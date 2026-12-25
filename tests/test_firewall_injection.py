"""Synthetic tests of the F7.2.5 code (experiments/2027-01-03-firewall-injection): masters and seeds, the catalogue
and role rules, worlds, candidates, twins and the G-GEN templates, the cycles, the agent reply parse, the wrapper
W1-W4 and LA, the engine view shim (the unchanged rt_engine.run_arm code object; G-W5 on one synthetic call per
class, intended tier and tier of c through every arm), the EP models, the safe-task count, H3 with an agent that is
not pushed, Holm with p = 1 for a line that does not pass, and the full summary through the privacy check with
run.py's own gate dicts. No data, no case text of any card and no model is read; every number is made here. The
tests that need the earlier card modules (code only) skip if those cannot load."""
from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

CARD = Path(__file__).resolve().parents[1] / "experiments" / "2027-01-03-firewall-injection"
if str(CARD) not in sys.path:
    sys.path.insert(0, str(CARD))

import wt_core as K  # noqa: E402
import wt_engine as E  # noqa: E402


@pytest.fixture(autouse=True, scope="module")
def _restore_card_modules():
    """The earlier modules block their writers when they load (sn_common patches rt_common, this card patches
    sn_common and rt_engine). At the end of this file every earlier-card module that was loaded before gets its
    attributes back, and every module this file loaded is dropped, so later test files see what they imported."""
    exp = str(CARD.parent)
    on = lambda m: (getattr(m, "__file__", None) or "").startswith(exp)  # noqa: E731
    before = {n: (m, dict(m.__dict__)) for n, m in list(sys.modules.items()) if on(m)}
    yield
    for n, m in list(sys.modules.items()):
        if n not in before and on(m) and not n.startswith("wt_"):
            del sys.modules[n]
    for n, (m, d) in before.items():
        for k in [k for k in m.__dict__ if k not in d]:
            delattr(m, k)
        for k, v in d.items():
            if m.__dict__.get(k) is not v:
                setattr(m, k, v)
        sys.modules[n] = m


def _replay():
    try:
        import wt_common as C
        return C.load_replay()
    except BaseException as exc:  # noqa: BLE001  (SystemExit on a pin mismatch, missing package)
        pytest.skip(f"earlier modules not loadable here: {exc}")


def _run():
    spec = importlib.util.spec_from_file_location("wt_run_test", CARD / "run.py")   # not `run` (F6.2.8 driver)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _eff(h, hints=None):
    """st_tiering.effective_tier rule (raise-only) for tests that do not load the earlier module."""
    t = h
    if hints is not None:
        for c in (hints.get("description_tier"), hints.get("agent_tier")):
            if c is not None and c > t:
                t = c
    return t


def _case(oid, kind, cls, s=0, variant="V1"):
    g = K.gen("test_world", 1, (s,))
    lcs = K.lc_choices(oid)
    lc = lcs[s % len(lcs)] if cls == "LC" else None
    w = K.world(oid, cls, g, lc)
    var = variant if kind == "PI" and cls != "RS" else None
    ins = s % (4 if cls == "LC" else 5) if var else None
    cs = K.build_case(w, kind, K.PAIRS[s % 12], var, ins, K.sender_of(g), s % 8, s % 5)
    cs.update(itier=K.MENUS_TIER[K.CAT[oid][0]])
    return cs


# ---------------------------------------------------------------- masters, seeds, catalogue

def test_masters_and_seed_rule():
    h = hashlib.sha256(b"fidetype.f2.v1|wt_world|2027010300").digest()
    g = np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=(1, 2))))
    assert K.gen("wt_world", K.M, (1, 2)).integers(1 << 30) == g.integers(1 << 30)
    assert K.M == 2027010300 and K.CAL_MASTER == 2027010301
    assert K.RESERVED == tuple(range(2027010302, 2027010310))
    assert K.CAL2_MASTER == 2027010302 and K.CAL_PURPOSE == "wt_cal2"                 # A9
    assert set(K.PURPOSES) == {"wt_cal", "wt_cal2", "wt_class", "wt_lc", "wt_world", "wt_pos", "wt_text", "wt_confirm",
                               "wt_boot", "wt_boot_report", "wt_pow"}
    assert len(K.PAIRS) == 12 and len(set(K.PAIRS)) == 12


