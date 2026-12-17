"""Generated EMG checkpoint contention. No recordings or model imports."""
import importlib.util
import json
import os
import pickle
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.utils import atomic

EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments"
RUNNERS = ["2026-11-21-p11-18-emg-above-alpha", "2026-11-21-p11-19-multi-split"]


def load(script, root, monkeypatch):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(root))
    monkeypatch.setenv("P1119_OWN", str(root / "memo"))
    monkeypatch.setattr(sys, "path", sys.path.copy())
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        monkeypatch.setenv(key, "1")
    for key in ("CUDA_VISIBLE_DEVICES", "HIP_VISIBLE_DEVICES"):
        monkeypatch.setenv(key, "-1")
    spec = importlib.util.spec_from_file_location("emg_fixture", EXPERIMENTS / script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def held(monkeypatch):
    readers = []

    def install(name, timeout):
        calls = []
        elapsed = [0.]

        def publish(src, dst):
            calls.append(dst.name)
            if dst.name == name:
                if not readers:
                    readers.append((dst if dst.exists() else src).open("rb"))
                if os.name != "nt" and not readers[0].closed:
                    raise PermissionError("simulated sharing violation")
            os.replace(src, dst)

        def sleep(delay):
            assert delay > 0
            elapsed[0] += atomic.DEFAULT_TIMEOUT_S if timeout else delay
            if not timeout:
                readers[0].close()

        monkeypatch.setattr(atomic, "os", SimpleNamespace(replace=publish))
        monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=lambda: elapsed[0], sleep=sleep))
        return calls

    yield install
    for reader in readers:
        reader.close()


PUBLICATIONS = ["fake.feat.npy", "fake.lab.npz", "fake.done.json", "norm_generic_train.npz", "index.json", "DONE"]


@pytest.fixture
def generated_prep(tmp_path, monkeypatch):
    prep = load("2026-11-16-p11-01-emg-decoder/prep.py", tmp_path, monkeypatch)
    features = np.arange(2 * 32 * 12, dtype=np.float16).reshape(2, 32, 12)
    calls = []

    def generate(session, dest):
        calls.append(1)
        np.save(dest, features)
        arr = features.astype(float)
        return len(arr), arr.sum(axis=0), (arr ** 2).sum(axis=0)

    session = SimpleNamespace(user="generated", n_samples=84)
    prep.e2q = SimpleNamespace(read_metadata=lambda _: [], list_sessions=lambda _: [tmp_path / "fake.h5"],
                               Session=lambda _: nullcontext(session))
    prep.estimate_bytes = lambda _: 0
    prep.session_features = generate
    prep.session_labels = lambda *_: dict(key_frame=[1], key_tok=[2], prompt_lo=[0], prompt_hi=[2], dropped_keys=0)
    args = ["features", str(tmp_path), str(tmp_path), "--workers", "1", "--min-free-gb", "0"]
    return prep, args, features, calls


@pytest.mark.parametrize("target", PUBLICATIONS)
@pytest.mark.parametrize("timeout", [False, True])
def test_features_resume(target, timeout, tmp_path, generated_prep, held, capsys):
    prep, args, features, calls = generated_prep
    order = held(target, timeout)
    if timeout:
        if target.startswith("fake."):
            assert prep.main(args) == 1
            assert not (tmp_path / "sessions/fake.done.json").exists()
        else:
            with pytest.raises(PermissionError):
                prep.main(args)
        assert not (tmp_path / "DONE").exists()
    else:
        assert prep.main(args) == 0
        assert list(dict.fromkeys(order)) == PUBLICATIONS
        assert prep.main(args) == 0
        assert (tmp_path / "DONE").is_file()
        np.testing.assert_array_equal(np.load(tmp_path / "sessions/fake.feat.npy"), features)
        with np.load(tmp_path / "norm_generic_train.npz") as z:
            np.testing.assert_array_equal(z["mean"], features.astype(float).mean(axis=0))
            assert z["n_frames"] == 2
    assert calls == [1]
    assert capsys.readouterr().err.count(": retry 1 ") == 1


@pytest.mark.parametrize("damage", ["missing_lab", "missing_feat", "truncated", "wrong_session",
                                    "missing_count", "missing_marker", "short_feat", "short_lab",
                                    "wrong_lab"])
