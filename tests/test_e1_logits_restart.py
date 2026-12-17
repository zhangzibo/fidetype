"""Fresh-process coverage for the GPU-capable E1 logits exporter, without Torch or recordings.

The generated backend substitutes only the model, tensor interface and dataset.
The real main loop handles batching, split selection, STOP and on-disk completion.
"""
import contextlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest


SCRIPT = (Path(__file__).resolve().parents[1] / "experiments" /
          "2026-11-20-p15-25-e1-same-lm" / "logits.py")
RUNS = ["R-b30-s0", "E-ball-s1", "E-b30-s0-labelshuf"]


@pytest.fixture
def exporter(monkeypatch):
    # The script prepends its own directory and imports a module named common.
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.delitem(sys.modules, "common", raising=False)
    spec = importlib.util.spec_from_file_location("generated_logits", SCRIPT)
    runner = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(runner)
        yield runner
    finally:
        sys.modules.pop("common", None)


def test_reader_conflicts_preserve_publication_order(exporter, tmp_path, monkeypatch, capsys):
    payload = tmp_path / "test.npy"
    metadata = tmp_path / "test.json"
    done = tmp_path / "DONE.json"
    payload.write_bytes(b"old")
    expected = np.arange(6).reshape(2, 3)
    replace = os.replace
    attempts = []

    def conflict(src, dst):
        first = dst not in attempts
        attempts.append(dst)
        assert not done.exists()
        if dst == payload:
            assert payload.read_bytes() == b"old" and not metadata.exists()
        else:
            np.testing.assert_array_equal(np.load(payload), expected)
            assert metadata.exists() == (dst == done)
        if first:
            # A new marker has no target yet. Hold its staged source instead.
            with (dst if dst == payload else src).open("rb"):
                if os.name == "nt":
                    return replace(src, dst)
                raise PermissionError("generated reader conflict")
        return replace(src, dst)

    monkeypatch.setattr(os, "replace", conflict)
    exporter.save_split(tmp_path, "test", [expected], [4], 9)
    exporter.C.save_json({"step": 9}, done)
    assert attempts == [payload, payload, metadata, metadata, done, done]
    assert capsys.readouterr().err.count("retry 1 in") == 3
    assert np.load(payload).dtype == np.float32
    assert json.loads(metadata.read_bytes()) == {"offsets": [0, 2], "idx": [4], "step": 9}
    assert json.loads(done.read_bytes()) == {"step": 9}


@pytest.mark.parametrize("blocked", ["test.npy", "test.json"])
def test_failed_publication_stays_resumable(exporter, tmp_path, monkeypatch, blocked):
    from fidetype.utils import atomic

    replace = os.replace
    clock = SimpleNamespace(now=0)
    clock.monotonic = lambda: clock.now
    clock.sleep = lambda _: setattr(clock, "now", 61)

    def conflict(src, dst):
        if dst.name == blocked:
            raise PermissionError("still open")
        return replace(src, dst)

    data = [np.ones((2, 3))]
    with monkeypatch.context() as patch:
        patch.setattr(atomic, "time", clock)
        patch.setattr(os, "replace", conflict)
        with pytest.raises(PermissionError, match="still open"):
            exporter.save_split(tmp_path, "test", data, [1], 3)
    assert (tmp_path / "test.npy").exists() == (blocked == "test.json")
    assert not (tmp_path / "test.json").exists()
    exporter.save_split(tmp_path, "test", data, [1], 3)
    assert json.loads((tmp_path / "test.json").read_bytes())["step"] == 3
    np.testing.assert_array_equal(np.load(tmp_path / "test.npy"), data[0])


