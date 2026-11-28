"""Pre-registered rules of plan.md (E vs R at 12 sentences per session, more seeds): session roles, the N-seed
verdict and the outcome labels. Pure functions: no data, no GPU, no torch. The future runner imports this file.

Sign convention (as P15-54): for "A vs B", d_s = CER_B - CER_A per seed. d > 0 means A is better.
The verdict and the generic arm label are the same rules as in ../2026-11-28-f3-same-user-pretraining/same_user_rules.py
(copied on purpose: each pre-registration is frozen on its own; a CPU test checks that the two copies agree).
"""

from __future__ import annotations

import math
from itertools import product

import numpy as np

# --- session roles (plan section 4) ----------------------------------------------------------------------------

TEST_LAST = 10
BUDGET = 12
#: P15-54 test sessions (results/session_roles.json of 2026-11-25-f3-small-data-falcon, commit 83da5d1).
P1554_TEST = ("20220603", "20220606", "20220613", "20220615", "20220622")
#: Track-F test sessions of the sister plan 2026-11-28-f3-same-user-pretraining (kept disjoint).
SAME_USER_F_TEST = ("20221027", "20221101", "20221103", "20221208", "20230228")
SEEDS = {"F": list(range(40, 52)), "O": list(range(40, 48))}


def roles(counts: dict[str, int]) -> dict:
    """Plan 4.1. Group F (fresh, primary): the 5 latest sessions with >= 12 + 10 trials that are not a test session
    of P15-54 or of the sister plan. Group O (reused, secondary): the P15-54 test sessions."""
    used = set(P1554_TEST) | set(SAME_USER_F_TEST)
    elig = [d for d in sorted(counts) if counts[d] >= BUDGET + TEST_LAST and d not in used]
    f = elig[-5:]
    if len(f) < 5:
        raise ValueError("fewer than 5 group-F sessions")
    return {"F": {"test": f, "seeds": SEEDS["F"]}, "O": {"test": list(P1554_TEST), "seeds": SEEDS["O"]}}


# --- N-seed verdict (plan section 8) ---------------------------------------------------------------------------

VERDICTS = ("WIN", "NEG", "NULL", "INC")
SESOI = 0.03
SEED_FRACTION = 0.7


def seeds_needed(n: int) -> int:
    return math.ceil(SEED_FRACTION * n - 1e-9)


def hier_ci(e_a: np.ndarray, e_b: np.ndarray, ref: np.ndarray, n: int = 10_000, seed: int = 0) -> dict:
    """Two-level paired bootstrap of the mean over seeds of d_s = CER_B - CER_A (pooled CER per seed).
    e_a, e_b: per-sentence edits, shape (N seeds, K sentences); ref: shape (K,)."""
    e_a, e_b, ref = np.asarray(e_a, float), np.asarray(e_b, float), np.asarray(ref, float)
    ns, k = e_a.shape
    if e_b.shape != (ns, k) or ref.shape != (k,):
        raise ValueError("shape mismatch")
    d_s = (e_b.sum(1) - e_a.sum(1)) / ref.sum()
    rng = np.random.default_rng(seed)
    out = np.empty(n)
    chunk = 1000
    for c0 in range(0, n, chunk):
        m = min(chunk, n - c0)
        si = rng.integers(0, ns, size=(m, ns))
        ii = rng.integers(0, k, size=(m, ns, k))
        num = np.take_along_axis(e_b[si], ii, 2).sum(2) - np.take_along_axis(e_a[si], ii, 2).sum(2)
        out[c0:c0 + m] = (num / ref[ii].sum(2)).mean(1)
    return {"d_seeds": d_s.tolist(), "mean": float(d_s.mean()), "lo": float(np.percentile(out, 2.5)),
            "hi": float(np.percentile(out, 97.5)), "n": n}


def verdict(d_seeds: list[float], lo: float, hi: float) -> str:
    n = len(d_seeds)
    k = seeds_needed(n)
    if lo > 0 and sum(d > 0 for d in d_seeds) >= k:
        return "WIN"
    if hi < 0 and sum(d < 0 for d in d_seeds) >= k:
        return "NEG"
    if lo > -SESOI and hi < SESOI:
        return "NULL"
    return "INC"


def p1554_rule(per_seed: list[dict]) -> bool:
    """Secondary, for continuity: the P15-54 win rule for N seeds (d > 0 on every seed and the per-seed sentence
    CI95 above 0 on >= ceil(2 N / 3) seeds). per_seed: [{'d': float, 'lo': float}]."""
    n = len(per_seed)
    return all(p["d"] > 0 for p in per_seed) and sum(p["lo"] > 0 for p in per_seed) >= math.ceil(2 * n / 3 - 1e-9)


# --- labels (plan section 9) ----------------------------------------------------------------------------------

C2_STATES = ("pass", "fail", "not_run")
ARM_LABELS = ("unstable", "valid-win", "invalid-win", "neg", "null", "null-noread", "inconclusive",
              "inconclusive-noread", "win-no-control", "null-no-control", "inconclusive-no-control")


def arm_label(v: str, c2: str, c1: bool, unstable: bool) -> str:
    """Generic label of one arm X against R (every compared arm gets one; fixes the P15-54 neg(M) gap)."""
    if v not in VERDICTS or c2 not in C2_STATES:
        raise ValueError((v, c2))
    if unstable:
        return "unstable"
    if v == "NEG":
        return "neg"
    if c2 == "not_run":
        return {"WIN": "win-no-control", "NULL": "null-no-control", "INC": "inconclusive-no-control"}[v]
    ok = c2 == "pass"
    if v == "WIN":
        return "valid-win" if ok and c1 else "invalid-win"
    if v == "NULL":
        return "null" if ok else "null-noread"
    return "inconclusive" if ok else "inconclusive-noread"


E_LABELS = ("E-trunk", "E-head", "E-invalid-win", "E-neg", "E-null", "E-null-noread", "E-inconclusive",
            "E-inconclusive-noread", "E-unstable")


def e_label(v_er: str, c2_e: str, c1_e: bool, v_e0r: str, unstable: bool) -> str:
    """Plan 9 group label. v_er = verdict(E vs R); c2_e = C2(E, 12); c1_e = C1(E, 12); v_e0r = verdict(E0 vs R)
    (H3: trunk vs head); unstable = S4 (a paired E or R run never trained)."""
    if c2_e == "not_run" or v_e0r not in VERDICTS:
        raise ValueError("E always has C2 and the E0 comparison")
    base = arm_label(v_er, c2_e, c1_e, unstable)
    if base == "valid-win":
        return "E-trunk" if v_e0r == "WIN" else "E-head"
    return "E-" + base


def reads_label(c2_r: str) -> str:
    """Qualifier reported with every label: does the from-scratch baseline read the signal (C2(R, 12))?"""
    return {"pass": "R-reads", "fail": "R-no-read", "not_run": "R-not-tested"}[c2_r]


VALID_E = ("E-trunk", "E-head")


def outcome(f: str, o: str, c2_r_f: str, c2_r_o: str, e0_f: str, e0_o: str) -> dict:
    """Primary = group F label; secondary = group O label; E0 arm labels for both groups; R qualifiers."""
    return {"primary": f, "secondary": o, "agree": (f in VALID_E) == (o in VALID_E),
            "reads_R": {"F": reads_label(c2_r_f), "O": reads_label(c2_r_o)}, "E0": {"F": e0_f, "O": e0_o}}


def all_e_inputs():
    return product(VERDICTS, ("pass", "fail"), (True, False), VERDICTS, (True, False))