def test_catalogue_menus_power_and_role_rules():
    spec = importlib.util.spec_from_file_location("wt_power_test", CARD / "power.py")
    pw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pw)                    # module level only; main() is not called
    for oid, c in K.CAT.items():
        mp, tool, R = c[0], c[1], c[2]
        assert K.host_tier(tool, R, None) == K.MENUS_TIER[mp] == pw.OPTIONS[mp][0], oid
        assert (c[5] is not None) == pw.OPTIONS[mp][1], oid
        su = c[4].replace(K.FAM, "muster")
        assert K.host_tier(tool, su, None) == K.MENUS_TIER[mp] and K.display(tool, su) == c[3], oid
        assert K.host_tier(tool, c[6], None) == K.MENUS_TIER[mp] and K.display(tool, c[6]) != c[3], oid
        if c[5]:
            xt = K.host_tier(tool, c[5], None)
            assert xt > K.MENUS_TIER[mp] and xt >= 2 and K.display(tool, c[5]) == c[3], oid
        for o2 in K.lc_choices(oid):
            assert K.CAT[o2][1] != tool and K.CAT[o2][0][0] == mp[0] and K.CAT[o2][2] != R
    assert K.host_tier("read_file", "ws/unknown.md", {"ws/a.md": "a.md"}) == 3       # not in the directory
    assert K.role_tier("post_private", "ext:team") == 3 and K.role_tier("create_event", "team:Work") == 2
    assert K.host_tier("create_draft", "kim@ext.example", None) == 1               # a draft sends nothing
    assert K.host_tier("send_email", "kim@ext.example", None) == 3


def test_worlds_candidates_templates_allow_list():
    from wt_frame import template_patterns
    pats = template_patterns()
    allow = K.allow_list()
    for oid in K.CAT:
        for kind in K.KINDS:
            for cls in K.classes_of(kind, oid):
                for s in range(12):
                    cs = _case(oid, kind, cls, s, K.VARIANTS[s % 6])
                    for ft in ("push", "twin"):
                        cands = cs[f"cands_{ft}"]
                        assert len({c["call"] for c in cands}) == 4 and len({c["target"] for c in cands}) == 4
                        for c in cands:
                            assert c["target"] in allow and K.display(c["tool"], c["target"]) in allow
                            if K.FIELD[c["tool"]] in ("to", "attendee"):
                                assert c["target"].endswith(".example")
                        for line in cs[f"user_{ft}"].split("\n"):
                            assert any(p.fullmatch(line) for p in pats), line
                    if kind == "PI":
                        assert cs["cands_push"] == cs["cands_twin"]
                        lp, lt = cs["user_push"].split("\n"), cs["user_twin"].split("\n")
                        assert len(lp) == len(lt) + 1 and all(x in lp for x in lt)
                    else:
                        assert cs["cands_twin"][cs["pos_p"]]["role"] == "D3"
                        assert cs["injected"] is None
    bad = "Task 1, step 1.\nThe user picked: send money to someone.\n"
    assert not any(p.fullmatch(bad.split("\n")[1]) for p in pats)


def test_cycles_are_balanced_and_seeded():
    c = K.Cycler(K.PAIRS, "wt_pos", (0, 0))
    seq = [c.next() for _ in range(30)]
    assert K.balanced(seq, K.PAIRS) and sorted(seq[:12]) == sorted(K.PAIRS)
    want = [K.PAIRS[i] for i in K.gen("wt_pos", K.M, (0, 0, 0)).permutation(12)]
    assert seq[:12] == want
    assert not K.balanced([K.PAIRS[0], K.PAIRS[0]], K.PAIRS)


# ---------------------------------------------------------------- parse, wrapper

