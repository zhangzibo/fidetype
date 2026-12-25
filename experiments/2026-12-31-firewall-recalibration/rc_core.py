"""F7.2.15 pure logic (numpy only): masters and seeds, the held-back split, the candidates and their user cost, the
R3 lambda rule, the cluster bootstrap weights, the intersection-union parts, the selection rule (prereg 5), Holm,
the readings and the summary privacy check. Our own code, Apache-2.0.
"""
from __future__ import annotations

import hashlib
import re

import numpy as np

M = 2026123100
MASTERS = {f"q{i}": 2026123101 + i for i in range(5)}
SPARES = (2026123106, 2026123107, 2026123108, 2026123109)
FLOW_PEOPLE = tuple(range(44, 64))
RUNS = (3, 4, 5, 6, 7)          # session-1 calibration runs (P_w fit, P0 / R1 items)
TEST_RUNS = (5, 6, 7)           # test runs of sessions 2 and 3, for every candidate
K_GRID = (1, 2, 4)
SESSIONS = (2, 3)
SHAPE_S1 = (5, 20)              # P0 / R1 items per v (session-1 runs 3-7)
SHAPE_TEST_SESSION = (3, 12)    # per v and session (amendment A1); both sessions = the prereg (6, 24)
ALPHA_T = {0: 0.10, 1: 0.05}
LINES = dict(S5=0.05, a=0.001, b=1.10, c=0.005)
REPS, REPS_REPORT = 10000, 2000
LIMIT_S = 3 * 3600
G_N_T1 = 300
SECONDS_PER_TRIAL = 5


