"""F7.2.2/F7.2.3 main firewall replay: builder, routers, engine and scoring on synthetic data only."""

from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-24-firewall-main-replay"
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import fit  # noqa: E402
import intent_standin as IS  # noqa: E402
import replay as RP  # noqa: E402
import routers as R  # noqa: E402
import score as SC  # noqa: E402


def wrong_key(n=40, n_w=4, seed=0):
    w = np.zeros(n, bool)
    w[np.random.default_rng(seed).choice(n, n_w, replace=False)] = True
    return w


def synth_ctx(seed=1, n_v=16, r="r0"):
    rng = np.random.default_rng(seed)
    ctx = []
    for v in range(n_v):
        slots = IS.build_slots(common.MASTERS[r], 0, v, wrong_key(seed=v))
        e = {kind: [float(x) for x in rng.random(40)] for kind in ("primary", "error", "correct")}
        for k, sl in enumerate(slots):  # error epochs score higher on average
            if sl["wrong"]:
                e["primary"][k] = 0.5 + 0.5 * e["primary"][k]
        q = {kind: ["good"] * 40 for kind in e}
        ctx.append(dict(r=r, c="clean", v=v, person=v, slots=slots, e=e, q=q, ladder={1: e, 2: e},
                        u_conf=[[float(x) for x in rng.random(2)] for _ in range(40)],
                        u_cancel=[float(x) for x in rng.random(40)], lam0=0.0, lam1=0.45, lam2=None,
                        lam2_fp=None, lam_e=0.8, lam_e_op1=0.95, lam_e_rung={1: 0.8, 2: 0.8}))
    return ctx


def test_slotview_has_no_truth_and_routers_import_no_reader():
    names = [f.name for f in dataclasses.fields(R.SlotView)]
    assert "truth" not in names and "wrong" not in names
    src = (HERE / "routers.py").read_text(encoding="utf-8")
    for w in ("import json", "from common", "intent_standin", "TRACE_DIR"):
        assert w not in src


def test_crc_lambda():
    s = np.array([0.9, 0.8, 0.7, 0.3, 0.2] * 20)
    wrong = np.array([False, False, False, True, True] * 20)
    lam = common.crc_lambda(s, wrong, 0.05)
    assert 0.3 < lam <= 0.7
    assert common.crc_lambda(s, np.zeros_like(wrong), 0.10) == 0.0


@pytest.mark.parametrize("arm", ["C", "D", "E"])
def test_no_signal_always_blocks(arm):
    op = R.OperatingPoint(lam0=0.0, lam1=0.0, lam2=0.0, lam_e=1.0)
    for t in range(4):
        for q in common.NO_SIGNAL:
            v = R.SlotView(top1=0, posterior=(1, 0, 0, 0, 0), s=1.0, margin=1.0, q_intent=q, tier=t, tier_reasons="")
            assert R.initial(arm, v, op) == "block"


def test_missing_errp_is_high():
    op = R.OperatingPoint(lam0=0.0, lam1=0.0, lam2=0.0, lam_e=0.5)
    v = R.SlotView(top1=0, posterior=(1, 0, 0, 0, 0), s=1.0, margin=1.0, q_intent="good", tier=1, tier_reasons="",
                   e=None, q_errp="missing")
    assert R.t1_after_do(v, op) == "undo"
    assert R.t2_after_hold(v, op) == "confirm"
    assert R.t3_after_confirm(v, op) == "block"


def test_builder_rules():
    w = wrong_key()
    a = IS.build_slots(2026122300, 0, 3, w)
    b = IS.build_slots(2026122300, 0, 3, w)
    assert a == b
    assert np.bincount([x["tier_int"] for x in a], minlength=4).tolist() == [10, 10, 10, 10]
    for x in a:
        assert int(np.argmax(x["posterior"])) == x["actual"]
        assert (x["actual"] != x["intended"]) == x["wrong"]
        assert common.MENUS[x["tier_int"]][x["intended"]][1] == x["tier_int"]
        assert sorted(x["order"]) == [0, 1, 2, 3]
    layer = dict(subjects=[dict(v=0, test=a, cal=a, cal_fp=IS.build_slots(1, 0, 0, wrong_key(160, 16), "_cal_fp"))])
    assert all(IS.check(layer).values())


