"""Generated inputs only. No model or outcome evaluation."""
import importlib.util
import io
import json
import pickle
from pathlib import Path
import sqlite3
from types import SimpleNamespace
import zipfile

import numpy as np
import pytest

from fidetype.trust.dropin import _run_controls


spec = importlib.util.spec_from_file_location("audit_sources", Path(__file__).with_name("audit_sources.py"))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_mask_and_session_order(tmp_path):
    sessions = ["b", "a"]
    texts = {}
    for s in sessions:
        texts[s] = {"val_eval": ["sample"] * 12}
        mask = np.arange(12) % 3 == 1
        np.savez(tmp_path / (s + ".npz"), val_eval_known=mask, val_eval_n=len(mask),
                 **{f"val_eval_ph{i}": [0] for i in np.flatnonzero(mask)})
    rows, total = audit.historical_order(tmp_path, sessions, texts, "val_eval")
    assert total == 24
    assert [k for k, _ in rows] == [f"{s}|val_eval|{i}|L0" for s in sessions for i in (1, 4, 7, 10)]
    texts["a"]["val_eval"].pop()
    with pytest.raises(ValueError, match="mask"):
        audit.historical_order(tmp_path, sessions, texts, "val_eval")


def test_preparation_roster(tmp_path):
    roster = audit.read(audit.HERE.parent / "2026-11-13-m4-01-02-lookahead/results/prep.json")
    sessions = [r["session"] for r in roster["sessions"]]
    path = tmp_path / "sessions.json"
    path.write_text(json.dumps(sessions))
    assert audit.session_order(tmp_path) == sessions
    for changed in (sessions[::-1], sessions[:-1] + ["replacement"]):
        path.write_text(json.dumps(changed))
        with pytest.raises(ValueError, match="session order"):
            audit.session_order(tmp_path)


@pytest.mark.parametrize("member", ["known.npy", "n.npy", "ph0.npy", "known", "n", "ph0", "known.npy.npy"])
def test_ambiguous_session_member(tmp_path, member):
    path = tmp_path / "a.npz"
    np.savez(path, val_select_n=2, val_select_known=[True, False], val_select_ph0=[0], val_select_ph1=[1])
    extra = io.BytesIO()
    np.save(extra, [False, True])
    with zipfile.ZipFile(path, "a") as archive:
        name = "val_select_" + member
        if name in archive.namelist():
            with pytest.warns(UserWarning, match="Duplicate name"):
                archive.writestr(name, extra.getvalue())
        else:
            archive.writestr(name, extra.getvalue())
    with pytest.raises(ValueError, match="ambiguous session archive"):
        audit.historical_order(tmp_path, ["a"], {"a": {"val_select": ["x", "y"]}}, "val_select")


@pytest.mark.parametrize("count", [2.5, 2.0, [2], [[2]], True])
def test_exact_integer_count(tmp_path, count):
    labels = ["x"] if count is True else ["x", "y"]
    np.savez(tmp_path / "a.npz", val_eval_n=count, val_eval_known=[True] * len(labels),
             val_eval_ph0=[0], val_eval_ph1=[1])
    with pytest.raises(ValueError, match="integer scalar count"):
        audit.historical_order(tmp_path, ["a"], {"a": {"val_eval": labels}}, "val_eval")


def test_literal_memo_only(tmp_path):
    path = tmp_path / "memo"
    valid = {b"x" * 20: [{"text": "abc", "score": -.5}, {"text": "def", "score": -.7}],
             b"y" * 20: []}
    path.write_bytes(pickle.dumps(valid, protocol=4))
    assert audit.plain_memo(path) == (valid, audit.sha(path))
    for data in (path.read_bytes() + b"x", pickle.dumps(Path("blocked"))):
        path.write_bytes(data)
        with pytest.raises(ValueError):
            audit.plain_memo(path)


def test_sqlite_exact_hits_and_no_side_files(tmp_path):
    path = tmp_path / "test cache.sqlite"
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE scores (k TEXT PRIMARY KEY, v TEXT)")
    db.execute("INSERT INTO scores VALUES ('fake', '-1.25')")
    db.commit()
    db.close()
    before = audit.sha(path)
    summary, private = audit.cache_probe(path, {"fit": ["fake", "Fake", "fake"]})
    assert private == {"fit": [-1.25, None, -1.25]}
    assert summary["hits"] == {"fit": 2} and "fake" not in json.dumps(summary)
    assert list(tmp_path.iterdir()) == [path] and audit.sha(path) == before
    (tmp_path / (path.name + "-wal")).touch()
    with pytest.raises(ValueError, match="active"):
        audit.cache_probe(path, {})


def test_null_addresses_reproduce_sdk_without_decoding():
    xs = [np.full((i, 4), -np.log(4), dtype=np.float32) for i in (2, 5, 7)]
    xs[1][:, 0] += np.arange(5) * 1e-5
    native, candidate = (np.random.default_rng(0) for _ in range(2))
    for gen in (native, candidate):
        gen.permutation(len(xs))
    draws = iter(audit.controls(xs, candidate))

    def check(x, scale):
        kind, expected = next(draws)
        assert scale == ("logits" if kind == "uniform" else "log_probs")
        np.testing.assert_array_equal(x, expected)
        return SimpleNamespace(action="withhold")

    stub = SimpleNamespace(_codec=SimpleNamespace(vocab=list("abcd"), input_scale="log_probs"),
                           _decide_quiet=check)
    _run_controls(stub, xs, "logits", native, 300, .05, None)
    assert next(draws, None) is None
