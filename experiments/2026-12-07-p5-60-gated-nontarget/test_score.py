"""Generated inputs only. No released weights, text assets or original bank required."""
import importlib.util
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

import numpy as np
import pytest


spec = importlib.util.spec_from_file_location("paired_score", Path(__file__).with_name("score.py"))
score = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)


def inputs():
    x = np.random.default_rng(22).normal(size=(8, 41)).astype(np.float32)
    return [x - np.logaddexp.reduce(x, axis=1, keepdims=True)]


class FixtureRelease(score.pretrained.PretrainedDecoder):
    def text_decoder(self):
        return lambda matrix: [{"text": "fixture one", "score": -1.0}, {"text": "fixture two", "score": -1.1}]


def test_normal_entry(tmp_path, monkeypatch, capsys):
    (tmp_path / "derived").mkdir()
    release = FixtureRelease(score.pretrained.info(score.MODEL), {}, cache_dir=tmp_path, weights=None)
    def load(name, **kwargs):
        assert (name, kwargs) == (score.MODEL, dict(weights=tmp_path, verify=True, download=False))
        return release

    monkeypatch.setattr(score.pretrained, "load", load)
    monkeypatch.setattr(score, "committed", lambda: None)
    monkeypatch.setattr(score, "templates", lambda derived: inputs())
    monkeypatch.setattr(score, "BANK", score.hb.make_nontarget(inputs(), n_segments=300, seed=0).digest())
    for name in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        monkeypatch.setenv(name, "-1")
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        monkeypatch.setenv(name, "1")
    args = ["--execute-reviewed", "--model-dir", str(tmp_path), "--data-root", str(tmp_path)]
    assert score.main(args) == 0
    output = capsys.readouterr().out
    assert "fixture one" not in output and str(tmp_path) not in output
    report = json.loads(output)
    assert report["guard_ids"] == {"shipped": score.GATED, "ungated": score.CONFIG}
    for kind in score.hb.NONTARGET_KINDS:
        old = report["arms"]["ungated"]["kinds"][kind]
        new = report["arms"]["shipped"]["kinds"][kind]
        assert old["unintended_output_rate"] == new["unintended_output_rate"]
        assert old["offer_rate"]["n"] == new["offer_rate"]["n"] == 300
        assert new["offer_rate"]["k"] == report["paired"][kind]["offers_retained"]
        assert old["offer_rate"]["k"] - new["offer_rate"]["k"] == report["paired"][kind]["offers_withheld"]
    assert report["paired"]["rest"]["offers_withheld"] > 0
    monkeypatch.setattr(score, "paired_actions", lambda *a: pytest.fail("recomputed saved pair"))
    assert score.main(args) == 0 and capsys.readouterr().out == output


def test_pair_admission():
    def guard(action, text):
        decision = SimpleNamespace(action=action, raw_action=action, text=text, choices=[],
                                   complete=True, n_words_committed=1)
        return SimpleNamespace(decide=lambda _: decision, audit_log=[])
    with pytest.raises(ValueError, match="invalid action"):
        score.paired_actions(guard("withhold", ""), guard("offer", ""), None)
    with pytest.raises(ValueError, match="retained decision"):
        score.paired_actions(guard("commit", "first"), guard("commit", "second"), None)
    bank = score.hb.make_nontarget(inputs(), n_segments=3, seed=0)
    with pytest.raises(ValueError, match="unmatched"):
        score.score_bank(bank, None, None, None, expected_digest="wrong", n_segments=3, software="fixture")


def test_partial_retry(tmp_path, monkeypatch):
    bank = score.hb.make_nontarget(inputs(), n_segments=4, seed=0)
    expected = [("offer", "withhold"), ("offer", "offer"), ("commit", "commit"), ("withhold", "withhold")] * 3
    args = (bank, SimpleNamespace(guard_id="a"), SimpleNamespace(guard_id="b"))
    kwargs = dict(expected_digest=bank.digest(), n_segments=4, software="fixture")
    path = tmp_path / "pairs.sqlite"
    for sequence in (expected[:5], expected[5:]):
        it = iter(sequence)
        monkeypatch.setattr(score, "paired_actions", lambda *a: next(it))
        db = sqlite3.connect(path)
        try:
            if len(sequence) == 5:
                with pytest.raises(StopIteration):
                    score.score_bank(*args, db, **kwargs)
            else:
                report = score.score_bank(*args, db, **kwargs)
        finally:
            db.close()
    for kind in bank.kinds():
        rate = report["arms"]["ungated"]["kinds"][kind]["offer_rate"]
        assert rate == dict(n=4, k=2, value=0.5, cp95=[0.0676, 0.9324])
        assert report["arms"]["shipped"]["kinds"][kind]["total_commits"] == 1
        assert report["paired"][kind] == dict(n=4, offers_retained=1, offers_withheld=1)


def test_template_roster(tmp_path):
    folder = tmp_path / "trust-reruns-m4-13"
    folder.mkdir()
    sessions = tmp_path / "m4-01-02-lookahead"
    sessions.mkdir()
    (sessions / "sessions.json").write_text('["b", "a"]')
    meta = folder / "decode-m4-13-long0-val_eval.json"
    metadata = dict(checkpoint_sha256=score.CHECKPOINT, part="val_eval", step=115000)
    meta.write_text(json.dumps(metadata))
    rows = {f"a|val_eval|{i}|x": np.array([[i]]) for i in reversed(range(700))}
    rows["b|val_eval|0|x"] = np.array([[-1]])
    rows["b|val_select|0|x"] = np.array([[-2]])
    np.savez(folder / "logprobs-m4-13-long0-val_eval.npz", **rows)
    actual = score.templates(tmp_path)
    assert all(x.dtype == np.float32 for x in actual)
    assert [x.item() for x in actual] == list(range(-1, 700))
    meta.write_text(json.dumps(dict(metadata, step=999)))
    with pytest.raises(ValueError, match="metadata"):
        score.templates(tmp_path)
