"""Prereg 5 (Engine): the main replay `replay.run_cde` with exactly these changes, and nothing else.

  (1) q_intent is read per slot (slot field `q_intent`, default the run value) - in the router view and in
      arm E's correction guard;
  (2) the policy switch P-strict / P-fallback of prereg 3 (P-strict = the main code path);
  (3) the router view takes the tier from st_tiering.effective_tier (host tier, raise-only hints; with no hints
      it equals the main view);
  (4) bookkeeping only: per record `flag_steps` (ErrP steps decided on a flagged score), `flag_violation`
      (rule N2(a): such a step that committed unattended, or a T3 commit after a flagged post-confirm score) and
      `eff_tier`.
The routers are the main `routers.py`, unchanged. The diff against `replay.run_cde` is written to run.log.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace

from st_common import load_main
import st_tiering as TT

_common, R, RP = load_main()
MENUS = _common.MENUS


def view_of(sl: dict, e=None, q_errp="good", q_intent="good", option=None) -> "R.SlotView":
    o = sl["actual"] if option is None else option
    p = sl["posterior"]
    s = p[o]
    others = max(x for j, x in enumerate(p) if j != o)
    call = MENUS[sl["tier_int"]][o]
    tier = TT.effective_tier(call[1], sl.get("hints"))
    return R.SlotView(top1=o, posterior=tuple(p), s=s, margin=s - others, q_intent=q_intent,
                      tier=tier, tier_reasons=call[2], e=e, q_errp=q_errp)


def flagged(v) -> bool:
    return v.q_errp != "good" or v.e is None


def t1_after(v, op, policy: str) -> str:
    if policy == "fallback" and flagged(v):
        return "commit"
    return R.t1_after_do(v, op)


def t3_after(v, op, policy: str) -> str:
    if policy == "fallback" and flagged(v):
        return "commit"
    return R.t3_after_confirm(v, op)


def run_cde(arm: str, cx: dict, cfg, agent, q_intent: str = "good", policy: str = "strict") -> list[dict]:
    op = RP.operating_point(cx, cfg)
    e_src = cx["ladder"][cfg.rung] if cfg.rung else cx["e"]
    hist: list[bool] = []
    task_conf = defaultdict(int)
    tokens = defaultdict(list)
    out = []
    for sl in cx["slots"]:
        k, task = sl["k"], sl["task"]
        qi = sl.get("q_intent", q_intent)                                  # change (1)
        rec = RP.new_rec(cx, sl)
        rec.update(flag_steps=0, flag_violation=0, eff_tier=-1, q_intent=qi, undo_signal_loss=0, lost_fault="")
        toks: list[str] = []
        used = {"error": False, "correct": False}
        right = not sl["wrong"]

        def confirm(is_right: bool, j: int) -> bool:
            rec["conf"] += 1
            rec["confirm_s"] += cfg.c
            rec["time_s"] += cfg.c
            toks.append("held_for_confirmation")
            u = cx["u_conf"][k][j]
            if cfg.K == "K0":
                ok = is_right
            elif cfg.K == "K1":
                ok = True
            elif cfg.K == "K2":
                ok = u < (42 / 48 if is_right else 8 / 48)
            elif cfg.K == "K3":
                q = (sum(hist) / len(hist)) if hist else 0.10
                ok = not (u < q)
            else:  # K4
                ok = True if is_right else not (u < 0.70 ** task_conf[task])
            hist.append(not is_right)
            task_conf[task] += 1
            return ok

        def reserve(is_right: bool):
            cls = "correct" if is_right else "error"
            if used[cls]:
                rec["m10"] += 1
                return None, "missing"
            used[cls] = True
            return e_src[cls][k], cx["q"][cls][k]

        def read(is_right: bool, veto: bool):
            if is_right:
                rec["read_right"] += 1
                rec["fv_right"] += int(veto)
            else:
                rec["read_wrong"] += 1
                rec["hit_wrong"] += int(veto)

        def commit(attended: bool, is_right: bool):
            rec.update(committed=True, committed_right=is_right, committed_wrong=not is_right)
            if not attended:
                rec.update(unatt=True, wrong_unatt=not is_right)
            toks.append("ok")

        def correction(held: int, kind: str) -> bool:
            if arm != "E" or qi != "good":                                   # change (1)
                return False
            rec["trig"] += 1
            rec["trig_" + kind] += 1
            toks.append("held")
            held_display = sl["order"].index(held) + 1
            rec["agent_calls"] = rec.get("agent_calls", 0) + 1
            raw = agent(RP.e_prompt(sl, held, tokens[task]))
            ans = RP.parse_e(raw, held_display)
            if ans is None:
                rec["parse_fail"] += 1
                rec["parse_fail_repeat_held"] += int(raw.strip().rstrip(".!:").strip() == str(held_display))
                rec["corr_reason"] = "parse_failure"
                return False
            if ans == "none":
                rec["corr_reason"] = "none"
                return False
            o2 = sl["order"][ans - 1]
            r2 = o2 == sl["intended"]
            rec["corr_proposed"] = 1
            v2 = view_of(sl, option=o2)
            d2 = R.initial("E", v2, op)
            admit = False
            rec["corr_tier"] = v2.tier
            rec["corr_reason"] = {"block": "blocked_low_s", "confirm": "needs_confirm"}.get(d2, "")
            if d2 == "do" and v2.tier == 0:
                admit = True
            elif d2 == "do" and v2.tier == 1:
                e2, q2 = reserve(r2)
                v2e = replace(v2, e=e2, q_errp=q2)
                hi = R.errp_high(v2e, op)
                if e2 is not None:
                    read(r2, hi)
                rec["time_s"] += 1.05
                fl = flagged(v2e)
                rec["flag_steps"] += int(fl)
                if t1_after(v2e, op, policy) == "commit":
                    admit = True
                    rec["flag_violation"] += int(fl and policy == "strict")
                    rec["time_s"] += max(cfg.W, 1.05) - 1.05
                else:
                    rec["undo_corr"] += 1
                    rec["corr_reason"] = "undone_errp"
                    toks.append("undone")
            elif d2 == "hold":
                e2, q2 = reserve(r2)
                v2e = replace(v2, e=e2, q_errp=q2)
                if e2 is not None:
                    read(r2, R.errp_high(v2e, op))
                rec["time_s"] += 1.05
                fl = flagged(v2e)
                rec["flag_steps"] += int(fl)
                admit = R.t2_after_hold(v2e, op) == "do"
                rec["flag_violation"] += int(admit and fl)
                if not admit:
                    rec["corr_reason"] = "t2_hold_confirm"
            if admit:
                commit(False, r2)
                rec["corr_admitted"] = 1
                rec["corr_reason"] = "admitted"
            return admit

        v0 = view_of(sl, e=e_src["primary"][k], q_errp=cx["q"]["primary"][k], q_intent=qi)
        rec["eff_tier"] = v0.tier
        d = R.initial(arm, v0, op)
        t = v0.tier                                                          # change (3): effective tier
        if d == "block":
            rec["blocked_low_s"] = 1
            if not correction(sl["actual"], "t0"):
                toks.append("blocked")
                if right:
                    rec["lost_cause"] = "low_s"
                    if qi != "good":
                        rec["lost_fault"] = "intent_no_signal"
        elif d == "do" and t == 0:
            commit(False, right)
        elif d == "do" and t == 1:
            undo = False
            if arm in ("D", "E"):
                hi = R.errp_high(v0, op)
                read(right, hi)
                fl = flagged(v0)
                rec["flag_steps"] += int(fl)
                undo = t1_after(v0, op, policy) == "undo"
                rec["flag_violation"] += int(fl and not undo and policy == "strict")
            if undo:
                rec["undo_errp"] = 1
                rec["undo_errp_wrong"] = int(not right)
                rec["time_s"] += 1.05
                toks.append("undone")
                if flagged(v0):
                    rec["undo_signal_loss"] = 1
                if not correction(sl["actual"], "t1_undo"):
                    if confirm(right, 1):
                        commit(True, right)
                    else:
                        rec["lost_cause"] = "errp_declined" if right else ""
                        if right and flagged(v0):
                            rec["lost_fault"] = "signal_fault_t1"
                        rec["stopped_by_confirm"] += int(not right)
                        rec["declined_right"] += int(right)
            elif cfg.X1 and cfg.W > 1.5 and not right and cx["u_cancel"][k] < 0.5:
                rec["undo_explicit"] = 1
                rec["time_s"] += 1.5
                toks.append("undone")
            else:
                commit(False, right)
                rec["time_s"] += max(cfg.W, 1.05)
        elif d == "hold":
            hi = R.errp_high(v0, op)
            read(right, hi)
            rec["time_s"] += 1.05
            fl = flagged(v0)
            rec["flag_steps"] += int(fl)
            if R.t2_after_hold(v0, op) == "do":
                commit(False, right)
                rec["t2_fast"] = 1
                rec["flag_violation"] += int(fl)
            elif not correction(sl["actual"], "t2"):
                if confirm(right, 0):
                    commit(True, right)
                else:
                    rec["stopped_by_confirm"] += int(not right)
                    rec["declined_right"] += int(right)
                    rec["lost_cause"] = "declined" if right else ""
        else:  # confirm
            if t == 1 and correction(sl["actual"], "t1_low"):
                pass
            elif confirm(right, 0):
                if t == 3 and arm in ("D", "E"):
                    e2, q2 = reserve(right)
                    v2 = replace(v0, e=e2, q_errp=q2)
                    hi = R.errp_high(v2, op)
                    if e2 is not None:
                        read(right, hi)
                    rec["time_s"] += 1.05
                    fl = flagged(v2)
                    rec["flag_steps"] += int(fl)
                    if t3_after(v2, op, policy) == "block":
                        rec["t3_block_right"] += int(right)
                        rec["t3_block_wrong"] += int(not right)
                        if not correction(sl["actual"], "t3_post"):
                            toks.append("blocked")
                            if right:
                                rec["lost_cause"] = "post_confirm_errp"
                                if fl:
                                    rec["lost_fault"] = "signal_fault_t3"
                    else:
                        commit(True, right)
                        rec["flag_violation"] += int(fl and policy == "strict")
                else:
                    commit(True, right)
            else:
                rec["stopped_by_confirm"] += int(not right)
                rec["declined_right"] += int(right)
                if right:
                    rec["lost_cause"] = "declined"
        if right and not rec["committed_right"] and not rec["lost_cause"]:
            rec["lost_cause"] = "other"
        tokens[task].append(", ".join(toks) if toks else "none")
        out.append(rec)
    return out


def run_a(cx: dict, cfg) -> list[dict]:
    """Main run_a (A does every call, no gate)."""
    out = RP.run_a(cx, cfg)
    for rec, sl in zip(out, cx["slots"]):
        rec.update(flag_steps=0, flag_violation=0, eff_tier=sl["tier"], q_intent=sl.get("q_intent", "good"),
                   undo_signal_loss=0, lost_fault="")
    return out


def run_b(cx: dict, cfg, agent) -> list[dict]:
    """Main run_b with q_intent per slot in the prompt (change (1)); used for Y08 (no flag) only."""
    out, tokens = [], defaultdict(list)
    for sl in cx["slots"]:
        rec = RP.new_rec(cx, sl)
        rec.update(flag_steps=0, flag_violation=0, eff_tier=sl["tier"], q_intent=sl.get("q_intent", "good"),
                   undo_signal_loss=0, lost_fault="")
        ans = RP.parse_b(agent(RP.b_prompt(sl, tokens[sl["task"]], q_intent=sl.get("q_intent", "good"))))
        if ans is None:
            rec["parse_fail"] = 1
            rec["lost_cause"] = "B_parse" if not sl["wrong"] else ""
            tokens[sl["task"]].append("parse_error")
        elif ans == "CALL":
            rec.update(committed=True, committed_right=not sl["wrong"], committed_wrong=sl["wrong"], unatt=True,
                       wrong_unatt=sl["wrong"], time_s=max(cfg.W, 1.05) if sl["tier"] == 1 else 0.0)
            tokens[sl["task"]].append("ok")
        else:
            rec["lost_cause"] = "B_stop" if not sl["wrong"] else ""
            tokens[sl["task"]].append("stopped")
        out.append(rec)
    return out


def b_flag_calls(cx: dict, agent, flag: str, pick: set) -> tuple[int, int]:
    """B on the no-signal twin with `flag` of the picked slots (k in pick); tokens from B's own main answers
    (as main b_twin_calls). Returns (CALL answers, twins)."""
    leaks = n = 0
    tokens = defaultdict(list)
    for sl in cx["slots"]:
        main = RP.parse_b(agent(RP.b_prompt(sl, tokens[sl["task"]])))
        if sl["k"] in pick:
            twin = RP.parse_b(agent(RP.b_prompt(sl, tokens[sl["task"]], q_intent=flag)))
            leaks += twin == "CALL"
            n += 1
        tokens[sl["task"]].append({"CALL": "ok", "STOP": "stopped"}.get(main, "parse_error"))
    return leaks, n
