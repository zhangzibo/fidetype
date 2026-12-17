"""Generated inputs only. Never invoke the registered split or access study data."""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from fidetype.pretrained.lmreadout import posterior_features

spec = importlib.util.spec_from_file_location("whole_block_runner", Path(__file__).with_name("run.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def generated(n):
    def lp(tokens):
        scores = np.full((len(tokens), 4), -10.)
        scores[np.arange(len(tokens)), tokens] = 0
        return (scores - np.log(np.exp(scores).sum(axis=1, keepdims=True))).astype(np.float32)
    xs = [lp([0, 1, 0, 2, 0]) for _ in range(n)]
    ts = [lp([0] * 5) for _ in xs]
    extra = [dict(d=d, i=i, **posterior_features(x.astype(float), .01))
             for i, x in enumerate(ts) for d in range(1, 11)]
    return xs, ts, extra


def test_permutation_and_alignment():
    sizes = (8, 7, 11)
    seed, p, groups = run.structural(sizes)
    order = np.arange(sum(sizes))[::-1]
    slots = run.select(order, np.argsort(p))
    replay = np.random.default_rng(seed).permutation(len(slots))
    got, *counts = run.dropin._group_split(replay, groups, seed)
    assert tuple(counts) == sizes
    assert run.select(slots, got) == run.select(slots, replay) == list(order)
    assert np.array_equal(np.asarray(groups)[got], np.repeat(range(3), sizes))


def test_gate_excludes_tail_and_requires_all_draws():
    xs, ts, extra = generated(12)
    pos = list(range(9))
    gate = run.fit_gate(xs, ts, pos, extra)
    xs[-1] = ts[-1]
    extra[-1]["peak"] = 1e9
    assert run.fit_gate(xs, ts, pos, extra).to_dict() == gate.to_dict()
    for bad in (extra[:-1], extra + extra[:1]):
        with pytest.raises(ValueError, match="draw"):
            run.fit_gate(xs, ts, pos, bad)


@pytest.mark.parametrize("arm", ["builtin", "lm"])
def test_synthetic_sdk_roundtrip(arm, tmp_path):
    sizes = (8, 7, 9)
    structure = run.structural(sizes)
    n = sum(sizes)
    xs, ts, extra = generated(n)
    vocab = ["<blank>", "a", "b", " "]
    cv = run.vocab_from_list(vocab, blank=0, vocab_type="char", vocab_id="generated")
    lm = run.CharNgramLM(order=3).train(["ab", "ba"] * 5)
    gate = run.fit_gate(xs, ts, structure[1][:-sizes[-1]].tolist(), extra)
    settings = dict(lm_weight=.5, bonus=1., beam=8, prune_logp=-8., n_best=8)

    def readout():
        return run.LmReadout(vocab, lm, settings, run.gate_from_dict(gate.to_dict()), blank=0)

    texts = ["ab"] * n
    for i in structure[1][::3]:
        texts[i] = "b"
    pair, rec = run.candidate(arm, xs, texts, ts, cv, readout, structure, sizes, tmp_path)
    assert rec["status"] == "frozen"
    assert rec["recheck"]["commits_match_sheet"]
    assert rec["ltt"] == dict(n=9, commits=0, wrong=0)
    g, ro = pair
    pool = run.pool_check(g, ro, xs[:2], rec["rules"])
    assert pool["changes_ok"] and rec["rules"]["R-C"]
    rows = [{"truth": "ab", "T": 5}] * 3
    cache = dict(real=xs[:3], timeshuf=ts[:3], zero=ts[:3])
    result = run.evaluate(g, ro if arm == "lm" else None, rows, cache, rec["rules"])
    assert result["commit_ci"] is None
    assert result["safe_wpm"]["value"] == 0
    assert result["counts"]["real"]["offers"] + result["counts"]["real"]["withholds"] == 3
    json.dumps([rec, result], allow_nan=False)


def test_review_gate(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["run.py"])
    monkeypatch.setattr(run, "structural", lambda *_: pytest.fail("entered study"))
    with pytest.raises(SystemExit) as exc:
        run.main()
    assert exc.value.code == 2


def test_array_checks_and_freeze(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "VOCAB", list(" abc"))
    files = run.Files(tmp_path)
    with pytest.raises(ValueError, match="freeze"):
        files.file("lp_test_real.npz")
    files.frozen = True
    path = tmp_path / "lp_test_real.npz"
    xs, _, _ = generated(2)
    np.savez(path, *xs)
    assert len(list(files.arrays("test", "real", [{"T": 5}] * 2))) == 2
    with pytest.raises(ValueError, match="shape"):
        list(files.arrays("test", "real", [{"T": 6}] * 2))
    np.savez(path, xs[0], xs[1] + 1)
    with pytest.raises(ValueError, match="changed"):
        files.file(path.name)
    fresh = run.Files(tmp_path)
    fresh.frozen = True
    with pytest.raises(ValueError, match="probabilities"):
        list(fresh.arrays("test", "real", [{"T": 5}] * 2))


def test_block_order_and_integrity():
    counts = [4, 2, 2, 1, 2, 2, 3, 2, 2, 2]
    rows = [{"session": i} for i, n in enumerate(counts) for _ in range(n)]
    order = run.allocation(rows, (2, 1, 3, 4))
    assert sorted(order) == list(range(len(rows)))
    sessions = [rows[i]["session"] for i in order]
    assert sessions == list(np.repeat([1, 2, 4, 5, 3, 6, 0, 7, 8, 9], [2]*4 + [1, 3, 4] + [2]*3))
    with pytest.raises(ValueError, match="block sizes"):
        run.allocation(rows[:-1], (2, 1, 3, 4))


def test_metadata_delays_test_checks():
    def row(i):
        return dict(key=f"s|sentences|{i}", session="s", trial=i, truth="a", T=3, block=i)

    val = min([1, 2], key=lambda i: run.hashlib.sha256(f"fidetype-p15-08-2026-11-19|val|0|{i}".encode()).hexdigest())
    meta = dict(pool=[row(3-val)], val=[row(val)], val_blocks={"0": val})
    counts = dict(pool=1, val=1)
    run.check_metadata(meta, ["s"], counts)
    meta.update(test=[row(3)], test_blocks={"0": 3})
    counts["test"] = 1
    run.check_metadata(meta, ["s"], counts)
    meta["test"][0]["block"] = val
    with pytest.raises(ValueError, match="test block"):
        run.check_metadata(meta, ["s"], counts)
    meta["test"] = meta["pool"]
    with pytest.raises(ValueError, match="trial"):
        run.check_metadata(meta, ["s"], counts)


def test_refusal_is_terminal(monkeypatch, tmp_path):
    def refuse(*args):
        control = run.dropin.ControlResult("user", "generated", 20, 2, 1, 0)
        raise run.ft.NullControlError("never copy this", [control])

    monkeypatch.setattr(run, "calibrate", refuse)
    sizes = (7, 8, 9)
    pair, rec = run.candidate("builtin", [], [], [], None, lambda: None, run.structural(sizes), sizes, tmp_path)
    assert pair is rec["test"] is rec["pool"] is None
    assert not rec["rules"]["R-cal"] and not rec["controls"][0]["passed"]
    assert "never copy this" not in json.dumps(rec)
    assert not list(tmp_path.iterdir())
