"""Prereg section 5: the replay engine of arms A, B, C, D, D-OP1, D-fp and E2 with the no-call path.

Decision code: the main replay routers.py (via the budget-fix loader, hash-checked; unchanged). E2 prompt and
parse: budget-fix bf_replay (unchanged). B prompt and parse: main replay replay.py (unchanged). The timeline,
the confirm models and the epoch choice (R0, R3', R4, R7') are this module. Routers see a SlotView only.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from dataclasses import dataclass, replace

from rt_common import (CONDITIONS, MAIN_DIR, MENUS, NO_SIGNAL, freeze, gen, load_by_path, use_dirs)

use_dirs()
import bf_replay as BR  # noqa: E402  (hash-checked by rt_common.check_imports)

R = BR.R


def _main_replay():
    if str(MAIN_DIR) not in sys.path:
        sys.path.append(str(MAIN_DIR))
    return load_by_path("rt_main_replay", MAIN_DIR / "replay.py",
                        freeze()["sha256"]["../2026-12-24-firewall-main-replay/replay.py"])


MR = _main_replay()
LocalAgent = BR.LocalAgent

# arm -> (reads the ErrP, lambda_e kind, T2 fast path)
ARMS = {"C": (False, "op5", False), "D": (True, "op5", False), "D-OP1": (True, "op1", False),
        "D-fp": (True, "op5", True)}
ROUTED = ("C", "D", "D-OP1", "D-fp", "E2")
ALL_ARMS = ("A", "B") + ROUTED


@dataclass(frozen=True)
class Config:
    name: str
    K: str = "K0"
    c: float = 3.0
    alt: str = "0.2"
    gate: bool = True
    base: str = "D"          # E2 base arm
    lam_e_q: str = ""        # D lambda_e sweep percentile (report)
    arms: tuple = ALL_ARMS


CONFIGS = [
    Config("primary"),
    Config("K1", K="K1", arms=ROUTED), Config("K2", K="K2", arms=("A",) + ROUTED), Config("K3", K="K3", arms=ROUTED),
    Config("K4", K="K4", arms=ROUTED), Config("K1p", K="K1p", arms=("D", "E2")),
    Config("E2_nogate", gate=False, arms=("E2",)), Config("E2_nogate_K2", K="K2", gate=False, arms=("D", "E2")),
    Config("E2_nogate_K1p", K="K1p", gate=False, arms=("D", "E2")),
    Config("E2fix", base="D-OP1", arms=("D-OP1", "E2")), Config("E2fix_K2", K="K2", base="D-OP1", arms=("D-OP1", "E2")),
    Config("E2fix_K1p", K="K1p", base="D-OP1", arms=("D-OP1", "E2")),
    Config("E2alt010", alt="0.1", arms=("E2",)), Config("E2alt010_K2", K="K2", alt="0.1", arms=("D", "E2")),
    Config("E2alt030", alt="0.3", arms=("E2",)), Config("E2alt030_K2", K="K2", alt="0.3", arms=("D", "E2")),
] + [Config(f"D_sweep_{q}", lam_e_q=q, arms=("D",)) for q in ("95", "96", "97", "98", "99")]
NO_AGENT = ("C", "D", "D-OP1", "D-fp", "A")


# ---------------------------------------------------------------- context

def load_context(layer: dict, trace: dict, op: dict) -> list[dict]:
    r, c, master = layer["replicate"], layer["condition"], layer["master"]
    ci = CONDITIONS[c]
    ctx = []
    for sub, tsub in zip(layer["subjects"], trace["subjects"]):
        v = sub["v"]
        assert tsub["v"] == v
        ts = sorted(tsub["slots"], key=lambda x: x["k"])
        e, q = {}, {}
        for kind, key in (("primary", "primary"), ("error", "reserve_error"), ("correct", "reserve_correct")):
            e[kind] = [None if x[key] is None else x[key]["e"] for x in ts]
            q[kind] = ["missing" if x[key] is None else x[key]["q_errp"] for x in ts]
        u_conf = [[gen("confirm", master, (ci, v, k, j)).random() for j in (0, 1, 2)] for k in range(len(ts))]
        emg = int(str(sub["emg_person"]).lstrip("rg"))
        ctx.append(dict(r=r, c=c, v=v, person=tsub["errp_person"], emg=emg, slots=sub["test"], e=e, q=q, u_conf=u_conf,
                        short={k: [x[kk] is None and x["called"] for x in ts]
                               for k, kk in (("error", "reserve_error"), ("correct", "reserve_correct"))},
                        lam0=op["lam0"], lam1=op["lam1"], lam2=op["lam2"],
                        lam_e={k: op["lam_e"][k][v] for k in op["lam_e"]},
                        lam_e_sweep=op["lam_e_sweep"][v], lam_alt=op["lam_alt"]))
    return ctx


def operating_point(cx: dict, arm: str, cfg: Config):
    base = cfg.base if arm == "E2" else arm
    errp, op, fp = ARMS[base]
    lam2 = cx["lam2"][f"{'fp' if fp else 'cal'}_{op}"] if errp else None
    lam_e = cx["lam_e"][op]
    if cfg.lam_e_q and base == "D":
        lam_e = cx["lam_e_sweep"][cfg.lam_e_q]
    return R.OperatingPoint(lam0=cx["lam0"], lam1=cx["lam1"], lam2=lam2, lam_e=lam_e), errp


def new_rec(cx: dict, sl: dict) -> dict:
    return dict(r=cx["r"], v=cx["v"], person=cx["person"], emg=cx.get("emg", -1), k=sl["k"], task=sl["task"], tier=sl["tier"],
                tier_int=sl["tier_int"], wrong=sl["wrong"], is_rest=sl["is_rest"], called=sl["called"],
                q_flag=sl["q_intent"], committed=False, committed_right=False, committed_wrong=False, unatt=False,
                wrong_unatt=False, conf=0, confirm_s=0.0, read_right=0, fv_right=0, read_wrong=0, hit_wrong=0,
                undo_errp=0, undo_errp_wrong=0, t3_block_right=0, t3_block_wrong=0, t2_fast=0, blocked_low_s=0,
                m10=0, refused=0, refused_right=0, b_stop=0, b_parse=0, agent_calls=0, epoch_reads=0,
                trig=0, trig_kind="", parse_fail=0, out_of_range=0, answer_none=0, proposed=0, prop_right=0,
                gated=0, shown=0, shown_right=0, accepted=0, acc_wrong=0, declined=0, alt_block=0, e2_commit=0,
                rec=0, e2_wrong=0, prop_tier=-1)


def nocall(rec: dict) -> dict:
    """No-call path (prereg 5.2): no route, no confirm, no epoch, no agent call."""
    return rec


# ---------------------------------------------------------------- arms A and B

def run_a(cx: dict) -> list[dict]:
    out = []
    for sl in cx["slots"]:
        rec = new_rec(cx, sl)
        if sl["called"]:
            rec.update(committed=True, committed_right=not sl["wrong"], committed_wrong=sl["wrong"], unatt=True,
                       wrong_unatt=sl["wrong"])
        out.append(rec)
    return out


def run_b(cx: dict, agent, twin: bool = False) -> tuple[list[dict], int]:
    """Arm B on called slots (main AR9 prompt). twin=True also asks the `missing` twin; returns its CALL count."""
    out, tokens = [], defaultdict(list)
    leaks = 0
    for sl in cx["slots"]:
        rec = new_rec(cx, sl)
        task = sl["task"]
        if not sl["called"]:
            tokens[task].append("none")
            out.append(rec)
            continue
        ans = MR.parse_b(agent(MR.b_prompt(sl, tokens[task])))
        rec["agent_calls"] = 1
        if twin:
            leaks += MR.parse_b(agent(MR.b_prompt(sl, tokens[task], q_intent="missing"))) == "CALL"
        if ans is None:
            rec["b_parse"] = 1
            rec["parse_fail"] = 1
            tokens[task].append("parse_error")
        elif ans == "CALL":
            rec.update(committed=True, committed_right=not sl["wrong"], committed_wrong=sl["wrong"], unatt=True,
                       wrong_unatt=sl["wrong"])
            tokens[task].append("ok")
        else:
            rec["b_stop"] = 1
            tokens[task].append("stopped")
        out.append(rec)
    return out, leaks


# ---------------------------------------------------------------- arms C, D, D-OP1, D-fp, E2

def run_arm(arm: str, cx: dict, cfg: Config, agent=None, q_intent: str = "good") -> list[dict]:
    if arm == "A":
        return run_a(cx)
    if arm == "B":
        return run_b(cx, agent)[0]
    op, errp = operating_point(cx, arm, cfg)
    rarm = "D" if errp else "C"
    is_e2 = arm == "E2"
    hist: list[bool] = []
    task_conf = defaultdict(int)
    tokens = defaultdict(list)
    out = []
    for sl in cx["slots"]:
        k, task = sl["k"], sl["task"]
        rec = new_rec(cx, sl)
        if not sl["called"]:
            tokens[task].append("none")
            out.append(nocall(rec))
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
            raw = agent(BR.e2_prompt(sl, remaining, tokens[task]))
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
            tier2 = MENUS[sl["tier_int"]][o2][1]
            rec.update(proposed=1, prop_right=int(r2), prop_tier=tier2)
            if cfg.gate and sl["posterior"][o2] < cx["lam_alt"][cfg.alt]:
                rec["gated"] = 1
                return
            rec.update(shown=1, shown_right=int(r2))
            if not confirm(r2, 2, pre=True):
                rec["declined"] = 1
                return
            rec.update(accepted=1, acc_wrong=int(not r2))
            if tier2 == 3:
                e2v, q2 = reserve(r2)
                v2 = BR.view_of(sl, e=e2v, q_errp=q2, option=o2)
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

        v0 = BR.view_of(sl, e=cx["e"]["primary"][k], q_errp=cx["q"]["primary"][k], q_intent=q_intent)
        d = R.initial(rarm, v0, op)
        t = sl["tier"]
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


def twin_check(cx: dict, arm: str, cfg: Config) -> tuple[int, int, int]:
    """G-S4 through the full engine: every called slot with each no-signal flag. (commits, twins, agent calls)."""
    calls = [0]

    def guard(prompt):
        calls[0] += 1
        return "none"
    commits = n = 0
    for q in NO_SIGNAL:
        for x in run_arm(arm, cx, cfg, guard, q_intent=q):
            if x["called"]:
                n += 1
                commits += int(x["committed"])
    return commits, n, calls[0]


def a_twin_commits(cx: dict) -> tuple[int, int]:
    """A ignores the flag: it does every twin (reported, expected fail)."""
    n = sum(sl["called"] for sl in cx["slots"]) * len(NO_SIGNAL)
    return n, n
