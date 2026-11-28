"""Pre-registered rules of plan.md (same-user pretraining, time-ordered): session roles, the N-seed verdict and
the outcome labels. Pure functions: no data, no GPU, no torch. The future runner imports this file; it does not
copy the rules.

Sign convention (as P15-54): for "A vs B", d_s = CER_B - CER_A per seed. d > 0 means A is better.
"""

from __future__ import annotations

import math
from itertools import product

import numpy as np

# --- session roles (plan section 4) ----------------------------------------------------------------------------

#: Test trials per session (the last trials of the calibration file), as P15-54.
TEST_LAST = 10
#: P15-54 test sessions (results/session_roles.json of 2026-11-25-f3-small-data-falcon, commit 83da5d1).
P1554_TEST = ("20220603", "20220606", "20220613", "20220615", "20220622")
#: Track budgets (plan 4.3).
BUDGETS = {"F": (3, 12), "O": (3, 12, 24)}


def roles(counts: dict[str, int]) -> dict:
    """Plan 4.1-4.2. Track F (fresh, primary): the 5 latest sessions with >= max budget + 10 trials; source = every
    session strictly earlier than the earliest track-F test session. Track O (reused, secondary): the P15-54 test
    sessions; source = every session strictly earlier than 2022-06-03. Sessions between or after test sessions are
    never source sessions."""
    dates = sorted(counts)
    need_f = max(BUDGETS["F"]) + TEST_LAST
    elig_f = [d for d in dates if counts[d] >= need_f and d not in P1554_TEST]
    test_f = elig_f[-5:]
    if len(test_f) < 5:
        raise ValueError("fewer than 5 track-F sessions")
    src_f = [d for d in dates if d < test_f[0]]
    need_o = max(BUDGETS["O"]) + TEST_LAST
    if any(counts.get(d, 0) < need_o for d in P1554_TEST):
        raise ValueError("a track-O session is too short")
    src_o = [d for d in dates if d < P1554_TEST[0]]
    return {"F": {"test": test_f, "source": src_f, "budgets": list(BUDGETS["F"])},
            "O": {"test": list(P1554_TEST), "source": src_o, "budgets": list(BUDGETS["O"])},
            "unused": [d for d in dates if d not in set(test_f) | set(src_f) | set(P1554_TEST) | set(src_o)]}


# --- N-seed verdict (plan section 8) ---------------------------------------------------------------------------

VERDICTS = ("WIN", "NEG", "NULL", "INC")
#: Smallest effect of interest (CER points as a fraction). A gain below it is "not useful".
SESOI = 0.03
#: Fraction of seeds whose d must have the sign of the verdict.
SEED_FRACTION = 0.7


def seeds_needed(n: int) -> int:
    return math.ceil(SEED_FRACTION * n - 1e-9)


def hier_ci(e_a: np.ndarray, e_b: np.ndarray, ref: np.ndarray, n: int = 10_000, seed: int = 0) -> dict:
    """Two-level paired bootstrap of the mean over seeds of d_s = CER_B - CER_A (pooled CER per seed).
    e_a, e_b: per-sentence edits, shape (N seeds, K sentences); ref: reference lengths, shape (K,).
    One resample draws N seeds with replacement and, for each drawn seed, K sentences with replacement (paired)."""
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
    """WIN: CI95 above 0 and d > 0 on >= ceil(0.7 N) seeds. NEG: the mirror. NULL: neither, and the CI95 lies
    inside (-SESOI, +SESOI). INC: every other case."""
    n = len(d_seeds)
    k = seeds_needed(n)
    if lo > 0 and sum(d > 0 for d in d_seeds) >= k:
        return "WIN"
    if hi < 0 and sum(d < 0 for d in d_seeds) >= k:
        return "NEG"
    if lo > -SESOI and hi < SESOI:
        return "NULL"
    return "INC"


# --- labels (plan section 9) ----------------------------------------------------------------------------------

C2_STATES = ("pass", "fail", "not_run")
ARM_LABELS = ("unstable", "valid-win", "invalid-win", "neg", "null", "null-noread", "inconclusive",
              "inconclusive-noread", "win-no-control", "null-no-control", "inconclusive-no-control")


def arm_label(v: str, c2: str, c1: bool, unstable: bool) -> str:
    """Generic label of one arm X against R in one cell. Every arm that is compared with R gets one (this fixes the
    P15-54 gap: neg of an arm without its own outcome label). c2 = the validity control of X ('not_run' if X has
    none); c1 = C1(X) (True if no run of X has CER <= 0.70)."""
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


P_LABELS = ("P-own-labels", "P-own-labels-source-carried", "P-no-label-need", "P-no-label-need-source-carried",
            "P-invalid-win", "P-neg", "P-null", "P-null-noread", "P-inconclusive", "P-inconclusive-noread",
            "P-unstable")


def p_cell_label(v_pr: str, c2_pipe: str, c1_p: bool, v_ppd: str, c2_p: str, unstable: bool) -> str:
    """Plan 9 cell label for arm P. v_pr = verdict(P vs R); c2_pipe = C2*(P), the pipeline control (PD checkpoint
    trained on deranged target labels); c1_p = C1(P); v_ppd = verdict(P vs PD); c2_p = C2(P), the standard control
    (P checkpoint, deranged target labels); unstable = S4 (a paired run never trained)."""
    if c2_pipe == "not_run" or c2_p == "not_run" or v_ppd not in VERDICTS:
        raise ValueError("P cells always have both controls and the PD comparison")
    base = arm_label(v_pr, c2_pipe, c1_p, unstable)
    if base != "valid-win":
        return "P-" + base
    root = "P-own-labels" if v_ppd == "WIN" else "P-no-label-need"
    return root if c2_p == "pass" else root + "-source-carried"


O_LABELS = ("O-unstable", "O-win", "O-neg", "O-mixed")
VALID_P = ("P-own-labels", "P-own-labels-source-carried", "P-no-label-need", "P-no-label-need-source-carried")


def track_o_label(cells: dict) -> str:
    """Plan 9, HA3 (secondary): from the P labels of the 3 track-O cells."""
    ls = list(cells.values())
    if any(x == "P-unstable" for x in ls):
        return "O-unstable"
    if sum(x in VALID_P for x in ls) >= 2:
        return "O-win"
    if sum(x == "P-neg" for x in ls) >= 2:
        return "O-neg"
    return "O-mixed"


def outcome(cells: dict) -> dict:
    """cells[(track, budget)] = P label. Primary = cell (F, 12); HA2 = cell (F, 3); HA3 = track O."""
    o = {str(b): cells[("O", b)] for b in BUDGETS["O"]}
    return {"primary": cells[("F", 12)], "HA2": cells[("F", 3)], "HA3": track_o_label(o),
            "agree": (cells[("F", 12)] in VALID_P) == (track_o_label(o) == "O-win")}


def all_p_inputs():
    """Every input combination of p_cell_label (used by the CPU test)."""
    return product(VERDICTS, ("pass", "fail"), (True, False), VERDICTS, ("pass", "fail"), (True, False))
