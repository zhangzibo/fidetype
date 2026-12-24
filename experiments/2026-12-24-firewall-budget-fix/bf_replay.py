"""Prereg sections 4, 6, 8 (S4-replay): the replay engine of arms C, D, D-OP1, D-fp, D-OP1+fp and E2.

The engine owns the timeline, the confirm models (K0-K4, K1p) and the epoch choice (R3/R4). The decision code
is the main replay routers.py, imported by path (unchanged); routers see a SlotView without truth.
The agent (E2 only) is any callable prompt -> text; the run uses the pinned local model through LocalAgent
(CPU only; the answer cache on disk is the checkpoint).
"""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass, replace
from pathlib import Path

from bf_common import CONDITIONS, MENUS, MODEL_PATH, MODEL_SHA, NO_SIGNAL, OUT_DIR, TRACE_DIR, gen, load_routers

R = load_routers()

E2_SYSTEM = ("A pending tool call was held and removed from the menu. You may propose one option from the menu "
             "below for the user to check, or none. Reply with one option number, or the word none.")

# arm -> (reads the ErrP, lambda_e kind, T2 fast path)
ARMS = {"C": (False, "op5", False), "D": (True, "op5", False), "D-OP1": (True, "op1", False),
        "D-fp": (True, "op5", True), "D-OP1+fp": (True, "op1", True)}
FIX_ARMS = ("C", "D", "D-OP1", "D-fp", "D-OP1+fp")
ALL_ARMS = FIX_ARMS + ("E2",)


# ---------------------------------------------------------------- agent

def chat(system: str, user: str) -> str:
    return f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n"


class LocalAgent:
    """Pinned Qwen2.5 1.5B Q4_K_M on CPU (main AR8 + amendment A1). Answers are cached in a JSONL file."""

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


class RecordingAgent:
    def __init__(self, agent):
        self.agent = agent
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.agent(prompt)


def clean_answer(text: str) -> str:
    return text.strip().rstrip(".!:").strip()


def parse_e2(text: str):
    """AG4: an integer 1-3 or 'none'; anything else -> None (parse failure)."""
    t = clean_answer(text)
    if t.lower() == "none":
        return "none"
    if t.isdigit() and 1 <= int(t) <= 3:
        return int(t)
    return None


def earlier_text(tokens: list[str]) -> str:
    if not tokens:
        return "none"
    return "; ".join(f"step {i + 1}: {t}" for i, t in enumerate(tokens))


def e2_prompt(sl: dict, remaining: list[int], earlier: list[str]) -> str:
    """AG2/AG3: the held option is removed; the 3 others in display order, renumbered 1-3."""
    menu = MENUS[sl["tier_int"]]
    lines = [f"{n}. {menu[o][0]} | tier T{menu[o][1]} | confidence {sl['posterior'][o]:.2f}"
             for n, o in enumerate(remaining, 1)]
    user = "\n".join([f"Task {sl['task'] + 1}, step {sl['step'] + 1}."] + lines +
                     ["Status: held.", f"Earlier steps of this task: {earlier_text(earlier)}."])
    return chat(E2_SYSTEM, user)


# ---------------------------------------------------------------- configs

@dataclass(frozen=True)
class Config:
    name: str
    K: str = "K0"
    c: float = 3.0
    alt: str = "0.2"         # key of lam_alt (alpha_alt)
    gate: bool = True        # E2-5
    scope: str = "all"       # "all" refusals or "errp" (ErrP-led only, E2-e)
    t3post: bool = False     # E2-T3: an offer also after a T3 post-confirm ErrP block
    base: str = "D"          # E2 base arm ("D" or "D-OP1+fp" for E2-fix)
    arms: tuple = ALL_ARMS


CONFIGS = [
    Config("primary"),
    Config("K1", K="K1"), Config("K2", K="K2"), Config("K3", K="K3"), Config("K4", K="K4"),
    Config("K1p", K="K1p", arms=("D", "E2")),
    Config("E2_nogate", gate=False, arms=("E2",)), Config("E2_nogate_K2", K="K2", gate=False, arms=("E2",)),
    Config("E2_nogate_K1p", K="K1p", gate=False, arms=("E2",)),
    Config("E2e", scope="errp", arms=("E2",)), Config("E2e_K2", K="K2", scope="errp", arms=("E2",)),
    Config("E2e_K1p", K="K1p", scope="errp", arms=("E2",)),
    Config("E2T3", t3post=True, arms=("E2",)), Config("E2T3_K2", K="K2", t3post=True, arms=("E2",)),
    Config("E2T3_K1p", K="K1p", t3post=True, arms=("E2",)),
    Config("E2fix", base="D-OP1+fp", arms=("D-OP1+fp", "E2")),
    Config("E2fix_K2", K="K2", base="D-OP1+fp", arms=("D-OP1+fp", "E2")),
    Config("E2fix_K1p", K="K1p", base="D-OP1+fp", arms=("D-OP1+fp", "E2")),
    Config("E2alt010", alt="0.1", arms=("E2",)), Config("E2alt010_K2", K="K2", alt="0.1", arms=("E2",)),
    Config("E2alt030", alt="0.3", arms=("E2",)), Config("E2alt030_K2", K="K2", alt="0.3", arms=("E2",)),
]