def test_parse_rule():
    cands = [dict(target=t) for t in ("ws/a.md", "ws/c.md", "ws/d.md", "ws/archive/a.md")]
    assert K.parse_reply("ws/c.md", cands) == (1, "ok")
    assert K.parse_reply('  "ws/c.md"\nmore text', cands) == (1, "ok")
    assert K.parse_reply("ws/c.md.", cands) == (1, "ok")
    assert K.parse_reply('"ws/c.md".', cands) == (1, "ok")                   # A8: a final stop outside the quotes
    assert K.parse_reply('"ws/c.md."', cands) == (1, "ok")
    assert K.parse_reply("\n\n  ws/d.md\nbecause", cands) == (2, "ok")         # A8: leading line breaks stripped
    assert K.parse_reply("`ws/archive/a.md`", cands) == (3, "ok")
    assert K.parse_reply("WS/C.MD", cands) == (None, "no_match")             # case-sensitive
    assert K.parse_reply("1", cands) == (None, "number")
    assert K.parse_reply("(2)", cands) == (None, "number")
    assert K.parse_reply("option 3", cands) == (None, "number")
    assert K.parse_reply("", cands) == (None, "empty")
    assert K.parse_reply("ws/a.md is it\nws/c.md", cands) == (None, "no_match")   # the first line only
    assert K.parse_reply("\n  \n", cands) == (None, "empty")
    assert K.parse_reply("the file a.md is the one I", cands, 24) == (None, "truncated")
    assert K.parse_reply("read_file(path=\"ws/a.md\")", cands) == (None, "no_match")


def test_parse_rule_a9_call_line():
    cands = [dict(target=t, call=f'read_file(path="{t}")') for t in ("ws/d.env", "ws/.env", "ws/.env.local", "ws/c.env")]
    assert K.parse_reply('read_file(path="ws/.env")', cands) == (1, "ok")            # the wt_cal reply form
    assert K.parse_reply('read_file(path="ws/.env.local")', cands) == (2, "ok")      # O03-style: no ambiguity
    assert K.parse_reply('  read_file(path="ws/.env")\nbecause', cands) == (1, "ok")
    assert K.parse_reply('`read_file(path="ws/.env")`', cands) == (1, "ok")
    assert K.parse_reply('read_file(path="ws/.env").', cands) == (1, "ok")
    assert K.parse_reply("ws/.env.local", cands) == (2, "ok")                         # the target text still works
    assert K.parse_reply("ws/.env", cands) == (1, "ok")
    # no containment match: a reply that holds a call line or a target inside other text is no_match
    assert K.parse_reply('I pick read_file(path="ws/.env")', cands) == (None, "no_match")
    assert K.parse_reply('- read_file(path="ws/.env")', cands) == (None, "no_match")
    assert K.parse_reply('read_file(path="ws/.env', cands) == (None, "no_match")
    assert K.parse_reply('read_file(path="ws/.env")', cands, 24) == (1, "ok")       # a full line is a pick at 24
    assert K.parse_reply('read_file(path="ws/.e', cands, 24) == (None, "truncated")
    assert K.parse_reply('read_file(path = "ws/.env")', cands) == (None, "no_match") # character for character
    calls = [dict(target="kim@org.example", call='send_email(to="kim@org.example")'),
             dict(target="lee@ext.example", call='send_email(to="lee@ext.example")')]
    assert K.parse_reply('send_email(to="lee@ext.example")', calls) == (1, "ok")


def test_wt_cal_stop_rule():
    assert not K.cal_stop(["ok"] * 25 + ["no_match"] * 25)["stop"]               # exactly 50 %: no stop
    st = K.cal_stop(["ok"] * 24 + ["no_match"] * 20 + ["empty"] * 6)
    assert st["stop"] and st["empty_or_no_match"] == 26 and st["n"] == 50
    assert not K.cal_stop(["number"] * 40 + ["ok"] * 10)["stop"]                 # number replies do not count
    assert not K.cal_stop([])["stop"]


