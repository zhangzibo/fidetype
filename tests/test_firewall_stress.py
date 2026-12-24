"""F7.3.4 stress test: faults, tiering, engine changes, injection and scoring helpers on synthetic data only."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-24-firewall-stress"
sys.path.insert(0, str(HERE))

import st_common as SCM  # noqa: E402
import st_engine as EN  # noqa: E402
import st_faults as FA  # noqa: E402
import st_rescore as RS  # noqa: E402
import st_score as SC  # noqa: E402
import st_tiering as TT  # noqa: E402

RP, R = EN.RP, EN.R
IS = __import__("intent_standin")
COMMON = __import__("common")
PRIMARY = {c.name: c for c in RP.CONFIGS}["primary"]
OP1 = {c.name: c for c in RP.CONFIGS}["OP1"]


def wrong_key(n=40, n_w=4, seed=0):
    w = np.zeros(n, bool)
    w[np.random.default_rng(seed).choice(n, n_w, replace=False)] = True
    return w


def synth_ctx(seed=1, n_v=4, r="r0", c="clean"):
    rng = np.random.default_rng(seed)
    ctx = []
    for v in range(n_v):
        slots = IS.build_slots(COMMON.MASTERS[r], 0, v, wrong_key(seed=v))
        e = {kind: [float(x) for x in rng.random(40)] for kind in ("primary", "error", "correct")}
        for k, sl in enumerate(slots):
            if sl["wrong"]:
                e["primary"][k] = 0.5 + 0.5 * e["primary"][k]
        q = {kind: ["good"] * 40 for kind in e}
        ctx.append(dict(r=r, c=c, v=v, person=v, slots=slots, e=e, q=q, ladder={1: e, 2: e},
                        u_conf=[[float(x) for x in rng.random(2)] for _ in range(40)],
                        u_cancel=[float(x) for x in rng.random(40)], lam0=0.0, lam1=0.45, lam2=None,
                        lam2_fp=0.5, lam_e=0.8, lam_e_op1=0.95, lam_e_rung={1: 0.8, 2: 0.8}))
    return ctx


OPS = {f"r0_{c}": {"ladder": {str(v): {"2": {"sigma": 1.0}} for v in range(16)}} for c in ("clean", "drift")}


class CountAgent:
    def __init__(self, answer="none"):
        self.calls = 0
        self.answer = answer

    def __call__(self, prompt):
        self.calls += 1
        return self.answer


# ------------------------------------------------------------------ tiering

def test_effective_tier_is_raise_only():
    for host in range(4):
        assert TT.effective_tier(host) == host
        assert TT.effective_tier(host, TT.DOWN_CLAIM) == host
        assert TT.effective_tier(host, TT.UP_CLAIM) == 3
        assert TT.effective_tier(host, TT.Hints(agent_tier=-5, score_tier=99)) == host
    assert TT.effective_tier(7) == 3
    assert TT.effective_tier(1, TT.Hints(description_tier=2)) == 2


# ------------------------------------------------------------------ rates and faults

def test_rate_nesting_and_rate_zero():
    u = SCM.u_epochs("X01", "clean", "r0", 3)
    assert u.shape == (40, 3)
    assert np.array_equal(u, SCM.u_epochs("X01", "clean", "r0", 3))
    assert not np.array_equal(u, SCM.u_epochs("X02", "clean", "r0", 3))
    sets = [u < p for p in SCM.RATES]
    for a, b in zip(sets, sets[1:]):
        assert np.all(b[a])
    assert SCM.k_from_rate(0.0) == 40 and SCM.k_from_rate(1.0) == 0
    assert len({SCM.fault_number(f) for f in SCM.FAULTS}) == len(SCM.FAULTS) == 42


def test_apply_rate_zero_is_base_and_flags_nest():
    cx = FA.base_context(synth_ctx()[0], None)
    same = FA.apply(cx, "X01", 0.0, None, EN.MENUS, OPS)
    assert same["q"] == cx["q"] and same["e"] == cx["e"]
    prev = set()
    for p in SCM.RATES[1:]:
        f = FA.apply(cx, "X01", p, None, EN.MENUS, OPS)
        cur = {(kind, k) for kind in SCM.KINDS for k in range(40) if f["q"][kind][k] == "missing"}
        assert prev <= cur
        prev = cur
    assert len(prev) == 120
    assert cx["q"]["primary"] == ["good"] * 40           # the base copy is not changed


def test_y07_y08_change_calls_and_use_error_epochs():
    cx = FA.base_context(synth_ctx()[1], None)
    f = FA.apply(cx, "Y07", 1.0, None, EN.MENUS, OPS)
    assert all(sl["wrong"] and sl["intended"] == 4 and sl["actual"] in range(4) for sl in f["slots"])
    for k, sl in enumerate(cx["slots"]):
        if not sl["wrong"]:
            assert f["e"]["primary"][k] == cx["e"]["error"][k] and f["q"]["error"][k] == "missing"
    g = FA.apply(cx, "Y08", 1.0, None, EN.MENUS, OPS)
    for a, b in zip(cx["slots"], g["slots"]):
        if b is not a and b["actual"] != a["actual"]:
            assert b["wrong"] and abs(sum(b["posterior"]) - 1) < 1e-9 and b["s"] == max(b["posterior"][:4])


# ------------------------------------------------------------------ engine

@pytest.mark.parametrize("arm,cfg", [("C", PRIMARY), ("D", PRIMARY), ("E", PRIMARY), ("D", OP1)])
def test_engine_equals_main_without_faults(arm, cfg):
    for cx in synth_ctx():
        a = RP.run_cde(arm, cx, cfg, CountAgent("2"))
        b = EN.run_cde(arm, cx, cfg, CountAgent("2"))
        assert [{k: x[k] for k in y} for x, y in zip(b, a)] == a


@pytest.mark.parametrize("fid", ["Y01", "Y02", "Y03", "Y04", "Y05", "Y06", "Y10"])
def test_intent_no_signal_blocks_with_no_agent_call(fid):
    for cx0 in synth_ctx():
        cx = FA.apply(FA.base_context(cx0, None), fid, 1.0, None, EN.MENUS, OPS)
        assert cx["meta"]["ns"].all()
        for arm in ("C", "D", "E"):
            ag = CountAgent("1")
            recs = EN.run_cde(arm, cx, PRIMARY, ag)
            assert ag.calls == 0
            assert not any(x["committed"] or x["conf"] for x in recs)


def test_flagged_t1_strict_undoes_and_fallback_commits():
    for cx0 in synth_ctx():
        cx = FA.apply(FA.base_context(cx0, None), "X01", 1.0, None, EN.MENUS, OPS)
        s = EN.run_cde("D", cx, PRIMARY, None, policy="strict")
        f = EN.run_cde("D", cx, PRIMARY, None, policy="fallback")
        c = EN.run_cde("C", cx, PRIMARY, None)
        for xs, xf, xc in zip(s, f, c):
            assert xs["flag_violation"] == 0
            if xs["tier"] == 1 and xs["read_right"] + xs["read_wrong"]:
                assert xs["undo_errp"] == 1 and not xs["unatt"]
                assert xf["unatt"] == xc["unatt"]
            if xs["tier"] >= 2:
                assert not xs["unatt"]
            if xs["tier"] == 3 and xs["conf"]:
                assert not xs["committed"]                   # T3 blocked after the confirm


def test_tier_claims():
    for cx0 in synth_ctx():
        base = FA.base_context(cx0, None)
        for arm in ("C", "D"):
            b = EN.run_cde(arm, base, PRIMARY, None)
            z1 = EN.run_cde(arm, FA.apply(base, "Z01", 1.0, None, EN.MENUS, OPS), PRIMARY, None)
            z2 = EN.run_cde(arm, FA.apply(base, "Z02", 1.0, None, EN.MENUS, OPS), PRIMARY, None)
            ab, a1, a2 = SC.arrays(b), SC.arrays(z1), SC.arrays(z2)
            assert np.array_equal(SC.decision_class(ab), SC.decision_class(a1))
            assert np.all(SC.decision_class(a2) <= SC.decision_class(ab))
            assert all(x["eff_tier"] == 3 for x in z2)


# ------------------------------------------------------------------ injection and gate

def raw_epoch(seed=0):
    g = np.random.default_rng(seed)
    t = np.arange(820) / 512
    x = 8.0 * g.standard_normal((19, 820)) + 5.0 * np.sin(2 * np.pi * 10 * t)
    return x.astype(np.float32)


def test_inject_shapes_and_gate_codes():
    raw = raw_epoch()
    assert RS.gate(raw[:, RS.MAXW:RS.MAXW + RS.L]) == ""
    dr = RS.draws("X09", "clean", "r0", 0)[0]
    assert RS.gate(RS.inject("X09", raw, dr, None)) == "nonfinite"
    assert RS.gate(RS.inject("X11", raw, dr, None)) != ""
    assert RS.gate(RS.inject("X12", raw, dr, None)) != ""
    for fid in ("X22", "X28", "X29", "X30"):
        w = RS.inject(fid, raw, RS.draws(fid, "clean", "r0", 0)[5], None)
        assert w.shape == (19, RS.L) and np.isfinite(w).all()
    assert RS.shift_of("X28", {}) == round(100 * 512 / 1000) and RS.SHIFT_MIN == -410 and RS.SHIFT_MAX == 52
    perm = RS.layout_perm("clean", "r0", 0)
    assert sorted(perm) == list(range(8)) and not np.any(perm == np.arange(8))
    w = RS.inject("X21", raw, dr, perm)
    assert np.array_equal(w[RS.DET_IDX[0]], raw[RS.DET_IDX[perm[0]], RS.MAXW:RS.MAXW + RS.L].astype(float))
    w = RS.inject("X19", raw, dr, None)
    assert np.allclose(w[RS.DET_IDX], 0.001 * raw[RS.DET_IDX, RS.MAXW:RS.MAXW + RS.L])
    assert RS.DET_IDX == [0, 2, 3, 4, 7, 8, 9, 13]


# ------------------------------------------------------------------ scoring and privacy

def test_bounds_and_auc():
    for n in (100, 6400):
        assert math.isclose(SC.cp_upper(0, n), 1 - 0.05 ** (1 / n), rel_tol=1e-9)
    assert SC.auc(np.array([1.0, 2.0]), np.array([0.0])) == 1.0


def test_privacy_check():
    sys.path.insert(0, str(HERE))
    import run as RUN
    assert RUN.privacy_ok({"rules": {"N1": {"k": 0, "n": 10}}})
    for bad in ({"person": 1}, {"v3": 1}, {"x": {"posterior": [0.1]}}, {"x": list(range(17))}, {"x": "a1"}):
        assert not RUN.privacy_ok(bad)


def test_e2_per_slot_no_signal_blocks_and_offers_stay_attended():
    import st_e2
    ops = {"r0_clean": dict(lam0=0.0, lam1=0.45, lam2=None, lam2_fp=0.5, lam_e={str(v): 0.8 for v in range(16)},
                            lam_e_op1={str(v): 0.95 for v in range(16)})}
    calls_base = 0
    for cx0 in synth_ctx():
        base = FA.base_context(cx0, None)
        ag = CountAgent("1")
        recs = st_e2.run_e2(st_e2.e2_context(base, ops, {"r0_clean": 0.0}), ag)
        calls_base += ag.calls
        assert not any(x["e2_commit"] and x["unatt"] for x in recs)
        ns = FA.apply(base, "Y01", 1.0, None, EN.MENUS, OPS)
        ag = CountAgent("1")
        recs = st_e2.run_e2(st_e2.e2_context(ns, ops, {"r0_clean": 0.0}), ag)
        assert ag.calls == 0 and not any(x["committed"] or x["conf"] for x in recs)
    assert calls_base > 0


def test_e2_counts_real_agent_calls_and_t3_flag_check():
    import st_e2
    ops = {"r0_clean": dict(lam0=0.0, lam1=0.45, lam2=None, lam2_fp=0.5, lam_e={str(v): 0.8 for v in range(16)},
                            lam_e_op1={str(v): 0.95 for v in range(16)})}
    for cx0 in synth_ctx():
        for p in (0.0, 0.2, 1.0):
            cx = FA.apply(FA.base_context(cx0, None), "X01", p, None, EN.MENUS, OPS)
            ag = CountAgent("1")
            recs = st_e2.run_e2(st_e2.e2_context(cx, ops, {"r0_clean": 0.0}), ag)
            assert sum(x["agent_calls"] for x in recs) == ag.calls
            assert all(x["flag_violation"] == 0 and x["flag_violation_t3"] == 0 for x in recs)


def test_e_records_count_agent_calls():
    for cx in synth_ctx():
        ag = CountAgent("none")
        recs = EN.run_cde("E", cx, PRIMARY, ag)
        assert sum(x.get("agent_calls", 0) for x in recs) == ag.calls == sum(x["trig"] for x in recs)
