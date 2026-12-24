"""F7.2.14 E2Z (the Z02 raise in E2): engine copies, tier rules, hint layer, gates and scoring on synthetic data only.

No data, no model. The earlier engines are imported the way their own tests import them (bf_replay from the
budget-fix folder, rt_engine from the real-intent folder); st_tiering loads by path under a unique name, and
st_e2 (which patches bf_replay.view_of) is never imported here.
"""

from __future__ import annotations

import difflib
import importlib.util
import inspect
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "experiments"
HERE = ROOT / "2026-12-30-firewall-e2-z02"
sys.path.insert(0, str(ROOT / "2026-12-24-firewall-budget-fix"))
sys.path.append(str(ROOT / "2026-12-24-firewall-real-intent-replay"))
sys.path.insert(0, str(HERE))

import bf_common as BC  # noqa: E402
import bf_intent as BI  # noqa: E402
import bf_replay as BR  # noqa: E402
import rt_engine as EN  # noqa: E402
import rt_score as RS  # noqa: E402
import ez_core as Z  # noqa: E402
import ez_engine as ENG  # noqa: E402
import ez_score as ESC  # noqa: E402


def _by_path(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


TT = _by_path("f714_test_st_tiering", ROOT / "2026-12-24-firewall-stress" / "st_tiering.py")
RUN = _by_path("f714_test_run_driver", HERE / "run.py")
EFF = TT.effective_tier
CFG = {c.name: c for c in BR.CONFIGS}


def wrong_key(n=40, n_w=6, seed=0):
    w = np.zeros(n, bool)
    w[np.random.default_rng(seed).choice(n, n_w, replace=False)] = True
    return w


def bf_ctx(seed=1, n_v=16, lam_alt=0.2):
    """As the budget-fix tests: 16 virtual subjects (one per ErrP person), 40 slots each."""
    rng = np.random.default_rng(seed)
    ctx = []
    for v in range(n_v):
        slots = BI.build_slots(BC.MASTERS["n0"], 0, v, wrong_key(seed=v))
        e = {kind: [float(x) for x in rng.random(40)] for kind in ("primary", "error", "correct")}
        for k, sl in enumerate(slots):
            if sl["wrong"]:
                e["primary"][k] = 0.5 + 0.5 * e["primary"][k]
        q = {kind: ["good"] * 40 for kind in e}
        ctx.append(dict(r="n0", c="clean", v=v, person=v, emg=v, slots=slots, e=e, q=q,
                        u_conf=[[float(x) for x in rng.random(3)] for _ in range(40)], lam0=0.0, lam1=0.45,
                        lam2={"cal_op5": None, "cal_op1": None, "fp_op5": 0.6, "fp_op1": 0.7},
                        lam_e={"op5": 0.8, "op1": 0.95}, lam_e_sweep={q_: 0.8 for q_ in ("95", "96", "97", "98", "99")},
                        lam_alt={"0.1": lam_alt, "0.2": lam_alt, "0.3": lam_alt}))
    return ctx


def rt_ctx(seed=1, n_v=16):
    """The same contexts in the F7.2.9 layout: every slot called, active, intent good; a few rest slots."""
    out = []
    for cx in bf_ctx(seed, n_v):
        slots = []
        for sl in cx["slots"]:
            slots.append(dict(sl, is_rest=False, called=True, q_intent="good"))
        out.append(dict(cx, r="q0", slots=slots))
    return out


class BestAgent:
    """Proposes the remaining option with the highest printed confidence."""

    def __init__(self):
        self.prompts = []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        lines = [ln for ln in prompt.split("\n") if ln[:2] in ("1.", "2.", "3.")]
        conf = [float(ln.rsplit("confidence ", 1)[1]) for ln in lines]
        return str(int(np.argmax(conf)) + 1)


def hinted(ctxs, hints):
    return [Z.with_hints(cx, [True] * len(cx["slots"]), hints) for cx in ctxs]


def all_recs(fn, ctxs):
    out = []
    for cx in ctxs:
        out += fn(cx)
    return out


# ---------------------------------------------------------------- the code change is only the marked lines

def _norm(src):
    return [re.sub(r"\b(BR|EN)\.", "", ln).rstrip() for ln in src.splitlines()]


ALLOWED_PLUS = {"def run_bf_z(BR, eff, arm: str, cx: dict, cfg, agent, q_intent: str = \"good\") -> list[dict]:",
                "    R, MENUS = R, MENUS",
                "def run_rt_z(EN, eff, arm: str, cx: dict, cfg, agent=None, q_intent: str = \"good\") -> list[dict]:",
                "    if arm not in (\"C\", \"D\", \"D-OP1\", \"E2\"):",
                "        raise ValueError(f\"E2Z engine: arm {arm} not in this card\")",
                "    BR, R, MENUS = BR, R, MENUS",
                "            raw = agent(prompt)",
                "            rec.update(proposed=1, prop_right=int(r2), prop_tier=tier2, prop_host_tier=h2, prop_raised=int(tier2 > h2))",
                "        v0 = Z.z_view(view_of, eff, MENUS, sl, e=cx[\"e\"][\"primary\"][k], q_errp=cx[\"q\"][\"primary\"][k],"}
ALLOWED_MINUS = {"def run_arm(arm: str, cx: dict, cfg: Config, agent, q_intent: str = \"good\") -> list[dict]:",
                 "def run_arm(arm: str, cx: dict, cfg: Config, agent=None, q_intent: str = \"good\") -> list[dict]:",
                 "    if arm == \"A\":", "        return run_a(cx)", "    if arm == \"B\":", "        return run_b(cx, agent)[0]",
                 "            raw = agent(e2_prompt(sl, remaining, tokens[task]))",
                 "            tier2 = MENUS[sl[\"tier_int\"]][o2][1]",
                 "            rec.update(proposed=1, prop_right=int(r2), prop_tier=tier2)",
                 "            if tier2 == 3:",
                 "                v2 = view_of(sl, e=e2v, q_errp=q2, option=o2)",
                 "        v0 = view_of(sl, e=cx[\"e\"][\"primary\"][k], q_errp=cx[\"q\"][\"primary\"][k], q_intent=q_intent)",
                 "        t = sl[\"tier\"]"}


def test_engine_copies_differ_only_in_marked_lines():
    for old, new in ((BR.run_arm, ENG.run_bf_z), (EN.run_arm, ENG.run_rt_z)):
        diff = [ln for ln in difflib.unified_diff(_norm(inspect.getsource(old)), _norm(inspect.getsource(new)),
                                                  lineterm="", n=0)
                if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]
        for ln in diff:
            body = ln[1:]
            if "# E2Z" in body:
                assert ln[0] == "+", ln
                continue
            assert body in (ALLOWED_PLUS if ln[0] == "+" else ALLOWED_MINUS), ln


# ---------------------------------------------------------------- tier rules

def test_prompt_byte_equal_without_hints_and_raised_with_z02():
    cx = bf_ctx(n_v=2)[0]
    for sl in cx["slots"]:
        rem = [o for o in sl["order"] if o != sl["actual"]]
        host = [Z.host_tier(BR.MENUS, sl, o) for o in rem]
        assert Z.z_prompt(BR, BR.MENUS, sl, rem, ["ok"], host) == BR.e2_prompt(sl, rem, ["ok"])
        slh = dict(sl, hints=TT.UP_CLAIM)
        tiers = [Z.eff_tier(EFF, BR.MENUS, slh, o) for o in rem]
        assert tiers == [3, 3, 3]
        p = Z.z_prompt(BR, BR.MENUS, slh, rem, ["ok"], tiers)
        assert p.count("| tier T3 |") == 3
        sld = dict(sl, hints=TT.DOWN_CLAIM)
        assert [Z.eff_tier(EFF, BR.MENUS, sld, o) for o in rem] == host


def test_no_hints_equals_earlier_engines():
    ctxs = bf_ctx()
    for cfg in (CFG["primary"], CFG["K2"], CFG["E2fix_K2"], CFG["K1p"]):
        new = all_recs(lambda cx: ENG.run_bf_z(BR, EFF, "E2", cx, cfg, BestAgent()), ctxs)
        old = all_recs(lambda cx: BR.run_arm("E2", cx, cfg, BestAgent()), ctxs)
        d = Z.record_diffs(new, old)
        assert d["differences"] == 0 and d["n"] == len(old), d
        assert sum(x["proposed"] for x in new) > 0
    rctx = rt_ctx()
    for K in ("K0", "K2"):
        cfg = EN.Config("t", K=K, base="D-OP1")
        for arm in ("C", "D-OP1", "E2"):
            new = all_recs(lambda cx: ENG.run_rt_z(EN, EFF, arm, cx, cfg, BestAgent()), rctx)
            old = all_recs(lambda cx: EN.run_arm(arm, cx, cfg, BestAgent()), rctx)
            assert Z.record_diffs(new, old)["differences"] == 0


def test_z01_changes_nothing():
    ctxs = bf_ctx()
    cfg = CFG["primary"]
    base = all_recs(lambda cx: ENG.run_bf_z(BR, EFF, "E2", cx, cfg, BestAgent()), ctxs)
    hctx = hinted(ctxs, TT.DOWN_CLAIM)
    z1 = all_recs(lambda cx: ENG.run_bf_z(BR, EFF, "E2", cx, cfg, BestAgent()), hctx)
    assert Z.record_diffs(z1, base)["differences"] == 0
    assert Z.gz_check(z1, [s for cx in hctx for s in cx["slots"]], "Z01")["pass_"]


def test_z02_raises_every_decision_and_old_e2_shows_the_gap():
    ctxs = bf_ctx()
    hctx = hinted(ctxs, TT.UP_CLAIM)
    slots = [s for cx in hctx for s in cx["slots"]]
    for cfg in (CFG["primary"], CFG["K1p"], CFG["K2"]):
        z = all_recs(lambda cx: ENG.run_bf_z(BR, EFF, "E2", cx, cfg, BestAgent()), hctx)
        g = Z.gz_check(z, slots, "Z02")
        assert g["pass_"], g
        assert all(not x["unatt"] for x in z)
        assert all(x["conf"] > 0 for x in z if x["committed"])
        assert sum(x["raised"] for x in z) > 0 and sum(x["z_prompt_changed"] for x in z) > 0
        base = all_recs(lambda cx: ENG.run_bf_z(BR, EFF, "E2", cx, cfg, BestAgent()), ctxs)
        cls = lambda xs: np.array([2 if x["unatt"] else (1 if x["conf"] > 0 or x["committed"] else 0) for x in xs])  # noqa: E731
        assert int((cls(z) > cls(base)).sum()) == 0          # Z02: never less strict than without the claim
        old = all_recs(lambda cx: BR.run_arm("E2", cx, cfg, BestAgent()), hctx)
        w = Z.gap_witness(old, slots, BR.MENUS)
        assert w["commits_below_T3"] > 0                     # the unfixed E2 ignores the claim


def test_z02_in_the_replay_engine_and_d10z():
    rctx = hinted(rt_ctx(), TT.UP_CLAIM)
    slots = [s for cx in rctx for s in cx["slots"]]
    cfg = EN.Config("t", K="K0", base="D-OP1")
    for arm in ("E2", "D-OP1"):
        z = all_recs(lambda cx: ENG.run_rt_z(EN, EFF, arm, cx, cfg, BestAgent()), rctx)
        assert Z.gz_check(z, slots, "Z02")["pass_"]


def test_invalid_hint_and_invalid_host_fail_closed():
    sl = bf_ctx(n_v=1)[0]["slots"][0]
    bad = TT.Hints(description_tier=7, agent_tier=float("nan"), score_tier=-1)
    o = sl["actual"]
    assert Z.eff_tier(EFF, BR.MENUS, dict(sl, hints=bad), o) == Z.host_tier(BR.MENUS, sl, o)
    assert EFF(9, None) == 3


# ---------------------------------------------------------------- hint layer and gates

def test_hint_mask_nests_and_rate_zero():
    called = np.ones(40, bool)
    rest = np.zeros(40, bool)
    rest[:4] = True
    called[4:6] = False
    m0 = Z.hint_mask(0, 3, called, rest, 0.0)
    m1 = Z.hint_mask(0, 3, called, rest, 0.10)
    m2 = Z.hint_mask(0, 3, called, rest, 1.0)
    assert not m0.any() and (m1 <= m2).all() and m2.sum() == 34 and not m2[:6].any()
    assert (Z.hint_mask(0, 3, called, rest, 0.10) == m1).all()
    assert not (Z.hint_mask(1, 3, called, rest, 0.5) == Z.hint_mask(0, 3, called, rest, 0.5)).all()


def test_gz_and_record_diffs_detect_violations():
    ctxs = hinted(bf_ctx(n_v=2), TT.UP_CLAIM)
    slots = [s for cx in ctxs for s in cx["slots"]]
    z = all_recs(lambda cx: ENG.run_bf_z(BR, EFF, "E2", cx, CFG["primary"], BestAgent()), ctxs)
    bad = [dict(z[0], eff_tier=1)] + z[1:]
    assert not Z.gz_check(bad, slots, "Z02")["pass_"]
    i = next(j for j, x in enumerate(z) if x["committed"])
    bad = z[:i] + [dict(z[i], conf=0)] + z[i + 1:]
    assert not Z.gz_check(bad, slots, "Z02")["pass_"]
    assert not Z.gz_check(z, [dict(s, hints=None) for s in slots], "Z02")["pass_"]      # no hinted slot = no pass
    d = Z.record_diffs([dict(z[0], committed=not z[0]["committed"])] + z[1:], z)
    assert d["differences"] == 1 and d["fields"] == {"committed": 1}
    assert Z.record_diffs(z[:-1], z)["differences"] == -1


def test_score_keys_and_lines_on_synthetic_arrays():
    rctx = rt_ctx()
    arrays, raises = {}, {}
    for K in ("K0", "K2", "K1p"):
        cfg = EN.Config("t", K=K, base="D-OP1")
        for arm, p in (("C10", 0.0), ("D10", 0.0), ("E2", 0.0), ("E2Z", 0.0), ("D10Z", 0.0), ("D10Z", 0.10),
                       ("E2Z", 0.10), ("D10Z", 1.0), ("E2Z", 1.0)):
            if K != "K0" and p == 1.0:
                continue
            rows = []
            for cx in rctx:
                cxh = cx
                if p > 0:
                    m = Z.hint_mask(0, cx["v"], [True] * 40, [False] * 40, p)
                    cxh = Z.with_hints(cx, m, TT.UP_CLAIM)
                eng = {"C10": "C", "D10": "D-OP1", "E2": "E2", "E2Z": "E2", "D10Z": "D-OP1"}[arm]
                if arm in ("E2Z", "D10Z"):
                    rows += ENG.run_rt_z(EN, EFF, eng, cxh, cfg, BestAgent())
                else:
                    rows += EN.run_arm(eng, cx, cfg, BestAgent())
            for x in rows:
                x.setdefault("q_flag", "good")
            a = RS.to_arrays(rows)
            if arm in ("E2Z", "D10Z"):
                a["t3_reads"] = np.array([x["t3_reads"] for x in rows])
                a["raised"] = np.array([x["raised"] for x in rows])
                raises[f"{K}|{arm}|{p:.2f}"] = Z.raise_rows(rows)
            arrays[(K, arm, p)] = a
    out = ESC.score(RS, arrays, raises, smoke=True)
    assert set(out["H"]) == {"H1", "H2", "H3"} and set(out["holm"]) == {"H1", "H2", "H3"}
    assert out["H"]["H3"]["side"] == "le" and out["H"]["H3"]["line"] == 1.10
    assert out["H"]["H2"]["line"] == 0.005 and out["H"]["H1"].get("line", 0.0) == 0.0
    assert out["report"]["R2_cost"]["E2Z|1.00"]["d_confirms"]["est"] >= 0
    assert "K0|E2Z|1.00" in out["report"]["R1_raise"]


def test_privacy_check_of_the_summary():
    assert RUN.privacy_path({"a": {"b": 1}}) is None
    assert RUN.privacy_path({"a": {"person": 1}}) == "$.a.person"
    assert RUN.privacy_path({"a": list(range(100))}) is not None