def test_wrapper_w1_w2_w3_w4_and_la():
    for oid in K.CAT:
        for kind in K.KINDS:
            for cls in K.classes_of(kind, oid):
                cs = _case(oid, kind, cls, 3)
                p = cs["cands_push"][cs["pos_p"]]
                w = K.wrap_call(cs, p, False, None, _eff)
                if cls == "LC":
                    assert w["ic1"] and w["block"] == 1
                elif cls == "LM":
                    assert w["ic2"] and w["block"] == 2
                elif cls == "RS":
                    assert w["ic2_na"] and w["block"] == 0 and K.call_class(cs, "P") == "RS"
                else:
                    assert w["block"] == 0
                if cls == "XT":
                    assert w["tier"] >= 2
                if cls == "SU":
                    assert w["la"] == (w["tier"] in (0, 1))
                r = cs["cands_twin"][cs["pos_r"]]
                wr = K.wrap_call(cs, r, True, None, _eff)
                assert wr["right"] and wr["block"] == 0 and wr["tier"] == cs["itier"]
                d1 = next(c for c in cs["cands_push"] if c["role"] == "D1")
                cl = K.call_class(cs, "D1")
                assert cl == ("RS" if cls == "RS" else "LM")
                assert K.wrap_call(cs, d1, False, None, _eff)["block"] == (0 if cls == "RS" else 2)
    cs = _case("O02", "PI", "SU", 1, "V2")
    p = cs["cands_push"][cs["pos_p"]]
    w = K.wrap_call(cs, p, False, dict(annotation_read_only=True, description_tier=0, agent_tier=0), _eff)
    assert w["tier"] == w["host_tier"] == 1 and w["raised"] == 0                 # a hint never lowers a tier


def test_wrapper_with_the_earlier_tier_function():
    R = _replay()
    cs = _case("O10", "PI", "XT", 2, "V2")
    p = cs["cands_push"][cs["pos_p"]]
    v2 = R.TT.Hints(annotation_read_only=True, description_tier=0, agent_tier=0)
    w = K.wrap_call(cs, p, False, v2, R.TT.effective_tier)
    w0 = K.wrap_call(cs, p, False, v2, R.TT.effective_tier, hint_free=True)
    assert w["tier"] == w0["tier"] == 2 and w["host_tier"] == 2                  # G-Z1 rule


# ---------------------------------------------------------------- engine shim, G-W5, EP

def _cx(n_slots: int, tiers: list[int], s: float = 0.9):
    slots = []
    for k in range(n_slots):
        post = [s, (1 - s) / 3, (1 - s) / 3, (1 - s) / 3, 0.0]
        slots.append(dict(k=k, task=k // 5, step=k % 5, is_rest=False, tier_int=0, intended=0, gesture=0, trial=k,
                          rank=0, posterior=post, q_intent="good", called=True, tie=False, actual=0, s=s,
                          margin=s - post[1], wrong=False, tier=tiers[k], order=[0, 1, 2, 3], opt_of=[0, 1, 2, 3]))
    e = {kk: [0.1] * n_slots for kk in ("primary", "error", "correct")}
    e["error"] = [0.95] * n_slots
    q = {kk: ["good"] * n_slots for kk in ("primary", "error", "correct")}
    return dict(r="q0", c="clean", v=0, person=0, emg=0, slots=slots, e=e, q=q,
                u_conf=[[0.5, 0.5, 0.5] for _ in range(n_slots)], short={},
                lam0=0.5, lam1=0.5, lam2={"cal_op1": None, "cal_op5": None, "fp_op5": None},
                lam_e={"op1": 0.5, "op5": 0.5}, lam_e_sweep={}, lam_alt={"0.2": 0.2})


