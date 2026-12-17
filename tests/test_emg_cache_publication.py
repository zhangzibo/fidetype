"""Generated reader contention for EMG runners and compressed training arrays."""

import ast
import importlib.util
import os
import pickle
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.utils import atomic

ROOT = Path(__file__).resolve().parents[1]
RUNNERS = {
    7: "2026-11-20-p11-07-emg-beam-lm",
    12: "2026-11-20-p11-12-emg-nosignal-gate",
    16: "2026-11-21-p11-16-emg-prefix-confidence",
    17: "2026-11-21-p11-17-emg-calibration-ci",
    21: "2026-11-21-p11-21-lx-margin",
    23: "2026-11-21-p11-23-shift-margin-steps",
    28: "2026-11-22-p11-28-bx3-headroom",
}


@pytest.fixture
def runner(number, tmp_path, monkeypatch):
    monkeypatch.setattr(os, "environ", os.environ.copy())
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setattr(sys, "path", sys.path.copy())
    path = ROOT / "experiments" / RUNNERS[number] / "run.py"
    spec = importlib.util.spec_from_file_location("emg_fixture", path)
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, mod)
    if number == 7:
        monkeypatch.setitem(sys.modules, "lmbeam", SimpleNamespace())
    # Historical read-only consumers can load runners under a pre-atomic SDK.
    with monkeypatch.context() as frozen:
        frozen.setitem(sys.modules, "fidetype.utils.atomic", None)
        spec.loader.exec_module(mod)
    mod.OWN = tmp_path
    mod.messages = []
    mod.log = mod.messages.append
    return mod


@pytest.fixture(params=[False, True], ids=["released", "timeout"])
def timeout(request, monkeypatch):
    """Use a real open reader on Windows and emulate its lock on POSIX."""
    elapsed = 0.0
    attempts = []

    def replace(src, dst):
        attempts.append(dst)
        assert src.parent == dst.parent and src != dst
        if os.name != "nt" and not reader.closed:
            raise PermissionError("held")
        os.replace(src, dst)

    def sleep(delay):
        nonlocal elapsed
        assert delay > 0
        elapsed += atomic.DEFAULT_TIMEOUT_S if request.param else delay
        if not request.param:
            reader.close()

    def publish(dst, save):
        nonlocal reader
        monkeypatch.setattr(atomic, "os", SimpleNamespace(replace=replace))
        monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: elapsed, sleep=sleep))
        with dst.open("rb") as reader:
            if request.param:
                with pytest.raises(PermissionError):
                    save()
            else:
                save()
        assert attempts == [dst, dst]
        return request.param

    reader = None
    return publish


@pytest.mark.parametrize("number", RUNNERS)
def test_json(number, runner, tmp_path, timeout):
    dst = tmp_path / "stage.json"
    dst.write_bytes(b"old")
    failed = timeout(dst, lambda: runner.save_json({"x": "é"}, dst))
    assert "retry 1" in runner.messages[0]
    assert dst.read_bytes() == (b"old" if failed else '{\n "x": "é"\n}\n'.encode())


@pytest.mark.parametrize("number", [7, 16, 17, 21, 23])
def test_memo(number, runner, tmp_path, timeout):
    class Base:
        def __init__(self):
            self.memo = {}

    name = {7: "guard-memo.pkl", 21: "feat-w2.pkl", 23: "feat-w2.pkl"}.get(number, "feat.pkl")
    dst = tmp_path / name
    old = pickle.dumps({"old": 1}, protocol=4)
    dst.write_bytes(old)
    runner.m14 = lambda: SimpleNamespace(Analyser=Base)
    runner.p16 = lambda: SimpleNamespace(make_analyser=Base)
    runner.p17 = lambda: runner
    if number == 7:
        obj = runner.GuardDecoder.__new__(runner.GuardDecoder)
        obj.memo = {}
        obj.load()
    else:
        obj = runner.make_analyser(2) if number in (21, 23) else runner.make_analyser()
    assert obj.memo == {"old": 1}
    obj.memo["new"] = 2
    obj.dirty = 3
    failed = timeout(dst, obj.save)
    assert "retry 1" in runner.messages[0]
    assert obj.dirty == (3 if failed else 0)
    assert dst.read_bytes() == (old if failed else pickle.dumps(obj.memo, protocol=4))


def test_compressed_cache(tmp_path, timeout, capsys):
    # Exercise the original helper without importing the optional torch runtime.
    path = ROOT / "src/fidetype/decoders/dataset.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_mmap_npz_member"]
    scope = dict(Path=Path, np=np, zipfile=zipfile)
    exec(compile(tree, str(path), "exec"), scope)
    load = scope["_mmap_npz_member"]
    dst = tmp_path / "sample.data.npy"
    np.save(dst, [1])
    os.utime(dst, (1000000000, 1000000000))
    src = tmp_path / "sample.npz"
    data = np.arange(6, dtype=np.float32).reshape(2, 3)
    np.savez_compressed(src, data=data)
    other = dst.with_suffix(".tmp.npy")
    other.write_bytes(b"other writer")
    result = []
    failed = timeout(dst, lambda: result.append(load(src, "data", tmp_path, src.name)))
    assert "retry 1" in capsys.readouterr().err
    assert other.read_bytes() == b"other writer"
    assert list(tmp_path.glob("*.tmp.npy")) == [other]
    if failed:
        np.testing.assert_array_equal(np.load(dst), [1])
    else:
        assert isinstance(result[0], np.memmap) and not result[0].flags.writeable
        np.testing.assert_array_equal(result[0], data, strict=True)
        result[0]._mmap.close()
