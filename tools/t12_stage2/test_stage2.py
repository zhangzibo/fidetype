"""Generated CPU-only checks of the prospective T12 wrapper."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stage2 as s

U1 = tuple(f"{arm}-U1-s{seed}" for arm in ("F", "FB", "SH", "ST", "OR", "CR", "FBX") for seed in (0, 1))


def test_normal_command_only_rehearses(tmp_path):
    code = """
import os, runpy, sys
def deny(event, args):
    if event == 'open' and args[2] & (os.O_CREAT | os.O_TRUNC | os.O_RDWR | os.O_WRONLY):
        raise AssertionError('write')
    if event in ('os.mkdir', 'os.remove', 'os.rename', 'socket.connect'):
        raise AssertionError(event)
sys.addaudithook(deny)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
assert 'torch' not in sys.modules
"""
    cmd = [sys.executable, "-I", "-B"]
    p = subprocess.run([*cmd, "-c", code, s.__file__, "--dry-run"], check=True, cwd=tmp_path,
                       capture_output=True, timeout=30)
    doc = json.loads(p.stdout)
    assert doc["trainer_blob"] == "6d3251706142ede343786943fcb7c73483ec33dc"
    assert not doc["admission_checked"] and not doc["training_started"] and not doc["measured_runs"]
    assert doc["base"] == list(range(7)) and doc["tuning"] == 7
    assert doc["replay"] == list(range(8, 24)) and doc["primary"] == list(range(19, 24))
    assert doc["fixture_windows"] == [[24, 45, 11 + i] for i in range(16)]
    order = doc["execution_order"]
    assert order[:4] == ["F-U1-s0", "FB-U1-s0", "F-U1-s1", "FB-U1-s1"]
    assert order[10:12] == ["CR-U1-s0", "CR-U1-s1"] and order[-2:] == ["FBX-U1-s0", "FBX-U1-s1"]
    assert len(order) == len(set(order)) == 24 and set(U1) <= set(order)
    assert doc["planned_fit_slots"] == {name: 0 if name.startswith("F-") else 32 for name in order}
    for options in ([], ["--dry-run", "--run", "base"]):
        p = subprocess.run([*cmd, s.__file__, *options], cwd=tmp_path, capture_output=True, timeout=30)
        assert p.returncode == 2 and not p.stdout
    assert not list(tmp_path.iterdir())


def test_pin_before_loading(monkeypatch):
    monkeypatch.setitem(s.PINS, "t12_stage2_wrapper.py", "0" * 40)
    with pytest.raises(ValueError, match="source mismatch"):
        s.sources()


@pytest.fixture(scope="module")
def setup():
    adapter, cfg = s.sources()
    return adapter, cfg, s.fixture(adapter)


def test_frozen_entry_and_loader_no_training(tmp_path, monkeypatch, setup):
    """Intercept the first output operation of the real main, before logging, torch setup or model creation."""
    adapter, cfg, rows = setup
    view, out = tmp_path / "generated", tmp_path / "derived" / "e2-t12" / "base"
    view.mkdir()
    base = []
    for d, row in enumerate(rows[:7]):
        path = view / (row.name + ".npz")
        counts = (20, 1, 1)
        data = {}
        for part, n in zip(s.PARTS, counts, strict=True):
            data[part + "_n"] = n
            data[part + "_known"] = [True] * n
            for i in range(n):
                data[f"{part}_X{i}"] = np.zeros((40, 512), dtype=np.float16)
                data[f"{part}_ph{i}"] = np.array([d + 1], dtype=np.int16)
        data["train_known"][0] = False
        data["train_ph1"] = np.array([], dtype=np.int16)
        data["train_ph2"] = np.arange(1, 5, dtype=np.int16)  # 40 bins give only three frames
        np.savez(path, **data)
        base.append(replace(row, counts=counts, archive=hashlib.sha256(path.read_bytes()).hexdigest(),
                            eligible=(tuple(range(3, 20)), (0,), (0,))))
    manifest = tuple(base) + rows[7:]
    expected = s.fingerprint(manifest)
    # This CPU environment need only provide numpy. Expose the import-time names
    # used by the pinned source, with no tensors, device probes or optimizer.
    torch = ModuleType("torch")
    torch.nn = ModuleType("torch.nn")
    torch.nn.Module = object
    torch.nn.functional = ModuleType("torch.nn.functional")
    torch.backends = SimpleNamespace(cudnn=SimpleNamespace(enabled=False))
    torch.no_grad = lambda: (lambda f: f)
    with monkeypatch.context() as imports:
        for module in (torch, torch.nn, torch.nn.functional):
            imports.setitem(sys.modules, module.__name__, module)
        trainer = adapter._load_trainer()
    monkeypatch.setattr(s, "sources", lambda: (adapter, cfg))
    monkeypatch.setattr(adapter, "_load_trainer", lambda: trainer)

    class BeforeWrite(Exception):
        pass

    def stop(path, *args, **kwargs):
        assert path == out == trainer.RUN and trainer.DERIVED == view
        assert sys.argv == [trainer.__file__]
        assert sys._getframe(1).f_code is trainer.main.__code__
        raise BeforeWrite

    def call():
        s.fit_base(manifest, expected, view, out, completed=U1, used_seconds=0)

    original = sys.argv
    with monkeypatch.context() as guard:
        guard.setattr(Path, "mkdir", stop)
        with pytest.raises(BeforeWrite):
            call()
    assert sys.argv is original and not out.parent.exists()
    names, loaded = trainer.load_parts(("train", "val"))
    assert names == [r.name for r in base]
    for part, n in (("train", 17), ("val", 1)):
        assert [(day, int(ph[0])) for day, _, ph in loaded[part]] == [(i, i + 1) for i in range(7) for _ in range(n)]
    extra = view / (rows[7].name + ".npz")
    extra.touch()
    with pytest.raises(ValueError, match="base only"):
        call()
    extra.unlink()
    (view / (base[0].name + ".npz")).write_bytes(b"changed")
    with pytest.raises(ValueError, match="archive changed"):
        call()
    assert not out.parent.exists()


def test_layout_rejects_drift_short_day_and_aliases(setup):
    adapter, _, rows = setup
    digest = s.fingerprint(rows)
    with pytest.raises(ValueError, match="manifest"):
        s.layout(adapter, rows[::-1], digest)
    short = (tuple(range(48)), tuple(range(12)), tuple(range(9)))
    for invalid in (rows[:-1], rows[::-1], (rows[1], *rows[1:]),
                    (*rows[:7], replace(rows[7], eligible=short), *rows[8:]),
                    (*rows[:-1], replace(rows[-1], eligible=short)),
                    (*rows[:-1], replace(rows[-1], partitions=rows[0].partitions))):
        with pytest.raises(ValueError):
            s.layout(adapter, invalid, s.fingerprint(invalid))


@pytest.mark.parametrize(("rented", "limit"), [(False, 82), (True, 22)])
def test_stage_start(rented, limit):
    s.check_start(U1, limit * 3600, rented=rented)
    for bad in (limit * 3600 + 1, float("nan"), float("inf"), -1, False):
        with pytest.raises(ValueError):
            s.check_start(U1, bad, rented=rented)
    with pytest.raises(ValueError):
        s.check_start(U1[1:], 0, rented=rented)


def test_base_stop_uses_last_epoch_and_requires_terminal_status():
    def epochs(values):
        return [dict(epoch=i, val_per=v, train_loss=1, val_loss=1) for i, v in enumerate(values, 1)]

    early = dict(status="early_stopped", epoch=21, best_per=0.2, best_epoch=1, bad=20)
    boundary = epochs([0.2] + [0.3] * 20)
    s.check_terminal(early, boundary)
    s.check_terminal(dict(status="done", epoch=120, best_per=0.002, best_epoch=120, bad=0),
                     epochs([i / 500 for i in range(120, 0, -1)]))
    with pytest.raises(ValueError, match="validation history"):
        s.check_terminal(dict(early, best_per=0.29), boundary)
    with pytest.raises(ValueError, match="base stop"):
        s.check_terminal(early, epochs([0.2] + [0.31] * 20))
    with pytest.raises(ValueError, match="non-finite"):
        s.check_terminal(early, epochs([float("nan")] + [0.3] * 20))
    for status in ("done", "running", "stopped"):
        with pytest.raises(ValueError, match="incomplete"):
            s.check_terminal(dict(status=status, epoch=21), boundary)
    with pytest.raises(ValueError, match="incomplete"):
        s.check_terminal(early, epochs([0.3] * 20 + [0.2]))


def test_calibration_stop():
    s.pre_replay((True,) * 45 + (False,) * 25, 70)
    for flags in ((False,) * 70, (True,) * 44 + (False,) * 26, (True,) * 69, (1,) * 70):
        with pytest.raises(ValueError):
            s.pre_replay(flags, 70)


def test_paired_grid_ties_and_denominators():
    a, b = s.LR
    rows = {69: (1, 4), 70: (2, 1)}
    assert s.choose_grid({a: rows, b: rows}, 71) == (a, 150)
    assert s.choose_grid({a: rows, b: {69: (0, 4), 70: (2, 1)}}, 71) == (b, 150)
    for bad in ({69: (1, 4)}, {68: (1, 4), 70: (2, 1)}, {69: (0, 5), 70: (0, 0)}, {69: (0, 1), 70: (1, 4)}):
        with pytest.raises(ValueError):
            s.choose_grid({a: rows, b: bad}, 71)


def test_fit_chronology_and_cr_exclusion(setup):
    _, _, rows = setup
    stream = s.items(8, rows[8])
    assert stream[47:49] == ((8, "train", 47), (8, "val", 0))
    assert stream[59:61] == ((8, "val", 11), (8, "pool", 0))
    sparse = replace(rows[8], eligible=((0, 3), (1,), (2,)))
    assert s.items(8, sparse) == ((8, "train", 0), (8, "train", 3), (8, "val", 1), (8, "pool", 2))
    s.check_fit(8, "day", set(stream[:24]), stream, set(), set())
    for bad in (stream[24], stream[68], stream[69], (7, "train", 0), (9, "train", 0)):
        with pytest.raises(ValueError):
            s.check_fit(8, "day", {bad}, stream, set(), set())
    s.check_fit(8, "nightly", set(stream), stream, set(), set())
    for phase in ("day", "nightly"):
        with pytest.raises(ValueError):
            s.check_fit(8, phase, {stream[0]}, stream, set(), {stream[0]})
        with pytest.raises(ValueError):
            s.check_fit(8, phase, set(), stream, {(7, "train", 0)}, set())
