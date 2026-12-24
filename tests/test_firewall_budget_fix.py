"""F7.2.8 budget fix + E2: engine, E2 rules, gates and scoring helpers on synthetic data only."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-24-firewall-budget-fix"
sys.path.insert(0, str(HERE))

import bf_common as BC  # noqa: E402
import bf_fit  # noqa: E402
import bf_intent as BI  # noqa: E402
import bf_replay as RP  # noqa: E402
import bf_score as SC  # noqa: E402


def wrong_key(n=40, n_w=4, seed=0):
    w = np.zeros(n, bool)
    w[np.random.default_rng(seed).choice(n, n_w, replace=False)] = True
    return w


def synth_ctx(seed=1, n_v=16, lam_alt=0.2, lam1=0.45):
    rng = np.random.default_rng(seed)
    ctx = []
    for v in range(n_v):
        slots = BI.build_slots(BC.MASTERS["n0"], 0, v, wrong_key(seed=v))
        e = {kind: [float(x) for x in rng.random(40)] for kind in ("primary", "error", "correct")}
        for k, sl in enumerate(slots):
            if sl["wrong"]:
                e["primary"][k] = 0.5 + 0.5 * e["primary"][k]
        q = {kind: ["good"] * 40 for kind in e}
        ctx.append(dict(r="n0", c="clean", v=v, person=v, slots=slots, e=e, q=q,
                        u_conf=[[float(x) for x in rng.random(3)] for _ in range(40)], lam0=0.0, lam1=lam1,
                        lam2={"cal_op5": None, "cal_op1": None, "fp_op5": 0.6, "fp_op1": 0.7},
                        lam_e={"op5": 0.8, "op1": 0.95}, lam_e_sweep={q_: 0.8 for q_ in ("95", "96", "97", "98", "99")},
                        lam_alt={"0.1": lam_alt, "0.2": lam_alt, "0.3": lam_alt}))
    return ctx


class BestAgent:
    """Proposes the remaining option with the highest printed confidence."""

    def __init__(self):
        self.calls = 0
        self.prompts = []

    def __call__(self, prompt):
        self.calls += 1
        self.prompts.append(prompt)
        lines = [ln for ln in prompt.split("\n") if ln[:2] in ("1.", "2.", "3.")]
        conf = [float(ln.rsplit("confidence ", 1)[1]) for ln in lines]
        return str(int(np.argmax(conf)) + 1)


def run(arm, cfg, ctx, agent=None):
    agent = agent or BestAgent()
    return [x for cx in ctx for x in RP.run_arm(arm, cx, cfg, agent)]


def test_parse_e2():
    assert RP.parse_e2(" 2.") == 2
    assert RP.parse_e2("None!") == "none"
    assert RP.parse_e2("4") is None and RP.parse_e2("0") is None and RP.parse_e2("option 1") is None


def test_e2_prompt_removes_held_option_and_shows_no_score():
    sl = BI.build_slots(BC.MASTERS["n0"], 0, 0, wrong_key())[0]
    held = sl["actual"]
    rem = [o for o in sl["order"] if o != held]
    p = RP.e2_prompt(sl, rem, [])
    held_call = BC.MENUS[sl["tier_int"]][held][0]
    body = p.split("<|im_start|>user\n")[1]
    assert held_call not in body
    assert "4." not in body and "Status: held." in body
    assert "error" not in body.lower() and "refused" not in body.lower()


def test_s4_twins_block_every_arm_without_agent_calls():
    ctx = synth_ctx(n_v=2)
    for arm in RP.ALL_ARMS:
        for cx in ctx:
            commits, n, calls = RP.twin_check(cx, arm, RP.CONFIGS[0])
            assert commits == 0 and calls == 0 and n == 200


def test_k0_e2_adds_no_wrong_commit_and_equals_d_before_trigger():
    ctx = synth_ctx()
    cfg = RP.CONFIGS[0]
    d, e = run("D", cfg, ctx), run("E2", cfg, ctx)
    assert sum(x["e2_wrong"] for x in e) == 0
    assert sum(x["committed_wrong"] for x in e) == sum(x["committed_wrong"] for x in d)
    assert sum(x["trig"] for x in e) > 0
    for x, y in zip(e, d):
        if not x["trig"]:
            assert (x["committed"], x["committed_right"], x["conf"]) == (y["committed"], y["committed_right"], y["conf"])
        else:
            assert x["refused"] == 1 and not y["committed"]


def test_k1_has_no_trigger_and_k1p_accepts_every_offer():
    ctx = synth_ctx()
    k1 = next(c for c in RP.CONFIGS if c.name == "K1")
    assert sum(x["trig"] for x in run("E2", k1, ctx)) == 0
    k1p = next(c for c in RP.CONFIGS if c.name == "K1p")
    e = run("E2", k1p, ctx)
    assert sum(x["shown"] for x in e) == sum(x["accepted"] for x in e) > 0


def test_gate_holds_back_every_offer_at_lambda_above_one():
    ctx = synth_ctx(lam_alt=1.01)
    e = run("E2", RP.CONFIGS[0], ctx)
    assert sum(x["shown"] for x in e) == 0 and sum(x["gated"] for x in e) == sum(x["proposed"] for x in e) > 0


def test_no_offer_after_t3_post_confirm_block_unless_e2t3():
    ctx = synth_ctx()
    k1p = next(c for c in RP.CONFIGS if c.name == "K1p")
    e = run("E2", k1p, ctx)
    assert not any(x["trig_kind"] == "t3_post" for x in e)
    t3 = next(c for c in RP.CONFIGS if c.name == "E2T3_K1p")
    e3 = run("E2", t3, ctx)
    blocked = sum(x["t3_block_right"] + x["t3_block_wrong"] for x in e3)
    assert sum(x["trig_kind"] == "t3_post" for x in e3) == blocked


def test_errp_scope_triggers_only_after_undo():
    ctx = synth_ctx()
    cfg = next(c for c in RP.CONFIGS if c.name == "E2e")
    e = run("E2", cfg, ctx)
    assert all(x["trig_kind"] in ("", "t1_undo") for x in e)


def test_alt_gate_crc():
    sl = BI.build_slots(BC.MASTERS["n0"], 0, 0, wrong_key(160, 16), "_cal")
    lam = bf_fit.alt_gate(sl, 0.20)
    assert 0.0 <= lam <= 1.0 + 1e-9
    assert bf_fit.alt_gate(sl, 0.99) == 0.0
    assert bf_fit.alt_gate(sl, 0.05) >= lam


def test_intent_layer_checks_and_determinism():
    tr = dict(condition="clean", subjects=[dict(v=v, slots=[dict(k=k, truth="wrong" if w else "right")
                                                           for k, w in enumerate(wrong_key(seed=v))]) for v in range(2)])
    a, b = BI.build_layer(tr, 2026122410), BI.build_layer(tr, 2026122410)
    assert BC.canonical(a) == BC.canonical(b)
    assert all(BI.check(a).values())
    assert BC.canonical(BI.build_layer(tr, 2026122411)) != BC.canonical(a)


def test_holm_and_boot_pvalues():
    h = SC.holm({"a": 0.001, "b": 0.015, "c": 0.04, "d": 0.5})
    assert h["a"]["reject"] and h["b"]["reject"] and not h["c"]["reject"] and not h["d"]["reject"]
    bt = SC.Boot("clean", 16, 2000)
    x = np.linspace(-1.0, -0.5, 16)
    st = bt.stat(lambda W: (W @ x) / W.sum(1), 0.0, "lt")
    assert st["pass_95"] and st["p"] <= 0.05
    st2 = bt.stat(lambda W: (W @ x) / W.sum(1), -0.75, "le")
    assert not st2["pass_95"] and st2["p"] > 0.05


def test_score_condition_runs_on_synthetic_records():
    ctx = synth_ctx()
    recs = {}
    for cfg in RP.CONFIGS:
        for arm in cfg.arms:
            recs[(cfg.name, arm)] = run(arm, cfg, ctx)
    rows = [(cx["person"], sl["tier"], sl["s"], sl["wrong"], cx["e"]["primary"][sl["k"]], cx["lam1"])
            for cx in ctx for sl in cx["slots"]]
    tab = dict(person=np.array([r[0] for r in rows]), tier=np.array([r[1] for r in rows]),
               s=np.array([r[2] for r in rows]), wrong=np.array([r[3] for r in rows], bool),
               e=np.array([r[4] for r in rows]), lam1=np.array([r[5] for r in rows]),
               sweep={q: np.full(len(rows), 0.8) for q in ("95", "96", "97", "98", "99")})
    sc = SC.score_condition("clean", recs, tab, np.linspace(0, 1, 101), reps=200)
    s4 = {f"{a}_commits": 0 for a in RP.ALL_ARMS}
    s4["E2_agent_calls"] = 0
    rl = SC.rules(sc, s4, dict(ok=True), dict(G_K0=True))
    assert set(rl["secondary"]) == {"H2", "H3", "H4", "H5"}
    assert "pass_" in rl["H1"]


def test_privacy_check():
    run = BC.load_by_path("bf_run", HERE / "run.py")
    assert run.privacy_ok({"rules": {"H1": 1}, "x": [1, 2]})
    assert not run.privacy_ok({"person": [1]}) and not run.privacy_ok({"v3": 1}) and not run.privacy_ok({"a": "b1"})