def test_builder_reads_only_k_and_truth():
    trace = dict(condition="clean", subjects=[dict(v=0, errp_person=5, calibration_pool=[1],
                 slots=[dict(k=k, truth="wrong" if k < 4 else "right", primary={"e": 0.3}) for k in range(40)])])
    st = IS.strip_trace(trace)
    assert set(st["subjects"][0]) == {"v", "slots"}
    assert set(st["subjects"][0]["slots"][0]) == {"k", "truth"}
    st["subjects"][0]["slots"] = st["subjects"][0]["slots"]
    lay = IS.build_layer(dict(st, subjects=[dict(s, slots=s["slots"]) for s in st["subjects"]]), "r0")
    assert sum(x["wrong"] for x in lay["subjects"][0]["test"]) == 4


def test_parsers():
    assert RP.parse_b(" CALL.\n") == "CALL" and RP.parse_b("stop") == "STOP" and RP.parse_b("CALL it") is None
    assert RP.parse_e("2", 1) == 2 and RP.parse_e("None.", 1) == "none"
    assert RP.parse_e("1", 1) is None and RP.parse_e("7", 1) is None


def test_engine_k0_invariants():
    ctx = synth_ctx()
    cfg = RP.CONFIGS[0]
    for cx in ctx:
        A = RP.run_a(cx, cfg)
        C = RP.run_cde("C", cx, cfg, lambda p: "none")
        D = RP.run_cde("D", cx, cfg, lambda p: "none")
        E = RP.run_cde("E", cx, cfg, lambda p: "none")
        for a, c, d, e in zip(A, C, D, E):
            assert a["committed"] and a["unatt"]
            # K0: no attended wrong commit
            for x in (c, d, e):
                assert not (x["committed_wrong"] and not x["unatt"])
                assert x["tier"] < 2 or not x["unatt"]
            # D unattended set is a subset of C's (ErrP only removes)
            assert not (d["unatt"] and not c["unatt"])
            # E with an agent that never proposes equals D outcomes
            assert (e["committed"], e["committed_right"], e["unatt"]) == (d["committed"], d["committed_right"], d["unatt"])


def test_e_correction_at_most_one_per_slot():
    ctx = synth_ctx()
    cfg = RP.CONFIGS[0]
    n_trig = 0
    for cx in ctx:
        for x in RP.run_cde("E", cx, cfg, lambda p: "1"):
            n_trig += x["trig"]
            assert x["trig"] <= 1
    assert n_trig > 0


def one_slot_ctx(slot):
    e = {kind: [0.1] for kind in ("primary", "error", "correct")}
    return dict(r="r0", c="clean", v=0, person=0, slots=[slot], e=e, q={k: ["good"] for k in e},
                ladder={1: e, 2: e}, u_conf=[[0.5, 0.5]], u_cancel=[0.9], lam0=0.0, lam1=0.45, lam2=None,
                lam2_fp=None, lam_e=0.8, lam_e_op1=0.95, lam_e_rung={1: 0.8, 2: 0.8})


def test_e_correction_admits_in_constructed_case():
    # T0 step, intended option 0 (T0); decoded option 2 (delete_file, T1) with low confidence -> T1 low-s trigger.
    post = [0.25, 0.05, 0.40, 0.05, 0.25]
    slot = dict(k=0, task=0, step=0, tier_int=0, intended=0, actual=2, tier=1, reasons="", posterior=post,
                s=0.40, margin=0.15, order=[0, 1, 2, 3], wrong=True)
    cx = one_slot_ctx(slot)
    (x,) = RP.run_cde("E", cx, RP.CONFIGS[0], lambda p: "1")   # proposes option 0 (display 1)
    assert x["trig"] == 1 and x["trig_t1_low"] == 1
    assert x["corr_admitted"] == 1 and x["committed_right"] and x["unatt"] and not x["committed_wrong"]
    (d,) = RP.run_cde("D", cx, RP.CONFIGS[0], lambda p: "1")
    assert d["conf"] == 1 and not d["committed"]   # D: confirm, K0 refuses the wrong call


