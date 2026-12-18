"""Exercise runner serializers with generated objects, without starting studies."""

import ast
import hashlib
import json
import math
import os
import pickle
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

EXP = Path(__file__).resolve().parents[1] / "experiments"


def runner(script, *functions, **bindings):
    """Execute the checkout binding and real functions without dataset imports."""
    path = EXP / (script + ".py")
    tree = ast.parse(path.read_bytes())
    tree.body = [
        node for node in tree.body
        if (isinstance(node, ast.ImportFrom) and node.module in ("__future__", "pathlib", "runpy"))
        or (isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "_staged")
        or (isinstance(node, ast.FunctionDef) and node.name in functions)
    ]
    env = dict(__file__=str(path), json=json, np=np, math=math, pickle=pickle, hashlib=hashlib,
               time=time, **bindings)
    exec(compile(tree, str(path), "exec"), env)
    return SimpleNamespace(**env)


@pytest.fixture
def contention(monkeypatch):
    """Hold each new publication twice. Check the old and staged bytes on each retry."""
    real = os.replace
    attempts = []
    delays = []

    def replace(src, dst):
        pair = (src, dst, src.read_bytes(), dst.read_bytes() if dst.exists() else None)
        if len(attempts) % 3:
            assert pair == attempts[-1]
        attempts.append(pair)
        if len(attempts) % 3:
            raise PermissionError("sensitive detail")
        real(src, dst)

    monkeypatch.setattr(os, "replace", replace)
    monkeypatch.setattr(time, "sleep", delays.append)
    return attempts, delays


@pytest.mark.parametrize("script,func", [
    ("2026-11-08-m2-offer-words/run", "dump"),
    ("2026-11-08-m2-real-keystroke/run", "dump"),
    ("2026-11-11-emg-toronto/trust", "dump"),
    ("2026-11-11-g1-async-meg-trust/run", "dump"),
    ("2026-11-13-confirmatory-t12/t12", "dump"),
    ("2026-11-13-m2-18-empty-commits/t12_dryrun", "dump"),
    ("2026-11-13-m4-01-02-lookahead/t15", "dump"),
    ("2026-11-13-m4-06-real-replay/run", "write_events"),
    ("2026-11-14-m4-12-decoder-retrain/t15", "dump"),
    ("2026-11-16-p6-01-tracks/run", "dump"),
    ("2026-11-17-p6-02b-v02-entries/run", "save_json"),
    ("2026-11-21-p13-13-refreeze-cards/run", "save_stage"),
    ("2026-11-21-p14-54-willett-order-gate/run", "save_json"),
    ("2026-11-21-p5-33-withhold/run", "jdump"),
    ("2026-11-29-p14-31-t12-guard/run", "save"),
    ("2026-11-29-p14-32-toronto-cnn/run", "save"),
    ("2026-12-16-willett-calibration/run", "save"),
])
def test_save_helper(script, func, tmp_path, contention, capsys):
    mod = runner(script, func, "clean", "_clean", "digest", STAGES=tmp_path, OUT=tmp_path,
                 M2=SimpleNamespace(clean=dict), to_jsonable=dict)
    path = tmp_path / "results.json"
    path.write_bytes(b'{"old":1}')
    row = {"x": 2}
    expected = row
    if func == "write_events":
        mod.write_events(path, [row])
    elif func == "save_stage":
        mod.save_stage("results", row)
    elif func == "save" and "willett" in script:
        assert mod.save(path, row) == hashlib.sha256(path.read_bytes()).hexdigest()
    elif func == "save":
        mod.save("new", row)
        expected = {"old": 1, "new": row}
    else:
        getattr(mod, func)(row, path)
    attempts, delays = contention
    assert len(attempts) == 3 and delays == [0.05, 0.1]
    assert list(tmp_path.iterdir()) == [path]
    assert json.loads(path.read_bytes()) == expected
    assert capsys.readouterr().err.splitlines() == ["[atomic] replace retry 1", "[atomic] replace retry 2"]


def test_replay_checkpoint_survives_interrupt(tmp_path, contention):
    mod = runner("2026-11-17-p3-08-b2t25-collector-replay/run", "nbest_cached", log=lambda _: None)
    path = tmp_path / "cache.json"
    keys = list(map(str, range(101)))

    def interrupt(i):
        if i == 100:
            raise InterruptedError
        return [{"id": i}]

    with pytest.raises(InterruptedError):
        mod.nbest_cached(path, keys, range(101), interrupt, "generated")
    assert len(json.loads(path.read_bytes())) == 100
    decoded = []

    def resume(i):
        decoded.append(i)
        return [{"id": i}]

    assert mod.nbest_cached(path, keys, range(101), resume, "generated") == [[{"id": i}] for i in range(101)]
    assert decoded == [100]
    assert len(contention[0]) == 6


def test_grid_periodic_and_final(tmp_path, contention):
    path = tmp_path / "grid.pkl"
    identity = lambda x: x
    bt = SimpleNamespace(CONFIG={"word_decoder_fixed": {}},
                         B=SimpleNamespace(to_symbol_stream=identity, trial_stream=identity))
    dec = SimpleNamespace(phonemes=identity, make_wdec=lambda _: SimpleNamespace(decode=lambda _: []))
    ctx = SimpleNamespace(bt=bt, dec=dec, fit=[], test=[SimpleNamespace(index=i, truth_words="a") for i in range(101)])
    mod = runner("2026-11-17-p14-15-retune/run", "stage_grid", GRID_PKL=path, grid_points=lambda _: [(1, 2, 3)],
                 C=SimpleNamespace(b2t_ctx=lambda: ctx, log=lambda _: None))
    mod.stage_grid()
    assert [len(pickle.loads(a[2])["trials"]) for a in contention[0][::3]] == [100, 101]
    assert path.read_bytes() == contention[0][-1][2]


def test_binary_and_broken_diagnostics(tmp_path, contention, monkeypatch):
    mod = runner("2026-11-13-confirmatory-t12/decode")
    path = tmp_path / "secret.npz"

    def broken(_):
        raise OSError("closed")

    monkeypatch.setattr(sys, "stderr", SimpleNamespace(write=broken))
    with mod._staged(path) as tmp:
        np.savez(tmp, x=np.arange(3))
    assert len(contention[0]) == 3
    with np.load(path, allow_pickle=False) as result:
        assert result["x"].tolist() == [0, 1, 2]


@pytest.mark.parametrize("failure", ["serializer", "disk", "timeout"])
def test_cleanup_on_failure(tmp_path, monkeypatch, failure, capsys):
    mod = runner("2026-12-07-p6-15-timing-only/original_meg_index")
    path = tmp_path / "private.json"
    path.write_bytes(b"old")
    calls = []
    clock = [0]

    def fail(*args):
        calls.append(args)
        raise PermissionError if failure == "timeout" else OSError("disk")

    monkeypatch.setattr(os, "replace", fail)
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(time, "sleep", lambda _: clock.__setitem__(0, 61))
    with pytest.raises(OSError):
        with mod._staged(path) as tmp:
            tmp.write_bytes(b"partial")
            if failure == "serializer":
                raise OSError("write")
    assert len(calls) == {"serializer": 0, "disk": 1, "timeout": 2}[failure]
    assert capsys.readouterr().err.count("retry") == int(failure == "timeout")
    assert list(tmp_path.iterdir()) == [path] and path.read_bytes() == b"old"
