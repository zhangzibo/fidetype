"""Exercise the historical save functions without running study startup or loading data."""

import ast
import importlib.util
import json
import os
import pickle
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.utils import atomic

ROOT = Path(__file__).resolve().parents[1]
PILOT = "2026-11-16-f1-e2-selfimprove-pilot/"
B1 = "2026-11-24-b1-memory-state-gate/b1run.py"
NULLS = "2026-11-30-cal-scores-label-nulls/run.py"


def source(name):
    return ast.parse((ROOT / "experiments" / name).read_bytes())


@pytest.fixture
def writers(monkeypatch):
    # Top-level study code changes thread counts, loads models or creates output directories.
    ns = dict(REPO=ROOT, Path=Path, np=np, json=json, sys=sys, importlib=importlib, pickle=pickle)
    monkeypatch.setitem(sys.modules, "_cal_scores_atomic", None)
    for name, funcs in [
        (NULLS, {"load_module", "save_record"}),
        (PILOT + "replay.py", {"save_state"}),
        (B1, {"jdump", "_jdefault", "save_features"}),
    ]:
        tree = source(name)
        tree.body = [n for n in tree.body if (
            isinstance(n, ast.FunctionDef) and n.name in funcs
            or isinstance(n, ast.ImportFrom) and n.module == "fidetype.utils.atomic"
            or isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "_atomic"
        )]
        with monkeypatch.context() as isolated:
            if name == NULLS:
                isolated.delitem(sys.modules, "fidetype")
            exec(compile(tree, name, "exec"), ns)
            if name == NULLS:
                assert "fidetype" not in sys.modules
    return SimpleNamespace(**ns)


@pytest.mark.parametrize("name,entry,call", [
    (PILOT + "replay.py", "run_arm", "save_state"),
    (PILOT + "replay_gated.py", "run_arm", "R.save_state"),
    (B1, "session_features", "save_features"),
    (NULLS, "save_items", "save_record"),
    (NULLS, "stage_e2q_groupctl", "save_record"),
])
def test_runner_routes_save(name, entry, call):
    function = next(n for n in source(name).body if isinstance(n, ast.FunctionDef) and n.name == entry)
    calls = [ast.unparse(n.func) for n in ast.walk(function) if isinstance(n, ast.Call)]
    assert calls.count(call) == 1


@pytest.mark.parametrize("kind", ["state", "stage", "features", "record"])
@pytest.mark.parametrize("failure", ["release", "timeout", "other"])
def test_resume_publication(tmp_path, monkeypatch, capsys, writers, kind, failure):
    path = tmp_path / {"state": "state.pkl", "stage": "gate.json",
                       "features": "session.npz", "record": "group.json"}[kind]
    staging = path.with_suffix({"stage": ".json.tmp", "features": ".part.npz"}.get(kind, ".tmp"))
    backend = writers._atomic if kind == "record" else atomic
    obj = {"days": [1, 2]}
    features = np.arange(6, dtype=np.float32).reshape(2, 3)

    def save():
        if kind == "state":
            writers.save_state(obj, path)
        elif kind == "stage":
            writers.jdump({"rank": np.int64(2)}, path)
        elif kind == "features":
            writers.save_features(path, main=features, y=np.array([0, 1]))
        else:
            writers.save_record(path, obj)

    # New features normally have no previous target. A scanner can hold the staged NPZ.
    if kind != "features":
        path.write_bytes(b"previous")
    replace = os.replace
    elapsed = [0.]
    attempts = []
    handles = []

    def publish(src, dst):
        assert src == staging and dst == path
        attempts.append(src.read_bytes())
        if failure == "other":
            raise FileNotFoundError("missing directory")
        if not handles:
            handles.append((src if kind == "features" else dst).open("rb"))
        if os.name != "nt" and not handles[0].closed:
            raise PermissionError("simulate Windows sharing violation")
        replace(src, dst)

    def sleep(delay):
        assert delay > 0
        elapsed[0] += delay
        if kind == "features":
            assert not path.exists()
        else:
            assert path.read_bytes() == b"previous"
        if failure == "timeout":
            elapsed[0] += backend.DEFAULT_TIMEOUT_S
        elif len(attempts) == 2:
            handles[0].close()

    monkeypatch.setattr(backend, "os", SimpleNamespace(replace=publish))
    monkeypatch.setattr(backend, "time", SimpleNamespace(monotonic=lambda: elapsed[0], sleep=sleep))
    try:
        if failure == "release":
            save()
        else:
            with pytest.raises(PermissionError if failure == "timeout" else FileNotFoundError):
                save()
    finally:
        for handle in handles:
            handle.close()
    logs = capsys.readouterr()
    assert not logs.out
    assert len(attempts) == {"release": 3, "timeout": 2, "other": 1}[failure]
    assert logs.err.count(": retry ") == len(attempts) - 1
    assert len(set(attempts)) == 1
    if failure != "release":
        if kind == "features":
            assert not path.exists()
        else:
            assert path.read_bytes() == b"previous"
        return
    assert not staging.exists() and path.read_bytes() == attempts[0]
    if kind == "features":
        with np.load(path, allow_pickle=False) as saved:
            np.testing.assert_array_equal(saved["main"], features, strict=True)
            np.testing.assert_array_equal(saved["y"], [0, 1])
    elif kind == "state":
        assert path.read_bytes() == pickle.dumps(obj)
    elif kind == "stage":
        assert path.read_text() == json.dumps({"rank": 2}, indent=1)
    else:
        assert path.read_text() == json.dumps(obj) + "\n"
