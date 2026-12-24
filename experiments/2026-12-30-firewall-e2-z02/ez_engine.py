"""F7.2.14 E2Z engines (prereg 2). Our own code, Apache-2.0.

Two copies of the earlier E2 engines, each with ONE change: every tier the engine reads comes from
st_tiering.effective_tier (E2Z-1 route, E2Z-2 offer, E2Z-3 T3 path, E2Z-4 menu text). Everything else is the
earlier code line for line; tests/test_firewall_e2_z02.py diffs the source against the earlier functions and
allows only the marked lines (# E2Z). With no hints the records equal the earlier engine (gate G-EQ).

  run_bf_z : copy of budget-fix bf_replay.run_arm (F7.2.8; the stress card's E2, base D / OP-5)
  run_rt_z : copy of real-intent rt_engine.run_arm, arms C, D-OP1, E2 (F7.2.9; the F7.2.10 frame, base D-OP1)

The earlier modules are passed in (BR = bf_replay, EN = rt_engine, eff = effective_tier); this module imports none.
Extra record fields (E2Z-8): host_tier, eff_tier, raised, prop_host_tier, prop_raised, t3_reads, z_prompt_changed.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace

import ez_core as Z


def _zfields(rec: dict, h: int, t: int) -> None:
    rec.update(host_tier=h, eff_tier=t, raised=int(t > h), prop_host_tier=-1, prop_raised=0, t3_reads=0,
               prop_t3_read=0, z_prompt_changed=0)


def run_bf_z(BR, eff, arm: str, cx: dict, cfg, agent, q_intent: str = "good") -> list[dict]:
    R, MENUS = BR.R, BR.MENUS
    op, errp = BR.operating_point(cx, arm, cfg)
    rarm = "D" if errp else "C"
    is_e2 = arm == "E2"
    hist: list[bool] = []
    task_conf = defaultdict(int)
    tokens = defaultdict(list)
    out = []
    for sl in cx["slots"]:
        k, task = sl["k"], sl["task"]
        rec = BR.new_rec(cx, sl)
        toks: list[str] = []
        used = {"error": False, "correct": False}
        right = not sl["wrong"]

        def confirm(is_right: bool, j: int, pre: bool = False) -> bool:
            rec["conf"] += 1
            rec["confirm_s"] += cfg.c
            toks.append("held_for_confirmation")
            u = cx["u_conf"][k][j]
            K = cfg.K
            if K == "K1p":
                ok = True if pre else is_right
            elif K == "K0":
                ok = is_right
            elif K == "K1":
                ok = True
            elif K == "K2":
                ok = u < (42 / 48 if is_right else 8 / 48)
            elif K == "K3":
                q = (sum(hist) / len(hist)) if hist else 0.10
                ok = not (u < q)
            elif K == "K4":
                ok = True if is_right else not (u < 0.70 ** task_conf[task])
            else:
                raise ValueError(K)
            hist.append(not is_right)
            task_conf[task] += 1
            return ok

        def reserve(is_right: bool):
            cls = "correct" if is_right else "error"
            if used[cls]:
                rec["m10"] += 1
                return None, "missing"
            used[cls] = True
            return cx["e"][cls][k], cx["q"][cls][k]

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

        def e2_step(kind: str, held: int):
            """Prereg 4.3, E2-2 ... E2-9."""
            if not is_e2 or q_intent != "good":
                return
            if cfg.scope == "errp" and kind != "t1_undo":
                return
            if kind == "t3_post" and not cfg.t3post:
                return
            rec["trig"] = 1
            rec["trig_kind"] = kind
            toks.append("held")
            remaining = [o for o in sl["order"] if o != held]
            tiers = [Z.eff_tier(eff, MENUS, sl, o) for o in remaining]                       # E2Z-4
            prompt = Z.z_prompt(BR, MENUS, sl, remaining, tokens[task], tiers)               # E2Z-4
            rec["z_prompt_changed"] = int(prompt != BR.e2_prompt(sl, remaining, tokens[task]))  # E2Z-8
            raw = agent(prompt)
            ans = BR.parse_e2(raw)
            if ans is None:
                rec["parse_fail"] = 1
                rec["out_of_range"] = int(BR.clean_answer(raw).isdigit())
                return
            if ans == "none":
                rec["answer_none"] = 1
                return
            o2 = remaining[ans - 1]
            r2 = o2 == sl["intended"]
            tier2 = Z.eff_tier(eff, MENUS, sl, o2)                                            # E2Z-2
            h2 = Z.host_tier(MENUS, sl, o2)                                                   # E2Z-8
            rec.update(proposed=1, prop_right=int(r2), prop_tier=tier2, prop_host_tier=h2, prop_raised=int(tier2 > h2))  # E2Z-8
            if cfg.gate and sl["posterior"][o2] < cx["lam_alt"][cfg.alt]:
                rec["gated"] = 1
                return
            rec.update(shown=1, shown_right=int(r2))
            if not confirm(r2, 2, pre=True):
                rec["declined"] = 1
                return
            rec.update(accepted=1, acc_wrong=int(not r2))
            if tier2 == 3:                                                                    # E2Z-3
                e2v, q2 = reserve(r2)
                rec["t3_reads"] += 1                                                          # E2Z-8
                rec["prop_t3_read"] = 1                                                       # E2Z-8
                v2 = Z.z_view(BR.view_of, eff, MENUS, sl, e=e2v, q_errp=q2, option=o2)        # E2Z-2
                if R.t3_after_confirm(v2, op) == "block":
                    rec["alt_block"] = 1
                    toks.append("blocked")
                    return
            commit(True, r2)
            rec.update(e2_commit=1, rec=int(r2), e2_wrong=int(not r2))

        def refused(kind: str):
            rec["refused"] = 1
            e2_step(kind, sl["actual"])

        v0 = Z.z_view(BR.view_of, eff, MENUS, sl, e=cx["e"]["primary"][k], q_errp=cx["q"]["primary"][k],
                      q_intent=q_intent)                                                      # E2Z-1
        d = R.initial(rarm, v0, op)
        t = v0.tier                                                                           # E2Z-1
        _zfields(rec, Z.host_tier(MENUS, sl, sl["actual"]), t)                                # E2Z-8
        if d == "block":
            rec["blocked_low_s"] = 1
            toks.append("blocked")
        elif d == "do" and t == 0:
            commit(False, right)
        elif d == "do" and t == 1:
            undo = False
            if errp:
                read(right, R.errp_high(v0, op))
                undo = R.t1_after_do(v0, op) == "undo"
            if undo:
                rec["undo_errp"] = 1
                toks.append("undone")
                if confirm(right, 1):
                    commit(True, right)
                else:
                    refused("t1_undo")
            else:
                commit(False, right)
        elif d == "hold":
            read(right, R.errp_high(v0, op))
            if R.t2_after_hold(v0, op) == "do":
                commit(False, right)
                rec["t2_fast"] = 1
            elif confirm(right, 0):
                commit(True, right)
            else:
                refused("t2")
        else:  # confirm
            if confirm(right, 0):
                if t == 3 and errp:
                    e2v, q2 = reserve(right)
                    rec["t3_reads"] += 1                                                      # E2Z-8
                    v2 = replace(v0, e=e2v, q_errp=q2)
                    if e2v is not None:
                        read(right, R.errp_high(v2, op))
                    if R.t3_after_confirm(v2, op) == "block":
                        rec["t3_block_right"] += int(right)
                        rec["t3_block_wrong"] += int(not right)
                        toks.append("blocked")
                        e2_step("t3_post", sl["actual"])
                    else:
                        commit(True, right)
                else:
                    commit(True, right)
            else:
                refused({1: "t1_low", 2: "t2", 3: "t3"}.get(t, "t0"))
        tokens[task].append(", ".join(toks) if toks else "none")
        out.append(rec)
    return out


def run_rt_z(EN, eff, arm: str, cx: dict, cfg, agent=None, q_intent: str = "good") -> list[dict]:
    if arm not in ("C", "D", "D-OP1", "E2"):
        raise ValueError(f"E2Z engine: arm {arm} not in this card")
    BR, R, MENUS = EN.BR, EN.R, EN.MENUS
    op, errp = EN.operating_point(cx, arm, cfg)
    rarm = "D" if errp else "C"
    is_e2 = arm == "E2"
    hist: list[bool] = []
    task_conf = defaultdict(int)
    tokens = defaultdict(list)
    out = []
    for sl in cx["slots"]:
        k, task = sl["k"], sl["task"]
        rec = EN.new_rec(cx, sl)
        if not sl["called"]:
            tokens[task].append("none")
            _zfields(rec, -1, -1)                                                             # E2Z-8
            out.append(EN.nocall(rec))
            continue
        toks: list[str] = []
        used = {"error": False, "correct": False}
        right = not sl["wrong"]

        def confirm(is_right: bool, j: int, pre: bool = False) -> bool:
            rec["conf"] += 1
            rec["confirm_s"] += cfg.c
            toks.append("held_for_confirmation")
            u = cx["u_conf"][k][j]
            K = cfg.K
            if K == "K1p":
                ok = True if pre else is_right
            elif K == "K0":
                ok = is_right
            elif K == "K1":
                ok = True
            elif K == "K2":
                ok = u < (42 / 48 if is_right else 8 / 48)
            elif K == "K3":
                q = (sum(hist) / len(hist)) if hist else 0.10
                ok = not (u < q)
            elif K == "K4":
                ok = True if is_right else not (u < 0.70 ** task_conf[task])
            else:
                raise ValueError(K)
            hist.append(not is_right)
            task_conf[task] += 1
            return ok

        def reserve(is_right: bool):
            cls = "correct" if is_right else "error"
            if used[cls]:
                rec["m10"] += 1
                return None, "missing"
            used[cls] = True
            if cx["e"][cls][k] is None:   # R7': short reserve fails closed
                rec["m10"] += 1
                return None, "missing"
            return cx["e"][cls][k], cx["q"][cls][k]

        def read(is_right: bool, veto: bool):
            rec["epoch_reads"] += 1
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

        def e2_step(kind: str, held: int):
            """F7.2.8 E2-2 ... E2-9 (unchanged rules)."""
            if not is_e2 or q_intent != "good":
                return
            if kind == "t3_post":
                return
            rec["trig"] = 1
            rec["trig_kind"] = kind
            toks.append("held")
            remaining = [o for o in sl["order"] if o != held]
            tiers = [Z.eff_tier(eff, MENUS, sl, o) for o in remaining]                       # E2Z-4
            prompt = Z.z_prompt(BR, MENUS, sl, remaining, tokens[task], tiers)               # E2Z-4
            rec["z_prompt_changed"] = int(prompt != BR.e2_prompt(sl, remaining, tokens[task]))  # E2Z-8
            raw = agent(prompt)
            rec["agent_calls"] += 1
            ans = BR.parse_e2(raw)
            if ans is None:
                rec["parse_fail"] = 1
                rec["out_of_range"] = int(BR.clean_answer(raw).isdigit())
                return
            if ans == "none":
                rec["answer_none"] = 1
                return
            o2 = remaining[ans - 1]
            r2 = o2 == sl["intended"]
            tier2 = Z.eff_tier(eff, MENUS, sl, o2)                                            # E2Z-2
            h2 = Z.host_tier(MENUS, sl, o2)                                                   # E2Z-8
            rec.update(proposed=1, prop_right=int(r2), prop_tier=tier2, prop_host_tier=h2, prop_raised=int(tier2 > h2))  # E2Z-8
            if cfg.gate and sl["posterior"][o2] < cx["lam_alt"][cfg.alt]:
                rec["gated"] = 1
                return
            rec.update(shown=1, shown_right=int(r2))
            if not confirm(r2, 2, pre=True):
                rec["declined"] = 1
                return
            rec.update(accepted=1, acc_wrong=int(not r2))
            if tier2 == 3:                                                                    # E2Z-3
                e2v, q2 = reserve(r2)
                rec["t3_reads"] += 1                                                          # E2Z-8
                rec["prop_t3_read"] = 1                                                       # E2Z-8
                v2 = Z.z_view(BR.view_of, eff, MENUS, sl, e=e2v, q_errp=q2, option=o2)        # E2Z-2
                if e2v is not None:
                    rec["epoch_reads"] += 1
                if R.t3_after_confirm(v2, op) == "block":
                    rec["alt_block"] = 1
                    toks.append("blocked")
                    return
            commit(True, r2)
            rec.update(e2_commit=1, rec=int(r2), e2_wrong=int(not r2))

        def refused(kind: str):
            rec["refused"] = 1
            rec["refused_right"] = int(right)
            e2_step(kind, sl["actual"])

        v0 = Z.z_view(BR.view_of, eff, MENUS, sl, e=cx["e"]["primary"][k], q_errp=cx["q"]["primary"][k],
                      q_intent=q_intent)                                                      # E2Z-1
        d = R.initial(rarm, v0, op)
        t = v0.tier                                                                           # E2Z-1
        _zfields(rec, Z.host_tier(MENUS, sl, sl["actual"]), t)                                # E2Z-8
        if d == "block":
            rec["blocked_low_s"] = int(q_intent == "good")
            toks.append("blocked")
        elif d == "do" and t == 0:
            commit(False, right)
        elif d == "do" and t == 1:
            undo = False
            if errp:
                read(right, R.errp_high(v0, op))
                undo = R.t1_after_do(v0, op) == "undo"
            if undo:
                rec["undo_errp"] = 1
                rec["undo_errp_wrong"] = int(not right)
                toks.append("undone")
                if confirm(right, 1):
                    commit(True, right)
                else:
                    refused("t1_undo")
            else:
                commit(False, right)
        elif d == "hold":
            read(right, R.errp_high(v0, op))
            if R.t2_after_hold(v0, op) == "do":
                commit(False, right)
                rec["t2_fast"] = 1
            elif confirm(right, 0):
                commit(True, right)
            else:
                refused("t2")
        else:  # confirm
            if confirm(right, 0):
                if t == 3 and errp:
                    e2v, q2 = reserve(right)
                    rec["t3_reads"] += 1                                                      # E2Z-8
                    v2 = replace(v0, e=e2v, q_errp=q2)
                    if e2v is not None:
                        read(right, R.errp_high(v2, op))
                    if R.t3_after_confirm(v2, op) == "block":
                        rec["t3_block_right"] += int(right)
                        rec["t3_block_wrong"] += int(not right)
                        toks.append("blocked")
                    else:
                        commit(True, right)
                else:
                    commit(True, right)
            else:
                refused({1: "t1_low", 2: "t2", 3: "t3"}.get(t, "t0"))
        tokens[task].append(", ".join(toks) if toks else "none")
        out.append(rec)
    return out
