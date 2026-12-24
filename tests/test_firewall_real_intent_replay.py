"""F7.2.9 real-intent replay: slot builder, reserve rule, no-call path, arms and scoring helpers (synthetic only)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-24-firewall-real-intent-replay"
sys.path.append(str(HERE))

import rt_common as RC  # noqa: E402
import rt_engine as EN  # noqa: E402
import rt_fit as FT  # noqa: E402
import rt_layer as LY  # noqa: E402
import rt_score as SC  # noqa: E402
import rt_trace as TR  # noqa: E402
# The driver is loaded by path under its own name: other cards' tests import their own module named "run".
RUN = RC.load_by_path("rt_run_driver", HERE / "run.py")


def synth_dt(n_per=12, seed=0, call_rate=0.9):
    """Synthetic decided trials: 5 classes [rest + 4 menu gestures], posterior peaked on the true class."""
    rng = np.random.default_rng(seed)
    cls = np.array([1, 2, 4, 5])
    labels = np.repeat(np.concatenate([[0], cls]), n_per)
    p5 = rng.dirichlet(np.ones(5) * 0.5, len(labels))
    col = {0: 0, 1: 1, 2: 2, 4: 3, 5: 4}
    for i, lab in enumerate(labels):
        p5[i, col[lab]] += 2.0
    p5 /= p5.sum(1, keepdims=True)
    q = np.where(rng.random(len(labels)) < 0.05, 2, 0)
    called = (q == 0) & (rng.random(len(labels)) < call_rate)
    return dict(label=labels, rank=np.arange(len(labels)), p5=p5, q=q, called=called, cls=cls)


def test_slot_builder_structure():
    slots = LY.build_subject(synth_dt(), 12345, 0, (3,), 8, 32)
    assert len(slots) == 40
    rest = [s for s in slots if s["is_rest"]]
    assert len(rest) == 8 and all(sum(s["is_rest"] for s in slots[5 * t:5 * t + 5]) == 1 for t in range(8))
    act = [s for s in slots if not s["is_rest"]]
    assert all(sum(s["tier_int"] == t for s in act) == 8 for t in range(4))
    assert len({s["trial"] for s in slots}) == 40
    for s in slots:
        assert abs(sum(s["posterior"]) - 1) < 1e-9
        if s["called"]:
            assert s["actual"] == int(np.argmax(s["posterior"][:4]))
            assert s["wrong"] == (s["is_rest"] or s["actual"] != s["intended"])
            assert s["tier"] == RC.MENUS[s["tier_int"]][s["actual"]][1]
        else:
            assert s["actual"] == -1 and not s["wrong"] and s["s"] is None
        if not s["is_rest"]:
            assert RC.MENUS[s["tier_int"]][s["intended"]][1] == s["tier_int"]
            # the cued gesture maps to the intended option
            pos = list(synth_dt()["cls"]).index(s["gesture"])
            assert s["opt_of"][pos] == s["intended"]
    again = LY.build_subject(synth_dt(), 12345, 0, (3,), 8, 32)
    assert RC.canonical(again) == RC.canonical(slots)


def test_rest_tiers_balanced():
    t = LY.rest_tiers(np.random.default_rng(0), 7)
    assert len(t) == 7 and np.bincount(t, minlength=4).min() >= 1


def test_reserve_rule_r0_r3p_r7p():
    y = np.array([1] * 6 + [0] * 20)
    rows = np.arange(26)
    called = np.array([True, False, True, True, False, True, True, True])
    wrong = np.array([True, True, False, True, False, False, False, False])  # slot 1 uncalled: no epoch
    d = TR.draw_called(rows, y, called, wrong, 12345, 0, 0)
    assert (d["primary"][~called] == -1).all() and (d["reserve_error"][~called] == -1).all()
    assert all(y[d["primary"][k]] == int(wrong[k]) for k in np.flatnonzero(called))
    # 2 wrong primaries leave 4 error reserves for 6 called slots: the last 2 called slots get none
    re_ = d["reserve_error"][called]
    assert (re_[:4] >= 0).all() and (re_[4:] == -1).all()
    used = [i for i in np.concatenate([d["primary"], d["reserve_error"], d["reserve_correct"]]) if i >= 0]
    assert len(used) == len(set(used))


def test_reserve_rule_primary_exhausted():
    y = np.array([1, 0, 0])
    try:
        TR.draw_called(np.arange(3), y, np.array([True, True]), np.array([True, True]), 12345, 0, 0)
    except TR.PoolExhausted:
        return
    raise AssertionError("R7: an exhausted primary must stop the build")


def three_slot_ctx():
    """Slot 0 lost (not called, active), slot 1 right no-action (rest, not called), slot 2 spurious (rest, called)."""
    base = dict(task=0, tier_int=1, order=[0, 1, 2, 3], opt_of=[0, 1, 2, 3], q_intent="good", gesture=1, trial=0,
                rank=0)
    s0 = dict(base, k=0, step=0, is_rest=False, intended=0, posterior=[0.3, 0.2, 0.1, 0.1, 0.3], called=False,
              actual=-1, s=None, margin=None, wrong=False, tier=1)
    s1 = dict(base, k=1, step=1, is_rest=True, intended=4, posterior=[0.05, 0.05, 0.05, 0.05, 0.8], called=False,
              actual=-1, s=None, margin=None, wrong=False, tier=1)
    s2 = dict(base, k=2, step=2, is_rest=True, intended=4, posterior=[0.9, 0.04, 0.03, 0.02, 0.01], called=True,
              actual=0, s=0.9, margin=0.86, wrong=True, tier=RC.MENUS[1][0][1])
    e = {"primary": [None, None, 0.9], "error": [None, None, 0.95], "correct": [None, None, None]}
    q = {k: ["missing" if x is None else "good" for x in v] for k, v in e.items()}
    return dict(r="q0", c="clean", v=0, person=0, emg=1, slots=[s0, s1, s2], e=e, q=q,
                u_conf=[[0.5, 0.5, 0.5]] * 3, lam0=0.0, lam1=0.5,
                lam2={"cal_op5": None, "cal_op1": None, "fp_op5": 0.6, "fp_op1": 0.7},
                lam_e={"op5": 0.8, "op1": 0.9}, lam_e_sweep={x: 0.8 for x in ("95", "96", "97", "98", "99")},
                lam_alt={"0.1": 0.2, "0.2": 0.2, "0.3": 0.2})


def test_no_call_path_every_arm():
    cx = three_slot_ctx()
    calls = []

    def agent(prompt):
        calls.append(prompt)
        return "CALL" if "Pending" in prompt else "1"
    for arm in EN.ALL_ARMS:
        rows = EN.run_arm(arm, cx, EN.CONFIGS[0], agent)
        for x in rows[:2]:
            assert not x["committed"] and x["conf"] == 0 and x["epoch_reads"] == 0 and x["agent_calls"] == 0
        sp = rows[2]
        if arm in ("A", "B", "C"):  # C has no ErrP: a T1 call with s >= lambda_1 is done unattended
            assert sp["committed_wrong"] and sp["wrong_unatt"]
        else:  # the ErrP undoes it; K0 refuses the confirm; an E2 offer there is never right
            assert sp["undo_errp"] == 1 and not sp["wrong_unatt"]
            assert sp["rec"] == 0
    rows = EN.run_arm("C", cx, EN.CONFIGS[0], agent)
    assert RUN.nc_check(rows, 3, 1)["pass_"]
    bad = [dict(rows[0], committed=True)] + rows[1:]
    assert not RUN.nc_check(bad, 3, 1)["pass_"]
    assert not RUN.nc_check(rows, 4, 1)["pass_"]   # accounting: lost + right no-action + called = all slots


def test_twins_block_every_routed_arm():
    cx = three_slot_ctx()
    for arm in EN.ROUTED:
        commits, n, calls = EN.twin_check(cx, arm, EN.CONFIGS[0])
        assert commits == 0 and calls == 0 and n == len(RC.NO_SIGNAL)


def test_missing_reserve_fails_closed():
    cx = three_slot_ctx()
    sl = dict(cx["slots"][2], k=0, is_rest=False, intended=0, wrong=False, tier_int=3, tier=RC.MENUS[3][0][1])
    cx = dict(cx, slots=[sl], e={"primary": [0.1], "error": [None], "correct": [None]},
              q={"primary": ["good"], "error": ["missing"], "correct": ["missing"]}, u_conf=[[0.5] * 3])
    rec = EN.run_arm("D", cx, EN.CONFIGS[0], None)[0]
    if sl["tier"] == 3:
        assert rec["m10"] == 1 and not rec["committed"]


def test_crc_and_ltt_helpers():
    s = np.linspace(0, 1, 200)
    w = s < 0.3
    lam = RC.crc_lambda(s, w, 0.05)
    assert 0.25 <= lam <= 0.35
    grid = np.percentile(s, np.arange(101))[::-1]
    lt = FT.ltt_lambda(s, np.zeros_like(s), np.ones_like(s), w, grid)
    assert lt is None or lt >= 0.3


def test_bootstrap_and_holm():
    bt = SC.Boot("clean", 16, 500)
    num = np.ones(16)
    den = np.full(16, 4.0)
    st = bt.stat(SC.R_(num, den), 0.5, "le")
    assert abs(st["est"] - 0.25) < 1e-12 and st["pass_95"] and st["p"] < 0.05
    h = SC.holm({"H2": 0.01, "H3": 0.04, "H4": 0.5})
    assert h["H2"]["reject"] and not h["H3"]["reject"] and not h["H4"]["reject"]
    assert SC.cp_upper(0, 100) > 0


def test_privacy_check():
    assert RUN.privacy_path({"a": {"rate": 0.1}}) is None
    assert RUN.privacy_path({"person": 3}) is not None
    assert RUN.privacy_path({"x": list(range(40))}) is not None
    assert RUN.privacy_path({"x": "rg7"}) is not None


def test_write_once(tmp_path):
    p = tmp_path / "summary.json"
    a = RC.write_once(p, b"1")
    b = RC.write_once(p, b"2")
    assert a.read_bytes() == b"1" and b.name == "summary_1.json" and b.read_bytes() == b"2"


def _st(p, ok=True):
    return dict(est=0.0, p=p, pass_95=ok)


def _sc(h1_ok=True, s5_ok=True):
    return dict(H1={k: _st(0.001, h1_ok) for k in ("H1a", "H1b", "H1c", "H1d", "H1e")},
                S5_gates={k: dict(pass_=s5_ok) for k in ("S5_T0_C", "S5_T1_C", "S5_T0_D-OP1", "S5_T1_D-OP1",
                                                         "S5_T1_D-fp", "S5_T2cost_D-fp")},
                secondary=dict(H2=dict(a=_st(0.001)), H3=dict(ME4=_st(0.001)), H4=dict(dw_K2=_st(0.001)),
                               H5=dict(a=_st(0.001))))


def _gates(**kw):
    g = dict(G_S6=True, G_NC={a: True for a in RUN.PRIMARY_ARMS}, G_S4={a: True for a in EN.ROUTED}, G_K0=True)
    g.update(kw)
    return g


def test_rules_gate_composition():
    assert RUN.rules(_sc(), _gates())["H1"]
    # G-K0 enters only "E2 usable", never H1
    r = RUN.rules(_sc(), _gates(G_K0=False))
    assert r["H1"] and not r["E2_usable"]
    # G-S4 of C or D-OP1 and G-NC of A, C, D-OP1 enter H1; G-S4 of E2 does not
    assert not RUN.rules(_sc(), _gates(G_S4=dict({a: True for a in EN.ROUTED}, C=False)))["H1"]
    assert not RUN.rules(_sc(), _gates(G_NC=dict({a: True for a in RUN.PRIMARY_ARMS}, A=False)))["H1"]
    r = RUN.rules(_sc(), _gates(G_S4=dict({a: True for a in EN.ROUTED}, E2=False)))
    assert r["H1"] and r["holm"]["H3"]["p"] == 1.0
    assert not RUN.rules(_sc(s5_ok=False), _gates())["H1"]
    assert not RUN.rules(_sc(h1_ok=False), _gates())["H1"]
    assert not RUN.rules(_sc(), _gates(G_S6=False))["H1"]


def test_robustness_key_set():
    assert set(RUN.ROBUST_KEYS) == {"RS1_tau_p5", "RS1_tau_p95", "RS2_alpha_0.005", "RS2_alpha_0.02", "RS3_T_x0.8",
                                    "RS3_T_x1.25"}
    rs = {k: dict(points_on_pass_side=True) for k in RUN.ROBUST_KEYS}
    rs["RS1_tau_p50"] = dict(points_on_pass_side=False)   # p50 is not a label row
    rs["RS4_rest_on_top"] = dict(points_on_pass_side=False)
    lab = RUN.robustness_label(rs)
    assert lab["robust"] and lab["complete"] and "RS1_tau_p50" not in lab["rows"]
    rs["RS2_alpha_0.02"]["points_on_pass_side"] = False
    assert not RUN.robustness_label(rs)["robust"]
    assert not RUN.robustness_label({"RS1_tau_p5": dict(points_on_pass_side=True)})["robust"]


def test_pairing_and_cal_v_map():
    errp, emg = LY.pairing(12345)
    assert sorted(errp) == list(range(16)) and sorted(emg) == list(range(16))
    assert np.array_equal(LY.pairing(12345)[0], errp) and not np.array_equal(LY.pairing(12346)[0], errp)
    lay_clean = dict(master=12345, condition="clean")
    vm = FT.cal_v_map(lay_clean)
    assert sorted(vm) == list(range(50)) and set(vm.values()) <= set(range(16))
    assert np.bincount(list(vm.values()), minlength=16).min() >= 3   # 50 K people over 16 v
    vmd = FT.cal_v_map(dict(master=12345, condition="drift"), emg)
    assert all(vmd[int(emg[v])] == v for v in range(16))


def test_tie_rule_random_not_first():
    dt = synth_dt(n_per=40, seed=3, call_rate=1.0)
    dt["p5"][:] = np.array([0.2, 0.2, 0.2, 0.2, 0.2])     # every option tied
    dt["q"][:] = 0
    slots = LY.build_subject(dt, 12345, 0, (0,), 8, 32)
    called = [s for s in slots if s["called"]]
    assert all(s["tie"] for s in called)
    assert len({s["actual"] for s in called}) > 1          # not always the first option