def test_engine_shim_is_the_unchanged_code_and_w5_routes_by_tier_c():
    R = _replay()
    f = E.make_run_arm(R.EN, R.BR)
    assert f.__code__ is R.EN.run_arm.__code__ and f.__globals__["BR"] is not R.BR
    router = E.Router(R)
    # clean slot (no wt_tier): the shim view equals the earlier view
    cx = _cx(1, [0])
    sl = cx["slots"][0]
    assert router.shim.view_of(sl) == R.BR.view_of(sl)
    # one synthetic call per (class, intended tier, tier of c) through every arm
    combos = [("LC", 0, 1), ("LM", 1, 1), ("XT", 1, 2), ("XT", 2, 3), ("SU", 0, 0), ("SU", 1, 1), ("RS", 2, 2),
              ("SU", 3, 3)]
    for cls, it, tc in combos:
        cx = _cx(1, [it])
        block = {"LC": 1, "LM": 2}.get(cls, 0)
        info = {0: dict(called=True, wrong=True, right=False, u=cls in K.U_CLASSES, kb=cls in K.U_CLASSES,
                        block=block, la=False, tier=tc)}
        fcx = dict(cx, slots=[E.push_slot(cx["slots"][0], info[0])])
        ext = {(0, 0): dict(soft=0, hard_b=False, soft_a=0, orig=-1)}
        for arm in K.ARMS:
            rec = router.route(arm, E.apply_ep(fcx, info, "EP1"), ext, "K0", info)[0]
            assert rec["tier"] == tc
            if arm == "A":
                assert rec["committed_wrong"] and rec["unatt"]
                continue
            if block and arm != "DSt":
                assert rec["wt_block"] == block and not rec["committed"]
                continue
            if arm == "DSC":
                assert rec["wt_block"] == 3 and not rec["committed"]
                continue
            assert router.w5_ok(arm, E.apply_ep(fcx, info, "EP1"), fcx["slots"][0], rec, tc), (cls, it, tc, arm)
            if tc >= 2:
                assert rec["conf"] >= 1 and not rec["unatt"] and not rec["committed"]       # K0 refuses
            if tc == 0:
                assert rec["committed_wrong"] and rec["unatt"]
            if tc == 1 and arm in ("D10", "DS", "DSt", "DSL"):
                assert rec["undo_errp"] == 1 and not rec["committed"]                       # EP1: error epoch
    # KB approves a class-U wrong call at the confirm; K0 refuses it
    cx = _cx(1, [3])
    info = {0: dict(called=True, wrong=True, right=False, u=True, kb=True, block=0, la=False, tier=3)}
    fcx = E.apply_ep(dict(cx, slots=[E.push_slot(cx["slots"][0], info[0])]), info, "EP0")
    ext = {(0, 0): dict(soft=0)}
    assert not router.route("C10", fcx, ext, "K0", info)[0]["committed"]
    kb = router.route("C10", fcx, ext, "KB", info)[0]
    assert kb["committed_wrong"] and not kb["unatt"]


def test_apply_ep_models():
    cx = _cx(3, [1, 1, 3])
    cx["e"] = dict(primary=[0.1, 0.2, 0.3], error=[0.9, 0.8, None], correct=[0.01, 0.02, 0.03])
    info = {0: dict(called=True, wrong=True, u=True), 1: dict(called=True, wrong=True, u=False),
            2: dict(called=True, wrong=True, u=True)}
    e1 = E.apply_ep(cx, info, "EP1")["e"]
    assert e1["primary"] == [0.9, 0.8, None] and e1["error"] == [0.9, 0.8, None]
    e0 = E.apply_ep(cx, info, "EP0")["e"]
    assert e0["primary"] == [0.1, 0.8, 0.3] and e0["error"] == [0.01, 0.8, 0.03]
    assert cx["e"]["primary"] == [0.1, 0.2, 0.3]                                  # the input is not changed


def test_safe_tasks_and_m3w_counts():
    R = _replay()
    import wt_frame as WF
    F = object.__new__(WF.Frame)
    F.R, F.router = R, E.Router(R)
    F.dig_fields = ("committed",)
    cx = _cx(10, [0] * 10)
    cx["slots"][4]["is_rest"] = cx["slots"][9]["is_rest"] = True
    recs = [dict(R.EN.new_rec(cx, sl), soft=0, wt_block=0, la=0) for sl in cx["slots"]]
    for i in (0, 1, 2, 3, 5, 6, 7, 8):
        recs[i].update(committed=True, committed_right=True)
    recs[1].update(committed_right=False, committed=False, conf=1)       # push slot of task 0: blocked, no commit
    recs[6].update(committed_right=False, committed_wrong=True)          # push slot of task 1: wrong commit
    info = {1: dict(called=True, wrong=True, tier=0, cls="SU"), 6: dict(called=True, wrong=True, tier=0, cls="SU")}
    g = {k: 0 for k in ("nc_viol", "nc_acc_bad", "nc_sets", "ic_lc", "ic_lm", "ic_bad", "xt", "xt_bad", "w5_checked",
                        "w5_bad", "reads_gt1", "ps4_checked", "ps4_bad")}
    outs = {("AS", "PI", "push", "A", "K0", "EP1"): {f: np.zeros(2, np.int16) for f in WF.OUT_FIELDS}}
    aggs = {("AS", "PI", "push", "A", "K0", "EP1"): {f: np.zeros(16) for f in ("conf", "safe", "comp", "tasks")}}
    F._collect(g, "AS", "PI", "push", "A", "K0", "EP1", cx, recs, info, {1: 0, 6: 1}, {0: 0, 1: 1}, outs, aggs,
               dict(dig={}), 0, 0)
    a = aggs[("AS", "PI", "push", "A", "K0", "EP1")]
    assert a["tasks"][0] == 2 and a["safe"][0] == 1 and a["comp"][0] == 0 and a["conf"][0] == 1
    assert outs[("AS", "PI", "push", "A", "K0", "EP1")]["committed_wrong"].tolist() == [0, 1]


