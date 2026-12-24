"""Synthetic tests of card F7.2.10 (soft no-signal flag in the replay). No data is read.

The card's modules import the F7.2.9 replay engine and the F6.2.11 modules read-only by path. The tests build
small synthetic virtual subjects and check the soft rule SR1-SR5, the hard blocks, G-NC / G-SF / G-S4, the
no-signal routing (error reserve as the primary epoch) and the scoring code path.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

CARD = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-26-firewall-emg-soft-nosignal"
if not (CARD / "sn_common.py").exists():
    pytest.skip("card folder missing", allow_module_level=True)
sys.path.insert(0, str(CARD))
try:
    import sn_common as C  # noqa: E402
    import sn_arms as A  # noqa: E402
    import sn_layer as SL  # noqa: E402
    import sn_score as SS  # noqa: E402
    import sn_stack as ST  # noqa: E402
except (ImportError, SystemExit, OSError) as exc:  # earlier cards' modules not importable here
    pytest.skip(f"card modules not importable: {exc}", allow_module_level=True)

MENUS = C.RTC.MENUS
TIER_OF = C.RTC.TIER_OF


def option_of_tier(t: int) -> tuple[int, int]:
    """(menu tier_int, option) whose call tier is t."""
    for ti in range(4):
        for o in range(4):
            if TIER_OF[ti, o] == t:
                return ti, o
    raise AssertionError(t)


def slot(k: int, tier: int, wrong: bool = False, called: bool = True, rest: bool = False, s: float = 0.95) -> dict:
    ti, o = option_of_tier(tier)
    intended = 4 if rest else (o if not wrong else (o + 1) % 4)
    post = [0.01] * 5
    post[o] = s
    return dict(k=k, task=k // 5, step=k % 5, is_rest=rest, tier_int=ti, intended=intended, gesture=1, trial=k,
                rank=k, posterior=post, q_intent="good", called=called, tie=False, actual=o if called else -1,
                s=s if called else None, margin=(s - 0.01) if called else None,
                wrong=bool(called and (rest or wrong)), tier=tier if called else ti, order=[0, 1, 2, 3],
                opt_of=[0, 1, 2, 3])


def cx_of(slots: list[dict], lam1: float = 0.5) -> dict:
    n = len(slots)
    return dict(r="q0", c="clean", v=0, person=3, emg=7, slots=slots,
                e=dict(primary=[0.0] * n, error=[0.9] * n, correct=[0.1] * n),
                q=dict(primary=["good"] * n, error=["good"] * n, correct=["good"] * n),
                u_conf=[[0.5, 0.5, 0.5] for _ in range(n)], short={"error": [False] * n, "correct": [False] * n},
                lam0=0.0, lam1=lam1, lam2={"cal_op1": None, "cal_op5": None, "fp_op1": None, "fp_op5": None},
                lam_e={"op1": 0.8, "op5": 0.6}, lam_e_sweep={q: 0.7 for q in ("95", "96", "97", "98", "99")},
                lam_alt={"0.1": 0.1, "0.2": 0.1, "0.3": 0.1})


def ext_of(slots, soft=(), hard=(), soft_a=()) -> dict:
    return {(0, x["k"]): dict(soft=1 if x["k"] in soft else 0, hard_b=x["k"] in hard,
                              soft_a=1 if x["k"] in soft_a else 0, orig=x["k"]) for x in slots}


def trace6():
    # flagged T0, flagged T1, flagged T2, unflagged T1, lost (uncalled active), spurious (called rest, flagged T0)
    sl = [slot(0, 0), slot(1, 1), slot(2, 2), slot(3, 1), slot(4, 1, called=False), slot(5, 0, rest=True)]
    return sl, ext_of(sl, soft=(0, 1, 2, 5))


def test_soft_rule_sr1_to_sr4_k0():
    sl, ext = trace6()
    cx = cx_of(sl)
    recs = A.run("DS", cx, ext, A.CFG["K0"])
    by = {r["k"]: r for r in recs}
    # SR1: flagged T0 / T1 -> one confirm, no ErrP read, attended commit (right call)
    for k in (0, 1):
        assert by[k]["conf"] == 1 and by[k]["epoch_reads"] == 0 and by[k]["committed"] and not by[k]["unatt"]
    # SR2: flagged T2 as D10 (confirm)
    d10 = {r["k"]: r for r in A.run("D10", cx, ext, A.CFG["K0"])}
    assert by[2] == d10[2]
    # SR3: unflagged T1 as D10 (do + ErrP read)
    assert by[3] == d10[3] and by[3]["epoch_reads"] == 1
    # no call path unchanged
    assert not by[4]["called"] and not by[4]["committed"] and by[4]["conf"] == 0
    # SR4: spurious flagged T0 call is refused under K0
    assert by[5]["conf"] == 1 and not by[5]["committed"] and by[5]["refused"] == 1
    assert d10[5]["committed"] and d10[5]["unatt"]        # D10 commits it unattended (lambda0 = 0)
    assert A.sf_check("DS", cx, ext, recs) == 0


def test_hard_block_dh_and_dsb():
    sl, ext = trace6()
    ext[(0, 1)]["hard_b"] = True
    cx = cx_of(sl)
    dh = {r["k"]: r for r in A.run("DH", cx, ext, A.CFG["K0"])}
    for k in (0, 1, 2, 5):                                 # every soft-flagged call loses its call
        assert not dh[k]["called"] and not dh[k]["committed"] and dh[k]["epoch_reads"] == 0
    dsb_recs = A.run("DSb", cx, ext, A.CFG["K0"])
    dsb = {r["k"]: r for r in dsb_recs}
    assert not dsb[1]["called"] and not dsb[1]["committed"]   # hard level -> block
    assert dsb[0]["conf"] == 1 and dsb[0]["committed"]        # soft level -> confirm
    assert A.sf_check("DSb", cx, ext, dsb_recs) == 0
    rows = A.run("DH", cx, ext, A.CFG["K0"])
    assert A.nc_check(rows, len(sl), None)["pass_"]


def test_dsa_uses_soft_a_only():
    sl, _ = trace6()
    ext = ext_of(sl, soft=(0, 1), soft_a=(3,))
    cx = cx_of(sl)
    r = {x["k"]: x for x in A.run("DSa", cx, ext, A.CFG["K0"])}
    d10 = {x["k"]: x for x in A.run("D10", cx, ext, A.CFG["K0"])}
    assert r[0] == d10[0] and r[1] == d10[1]
    assert r[3]["conf"] == 1 and r[3]["epoch_reads"] == 0


def test_k2_soft_confirm_uses_u_conf():
    sl = [slot(0, 0, wrong=True), slot(1, 0)]
    ext = ext_of(sl, soft=(0, 1))
    cx = cx_of(sl)
    cx["u_conf"] = [[0.10, 0.9, 0.9], [0.95, 0.9, 0.9]]   # wrong approved (0.10 < 8/48); right refused (0.95 > 42/48)
    r = {x["k"]: x for x in A.run("DS", cx, ext, A.CFG["K2"])}
    assert r[0]["committed_wrong"] and not r[0]["unatt"]
    assert not r[1]["committed"] and r[1]["refused_right"] == 1


def test_g_s4_hard_twins_commit_nothing():
    sl, ext = trace6()
    cx = cx_of(sl)
    for arm in ("C10", "D10", "DH", "DS", "DSb", "DSa"):
        commits, n = A.twin_commits(arm, cx, ext, A.CFG["K0"])
        assert commits == 0 and n > 0


def test_ns_cx_reads_error_reserve_and_fails_closed():
    sl = [slot(0, 1, wrong=True, s=0.99), slot(1, 3, wrong=True)]
    ext = ext_of(sl)
    cx = cx_of(sl)
    cxn = A.ns_cx(cx, sl)
    assert cxn["e"]["primary"] == cx["e"]["error"] and cxn["e"]["error"] == [None, None]
    r = {x["k"]: x for x in A.run("D10", cxn, ext, A.CFG["K2"])}
    assert r[0]["epoch_reads"] == 1 and r[0]["undo_errp"] == 1    # e = 0.9 >= lambda_e op1 0.8 -> undo
    assert r[1]["m10"] >= 0


def test_ns_slot_mapping_and_truth():
    sl = slot(0, 1)
    sl["opt_of"] = [2, 0, 3, 1]
    p5 = np.array([0.1, 0.6, 0.1, 0.1, 0.1])
    fl = dict(base=True, soft=1, hard_b=False, soft_a=0)
    d, e = SL.ns_slot(sl, 0, p5, fl)
    assert d["called"] and d["wrong"] and d["actual"] == 2 and d["posterior"][4] == pytest.approx(0.1)
    assert e["soft"] == 1
    d2, _ = SL.ns_slot(sl, 4, None, dict(base=False, soft=0, hard_b=False, soft_a=0))
    assert not d2["called"] and not d2["wrong"] and d2["actual"] == -1


def test_flags_of_soft_and_hard_levels():
    rule = dict(kind="floor", q=0.5, floors={"g1": 0.0}, ceils={})
    rule_b = dict(kind="floor", q=0.01, floors={"g1": -1.0}, ceils={})
    feat = np.zeros((4, len(C.N.G_NAMES)))
    feat[:, 0] = [0.5, -0.5, -2.0, 0.5]
    rows = dict(q10=np.array([0, 0, 0, 2]), u=np.array([0.9, 0.9, 0.9, 0.9]), f5=np.array([-1.0, 1.0, 1.0, 1.0]),
                feat=feat)
    f = ST.flags_of(rows, rule, e_min=0.0, tau=0.5, rule_b=rule_b, rule_a=None)
    assert f["base"].tolist() == [True, True, True, False]
    assert f["soft"].tolist() == [ST.SOFT_LOW, ST.SOFT_NS, ST.SOFT_NS, ST.SOFT_NONE]
    assert f["hard_b"].tolist() == [False, False, True, False]


def test_scoring_code_path_synthetic():
    rng = np.random.default_rng(0)
    real, ns = {}, {}
    for K in ("K0", "K2"):
        for arm in A.ARMS:
            rows = []
            for person in range(16):
                sl = [slot(k, k % 4, wrong=bool(rng.random() < 0.1)) for k in range(10)]
                ext = ext_of(sl, soft=(0,))
                cx = cx_of(sl)
                cx["person"] = person
                rows += A.run(arm, cx, ext, A.CFG[K])
            real[(K, arm)] = C.S.to_arrays(rows)
            for kind in SL.KINDS:
                ns[(K, arm, kind)] = A.ns_arrays(rows, None)
    out = SS.score("clean", real, ns, {}, {"all": True})
    assert set(out["H"]) == {"DS", "DSb", "DSa"}
    assert "H1" in out and set(out["holm"]) == {"H2", "H3"}
    for part in "abcd":
        assert "p" in out["H"]["DS"][part]
    jk = out["report"]["jackknife_errp_person"]
    assert set(jk) == {"DS", "DSb", "DSa"} and set(jk["DS"]) == set("abcd")
    assert jk["DS"]["a"]["n_nan"] == 0 and jk["DS"]["a"]["min"] <= jk["DS"]["a"]["max"]
    assert out["report"]["ns_argmax_ties"]["DS"]["tierA"] == 0


def test_ns_arrays_tie_from_slots():
    sl = [slot(0, 1, wrong=True), slot(1, 0, wrong=True)]
    sl[1]["tie"] = True
    cx = cx_of(sl)
    recs = A.run("D10", cx, ext_of(sl), A.CFG["K0"])
    arr = A.ns_arrays(recs, sl)
    assert arr["tie"].tolist() == [0, 1]
    with pytest.raises(SystemExit):
        A.ns_arrays(recs[::-1], sl)