def _child(root, stop_after):
    spec = importlib.util.spec_from_file_location("generated_logits", SCRIPT)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    common = runner.C
    common.OWN = common.OUT = root
    common.E1A_OUT = root / "generated"
    common.all_runs = lambda: RUNS
    common.peak_mb = lambda: 0
    xs = [np.arange(n * 98, dtype=np.float32).reshape(n, 98) for n in (4, 2, 3)]
    store = SimpleNamespace(x=xs, length=list(map(len, xs)), tgt=[0]*3,
                            meta=[{"session": 0}]*3, n_sessions=1,
                            splits={"test": [2, 0], "val": [1]})
    ctx = SimpleNamespace(trunk=None, ft=SimpleNamespace(max_frames=6))

    class Tensor:
        def __init__(self, values):
            self.values = values

        def to(self, device):
            assert device == "cpu"
            return self

        def cpu(self):
            return self

        def numpy(self):
            return self.values

    class Model(Tensor):
        def load_state_dict(self, state):
            self.values = state

        def eval(self):
            pass

        def __call__(self, x, sessions):
            scores = -x.values * self.values
            return Tensor(scores - np.logaddexp.reduce(scores, axis=-1, keepdims=True))

    def load(path, *, map_location, weights_only):
        assert map_location == "cpu" and weights_only
        with (root / "loads").open("a", encoding="utf8") as log:
            print(path.parent.name, file=log)
        if path.parent.name == stop_after:
            (root / "STOP").touch()
        return json.loads(path.read_bytes())

    def collate(rows):
        return {"x": np.stack([x for x, _, _ in rows]), "sess": np.zeros(len(rows))}

    sys.modules["torch"] = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False),
                                           __version__="fixture", load=load, no_grad=contextlib.nullcontext,
                                           from_numpy=Tensor)
    sys.modules["e1"] = SimpleNamespace(XBody=lambda *args: Model(None), collate=collate)
    backend = SimpleNamespace(WillettStore=lambda path: store, ctx_from_config=lambda *args: ctx)
    runner._load = lambda name, path: sys.modules["e1"] if name == "e1" else backend
    return runner.main([])


def _run(root, stop_after="", expected=0):
    env = dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1")
    result = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), str(root), stop_after],
                            env=env, cwd=root, capture_output=True, text=True, timeout=30)
    assert result.returncode == expected, result.stdout + result.stderr
    return (root / "loads").read_text().splitlines()


@pytest.mark.parametrize("count", [1, 2])
def test_stop_after_completed_model_and_resume(tmp_path, count):
    full, resumed = tmp_path / "full", tmp_path / "resumed"
    for root in (full, resumed):
        for step, name in enumerate(RUNS, 1):
            folder = root / "generated" / "runs" / name
            folder.mkdir(parents=True)
            (folder / "final.pt").write_text(json.dumps({"step": step, "model": step}))
            (folder / "licence.json").write_text('{"generated": true}')
    assert _run(full) == RUNS
    assert _run(resumed, RUNS[count-1], 3) == RUNS[:count]
    out = resumed / "lp"
    assert not (out / "DONE.json").exists()
    assert {p.name for p in out.iterdir()} == set(RUNS[:count])
    for name in RUNS[:count]:
        assert json.loads((out / name / "DONE.json").read_bytes())["run"] == name
    (resumed / "STOP").unlink()
    assert _run(resumed) == RUNS  # appended history, including the stopped process
    for parent in (out, full / "lp"):
        done = json.loads((parent / "DONE.json").read_bytes())
        assert (done["runs"], done["device"]) == (3, "cpu")  # exclude elapsed time and peak memory
        for step, name in enumerate(RUNS, 1):
            splits = ["test", "val", "shuf"] if step < 3 else ["test"]
            folder = parent / name
            assert json.loads((folder / "DONE.json").read_bytes())["splits"] == splits
            for split in splits:
                desc = json.loads((folder / f"{split}.json").read_bytes())
                assert desc["step"] == step
                assert desc["offsets"] == ([0, 2] if split == "val" else [0, 3, 7])
                assert np.load(folder / f"{split}.npy").shape == (desc["offsets"][-1], 98)

    def snapshot(parent):
        return {p.relative_to(parent): p.read_bytes() for p in parent.glob("*/*")}

    assert snapshot(out) == snapshot(full / "lp")


if __name__ == "__main__":
    raise SystemExit(_child(Path(sys.argv[1]), sys.argv[2]))
