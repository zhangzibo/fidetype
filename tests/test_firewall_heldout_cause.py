"""Synthetic tests of the F7.2.13 logic (experiments/2026-12-29-firewall-heldout-cause): folds, seeds, the estimand
sums, paired contrasts, Holm, the readings table, the lines on made-up sums, and the G-F / G-I check paths.
No data and no earlier card's data is read; every number is made here."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

CARD = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-29-firewall-heldout-cause"
F712 = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-28-firewall-fresh-emg"

if str(CARD) not in sys.path:
    sys.path.insert(0, str(CARD))

try:
    import ho_core as H
    import ho_score as HS
    import ho_common as HC
    import ho_replay as HR
except Exception as exc:  # pragma: no cover
    pytest.skip(f"F7.2.13 modules not importable: {exc}", allow_module_level=True)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- folds and seeds

def test_folds_are_disjoint_cover_and_hold_each_run_once():
    fs = H.folds()
    assert len(fs) == 5 and all(H.fold_ok(f) for f in fs)
    assert sorted(f["H"][0] for f in fs) == list(H.RUNS)
    assert fs[0] == dict(j=0, H=(3,), L=(4, 5), F=(6, 7))
    assert fs[4] == dict(j=4, H=(7,), L=(3, 4), F=(5, 6))
    assert not H.fold_ok(dict(j=0, H=(3,), L=(3, 4), F=(6, 7)))
    assert not H.fold_ok(dict(j=0, H=(3,), L=(4, 5), F=(6,)))
    assert list(H.ranks((3, 7))) == [2, 6]


def test_seed_rule_equals_the_shared_rule_and_picks_are_new():
    K = _load("fe_core_ho_test", F712 / "fe_core.py")
    assert H.gen("x", 5, (1, 2)).integers(1 << 30) == K.gen("x", 5, (1, 2)).integers(1 << 30)
    for ri in range(5):
        p = H.pick_of(ri)
        assert len(set(p.tolist())) == 16 and p.max() < 20
        assert np.array_equal(p, H.pick_of(ri))
    assert any(not np.array_equal(H.pick_of(r), K.pick_of(r)) for r in range(5))
    assert H.MASTERS["q0"] == 2026122901 and H.M == 2026122900
    assert not set(H.MASTERS.values()) & set(K.MASTERS.values())


# ---------------------------------------------------------------- estimand (amendment A1)

def test_sums_use_all_slots_at_the_tier_as_denominator():
    acc = {}
    emg = np.array([1, 1, 1, 1, 2, 2])
    tier = np.array([1, 1, 1, 0, 1, 1])
    wu = np.array([1, 0, 0, 0, 1, 0])
    called = np.array([1, 1, 0, 1, 1, 0], bool)        # one uncalled slot per person at T1
    rest = np.array([0, 0, 0, 0, 0, 1], bool)
    cright = np.array([0, 1, 0, 1, 0, 0], bool)
    H.add_sums(acc, emg, tier, wu, called, rest, cright)
    X = H.matrix(acc, [1, 2, 3])
    assert X.shape == (3, H.NCOL) and X[2].sum() == 0
    assert H.rate(X, 1) == pytest.approx(2 / 5)          # WU_1 / N_1 (5 slots), not / called (3)
    assert H.counts(X, 1) == dict(wrong_unatt=2, slots=5, called=3, lost_actions=3)   # active and not right
    W = np.array([[1.0, 0, 0], [0, 1.0, 0]])
    assert np.allclose(H.rate(X, 1, W), [1 / 3, 1 / 2])
    m = H.merge(acc, acc)
    assert np.allclose(m[1], 2 * acc[1])


def test_paired_contrast_is_zero_for_equal_inputs_and_holm_order():
    rng = np.random.default_rng(0)
    X = np.zeros((20, H.NCOL))
    X[:, 5] = rng.integers(30, 60, 20)
    X[:, 1] = rng.binomial(X[:, 5].astype(int), 0.1)
    W = H.weights("ho_boot", (1, 0), 20, 500)
    est, rr = H.contrast(X, X, 1, W)
    assert est == 0 and np.all(rr[np.isfinite(rr)] == 0)
    assert not H.one_sided(est, rr)["reject_at_05"]
    Y = X.copy()
    Y[:, 1] = np.minimum(Y[:, 5], Y[:, 1] + 8)
    est, rr = H.contrast(Y, X, 1, W)
    r = H.one_sided(est, rr)
    assert est > 0 and r["reject_at_05"] and r["p"] < 0.0167
    h = H.holm(dict(H1=0.04, H2=0.001, H3=0.02))
    assert h["H2"]["reject"] and h["H3"]["reject"] and h["H1"]["reject"]
    assert h["H2"]["level"] == pytest.approx(0.05 / 3) and h["H1"]["level"] == 0.05
    h = H.holm(dict(H1=0.04, H2=0.001, H3=0.03))
    assert h["H2"]["reject"] and not h["H3"]["reject"] and not h["H1"]["reject"]


def test_readings_table():
    yes, no = dict(reject=True), dict(reject=False)
    none = dict(lo=None, hi=None)
    assert H.within_session(dict(lo=0.04)) == "holds within session"
    assert H.within_session(dict(lo=0.06)) == "fails within session"
    r = H.readings(dict(H1=yes, H2=no, H3=no), "holds within session", none, none)
    assert r == ["(c) session shift is supported"]
    r = H.readings(dict(H1=yes, H2=yes, H3=yes), "fails within session", dict(lo=0.01), dict(hi=0.2))
    assert "within-session miscalibration" in r and "(a) in-sample optimism is supported" in r
    assert "(b) the channel change is supported (Rg, reused)" in r
    assert "the personal fit, not the prior, carries the excess" in r
    assert H.readings(dict(H1=no, H2=no, H3=no), "holds within session", none, none) == ["unresolved"]
    r = H.readings(dict(H1=no, H2=no, H3=no), "holds within session", none, dict(hi=0.04))
    assert r[0].startswith("the cross-fit alone repairs G-S5 on Flow")


# ---------------------------------------------------------------- lines on made-up sums

def _cell(rng, people, n, p_wrong, p_call=0.8):
    out = {}
    for q in people:
        row = np.zeros(H.NCOL)
        for t in range(4):
            row[4 + t] = n
            row[8 + t] = rng.binomial(n, p_call)
            row[t] = rng.binomial(int(row[8 + t]), p_wrong)
        out[q] = row
    return out


def _acc(rng, n_h=8, n_23=40, shift=0.12, opt=0.04, chan=0.10):
    flow, rg = list(range(44, 64)), list(range(1, 17))
    acc = {}
    for j in range(5):
        for arm in ("A", "C10"):
            acc[("C1-out", "h", j, arm)] = _cell(rng, flow, n_h, 0.04)
            acc[("C1-out", "23", j, arm)] = _cell(rng, flow, n_23, 0.04 + shift)
            acc[("C1-in", "23", j, arm)] = _cell(rng, flow, n_23, 0.04 + shift + opt)
            acc[("C1-in", "h", j, arm)] = _cell(rng, flow, n_h, 0.05)
            acc[("C2", "23", j, arm)] = _cell(rng, flow, n_23, 0.10)
            acc[("C2", "h", j, arm)] = _cell(rng, flow, n_h, 0.05)
            acc[("FX1", "23", j, arm)] = _cell(rng, flow, n_23, 0.08)
            acc[("C3-w", "23", j, arm)] = _cell(rng, rg, n_23, 0.04 + chan)
            acc[("C3-28", "23", j, arm)] = _cell(rng, rg, n_23, 0.04)
            acc[("C3-w", "h", j, arm)] = _cell(rng, rg, n_h, 0.04)
            acc[("C3-28", "h", j, arm)] = _cell(rng, rg, n_h, 0.04)
    for arm in ("A", "C10"):
        acc[("FX2", "3", -1, arm)] = _cell(rng, flow, 30, 0.05)
        acc[("FX2", "3", -2, arm)] = _cell(rng, rg, 30, 0.05)
    return acc, flow, rg


def test_lines_find_planted_effects_and_report_rows():
    acc, flow, rg = _acc(np.random.default_rng(3))
    ln = HS.lines(acc, flow, rg, reps=400)
    assert ln["H1"]["read"] and ln["H1"]["est"] > 0 and ln["holm"]["H1"]["reject"]
    assert ln["H3"]["est"] > 0 and ln["holm"]["H3"]["reject"]
    assert ln["G_N"]["C1-out|h"]["called_T1"] >= 150
    rep = HS.report(acc, flow, rg, reps=200)
    for name, _k, _w in HS.REPORT:
        for suf in (" | T1 | C10", " | T0 | C10", " | T1 | A"):
            assert name + suf in rep
    assert len(rep["per-fold R_1h C1-out (point values)"]) == 5
    rd = HS.read_all(ln, rep)
    assert rd["W"] == "holds within session" and "(c) session shift is supported" in rd["readings"]
    K = _load("fe_core_ho_test2", F712 / "fe_core.py")
    assert K.privacy_path(dict(lines=ln, report=rep, readings=rd)) is None


def test_no_effect_is_not_shown_and_g_n_miss_blocks_a_line():
    acc, flow, rg = _acc(np.random.default_rng(4), shift=0.0, opt=0.0, chan=0.0)
    ln = HS.lines(acc, flow, rg, reps=400)
    assert not any(v["reject"] for v in ln["holm"].values())
    acc, flow, rg = _acc(np.random.default_rng(5), n_h=1)
    ln = HS.lines(acc, flow, rg, reps=200)
    assert not ln["G_N"]["C1-out|h"]["ok"] and not ln["H1"]["read"] and not ln["holm"]["H1"]["reject"]
    assert HS.read_all(ln, HS.report(acc, flow, rg, reps=50))["W"] == "not read"      # W gated on held-out G-N


# ---------------------------------------------------------------- G-F and G-I check paths

def test_g_f_layer_catches_a_slot_from_another_run(monkeypatch):
    monkeypatch.setattr(HR, "dt_of", lambda job, menu, st: dict(orig=np.arange(len(job["set"]["rank"]))))
    jobs = {7: dict(set=dict(rank=np.array([3, 3, 4, 4])), fl={})}
    lay = dict(subjects=[dict(v=0, emg_person="r7", test=[dict(trial=0), dict(trial=1)])],
               cal=[dict(j=0, trial=2), dict(j=0, trial=3)])
    assert HR.g_f_layer(lay, jobs, {7: None}, {}, (4,), "test")
    assert HR.g_f_layer(lay, jobs, {7: None}, {}, (5,), "cal")
    assert not HR.g_f_layer(lay, jobs, {7: None}, {}, (5,), "test")
    lay["subjects"][0]["test"].append(dict(trial=2))           # a calibration-run trial leaks into the test
    assert not HR.g_f_layer(lay, jobs, {7: None}, {}, (4,), "test")


def test_g_i_compare_catches_a_test_slot_leak():
    """The G-I rule of ho_replay.replay: the lambda refit on the full layer must equal the refit with every test
    slot removed. A fitter that reads test slots fails it."""
    rng = np.random.default_rng(1)
    lay = dict(cal=[dict(s=float(v), wrong=bool(v > 0.8)) for v in rng.random(30)],
               subjects=[dict(v=v, test=[dict(s=float(x)) for x in rng.random(10)]) for v in range(16)])
    strip = dict(lay, subjects=[dict(s, test=[]) for s in lay["subjects"]])

    def honest(l_):
        return dict(lam=float(np.percentile([x["s"] for x in l_["cal"]], 90)))

    def leaky(l_):
        return dict(lam=float(np.percentile([x["s"] for x in l_["cal"]] + [x["s"] for s in l_["subjects"]
                                                                          for x in s["test"]], 90)))
    assert HC.jbytes(honest(lay)) == HC.jbytes(honest(strip))
    assert HC.jbytes(leaky(lay)) != HC.jbytes(leaky(strip))


def test_smoke_never_writes_results_and_outputs_are_write_once(tmp_path, monkeypatch):
    HC._STATE["smoke"] = True
    with pytest.raises(RuntimeError):
        HC.write_once(tmp_path / "summary.json", b"{}")
    HC._STATE["smoke"] = False
    a = HC.write_once(tmp_path / "summary.json", b"1")
    b = HC.write_once(tmp_path / "summary.json", b"2")
    assert a.name == "summary.json" and b.name == "summary_1.json" and a.read_bytes() == b"1"
    with pytest.raises(RuntimeError):
        HC._forbidden()
    with pytest.raises(AssertionError):
        HC.save(tmp_path / "x.pkl", 1)                         # outside this card's derived folder