def test_rebuild_incomplete_nontraining_session(damage, tmp_path, generated_prep):
    prep, args, features, calls = generated_prep
    (tmp_path / "splits.json").write_text('{"generic_train":[]}')
    assert prep.main(args) == 0
    folder = tmp_path / "sessions"
    marker = folder / "fake.done.json"
    if damage.startswith("missing_") and damage != "missing_count":
        names = {"missing_feat": "fake.feat.npy", "missing_lab": "fake.lab.npz", "missing_marker": marker.name}
        (folder / names[damage]).unlink()
    elif damage.startswith("short_"):
        (folder / ("fake.feat.npy" if damage == "short_feat" else "fake.lab.npz")).write_bytes(b"broken")
    elif damage == "wrong_lab":
        (folder / "fake.lab.npz").write_bytes((folder / "fake.feat.npy").read_bytes())
    elif damage == "truncated":
        marker.write_text("{")
    else:
        rec = json.loads(marker.read_bytes())
        if damage == "wrong_session":
            rec["session"] = "other"
        else:
            del rec["n_keys"]
        marker.write_text(json.dumps(rec))
    with pytest.raises(ValueError, match="incomplete session"):
        prep.main(["index", str(tmp_path)])
    assert prep.main(args) == 0
    assert len(calls) == 2 and (tmp_path / "DONE").is_file()
    assert json.loads(marker.read_bytes())["session"] == "fake"
    np.testing.assert_array_equal(np.load(folder / "fake.feat.npy"), features)
    with np.load(folder / "fake.lab.npz") as lab:
        np.testing.assert_array_equal(lab["key_tok"], [2])
    assert prep.main(args) == 0 and len(calls) == 2


def test_failed_repair_retires_both_markers(tmp_path, generated_prep):
    prep, args, _, calls = generated_prep
    assert prep.main(args) == 0
    marker = tmp_path / "sessions/fake.done.json"
    marker.write_text("{")
    generate = prep.session_features

    def interrupt(*args):
        assert not marker.exists() and not (tmp_path / "DONE").exists()
        raise RuntimeError("interrupted repair")

    prep.session_features = interrupt
    assert prep.main(args) == 1
    assert not marker.exists() and not (tmp_path / "DONE").exists()
    prep.session_features = generate
    assert prep.main(args) == 0 and len(calls) == 2
    marker.write_text("{")
    assert prep.process_one("fake.h5", str(tmp_path))["session"] == "fake"
    assert len(calls) == 3


@pytest.mark.parametrize("runner", RUNNERS)
@pytest.mark.parametrize("target", ["feat-w1.pkl", "row.json"])
@pytest.mark.parametrize("timeout", [True, False])
def test_draw_saves(runner, target, timeout, tmp_path, monkeypatch, held, capsys):
    mod = load(runner + "/run.py", tmp_path, monkeypatch)
    mod.p17 = lambda: SimpleNamespace(m14=lambda: SimpleNamespace(Analyser=GeneratedAnalyser))
    path = mod.own(target)
    memo = mod.make_analyser(1)
    memo.memo["new"] = 2
    memo.dirty = 1
    path.write_bytes(b"old")
    calls = held(target, timeout)
    save = memo.save if path.suffix == ".pkl" else lambda: mod.save_json(memo.memo, path)
    if timeout:
        with pytest.raises(PermissionError):
            save()
        assert path.read_bytes() == b"old" and memo.dirty == 1
    else:
        save()
        if path.suffix == ".pkl":
            assert path.read_bytes() == pickle.dumps(memo.memo, protocol=4)
            assert memo.dirty == 0 and mod.make_analyser(1).memo == memo.memo
        else:
            assert path.read_bytes() == (json.dumps(memo.memo, indent=1) + "\n").encode()
    assert calls == [target, target]
    assert capsys.readouterr().err.count(": retry 1 ") == 1


def test_split_and_empty_memo(tmp_path, monkeypatch, held, capsys):
    prep = load("2026-11-16-p11-01-emg-decoder/prep.py", tmp_path, monkeypatch)
    prep.e2q = SimpleNamespace(read_metadata=lambda _: [])
    split = {"generic_train": ["generated"], "counts": {"train": 1}}
    prep.make_splits = lambda _: split
    calls = held("splits.json", False)
    assert prep.main(["splits", str(tmp_path), str(tmp_path)]) == 0
    assert json.loads((tmp_path / "splits.json").read_bytes()) == split
    mod = load(RUNNERS[1] + "/run.py", tmp_path, monkeypatch)
    mod.p17 = lambda: SimpleNamespace(m14=lambda: SimpleNamespace(Analyser=GeneratedAnalyser))
    memo = mod.make_analyser(1, empty=True)
    memo.dirty = 1
    memo.save()
    assert not mod.own("feat-w1.pkl").exists() and memo.dirty == 0
    assert calls == ["splits.json", "splits.json"]
    assert capsys.readouterr().err.count(": retry 1 ") == 1


class GeneratedAnalyser:
    def __init__(self):
        self.memo = {}
