"""Synthetic tests of the preprint 1 statistics and tier harness (no data, no model)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import harness as H  # noqa: E402
import stats as S  # noqa: E402

from fidetype.benchmark import no_brain as NB  # noqa: E402


def test_shares_match_the_public_tool():
    xs, refs = NB.demo_set(30)
    for name, dec in NB.demo_decoders().items():
        rows: list[dict] = []
        rep = NB.run_audit(dec, xs, refs, conditions=("real", "zeroed", "noise", "lengthswap"), n_boot=0, rows=rows)
        nr = [NB._norm(r) for r in refs]
        tier = {c: np.array([[NB.edit_distance(nr[r["item"]], r["hypothesis"]) for r in rows if r["condition"] == c]])
                for c in ("real", "zeroed", "noise", "lengthswap")}
        perm = NB.derangement(nr, 0)
        floor = np.array([[NB.edit_distance(nr[j], nr[perm[j]]) for j in range(len(nr))]])
        got = S.lm_share(tier, floor, np.array([len(r) for r in nr]), np.ones((1, len(nr))))
        want = rep["lm_share"]["value"]  # None in the report = NaN here (real score at the floor)
        assert got["lm_share"][0] == pytest.approx(np.nan if want is None else want, abs=1e-4, nan_ok=True), name


def _data(n=60, null_l3=8.0):
    real = np.full((1, n), 2.0)
    mk = lambda e: {"real": real, "zeroed": np.full((1, n), 9.0), "noise": np.full((5, n), e),  # noqa: E731
                    "lengthswap": np.full((5, n), 9.0)}
    return {"L0": mk(9.0), "L3": mk(null_l3)}, np.full((1, n), 9.0), np.full(n, 10.0), [i // 6 for i in range(n)]


def test_contrast_known_value_and_null():
    d, fl, rl, cl = _data()
    r = S.contrast(d, fl, rl, cl, "L3", "L0", n_boot=200)
    assert r["delta"] == pytest.approx(1 / 7) and r["lower95_one_sided"] == pytest.approx(1 / 7)
    assert r["clusters"] == 10 and r["stable"]
    d, fl, rl, cl = _data(null_l3=9.0)
    assert S.contrast(d, fl, rl, cl, "L3", "L0", n_boot=200)["p_one_sided"] == 1.0


def test_contrast_flags_a_decoder_at_the_floor():
    d, fl, rl, cl = _data()
    d["L0"] = {**d["L0"], "real": np.full((1, 60), 9.0)}
    r = S.contrast(d, fl, rl, cl, "L3", "L0", n_boot=50)
    assert not r["stable"] and r["dropped_draws"] == 1.0 and "se" not in r


def test_cluster_draws_keep_clusters_whole():
    cl = ["a", "a", "b", "c", "c", "c"]
    w = S.cluster_draws(cl, 500)
    assert (w[:, 0] == w[:, 1]).all() and (w[:, 3] == w[:, 5]).all()
    assert (w[:, 0] + w[:, 2] + w[:, 3] == 3).all()


def test_holm():
    assert S.holm({"a": 0.01, "b": 0.04, "c": 0.03}) == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})


def test_pooled_equal_effects_and_errors():
    r = S.pooled([0.1] * 6, [0.02] * 6)
    assert r["mean"] == pytest.approx(0.1) and r["tau2"] == 0
    assert r["se"] == pytest.approx(0.02 / np.sqrt(6))
    assert r["lower_one_sided"] == pytest.approx(0.1 - 2.015048 * 0.02 / np.sqrt(6), abs=1e-6)
    with pytest.raises(ValueError):
        S.pooled([0.1, 0.2], [0.0, 0.1], min_se=0.0)


def test_jobs_and_counts_cover_every_cell():
    rng = np.random.default_rng(0)
    xs, refs = [rng.normal(size=(5 + i, 2)) for i in range(4)], ["ab c", "de", "fgh", "ij k"]
    rows, llm, seen = [], [], []
    for c, seed, j, x in H.jobs(xs, refs, k=2):
        seen.append((c, seed, j))
        assert x.shape[1] == 2
        rows.append({"c": c, "seed": seed, "item": j, "L0": "", "nbest": [{"text": refs[j], "score": 0.0},
                                                                             {"text": "zz", "score": -1.0}]})
        llm.append({"c": c, "seed": seed, "item": j, "logp": [-100.0, 0.0]})
    assert len(seen) == len(set(seen)) == 4 * (2 + 2 * 2)
    d = H.edit_counts(rows, llm, refs, 0.5, 2)
    assert d["L0"]["real"][0].tolist() == [4, 2, 3, 4]
    assert d["L1"]["noise"].sum() == 0 and d["L3"]["noise"].min() >= 2  # the LLM flips the top text
    assert H.edit_counts(rows, llm, refs, 0.0, 2)["L3"]["real"].sum() == 0
    with pytest.raises(SystemExit):
        H.edit_counts(rows[:-1], llm, refs, 0.5, 2)


def _blank_null():
    """A decoder that prints nothing without signal in both tiers; the LM only improves the real output."""
    n = 60
    mk = lambda real: {"real": np.full((1, n), real), "zeroed": np.full((1, n), 10.0),  # noqa: E731
                       "noise": np.full((5, n), 10.0), "lengthswap": np.full((5, n), 10.0)}
    return {"L0": mk(5.0), "L3": mk(3.0)}, np.full((1, n), 9.0), np.full(n, 10.0), [i // 6 for i in range(n)]


def test_clip_removes_the_blank_output_artefact():
    d, fl, rl, cl = _blank_null()
    raw = S.contrast(d, fl, rl, cl, "L3", "L0", n_boot=200, clip=False)
    assert raw["delta"] == pytest.approx(0.1 / 0.4 - 0.1 / 0.6)  # positive although no null output has text
    clipped = S.contrast(d, fl, rl, cl, "L3", "L0", n_boot=200)
    assert clipped["delta"] == 0 and clipped["se"] == 0 and clipped["p_one_sided"] == 1


def test_clip_keeps_shares_above_zero():
    d, fl, rl, cl = _data()
    d["L0"] = {**d["L0"], "zeroed": np.full((1, 60), 8.5)}
    a, b = (S.contrast(d, fl, rl, cl, "L3", "L0", n_boot=200, clip=c) for c in (False, True))
    assert a == b


def test_pooled_min_se():
    with pytest.raises(ValueError):
        S.pooled([0.0, 0.1], [0.0, 0.04], min_se=0.0)
    assert S.pooled([0.0, 0.1], [0.0, 0.04], min_se=0.01) == S.pooled([0.0, 0.1], [0.01, 0.04])
    assert S.pooled([0.0, 0.1], [0.0, 0.04]) == S.pooled([0.0, 0.1], [0.01, 0.04])  # the registered default


def test_weight_curve_uses_real_rows_only():
    refs = ["ab", "cd"]
    nb = [{"text": "xx", "score": 0.0}, {"text": "ab", "score": -1.0}]
    nb2 = [{"text": "cd", "score": 0.0}]
    rows = [{"c": "real", "seed": 0, "item": 0, "nbest": nb}, {"c": "real", "seed": 0, "item": 1, "nbest": nb2},
            {"c": "noise", "seed": 0, "item": 0, "nbest": nb}]
    llm = [{"c": "real", "seed": 0, "item": 0, "logp": [-4.0, 0.0]}, {"c": "real", "seed": 0, "item": 1, "logp": [0.0]},
           {"c": "noise", "seed": 0, "item": 0, "logp": [0.0, -99.0]}]
    c = H.weight_curve(rows, llm, refs)
    assert c[0.0] == c[0.1] == 0.5 and c[0.5] == c[2.0] == 0.0


def test_four_tiers_keep_l1_apart_from_the_l3_base():
    assert H.tiers_of("t15") == ("L0", "L1", "L2", "L3") and H.tiers_of("hw") == ("L0", "L1", "L3")
    rows, llm = [], []
    for c, n in (("real", 1), ("zeroed", 1), ("noise", 2), ("lengthswap", 2)):
        for s in range(n):
            rows.append({"c": c, "seed": s, "item": 0, "L0": "", "L1": "a", "t": [0, 0, 0, 0],
                         "nbest": [{"text": "ab", "score": 0.0}, {"text": "abc", "score": -1.0}]})
            llm.append({"c": c, "seed": s, "item": 0, "logp": [-9.0, 0.0], "t": 0})
    d = H.edit_counts(rows, llm, ["abc"], 1.0, 2, H.tiers_of("t15"))
    assert [d[t]["real"][0, 0] for t in ("L0", "L1", "L2", "L3")] == [3, 2, 1, 0]


# ---------------------------------------------------------------------------
# fixes of the 2026-12-17 review and the audit mode
# ---------------------------------------------------------------------------


def test_two_way_draws_multiply_and_widen():
    cl, st = ["p1", "p1", "p2", "p2"], ["s1", "s2", "s1", "s2"]
    w = S.cluster_draws(cl, 400, second=st)
    assert (w == S.cluster_draws(cl, 400) * S.cluster_draws(st, 400, 1)).all()


def test_blank_floor_raises_only_a_negative_floor():
    d, fl, rl, _ = _data()
    one = np.ones((1, 60))
    assert S.lm_share(d["L3"], fl, rl, one, True)["gap"] == S.lm_share(d["L3"], fl, rl, one)["gap"]
    neg = np.full((1, 60), 11.0)  # more edits than characters: a floor of -0.1
    assert S.lm_share(d["L3"], neg, rl, one, True)["gap"][0] == pytest.approx(0.8)


def test_a_torn_line_is_cut_before_the_resume(tmp_path):
    p = tmp_path / "x.jsonl"
    p.write_bytes(b'{"a": 1}\n{"a": 2}\n{"a": ')
    with H.open_append(p) as f:
        f.write('{"a": 3}\n')
    assert [r["a"] for r in H.read_jsonl(p)] == [1, 2, 3]


def test_llm_rows_must_match_their_nbest():
    rows = [{"c": "real", "seed": 0, "item": 0, "nbest": [{"text": "a", "score": 0.0}]}]
    ok = [{"c": "real", "seed": 0, "item": 0, "h": H.nbest_hash(rows[0]["nbest"]), "logp": [0.0]}]
    H.check_llm_rows(rows, ok, True)
    H.check_llm_rows(rows, [{**ok[0], "h": None}], False)
    for bad, strict in (([{**ok[0], "h": "0" * 16}], False), ([{**ok[0], "h": None}], True)):
        with pytest.raises(SystemExit):
            H.check_llm_rows(rows, bad, strict)


def test_the_audit_needs_a_matching_freeze(tmp_path, monkeypatch):
    exp = tmp_path / "experiments" / "e"
    (exp / "harness").mkdir(parents=True)
    (exp / "prereg.md").write_text("rules\n")
    monkeypatch.setattr(H, "HERE", exp / "harness")
    monkeypatch.setattr(H, "audit_items", lambda ds: pytest.fail("audit items were opened"))
    for stage in (H.stage_decode, H.stage_llm, H.stage_score):
        with pytest.raises(SystemExit, match="not frozen"):
            stage("hw", tmp_path, "audit")
    (exp / "freeze.json").write_text(json.dumps({"sha256": H.code_hashes()}))
    H.check_freeze()
    (exp / "prereg.md").write_bytes(b"rules\r\n")  # line ends do not count
    H.check_freeze()
    (exp / "prereg.md").write_text("other rules\n")
    with pytest.raises(SystemExit, match="differ"):
        H.stage_decode("hw", tmp_path, "audit")


def test_cpu_cap_stops_the_dataset(tmp_path):
    b = H.Budget("hw", tmp_path, "audit")
    b.add(3600)
    with pytest.raises(SystemExit, match="cap"):
        b.add(2 * 3600 * H.EST_H["hw"])
    assert (tmp_path / "hw-CAP").is_file()
    H.Budget("hw", tmp_path, "dev").add(1e9)
    m = H.Budget("t15", tmp_path, "audit")
    H.free_gib, real = (lambda: 1.0), H.free_gib
    try:
        with pytest.raises(SystemExit) as e:
            for _ in range(20):
                m.add(1.0)
        assert e.value.code == H.PAUSE_EXIT
    finally:
        H.free_gib = real


def test_prompt_draw():
    assert H.draw_prompts(5) == set(range(5))
    d = H.draw_prompts(3000)
    assert len(d) == 1000 and max(d) < 3000 and d == H.draw_prompts(3000)


def test_extra_conditions_use_the_context_of_the_other_item():
    xs = [np.full((4 + i, 2), i, np.float32) for i in range(4)]
    got = {(c, s) for c, s, _, _ in H.jobs(xs, list("abcd"), 2, H.extra_of("hw", "audit"))}
    assert {("phase", 0), ("shuffled", 0), ("contextswap", 0), ("noise", 1)} <= got and ("phase", 1) not in got
    assert "contextswap" not in H.extra_of("e2q", "audit") and H.extra_of("hw", "dev") == ()


def _report(delta, se, p=0.001, share=(0.2, 0.3), stable=True, items=80):
    c = {"hi": "L3", "lo": "L0", "delta": delta, "se": se, "p_one_sided": p, "stable": stable,
         "lower95_one_sided": delta - 1.645 * se, "ci95": [delta - 1.96 * se, delta + 1.96 * se]}
    return {"primary_items": items, "contrasts": [c], "intervals": {"L3": {"lm_share_fixed_floor": {"ci95": list(share)}}}}


def test_family_readings_and_exclusions():
    six = "abcdef"
    f = S.family({k: _report(0.1, 0.01) for k in six}, six)
    assert f["h1"]["pass"] and f["reading"] == "H1 passes" and all(v["h2"] for v in f["datasets"].values())
    f = S.family({k: _report(0.0, 0.02, 0.5) for k in six}, six)
    assert "material" in f["reading"] and f["material"] == list(six)
    assert "claim false" in S.family({k: _report(0.0, 0.02, 0.5, (0, 0.05)) for k in six}, six)["reading"]
    assert S.family({k: _report(0.0, 0.02, 0.5, (0, 0.2)) for k in six}, six)["reading"] == "inconclusive"
    assert "lower" in S.family({k: _report(-0.1, 0.01, 1.0) for k in six}, six)["reading"]
    r = {"a": _report(0.1, 0.01), "b": _report(0.1, 0.01, stable=False), "c": _report(0.1, 0.01, items=49)}
    f = S.family(r, "abcd")
    assert set(f["excluded"]) == {"b", "c", "d"} and "no pooled test" in f["reading"]


def test_tool_report_from_stored_text():
    import secondary as T

    xs, refs = NB.demo_set(12)
    demo = next(iter(NB.demo_decoders().values()))
    dec = lambda x: NB.read_output(demo(x))[0]  # noqa: E731 - the text only
    rows, llm, perm = [], [], NB.derangement(refs, 0)
    ctx = list(range(12))
    streams, _ = NB.iter_conditions(xs, refs, seed=0)
    for c, st in streams.items():
        for j, x in enumerate(st):
            t = dec(x)
            rows.append({"c": c, "seed": 0, "item": j, "L0": t, "nbest": [{"text": t, "score": 0.0}]})
            llm.append({"c": c, "seed": 0, "item": j, "logp": [0.0]})
    want = NB.run_audit(lambda x, context: dec(x), xs, refs, contexts=ctx, n_boot=20, pipeline="L3")
    assert T.tool_report(rows, llm, refs, [len(x) for x in xs], 0.5, "L3", 20) == want and perm