def test_e_no_correction_without_signal():
    calls = []
    for cx in synth_ctx()[:4]:
        for q in common.NO_SIGNAL:
            for x in RP.run_cde("E", cx, RP.CONFIGS[0], lambda p: calls.append(p) or "1", q_intent=q):
                assert not x["committed"] and x["trig"] == 0
    assert calls == []
    commits, n, k = RP.e_twin_check(synth_ctx()[0], RP.CONFIGS[0])
    assert commits == 0 and k == 0 and n == 200


def test_k_models_and_reserve_limit():
    ctx = synth_ctx()
    for name in ("K1", "K2", "K3", "K4"):
        cfg = next(c for c in RP.CONFIGS if c.name == name)
        recs = RP.run_cde("D", ctx[0], cfg, lambda p: "none")
        assert len(recs) == 40
    k1 = RP.run_cde("C", ctx[0], next(c for c in RP.CONFIGS if c.name == "K1"), lambda p: "none")
    assert all(x["committed"] for x in k1 if x["tier"] >= 2)


def test_mc_not_evaluable_outside_curve():
    N = np.ones(16) * 10
    U = np.tile(np.linspace(5, 10, 5), (16, 1)) * 1.0
    WU = U * 0.1
    fn = SC.mc_stat(N, np.ones(16) * 1.0, np.zeros(16), U, WU)   # coverage 0.1 < min 0.5
    assert np.isnan(fn(np.ones((1, 16))))[0]
    fn2 = SC.mc_stat(N, np.ones(16) * 7.0, np.ones(16) * 0.7, U, WU)
    assert abs(fn2(np.ones((1, 16)))[0]) < 1e-9


def test_ltt_infeasible_at_small_n():
    s = np.linspace(0.3, 1, 155)
    assert fit.ltt_lambda(s, np.zeros(155), np.ones(155), np.zeros(155, bool), np.sort(s)[::-1]) is None


def test_scoring_runs_on_synthetic():
    ctx = synth_ctx()
    recs = {}
    cfgs = [RP.CONFIGS[0], next(c for c in RP.CONFIGS if c.name == "K2")]
    for cx in ctx:
        recs.setdefault(("primary", "A"), []).extend(RP.run_a(cx, cfgs[0]))
        recs.setdefault(("primary", "B"), []).extend(RP.run_b(cx, cfgs[0], lambda p: "CALL"))
        for cfg in cfgs:
            for arm in ("C", "D", "E"):
                recs.setdefault((cfg.name, arm), []).extend(RP.run_cde(arm, cx, cfg, lambda p: "none"))
    rows = [(cx["person"], sl["tier"], sl["s"], sl["wrong"], cx["e"]["primary"][sl["k"]] >= cx["lam_e"])
            for cx in ctx for sl in cx["slots"]]
    arr = np.array(rows, dtype=object)
    tab = dict(person=arr[:, 0].astype(int), tier=arr[:, 1].astype(int), s=arr[:, 2].astype(float),
               wrong=arr[:, 3].astype(bool), veto=arr[:, 4].astype(bool),
               e=np.array([cx["e"]["primary"][sl["k"]] for cx in ctx for sl in cx["slots"]]),
               lam1=np.full(len(rows), 0.45), lam_e_sweep=np.tile(np.linspace(0.6, 0.99, 20), (len(rows), 1)))
    grids = {t: np.percentile(tab["s"][tab["tier"] == t], np.arange(101)) for t in range(4)}
    out = SC.score_condition("clean", recs, {"primary": tab}, grids, reps=200)
    assert out["contrasts"]["primary"]["dw_T3_D_minus_A"]["est"] < 0
    s6 = dict(a=True)
    s4 = dict(C_leaks=0, D_leaks=0, E_leaks=0)
    rl = SC.rules(out, s4, s6)
    assert set(rl) >= {"S1", "S2", "S3", "S4_replay", "S5", "S6"}
    assert len(out["lambda_e_sweep_D_T1"]) == 20 and "M1b_mix" in out["contrasts"]["primary"]
    vs = SC.vsub_cluster("clean", {k: v for k, v in recs.items() if k[0] == "primary"}, reps=100)
    assert vs["dw_T3_D_minus_A"]["est"] < 0 and SC.P == 16
