"""Generated inputs only. No timing measurements."""
import importlib.util
import itertools
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("cost", Path(__file__).with_name("run.py"))
cost = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cost)


@pytest.mark.parametrize("arm", ["end", "stream"])
def test_decoding_and_final_chunk(monkeypatch, tmp_path, arm):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setattr(cost, "clock", itertools.count().__next__)
    lf = cost.historical()
    p, r = lf.p1107(), lf.p1111()
    from fidetype.lm.ngram import CharNgramLM

    lm = CharNgramLM(order=2).train(["ab ab", "ba ba", "aa bb"])
    monkeypatch.setattr(p, "lm", lambda: lm)
    monkeypatch.setattr(p, "lex_norm", lambda: frozenset(["ab"]))
    monkeypatch.setattr(lf, "load_json", lambda f: dict(words=["ab"], k_min=1, r_min=0, r_max=1000))
    monkeypatch.setattr(r.DEC, "load_cache", lambda: pytest.fail("memo read"))
    monkeypatch.setattr(r.DEC, "beam", r.beam_nbest)
    monkeypatch.setattr(lf.Learned, "digest", lambda self: "c71fc7ed44fa")
    monkeypatch.setattr(cost, "read", lambda path: dict(mean=[0]*10, scale=[1]*10, lo=[-20]*10,
                                                        hi=[20]*10, coef=[.01]*10, intercept=2, dropped=[]))
    fn = cost.Confidence(lf, arm)
    v = fn.an.KV
    ids = [0, 0, 0, v.index("a"), v.index("a"), 0, v.index("b"), 0, 0]
    x = np.full((len(ids), len(v)), -20.)
    x[np.arange(len(ids)), ids] = 0.
    beam = cost.second_beam(v)
    for i in range(0, len(x), 4):
        beam.push(x[i:i+4])
    assert cost.finish(beam) == r.beam_nbest(x)
    expected = fn.an.analyse(x, "FL")
    assert expected["status"] == "ok"
    pushed, model = [], []

    def end():
        assert fn(x) == lf.two_item(expected["top"], fn.decode.conf(expected))
        return SimpleNamespace(action="offer", text=None, complete=True, n_words_committed=0, p_top1=.7)

    session = SimpleNamespace(push=lambda chunk: pushed.append(len(chunk)) or chunk, end=end)
    guard = SimpleNamespace(session=lambda: session, audit_log=[])
    with fn.installed():
        d, times = cost.window(x, guard, fn, SimpleNamespace(push=model.append))
        assert fn.analysis == expected
        assert d["gate"] and d["top1"] == "ab"
        assert model == [0, 4, 8] and pushed == [4, 4, 1]
        assert len(times["chunks"]) == 2
        assert times["D"] > times["last_push"] and times["ctc"] > 0
        nested = times["callback_beam"] + times["ctc"]
        assert nested == times["callback_beam_plus_ctc"] < times["callback_inclusive"]
        assert times["D"] >= times["callback_inclusive"] + times["last_push"]
        assert times["beam_plus_ctc"] == nested + times["last_second_push"]
        assert (times["last_second_push"] > 0) == (arm == "stream")
        assert (times["earlier_beam"] > 0) == (arm == "stream")
        fn.start()
        blank = x[:2]
        fn.push(blank)
        assert fn(blank) == [] and fn.exact_s == fn.beam_s == 0
    assert not list(tmp_path.iterdir())


def test_identity():
    d = dict(action="commit", text="abc", complete=True, n_words_committed=1,
             top1="abc", gate=True, p_top1=.8)
    assert cost.agrees(d, dict(d, p_top1=.8001))
    for k, v in dict(action="offer", text="ab", complete=False, n_words_committed=0,
                     top1="a", gate=False, p_top1=np.nan).items():
        assert not cost.agrees(d, {**d, k: v})


def test_percentile_and_control_evidence(tmp_path):
    path = tmp_path / "rows.jsonl"
    rows = [dict(kind=k, index=i, match=True, commit=k=="real" and i<285,
                 timing=dict(D=.05 if i<1160 else .06, chunks=[.04]))
            for k in cost.KINDS for i in range(cost.N)]
    score = dict(n_commits=285, n_wrong_commits=52, wrong_commit_rate=52/cost.N,
                 control_shuffled_commits=0, control_zeros_commits=0,
                 safe_v01=dict(status="certified", value=6.80, ci=[4.49,9.63]))

    def summary():
        path.write_text("".join(json.dumps(row)+"\n" for row in rows), encoding="utf8")
        return cost.summarize(path, score, True)

    assert summary()["budget"] and summary()["quality"]
    rows[1159]["timing"]["D"] = .051
    rows[-1]["match"] = False
    assert not summary()["budget"] and not summary()["quality"]
    rows[-1]["commit"] = True
    with pytest.raises(ValueError, match="counts"):
        summary()
    rows.pop()
    with pytest.raises(ValueError, match="incomplete"):
        summary()


def test_isolation_required(tmp_path):
    for arm, d in (("end", 60), ("stream", 48)):
        rec = dict(arm=arm, budget=d <= 50, quality=True, ms={"D":dict(n=cost.N, p95=d)})
        iso = dict(clean=True, affinity_set=True, priority_set=True, priority="above_normal", timing_lock_held=True,
                   cpus=[8,10,12,14], exit_code=0, command=[arm,str(tmp_path)], cpu_model="fake",
                   foreign_load_pct=0, idle_sibling_load_pct=0, wall_s=1)
        iso["class"] = "timing"
        (tmp_path/f"{arm}.json").write_text(json.dumps(rec))
        (tmp_path/f"{arm}.iso.json").write_text(json.dumps(iso))
    assert cost.compare(tmp_path, tmp_path)["success"]
    iso["clean"] = False
    (tmp_path/"stream.iso.json").write_text(json.dumps(iso))
    with pytest.raises(ValueError, match="unclean"):
        cost.compare(tmp_path, tmp_path)