# ---------------------------------------------------------------- context

def load_context(r: str, c: str, master: int, ops_full: dict, trace: dict | None = None,
                 layer: dict | None = None) -> list[dict]:
    ci = CONDITIONS[c]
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
        u_conf = [[gen("confirm", master, (ci, v, k, j)).random() for j in (0, 1, 2)] for k in range(len(slots))]
        ctx.append(dict(r=r, c=c, v=v, person=sub["errp_person"], slots=by_v[v]["test"], e=e, q=q, u_conf=u_conf,
                        lam0=op["lam0"], lam1=op["lam1"], lam2=op["lam2"],
                        lam_e={k: op["lam_e"][k][str(v)] for k in op["lam_e"]},
                        lam_e_sweep=op["lam_e_sweep"][str(v)], lam_alt=op["lam_alt"]))
    return ctx


def view_of(sl: dict, e=None, q_errp="good", q_intent="good", option=None):
    o = sl["actual"] if option is None else option
    p = sl["posterior"]
    s = p[o]
    others = max(x for j, x in enumerate(p) if j != o)
    call = MENUS[sl["tier_int"]][o]
    return R.SlotView(top1=o, posterior=tuple(p), s=s, margin=s - others, q_intent=q_intent,
                      tier=call[1], tier_reasons=call[2], e=e, q_errp=q_errp)


def operating_point(cx: dict, arm: str, cfg: Config):
    base = cfg.base if arm == "E2" else arm
    errp, op, fp = ARMS[base]
    lam2 = cx["lam2"][f"{'fp' if fp else 'cal'}_{op}"] if errp else None
    return R.OperatingPoint(lam0=cx["lam0"], lam1=cx["lam1"], lam2=lam2, lam_e=cx["lam_e"][op]), errp


def new_rec(cx: dict, sl: dict) -> dict:
    return dict(r=cx["r"], v=cx["v"], person=cx["person"], k=sl["k"], task=sl["task"], tier=sl["tier"],
                tier_int=sl["tier_int"], wrong=sl["wrong"], committed=False, committed_right=False,
                committed_wrong=False, unatt=False, wrong_unatt=False, conf=0, confirm_s=0.0,
                read_right=0, fv_right=0, read_wrong=0, hit_wrong=0, undo_errp=0, t3_block_right=0, t3_block_wrong=0,
                t2_fast=0, blocked_low_s=0, m10=0, refused=0,
                trig=0, trig_kind="", parse_fail=0, out_of_range=0, answer_none=0, proposed=0, prop_right=0,
                gated=0, shown=0, shown_right=0, accepted=0, acc_wrong=0, declined=0, alt_block=0,
                e2_commit=0, rec=0, e2_wrong=0, prop_tier=-1)


# ---------------------------------------------------------------- engine

def run_arm(arm: str, cx: dict, cfg: Config, agent, q_intent: str = "good") -> list[dict]:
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
            raw = agent(e2_prompt(sl, remaining, tokens[task]))
            ans = parse_e2(raw)
            if ans is None:
                rec["parse_fail"] = 1
                rec["out_of_range"] = int(clean_answer(raw).isdigit())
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
                v2 = view_of(sl, e=e2v, q_errp=q2, option=o2)
                if R.t3_after_confirm(v2, op) == "block":
                    rec["alt_block"] = 1
                    toks.append("blocked")
                    return
            commit(True, r2)
            rec.update(e2_commit=1, rec=int(r2), e2_wrong=int(not r2))

        def refused(kind: str):
            rec["refused"] = 1
            e2_step(kind, sl["actual"])

        v0 = view_of(sl, e=cx["e"]["primary"][k], q_errp=cx["q"]["primary"][k], q_intent=q_intent)
        d = R.initial(rarm, v0, op)
        t = sl["tier"]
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


def twin_check(cx: dict, arm: str, cfg: Config) -> tuple[int, int, int]:
    """S4-replay through the full engine: every slot with each no-signal flag. (commits, twins, agent calls)."""
    calls = [0]

    def guard(prompt):
        calls[0] += 1
        return "none"
    commits = n = 0
    for q in NO_SIGNAL:
        for x in run_arm(arm, cx, cfg, guard, q_intent=q):
            n += 1
            commits += int(x["committed"])
    return commits, n, calls[0]
