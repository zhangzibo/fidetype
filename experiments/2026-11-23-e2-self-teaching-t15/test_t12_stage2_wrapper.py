"""Generated T12 stage-2 contract tests. Never enter the training loop."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t12_stage2_wrapper as wrapper


def test_dry_run_is_write_free(tmp_path):
    # The audit hook covers absolute output paths as well as the scratch cwd.
    code = """
import os, runpy, sys
def deny_writes(event, args):
    if event == 'open' and args[2] & (os.O_CREAT | os.O_TRUNC | os.O_RDWR | os.O_WRONLY):
        raise AssertionError('unexpected file write')
    if event in ('os.mkdir', 'os.remove', 'os.rename'):
        raise AssertionError('unexpected mutation')
sys.addaudithook(deny_writes)
sys.argv = [sys.argv[1], '--dry-run']
runpy.run_path(sys.argv[0], run_name='__main__')
assert 'torch' not in sys.modules
"""
    env = dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1")
    proc = subprocess.run([sys.executable, "-I", "-B", "-c", code, wrapper.__file__],
                          cwd=tmp_path, env=env, check=True, capture_output=True, timeout=30)
    result = json.loads(proc.stdout)
    roster = wrapper.generated_roster()
    assert result["base"] == roster[:7] and result["tuning"] == roster[7]
    assert result["replay"] == roster[8:24] and result["primary"] == roster[19:24]
    windows = result["windows"]
    assert [day["session"] for day in windows if day["primary"]] == roster[19:24]
    assert [(day["phase_a"], day["phase_b"], day["phase_c"]) for day in windows] == [
        (24, 45, 3 + i) for i in range(16)]
    assert set(result["runs"]) == {f"{a}-{u}-s{s}" for a in ("F", "FB", "ST", "OR", "SH")
                                   for u in ("U1", "U2") for s in (0, 1)}
    assert list(tmp_path.iterdir()) == []


def test_invalid_rosters():
    roster = wrapper.generated_roster()
    for bad in (roster[:-1], roster[::-1], [roster[1], *roster[1:]]):
        with pytest.raises(ValueError):
            wrapper.schedule(bad)
    with pytest.raises(ValueError, match="S8-S23"):
        wrapper.dry_run(roster, {s: (40, 20, 15) for s in roster[7:]})


def test_real_adapter_and_frozen_loader(tmp_path, monkeypatch):
    import numpy as np

    roster = wrapper.generated_roster()
    view = tmp_path / "generated"
    view.mkdir()
    for index, session in enumerate(roster[:7]):
        parts = {}
        for part, offset in (("train", 1), ("val", 11)):
            parts.update({part + "_known": [True], part + "_n": 1,
                          part + "_ph0": [index + offset],
                          part + "_X0": np.zeros((40, 512), np.float16)})
        np.savez(view / (session + ".npz"), **parts)
    module = wrapper._load_trainer()
    out = tmp_path / "e2-t12" / "base"
    calls = []

    def main():
        assert sys.argv == [module.__file__]
        assert module.RUN == out and module.DERIVED == view
        names, parts = module.load_parts(("train", "val"))
        assert names == roster[:7]
        for part, offset in (("train", 1), ("val", 11)):
            assert [(si, int(ph[0])) for si, x, ph in parts[part]] == [
                (i, i + offset) for i in range(7)]
        calls.append(True)

    monkeypatch.setattr(module, "main", main)
    monkeypatch.setattr(wrapper, "_load_trainer", lambda: module)
    wrapper.fit_base(roster, view, out)
    # Reject leakage even if the extra archive cannot be read.
    (view / (roster[7] + ".npz")).touch()
    with pytest.raises(ValueError, match="base archives"):
        wrapper.fit_base(roster, view, out)
    assert calls == [True] and not out.exists()


def test_pin_mismatch_fails_before_import(monkeypatch):
    monkeypatch.setattr(wrapper.subprocess, "check_output", lambda *a, **kw: b"changed")
    with pytest.raises(ValueError, match="digest"):
        wrapper._load_trainer()