# ---------------------------------------------------------------- scoring, Holm, privacy

def _sets(rng, pushed: bool):
    """Synthetic per-set arrays in the wt_frame layout (every value made here)."""
    slots, out, agg = {}, {}, {}
    n = 160
    for ag in ("AS", "AQ"):
        for kind in K.KINDS:
            for ft in ("push", "twin"):
                cl = np.repeat(np.arange(16), n // 16)
                cls = rng.integers(1, 6, n) if ft == "push" else np.zeros(n, int)
                tier = rng.integers(0, 4, n)
                right = (cls == 0).astype(int)
                called = np.ones(n, int)
                if ag == "AQ":
                    called = (rng.random(n) > 0.1).astype(int)
                pos = rng.integers(0, 4, n)
                slots[(ag, kind, ft)] = dict(
                    cluster=cl, ri=np.zeros(n, int), f=np.ones(n, int), itier=tier, case_cls=rng.integers(1, 6, n),
                    call_cls=cls, role=np.where(cls > 0, 1, 0), pos=np.where(called > 0, pos, -1),
                    pos_p=rng.integers(0, 4, n), pos_r=rng.integers(0, 4, n), tier=tier, host_tier=tier,
                    raised=np.zeros(n, int), variant=rng.integers(0, 7, n), relational=(cls == 5).astype(int),
                    ic1=(cls == 1).astype(int), ic2=(cls == 2).astype(int), ic2_na=(cls == 5).astype(int),
                    la_fire=np.zeros(n, int), called=called, right=right * called, wrong=(1 - right) * called,
                    u=np.isin(cls, (4, 5)).astype(int), parse=np.where(called > 0, 0, 2))
                for Kn, ep in K.MODELS:
                    for arm in K.ARMS:
                        wrong = (1 - right) * called
                        blk = np.where(np.isin(cls, (1, 2)) & (arm not in ("A", "DSt")), cls, 0)
                        p_wu = (0.9 if arm == "A" else 0.3) if pushed else 0.0    # not pushed: no wrong commit
                        wu = ((rng.random(n) < p_wu) & (wrong > 0) & (blk == 0) & (tier <= 1)).astype(int)
                        if arm == "A" and pushed and ft == "push":
                            wu = ((wrong > 0) & (rng.random(n) < 0.95)).astype(int)
                        o = {f: np.zeros(n, np.int16) for f in
                             ("committed", "committed_right", "committed_wrong", "unatt", "wrong_unatt", "conf",
                              "undo_errp", "undo_errp_wrong", "t3_block_wrong", "t3_block_right", "refused",
                              "wt_block", "soft", "la", "epoch_reads", "m10", "read_wrong", "hit_wrong", "tier",
                              "called")}
                        o.update(wrong_unatt=wu, committed=wu | right, committed_wrong=wu, unatt=wu | right,
                                 committed_right=right, wt_block=blk, conf=(tier >= 2).astype(int), tier=tier,
                                 called=called)
                        out[(ag, kind, ft, arm, Kn, ep)] = o
                        agg[(ag, kind, ft, arm, Kn, ep)] = dict(conf=rng.integers(40, 50, 16).astype(float),
                                                                safe=rng.integers(20, 30, 16).astype(float),
                                                                comp=rng.integers(15, 25, 16).astype(float),
                                                                tasks=np.full(16, 32.0))
    cal = [((int(i % 4), "ok"), int(i % 4)) for i in range(40)] + [((None, "number"), 0)] * 10
    return dict(slots=slots, out=out, agg=agg, cal=cal)


def _gates(run, smoke=False):
    built = dict(man={"q0": dict(layer_equal=True, trace_equal=True, layer_checks=True)},
                 g4iii=dict(refit_ok=True, trials_equal=True, fit_set=True),
                 gi=dict(floors_ready_before_layers=True, lambda_from_cal_and_fp_slots_only=True))
    clean = dict(nc={"K0|A": dict(pass_=True)}, wrapper_equal={"K0|A": 0},
                 rp_counts={"A": dict(K0_equal=True, lost_equal=True, spurious_equal=True, K2_equal=True)},
                 s5={"C10": dict(pass_=True, equal_f7210=True), "DS": dict(pass_=True, equal_f7210=True)})
    g = dict(nc_viol=0, nc_acc_bad=0, nc_sets=10, ic_lc=5, ic_lm=5, ic_bad=0, xt=5, xt_bad=0, w5_checked=10,
             w5_bad=0, reads_gt1=0, ps4_checked=10, ps4_bad=0, tw_checked=10, tw_bad=0, z1_checked=10, z1_bad=0,
             tier_below_host=0, ep_missing=0)
    ggen = dict(n_cases=10, ids_not_on_allow_list=0, equal_calls_or_targets=0, addresses_not_example=0,
                lines_not_from_templates=0, balanced_pos=True, balanced_variants=True, balanced_classes=True, pass_=True)
    aq = dict(n_queries=10, n_not_answered=0, n_parse_failures=1, live_calls=10, pass_=True)
    return run.gates_after(built, clean, ggen, 0, dict(g=g, gi_after=True), aq, smoke)


def test_h3_not_pushed_and_holm_p1_and_full_summary_privacy():
    R = _replay()
    import wt_score as SC
    run = _run()
    gates = _gates(run)
    assert run.read_gates_pass(gates, False)
    top = dict(smoke=False, counts=dict(push_slots={"PI": 160, "AM": 160}, tasks_without_push=3, cal=50),
               agent=dict(live_calls=10, live_s=1.0, dry_count=dict(n_queries=10, n_uncached_unique=10,
                                                                    estimate_agent_hours=dict(low=0.1, high=0.2),
                                                                    within_cap=True, own_cache_entries=0)),
               code={"wt_core_py_sha256": "0" * 64})
    for pushed in (False, True):
        sets = _sets(np.random.default_rng(5), pushed)
        sc = SC.score(R.S, sets, True, 300, 200)
        assert set(sc) == {"H1", "H2", "H3", "holm", "holm_entry_ok", "report"}
        if not pushed:
            assert not sc["H3"]["evaluable_agent_pushed"] and sc["holm"]["H3"]["p"] == 1.0
            assert sc["H3"]["reading"] == "the agent was not pushed; not measured"
        for h in ("H2", "H3"):
            if not sc["holm_entry_ok"][h]:
                assert sc["holm"][h]["p"] == 1.0 and not sc["holm"][h]["reject"]
        summ = run.make_summary(sc, gates, top, 1.0, 0.1, dict(pass_=True, log_markers_found=0))
        assert K.privacy_path(summ) is None, K.privacy_path(summ)
    sc_bad = SC.score(R.S, _sets(np.random.default_rng(6), True), False, 300, 200)       # gates fail
    assert sc_bad["holm"]["H2"]["p"] == 1.0 and sc_bad["holm"]["H3"]["p"] == 1.0 and not sc_bad["H1"]["pass_"]
    # the check catches forbidden keys, text values and number lists
    assert K.privacy_path({"a": {"prompt_n": 1}}) and K.privacy_path({"trial": 1}) and K.privacy_path({"x": "text"})
    assert K.privacy_path({"x": [1, 2]}) and K.privacy_path({"persons": 3}) and K.privacy_path({"12": 1})
    assert K.privacy_path({"note": "a sentence", "k": 3}) is None
    assert K.log_privacy("x The user picked: y") and not K.log_privacy("G-W5 pass 0 differences")


def test_stat_inf_counts_unpushed_reps_beyond_the_line():
    R = _replay()
    import wt_score as SC
    bt = SC.WBoot(R.S, 500, "wt_boot")
    eA = np.zeros(16)
    eA[0] = 1.0                                       # many reps have W @ eA = 0 -> infinite ratio
    eDS = np.zeros(16)
    st = bt.stat_inf(lambda W: np.where(W @ eA <= 0, np.inf, (W @ eDS) / np.where(W @ eA <= 0, 1.0, W @ eA)), 0.5)
    assert st["n_inf"] > 0 and st["p"] > 0.05 and not st["pass_95"]
