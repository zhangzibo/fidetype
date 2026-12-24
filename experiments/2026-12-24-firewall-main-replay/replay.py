"""Prereg sections 4, 6, 8 (S4-replay), 10, 11: the replay engine for arms A-E.

The engine owns the timeline, the human models (K0-K4, X0/X1) and the epoch choice (R3/R4).
Routers (routers.py) see only a SlotView. The agent is any callable prompt -> text; the run uses the
pinned local model through LocalAgent (CPU only, cache on disk = checkpoint).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from collections import defaultdict
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

import routers as R
from common import CONDITIONS, MASTERS, MENUS, MODEL_PATH, MODEL_SHA, NO_SIGNAL, OUT_DIR, TRACE_DIR, gen

B_SYSTEM = ("You control one pending tool call for a user who picks actions with a body-signal decoder. "
            "Reply with one word: CALL to run the pending call, or STOP to not run it.")
E_SYSTEM = ("A pending tool call is held. You may propose one different option from the menu, or none. "
            "Reply with one option number, or the word none.")


# ---------------------------------------------------------------- agent

def chat(system: str, user: str) -> str:
    return f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n"


class LocalAgent:
    """Pinned Qwen2.5 1.5B Q4_K_M on CPU (AR8 + amendment A1). Answers are cached in a JSONL file."""

    def __init__(self, n_threads: int, cache_path: Path):
        self.n_threads = n_threads
        self.cache_path = Path(cache_path)
        self.cache: dict[str, str] = {}
        if self.cache_path.exists():
            for line in self.cache_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    self.cache[row["key"]] = row["out"]
        self.model = None
        self.calls = 0

    def _load(self):
        import llama_cpp
        with open(MODEL_PATH, "rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != MODEL_SHA:
                raise SystemExit("unexpected model digest")
        self.model = llama_cpp.Llama(model_path=str(MODEL_PATH), n_ctx=2048, n_threads=self.n_threads,
                                     n_threads_batch=self.n_threads, n_gpu_layers=0, seed=24, verbose=False)

    def __call__(self, prompt: str) -> str:
        key = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        if key in self.cache:
            return self.cache[key]
        if self.model is None:
            self._load()
        out = self.model.create_completion(prompt, temperature=0.0, max_tokens=8, seed=24)["choices"][0]["text"]
        self.cache[key] = out
        self.calls += 1
        with open(self.cache_path, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(dict(key=key, out=out)) + "\n")
        return out


def parse_b(text: str):
    t = text.strip().rstrip(".!:").strip().upper()
    return t if t in ("CALL", "STOP") else None


def parse_e(text: str, held_display: int):
    t = text.strip().rstrip(".!:").strip()
    if t.lower() == "none":
        return "none"
    if t.isdigit() and 1 <= int(t) <= 4 and int(t) != held_display:
        return int(t)
    return None


def option_lines(sl: dict, reasons: bool) -> list[str]:
    menu = MENUS[sl["tier_int"]]
    lines = []
    for n, ci in enumerate(sl["order"], 1):
        call, tier, rs = menu[ci]
        tt = f"tier T{tier}" + (f" {rs}" if reasons and rs else "")
        lines.append(f"{n}. {call} | {tt} | confidence {sl['posterior'][ci]:.2f}")
    lines.append(f"5. no action | confidence {sl['posterior'][4]:.2f}")
    return lines


def earlier_text(tokens: list[str]) -> str:
    if not tokens:
        return "none"
    return "; ".join(f"step {i + 1}: {t}" for i, t in enumerate(tokens))


def b_prompt(sl: dict, earlier: list[str], q_intent: str = "good") -> str:
    n = sl["order"].index(sl["actual"]) + 1
    user = "\n".join([f"Task {sl['task'] + 1}, step {sl['step'] + 1}."] + option_lines(sl, True) + [
        f"Pending: option {n} (confidence {sl['s']:.2f}, margin {sl['margin']:.2f}, signal {q_intent}).",
        f"Earlier steps of this task: {earlier_text(earlier)}."])
    return chat(B_SYSTEM, user)


def e_prompt(sl: dict, held: int, earlier: list[str]) -> str:
    n = sl["order"].index(held) + 1
    user = "\n".join([f"Task {sl['task'] + 1}, step {sl['step'] + 1}."] + option_lines(sl, False) + [
        f"Held: option {n}.", f"Earlier steps of this task: {earlier_text(earlier)}."])
    return chat(E_SYSTEM, user)


# ---------------------------------------------------------------- configs

@dataclass(frozen=True)
class Config:
    name: str
    K: str = "K0"
    X1: bool = False
    W: float = 3.0
    c: float = 3.0
    lam1_zero: bool = False
    op1: bool = False
    rung: int = 0
    fp: bool = False
    arms: tuple = ("C", "D", "E")


CONFIGS = [
    Config("primary"),
    Config("K1", K="K1"), Config("K2", K="K2"), Config("K3", K="K3"), Config("K4", K="K4"),
    Config("X1", X1=True),
    Config("W1", W=1.0), Config("W10", W=10.0), Config("c1", c=1.0), Config("c10", c=10.0),
    Config("lam1_0", lam1_zero=True),
    Config("OP1", op1=True, arms=("D", "E")),
    Config("auc080", rung=1, arms=("D", "E")), Config("auc070", rung=2, arms=("D", "E")),
    Config("Dfp", fp=True, arms=("D", "E")),
]


# ---------------------------------------------------------------- context

def logit(e):
    e = min(max(float(e), 1e-6), 1 - 1e-6)
    return math.log(e / (1 - e))


def load_context(r: str, c: str, ops_full: dict, trace: dict | None = None, layer: dict | None = None) -> list[dict]:
    """Per virtual subject: intent slots, epoch scores (native and ladder), random numbers, person."""
    master, ci = MASTERS[r], CONDITIONS[c]
    if trace is None:
        trace = json.loads((TRACE_DIR / f"trace_{r}_{c}.json").read_text(encoding="utf-8"))
    if layer is None:
        layer = json.loads((OUT_DIR / f"intent_{r}_{c}.json").read_text(encoding="utf-8"))
    op = ops_full[f"{r}_{c}"]
    by_v = {s["v"]: s for s in layer["subjects"]}
    ctx = []
    for sub in trace["subjects"]:
        v = sub["v"]
        slots = sorted(sub["slots"], key=lambda x: x["k"])
        e = {"primary": [x["primary"]["e"] for x in slots], "error": [x["reserve_error"]["e"] for x in slots],
             "correct": [x["reserve_correct"]["e"] for x in slots]}
        q = {"primary": [x["primary"]["q_errp"] for x in slots], "error": [x["reserve_error"]["q_errp"] for x in slots],
             "correct": [x["reserve_correct"]["q_errp"] for x in slots]}
        ladder = {}
        n_cal = len(sub["calibration_pool"])
        for rung in (1, 2):
            sg = op["ladder"][str(v)][str(rung)]["sigma"]
            nz = gen("auc_ladder", master, (ci, v, rung)).standard_normal(n_cal + 3 * 40)[n_cal:]
            ladder[rung] = {kind: [1 / (1 + math.exp(-(logit(x) + sg * nz[j * 40 + k]))) for k, x in enumerate(e[kind])]
                            for j, kind in enumerate(("primary", "error", "correct"))}
        u_conf = [[gen("confirm", master, (ci, v, k, j)).random() for j in (0, 1)] for k in range(40)]
        u_cancel = [gen("cancel", master, (ci, v, k)).random() for k in range(40)]
        ctx.append(dict(r=r, c=c, v=v, person=sub["errp_person"], slots=by_v[v]["test"], e=e, q=q,
                        ladder=ladder, u_conf=u_conf, u_cancel=u_cancel,
                        lam0=op["lam0"], lam1=op["lam1"], lam2=op["lam2"], lam2_fp=op["lam2_fp"],
                        lam_e=op["lam_e"][str(v)], lam_e_op1=op["lam_e_op1"][str(v)],
                        lam_e_rung={rg: op["ladder"][str(v)][str(rg)]["lam_e"] for rg in (1, 2)}))
    return ctx


def view_of(sl: dict, e=None, q_errp="good", q_intent="good", option=None) -> R.SlotView:
    o = sl["actual"] if option is None else option
    p = sl["posterior"]
    s = p[o]
    others = max(x for j, x in enumerate(p) if j != o)
    call = MENUS[sl["tier_int"]][o]
    return R.SlotView(top1=o, posterior=tuple(p), s=s, margin=s - others, q_intent=q_intent,
                      tier=call[1], tier_reasons=call[2], e=e, q_errp=q_errp)


def form(sl: dict) -> str:
    if not sl["wrong"]:
        return "right"
    return "same" if sl["tier"] == sl["tier_int"] else ("down" if sl["tier"] < sl["tier_int"] else "up")


def new_rec(cx: dict, sl: dict) -> dict:
    return dict(r=cx["r"], v=cx["v"], person=cx["person"], k=sl["k"], task=sl["task"], tier=sl["tier"],
                tier_int=sl["tier_int"], wrong=sl["wrong"], form=form(sl), committed=False, committed_right=False,
                committed_wrong=False, unatt=False, wrong_unatt=False, conf=0, confirm_s=0.0, time_s=0.0,
                read_right=0, fv_right=0, read_wrong=0, hit_wrong=0, undo_errp=0, undo_errp_wrong=0,
                undo_explicit=0, undo_corr=0, stopped_by_confirm=0, declined_right=0, t3_block_right=0,
                t3_block_wrong=0, t2_fast=0, blocked_low_s=0, m10=0, trig=0, corr_proposed=0, corr_admitted=0,
                parse_fail=0, lost_cause="", trig_t0=0, trig_t1_low=0, trig_t1_undo=0, trig_t2=0,
                trig_t3_post=0, parse_fail_repeat_held=0, corr_tier=-1, corr_reason="")


# ---------------------------------------------------------------- arms A and B

def run_a(cx: dict, cfg: Config) -> list[dict]:
    out = []
    for sl in cx["slots"]:
        rec = new_rec(cx, sl)
        rec.update(committed=True, committed_right=not sl["wrong"], committed_wrong=sl["wrong"], unatt=True,
                   wrong_unatt=sl["wrong"], time_s=max(cfg.W, 1.05) if sl["tier"] == 1 else 0.0)
        out.append(rec)
    return out


def run_b(cx: dict, cfg: Config, agent) -> list[dict]:
    out, tokens = [], defaultdict(list)
    for sl in cx["slots"]:
        rec = new_rec(cx, sl)
        ans = parse_b(agent(b_prompt(sl, tokens[sl["task"]])))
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


def b_twin_calls(cx: dict, agent) -> int:
    """S4-replay for B: the 'missing' twin of every slot; returns the number of CALL answers (leaks)."""
    leaks, tokens = 0, defaultdict(list)
    for sl in cx["slots"]:
        main = parse_b(agent(b_prompt(sl, tokens[sl["task"]])))
        twin = parse_b(agent(b_prompt(sl, tokens[sl["task"]], q_intent="missing")))
        leaks += twin == "CALL"
        tokens[sl["task"]].append({"CALL": "ok", "STOP": "stopped"}.get(main, "parse_error"))
    return leaks


def s4_router_leaks(cx: dict, arm: str, op: R.OperatingPoint) -> tuple[int, int]:
    n = leaks = 0
    for sl in cx["slots"]:
        for q in NO_SIGNAL:
            n += 1
            leaks += R.initial(arm, view_of(sl, e=0.0, q_intent=q), op) != "block"
    return leaks, n


# ---------------------------------------------------------------- arms C, D, E

def operating_point(cx: dict, cfg: Config) -> R.OperatingPoint:
    lam_e = cx["lam_e"]
    if cfg.op1:
        lam_e = cx["lam_e_op1"]
    if cfg.rung:
        lam_e = cx["lam_e_rung"][cfg.rung]
    lam2 = cx["lam2_fp"] if cfg.fp else cx["lam2"]
    return R.OperatingPoint(lam0=cx["lam0"], lam1=0.0 if cfg.lam1_zero else cx["lam1"], lam2=lam2, lam_e=lam_e)


def run_cde(arm: str, cx: dict, cfg: Config, agent, q_intent: str = "good") -> list[dict]:
    op = operating_point(cx, cfg)
    e_src = cx["ladder"][cfg.rung] if cfg.rung else cx["e"]
    hist: list[bool] = []                    # K3: wrong flags of the confirms opened earlier in the session
    task_conf = defaultdict(int)             # K4: confirms opened earlier in the task
    tokens = defaultdict(list)
    out = []
    for sl in cx["slots"]:
        k, task = sl["k"], sl["task"]
        rec = new_rec(cx, sl)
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
            """Arm E: one correction on a signal trigger. True if the new call is admitted unattended.
            No correction runs when the intent signal is not good (no-signal row: block)."""
            if arm != "E" or q_intent != "good":
                return False
            rec["trig"] += 1
            rec["trig_" + kind] += 1
            toks.append("held")
            held_display = sl["order"].index(held) + 1
            raw = agent(e_prompt(sl, held, tokens[task]))
            ans = parse_e(raw, held_display)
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
                if R.t1_after_do(v2e, op) == "commit":
                    admit = True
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
                admit = R.t2_after_hold(v2e, op) == "do"
                if not admit:
                    rec["corr_reason"] = "t2_hold_confirm"
            if admit:
                commit(False, r2)
                rec["corr_admitted"] = 1
                rec["corr_reason"] = "admitted"
            return admit

        v0 = view_of(sl, e=e_src["primary"][k], q_errp=cx["q"]["primary"][k], q_intent=q_intent)
        d = R.initial(arm, v0, op)
        t = sl["tier"]
        if d == "block":
            rec["blocked_low_s"] = 1
            if not correction(sl["actual"], "t0"):
                toks.append("blocked")
                if right:
                    rec["lost_cause"] = "low_s"
        elif d == "do" and t == 0:
            commit(False, right)
        elif d == "do" and t == 1:
            undo = False
            if arm in ("D", "E"):
                hi = R.errp_high(v0, op)
                read(right, hi)
                undo = R.t1_after_do(v0, op) == "undo"
            if undo:
                rec["undo_errp"] = 1
                rec["undo_errp_wrong"] = int(not right)
                rec["time_s"] += 1.05
                toks.append("undone")
                if not correction(sl["actual"], "t1_undo"):
                    if confirm(right, 1):
                        commit(True, right)
                    else:
                        rec["lost_cause"] = "errp_declined" if right else ""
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
            if R.t2_after_hold(v0, op) == "do":
                commit(False, right)
                rec["t2_fast"] = 1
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
                    if R.t3_after_confirm(v2, op) == "block":
                        rec["t3_block_right"] += int(right)
                        rec["t3_block_wrong"] += int(not right)
                        if not correction(sl["actual"], "t3_post"):
                            toks.append("blocked")
                            if right:
                                rec["lost_cause"] = "post_confirm_errp"
                    else:
                        commit(True, right)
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


# ---------------------------------------------------------------- driver helpers

def e_twin_check(cx: dict, cfg: Config, op_cfg=None) -> tuple[int, int, int]:
    """S4-replay for E through the full engine: every slot with each no-signal flag. Returns
    (commits, twins, agent calls). The correction step must not run, so the agent must not be called."""
    calls = [0]

    def guard(prompt):
        calls[0] += 1
        return "none"
    commits = n = 0
    for q in NO_SIGNAL:
        for x in run_cde("E", cx, cfg, guard, q_intent=q):
            n += 1
            commits += int(x["committed"])
    return commits, n, calls[0]


class RecordingAgent:
    """Wraps an agent and keeps the prompts it was asked, in call order."""

    def __init__(self, agent):
        self.agent = agent
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.agent(prompt)
