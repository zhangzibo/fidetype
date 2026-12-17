"""Synthetic tests of the preprint 1 statistics and tier harness (no data, no model)."""

from __future__ import annotations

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