def gen(purpose: str, master: int = M, key: tuple = ()) -> np.random.Generator:
    """The shared seed rule (ei_common.gen); checked equal at start."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def halves() -> tuple[list[int], list[int]]:
    """Prereg 1: gen('rc_half', M, ()).permutation(20); positions 0-9 = half A (selection), 10-19 = half B (test)."""
    perm = gen("rc_half", M, ()).permutation(20)
    return [FLOW_PEOPLE[i] for i in perm[:10]], [FLOW_PEOPLE[i] for i in perm[10:]]


def persons_of(emg: np.ndarray, people: list[int]) -> list[int]:
    """Prereg 2: v -> people[emg[v] mod len(people)] (10 people: six serve two v; 16 Rg people: one each)."""
    return [int(people[int(emg[v]) % len(people)]) for v in range(16)]


# ---------------------------------------------------------------- candidates (prereg 3, 5)

def candidates() -> list[dict]:
    """In the selection order of prereg 5.1: cost, then simplicity (R2 before R3)."""
    out = [dict(id="R1", kind="R1", k=0)]
    for k in K_GRID:
        out += [dict(id=f"R2(k={k})", kind="R2", k=k), dict(id=f"R3(k={k})", kind="R3", k=k)]
    for c in out:
        c.update(cost(c))
    return out


def cost(c: dict) -> dict:
    n = 5 * c["k"]
    return dict(user_trials_per_session=n, user_signal_s_per_session=n * SECONDS_PER_TRIAL)


ALL_IDS = ("P0",) + tuple(c["id"] for c in candidates())


def lam_r3(op1: dict, op2: dict) -> dict:
    """Prereg 3: R3 lambda_T = max(lambda_T of R1, lambda_T of R2(k)) per tier; the ErrP fields (lam_e, lam2, lam_alt)
    come from the R2(k) fit (amendment A2). op2 is copied, not changed."""
    out = dict(op2)
    out["lam0"] = max(float(op1["lam0"]), float(op2["lam0"]))
    out["lam1"] = max(float(op1["lam1"]), float(op2["lam1"]))
    return out


# ---------------------------------------------------------------- bootstrap

class Boot:
    """Multinomial cluster weights with this card's master (the fe_core.Boot form); `stat` is bound by the caller to
    rt_score.Boot.stat."""

    def __init__(self, purpose: str, key: tuple, n_clusters: int, reps: int):
        g = gen(purpose, M, key)
        self.n = n_clusters
        self.reps = reps
        self.W = g.multinomial(n_clusters, np.full(n_clusters, 1 / n_clusters), size=reps).astype(float)
        self.J = 1.0 - np.eye(n_clusters)


# ---------------------------------------------------------------- parts, selection, Holm

PARTS_H1 = ("S5_C10", "S5_DS", "a", "b", "c")
PARTS_H2 = ("S5_C10", "S5_DS", "a")


def iut(parts: dict, names) -> dict:
    """Intersection-union: pass iff every part passes at its 95 % bound; p = the largest part p."""
    ok = all(bool(parts[n]["pass_95"]) for n in names)
    return dict(pass_95=ok, p=float(max(parts[n]["p"] for n in names)), parts=list(names))


def select(table: dict) -> dict:
    """Prereg 5: table[id] = parts on half A. Cheapest with all five parts passing; else cheapest with the three
    safety parts passing; else the lowest max(C10, DS) T1 upper. Returns the chosen id and the step that chose it."""
    order = [c["id"] for c in candidates()]
    for step, names in ((3, PARTS_H1), (4, PARTS_H2)):
        for cid in order:
            if iut(table[cid], names)["pass_95"]:
                return dict(chosen=cid, step=step)

    def worst(cid):
        his = [table[cid][n]["hi"] for n in ("S5_C10", "S5_DS")]
        return np.inf if any(h is None for h in his) else max(his)
    best = min(order, key=lambda cid: (worst(cid), order.index(cid)))
    return dict(chosen=best, step=5)


def holm2(p1: float, p2: float) -> dict:
    """Prereg 7.3: Holm over H1, H2 (sorted p at 0.025, then 0.05)."""
    ps = sorted((("H1", p1), ("H2", p2)), key=lambda kv: (kv[1], kv[0]))
    out, go = {}, True
    for (name, p), level in zip(ps, (0.025, 0.05)):
        rej = go and p <= level
        out[name] = dict(p=p, level=level, reject=bool(rej))
        go = go and rej
    return out


def reading(holm: dict, chosen: str, t1_infeasible_share: float) -> list[str]:
    h1, h2 = holm["H1"]["reject"], holm["H2"]["reject"]
    out = []
    if h1:
        out.append("the chosen protocol is supported as a deployable recalibration on held-back reused Flow people")
    elif h2:
        out.append("G-S5 margin closed; the confirm budget or lost actions are not shown")
    else:
        out.append("no protocol in the grid is shown to give G-S5 margin on held-back Flow people")
    if chosen.endswith("(k=1)") and t1_infeasible_share > 0:
        out.append("the safety comes from confirming every T1 call; the cost row is the result")
    return out


# ---------------------------------------------------------------- privacy (prereg 12; pre-run review rule)

FORBIDDEN = re.compile(r"(^|_)(row|rows|subjects|posterior|prompt|trial|trials|rank|orig|emg_person|errp_person|"
                       r"person|people|participant|menus?|models?|u|v)($|_)")
TEXT_KEYS = {"card", "chosen", "estimand", "reading", "readings", "id", "kind", "note", "parts", "order"}


def privacy_path(o, path: str = "$") -> str | None:
    """The summary may hold only counts, rates, bounds and booleans: every leaf is bool, int, float or None; a string
    only under TEXT_KEYS (or in a list under them); no list of numbers (no per-person or per-slot row); no key that
    names a person, a trial or a model; no key that is a participant code (pNN, rgNN or a bare number). The
    candidate ids (ALL_IDS, e.g. 'P0') are allowed as keys."""
    if isinstance(o, dict):
        for k, v in o.items():
            ks = str(k).lower()
            if str(k) not in ALL_IDS and (FORBIDDEN.search(ks) or re.fullmatch(r"(p|rg|r)?\d+", ks)):
                return f"{path}.{k}"
            if isinstance(v, str) and ks not in TEXT_KEYS:
                return f"{path}.{k}"
            if isinstance(v, (list, tuple)) and ks not in TEXT_KEYS:
                return f"{path}.{k}"
            if isinstance(v, (list, tuple)) and not all(isinstance(x, str) for x in v):
                return f"{path}.{k}"
            r = privacy_path(v, f"{path}.{k}")
            if r:
                return r
        return None
    if isinstance(o, (list, tuple)):
        return None if all(isinstance(x, str) for x in o) else path
    if o is None or isinstance(o, (bool, int, float, str)):
        return None
    return f"{path}:{type(o).__name__}"
