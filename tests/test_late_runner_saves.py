"""Check late runner publication with generated files, without study startup."""

import ast
import json
import os
import pickle
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.utils import atomic

EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"
WRITERS = [
    "2026-11-20-p11-13-intended-text-cards/cards.py",
    "2026-11-20-p14-41-willett-guard/run.py",
    "2026-11-20-p14-48-willett-lm-readout/run.py",
    "2026-11-20-p14-49-willett-gate-blocked-lm/run.py",
    "2026-11-20-p15-34-margin-guard/run.py",
    "2026-11-20-p3-12-emg-latency-budget/run.py",
    "2026-11-21-p14-55-willett-gate-robustness/run.py",
    "2026-11-21-p14-57-direction-aware-offer/run.py",
    "2026-11-22-p14-59-ship-lo/run.py",
    "2026-11-22-p5-36-frame-order/run.py",
    "2026-11-22-p5-36b-two-direction-lm/run.py",
    "2026-11-22-p5-37-fixed-threshold/run.py",
    "2026-11-23-p14-60-ship-direction-gate/run.py",
    "2026-11-23-p5-38-fast-direction-gate/run.py",
    "2026-11-24-a1-things-eeg2-image-gate/a1data.py",
    "2026-11-24-p5-41-fast-builtin-direction-gate/run.py",
    "2026-11-25-p15-56-signal-check-tracks/run.py",
]


def fixture_writer(script, folder, messages):
    path = EXPERIMENTS / script
    tree = ast.parse(path.read_text(encoding="utf-8"))

    def capture(message, **kwargs):
        messages.append(message)
        raise BrokenPipeError("closed log")

    # Keep only the writer. The historical entry points can change process
    # settings, load other studies or construct data paths on import.
    env = dict(Path=Path, json=json, pickle=pickle, log=capture, print=capture)
    if script.endswith("a1data.py"):
        # This data module defines the restricted reader used by convert_eeg.
        exec(compile(tree, str(path), "exec"), env)
        data = np.arange(12, dtype=np.float32).reshape(2, 1, 2, 3)
        raw = folder / "generated.npy"
        raw.write_bytes(pickle.dumps(dict(preprocessed_eeg_data=data, times=np.arange(3),
                                          ch_names=["a", "b"]), protocol=4))

        def save():
            env["convert_eeg"](raw, folder, "test", data.shape)

        def check():
            np.testing.assert_array_equal(np.load(folder / "test.npy", allow_pickle=False), data)
            assert json.loads((folder / "test_meta.json").read_bytes())["shape"] == list(data.shape)

        return folder / "test.npy", save, check

    names = {"save_json", "make_live_pipeline"}
    tree.body = [n for n in tree.body if
                 (isinstance(n, ast.FunctionDef) and n.name in names)
                 or (isinstance(n, ast.ImportFrom) and n.module == "__future__")]
    exec(compile(tree, str(path), "exec"), env)
    obj = {"generated": [1, "caf\u00e9"]}
    if "make_live_pipeline" in env:
        # Only the superclass initialization is external to the local cache.
        class Base:
            def __init__(self, *args):
                pass

        env["R"] = SimpleNamespace(FrozenPipeline=Base)

        def open_cache():
            return env["make_live_pipeline"]("", None, {}, None, None, folder)

        cache = open_cache()
        cache.mine = obj
        cache.new = 1

        def save():
            assert cache.new == 1
            cache.save()

        def check():
            assert cache.new == 0 and open_cache().mine == obj

        return cache.mine_path, save, check

    dst = folder / "generated.json"

    def save():
        if "p15-34" in script:
            env["save_json"](dst, obj)
        else:
            env["save_json"](obj, dst)

    def check():
        assert json.loads(dst.read_bytes()) == obj

    return dst, save, check


@pytest.mark.parametrize("script", WRITERS)
@pytest.mark.parametrize("mode", ["release", "timeout", "permanent"])
def test_late_publication(script, mode, tmp_path, monkeypatch):
    messages = []
    dst, save, check = fixture_writer(script, tmp_path, messages)
    dst.write_bytes(b"previous")
    attempts = []
    elapsed = 0.0

    def replace(src, target):
        assert target == dst and src.parent == dst.parent and src != dst
        assert dst.read_bytes() == b"previous"
        attempts.append((src, src.read_bytes()))
        if mode == "permanent":
            raise FileNotFoundError("unrelated failure")
        if os.name != "nt" and not reader.closed:
            raise PermissionError("simulated sharing violation")
        os.replace(src, target)

    def sleep(delay):
        nonlocal elapsed
        assert delay > 0
        elapsed += atomic.DEFAULT_TIMEOUT_S if mode == "timeout" else delay
        if mode == "release":
            reader.close()

    with dst.open("rb") as reader, monkeypatch.context() as patch:
        patch.setattr(atomic, "os", SimpleNamespace(replace=replace))
        patch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: elapsed, sleep=sleep))
        if mode == "release":
            save()
        else:
            with pytest.raises(PermissionError if mode == "timeout" else FileNotFoundError):
                save()
            assert reader.read() == dst.read_bytes() == b"previous"
            assert not (tmp_path / "test_meta.json").exists()

    assert len(attempts) == (1 if mode == "permanent" else 2)
    assert attempts[0] == attempts[-1]
    expected = "Retrying array save after file contention" if script.endswith("a1data.py") else (
        "Retrying save after file contention"
    )
    assert messages == ([] if mode == "permanent" else [expected])
    if mode != "release":
        save()  # Retry the same save after the reader closes.
    assert not attempts[0][0].exists()
    assert dst.read_bytes() == attempts[0][1]
    check()
