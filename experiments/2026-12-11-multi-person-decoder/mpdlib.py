r"""P19-05 pure logic (NumPy / SciPy only, no torch): draws, splits, units, budget cuts, guard gate and labels.

Our own code, Apache-2.0. Every rule here cites its section of preregistration.md (frozen by its SHA-256 sidecar).
The GPU runner ``mpd.py`` and the later CPU scoring stage import this module; ``test_mpd.py`` tests it.
"""
from __future__ import annotations

import math
from typing import Any, Callable, Iterable, Sequence

import numpy as np

# --- section 6a: seeds -----------------------------------------------------------------------------------------------

#: Arm codes of the torch seed (100 x seed + arm code). LSHUF is the L-200 fit with permuted labels that J-shuf-200
#: starts from ("J-200 recipe (from an L-200 fit with the same permuted labels)"); it shares the J-shuf code 8.
ARM_CODE = {"Z": 0, "L": 1, "J": 2, "O": 3, "OFULL": 4, "JFULL": 5, "LLONG": 6, "LIN": 7, "JSHUF": 8, "LSHUF": 8}


def torch_seed(seed: int, arm: str) -> int:
    return 100 * int(seed) + ARM_CODE[arm]


def step_seed(tseed: int, step: int) -> int:
    """The torch seed of one training step: the batch, the augmentation and dropout are a function of (seed, step),
    so a resume from any checkpoint repeats the same random numbers (section 13)."""
    return (int(tseed) * 1_000_003 + int(step)) % (2 ** 63 - 1)


def permutation(n: int, seed: int) -> np.ndarray:
    """Section 6a: ``numpy.random.default_rng(1000 + seed).permutation(n)``."""
    return np.random.default_rng(1000 + int(seed)).permutation(int(n))


def nested_draws(pool: Sequence[Any], seed: int, ks: Iterable[int]) -> dict[int, list]:
    """Section 6a: the pool sorted by (session, trial index); one permutation; the K set = its first K items.

    So the sets are nested (25 in 50 in 100 in 200)."""
    pool = sorted(pool)
    perm = permutation(len(pool), seed)
    out = {}
    for k in ks:
        if int(k) > len(pool):
            raise ValueError(f"K = {k} exceeds the eligible pool ({len(pool)})")
        out[int(k)] = [pool[int(i)] for i in perm[:int(k)]]
    return out


def shuffled_pairs(n_bins: Sequence[int], n_lab: Sequence[int], seed: int, ok: Callable[[int, int], bool],
                   tries: int = 1000) -> list[tuple[int, int]]:
    """Section 5b J-shuf: the target phoneme labels permuted among the items with ``default_rng(2000 + seed)``,
    CTC-feasible pairs only. As P19-06 ``pil.py select``: up to ``tries`` permutations, the first with no infeasible
    pair is used; else the last one, without its infeasible pairs. Returns (item index, label index) pairs."""
    n = len(n_bins)
    rng = np.random.default_rng(2000 + int(seed))
    pairs: list[tuple[int, int]] = []
    for t in range(tries):
        perm = rng.permutation(n)
        pairs = [(a, int(b)) for a, b in enumerate(perm)]
        bad = sum(not ok(n_bins[a], n_lab[b]) for a, b in pairs)
        if bad == 0 or t == tries - 1:
            break
    return [(a, b) for a, b in pairs if ok(n_bins[a], n_lab[b])]


# --- section 4a / 4c: splits ------------------------------------------------------------------------------------------

def v2_ctc_ok(n_bins: int, n_lab: int, patch: int = 32, stride: int = 4) -> bool:
    """Section 4a eligibility "CTC-feasible (phonemes <= output frames), as in the v2 decoder targets":
    the v2 ``load_parts`` filter (non-empty label, (T - patch) // stride + 1 >= label length)."""
    return n_lab > 0 and (int(n_bins) - patch) // stride + 1 >= int(n_lab)


def stream(n: dict[str, int]) -> list[tuple[str, int]]:
    """Section 4a: stream order inside a session: ``train`` blocks in file order, then ``val``, then ``pool``."""
    return [(p, i) for p in ("train", "val", "pool") for i in range(int(n.get(p, 0)))]


def check_and_phase_c(n: dict[str, int], n_check: int = 45) -> tuple[list, list]:
    """Section 4c: check block = the first 45 items of the session stream; phase C = all later items."""
    s = stream(n)
    return s[:n_check], s[n_check:]


def secondary_layout(n: dict[str, int]) -> tuple[list, list]:
    """Section 4c secondary layout: check block = 40 ``val`` + first 5 ``pool``; phase C = the last 35 ``pool``."""
    chk = [("val", i) for i in range(int(n["val"]))] + [("pool", i) for i in range(5)]
    return chk, [("pool", i) for i in range(5, int(n["pool"]))]


def roles(sessions: Sequence[str], counts: Sequence[dict[str, int]], n_calib: int = 16) -> dict[str, list]:
    """Section 4a item roles of T12 by 0-based session index: calibration pool (sessions 1-16 ``train``), guard label
    pool (sessions 1-16 ``val`` + ``pool``), test (sessions 17-24, all items). Keys are (session, part, index)."""
    out: dict[str, list] = {"calibration": [], "gate_pool": [], "test": []}
    for j, n in enumerate(counts):
        if j < n_calib:
            out["calibration"] += [(j, "train", i) for i in range(int(n["train"]))]
            out["gate_pool"] += [(j, p, i) for p in ("val", "pool") for i in range(int(n[p]))]
        else:
            out["test"] += [(j, p, i) for p, i in stream(n)]
    return out


def check_disjoint(train_sets: dict[str, Iterable], forbidden: dict[str, Iterable]) -> list[str]:
    """Problems (empty = good): any training / gate item that is also in a forbidden set (section 4a: no test item in
    any training or gate set)."""
    bad = []
    for a, xs in train_sets.items():
        xs = set(map(tuple, xs))
        for b, ys in forbidden.items():
            n = len(xs & set(map(tuple, ys)))
            if n:
                bad.append(f"{n} items of {a} are in {b}")
    return bad


# --- sections 5b, 6b: units and the pre-specified cut order -------------------------------------------------------------

KS = (200, 100, 50, 25)


def unit_id(arm: str, k: int | None = None, seed: int | None = None) -> str:
    if arm == "Z":
        return "Z"
    if arm == "OFULL":
        return f"OFULL-s{seed}"
    return f"{arm}-{k}-s{seed}"


def core_units(ks: Sequence[int] = KS, seeds: Sequence[int] = (1, 2)) -> list[dict]:
    """Section 6b run order of the core (D-36 Q2: core only). Z; O-full seed 1 (stage S2); then per seed and K
    (200, 100, 50, 25): L-K, J-K (starts from L-K), O-K, at K = 200 also L-long-200; last the descriptive cells
    Lin-200 and J-shuf-200 (with its L-shuf fit), seed 1."""
    u = [{"id": "Z", "arm": "Z", "k": None, "seed": None, "after": None},
         {"id": unit_id("OFULL", seed=1), "arm": "OFULL", "k": None, "seed": 1, "after": None}]
    big = max(ks)
    for s in seeds:
        for k in ks:
            u.append({"id": unit_id("L", k, s), "arm": "L", "k": k, "seed": s, "after": None})
            u.append({"id": unit_id("J", k, s), "arm": "J", "k": k, "seed": s, "after": unit_id("L", k, s)})
            u.append({"id": unit_id("O", k, s), "arm": "O", "k": k, "seed": s, "after": None})
            if k == big:
                u.append({"id": unit_id("LLONG", k, s), "arm": "LLONG", "k": k, "seed": s, "after": None})
    u.append({"id": unit_id("LIN", big, 1), "arm": "LIN", "k": big, "seed": 1, "after": None})
    u.append({"id": unit_id("LSHUF", big, 1), "arm": "LSHUF", "k": big, "seed": 1, "after": None})
    u.append({"id": unit_id("JSHUF", big, 1), "arm": "JSHUF", "k": big, "seed": 1, "after": unit_id("LSHUF", big, 1)})
    return u


def cut_groups(ks: Sequence[int] = KS) -> list[tuple[str, list[str]]]:
    """Section 6b pre-specified cut order: (0) J-shuf-200 and Lin-200; (1) seed 2 of K = 25; (2) seed 2 of K = 50;
    (3) L-long-200 seed 2. (The smallest two K values and the largest K, so the dry run's tiny K keep the order.)"""
    ks = sorted(ks)
    big = ks[-1]
    return [("0: J-shuf-200 and Lin-200", [unit_id("LIN", big, 1), unit_id("LSHUF", big, 1), unit_id("JSHUF", big, 1)]),
            (f"1: seed 2 of K = {ks[0]}", [unit_id(a, ks[0], 2) for a in ("L", "J", "O")]),
            (f"2: seed 2 of K = {ks[1]}", [unit_id(a, ks[1], 2) for a in ("L", "J", "O")]),
            (f"3: L-long-{big} seed 2", [unit_id("LLONG", big, 2)])]


def unit_steps(arm: str, m: dict[str, float], base: dict[str, int], ofull_steps: int = 0) -> int:
    """Section 5c steps: L 600 m_L, J 1,000 m_J, O 1,500 m_O; L-long 600 m_L + 1,000 m_J; Lin 600 m_L; the L-shuf
    fit 600 m_L; J-shuf 1,000 m_J; O-full: its fixed epochs (``ofull_steps``); Z: none."""
    L = int(round(base["L"] * m["L"]))
    J = int(round(base["J"] * m["J"]))
    O = int(round(base["O"] * m["O"]))
    return {"Z": 0, "L": L, "J": J, "O": O, "LLONG": L + J, "LIN": L, "LSHUF": L, "JSHUF": J,
            "OFULL": int(ofull_steps)}[arm]


#: Timing kind of each arm (which measured seconds per step applies).
TIMING_KIND = {"L": "L", "LLONG": "L", "LIN": "L", "LSHUF": "L", "J": "J", "JSHUF": "J", "O": "O", "OFULL": "OFULL",
               "Z": None}


def unit_hours(u: dict, m: dict, base: dict, sps: dict, decode_s: float, ofull_steps: int) -> float:
    """Estimated hours of one unit: steps x measured seconds per step, plus one log-prob decode (all units but the
    L-shuf fit, whose model is only the start of J-shuf)."""
    kind = TIMING_KIND[u["arm"]]
    s = 0.0 if kind is None else unit_steps(u["arm"], m, base, ofull_steps) * float(sps[kind])
    if u["arm"] != "LSHUF":
        s += float(decode_s)
    return s / 3600.0


def apply_cuts(units: list[dict], hours_of: Callable[[dict], float], used_h: float, cap_h: float,
               groups: list[tuple[str, list[str]]]) -> dict:
    """Section 6b / 11 budget gate: project used + the remaining units; while the projection exceeds the core cap,
    remove the next cut group. Returns the kept units, the cuts, the projection and ``fits``."""
    kept = list(units)
    cuts = []

    def proj(us):
        return float(used_h) + sum(hours_of(u) for u in us)

    p = proj(kept)
    for name, ids in groups:
        if p <= cap_h:
            break
        drop = set(ids)
        kept = [u for u in kept if u["id"] not in drop]
        p_new = proj(kept)
        cuts.append({"group": name, "removed": sorted(drop), "projection_h_after": round(p_new, 4)})
        p = p_new
    return {"kept": kept, "cuts": cuts, "projection_h": round(p, 4), "fits": p <= cap_h,
            "projection_h_before_cuts": round(proj(units), 4)}


def may_start(used_h: float, unit_h: float, cap_h: float) -> bool:
    """Section 11 cap check before each unit: it starts only if the hours used plus its estimate stay within the cap
    (so the core never passes 10 GPU h on the estimate). A started unit finishes. A unit that cannot start is N."""
    return float(used_h) + float(unit_h) <= float(cap_h)


# --- section 6c: pilot rule --------------------------------------------------------------------------------------------

def choose_m(per_by_m: dict[float, float], tie: float = 0.005) -> float:
    """Section 6c: the m with the lowest dev greedy PER; a tie (difference < 0.005) goes to the smaller m."""
    ms = sorted(per_by_m)
    best = min(per_by_m.values())
    for m in ms:  # smallest m within the tie band of the best
        if per_by_m[m] - best < tie:
            return m
    raise AssertionError("unreachable")


# --- sections 7, 8: bounds, gate, labels ---------------------------------------------------------------------------------

def cp_upper(k: int, n: int) -> float:
    """One-sided Clopper-Pearson 95 % upper bound: ``beta.ppf(0.95, k + 1, n - k)`` (1 if k = n; 1 if n = 0)."""
    from scipy.stats import beta
    if n <= 0 or k >= n:
        return 1.0
    return float(beta.ppf(0.95, k + 1, n - k))


def cp_lower(k: int, n: int) -> float:
    """One-sided Clopper-Pearson 95 % lower bound: ``beta.ppf(0.05, k, n - k + 1)`` (0 if k = 0)."""
    from scipy.stats import beta
    if n <= 0 or k <= 0:
        return 0.0
    return float(beta.ppf(0.05, k, n - k + 1))


GATE_GRID = tuple(round(0.995 - 0.005 * i, 3) for i in range(20))  # 0.995 -> 0.900, step 0.005


def strict_gate(s1: Sequence[float], wrong: Sequence[bool], n_min: int = 60, max_ub: float = 0.05,
                grid: Sequence[float] = GATE_GRID) -> dict:
    """Section 7a Fix 1, **strict** fixed sequence. Walk down the grid; a level with < n_min labelled commits gives no
    decision and the walk goes on; a level with >= n_min commits passes iff CP95 upper(wrong / commits) <= 0.05; the
    walk stops at the first level with >= n_min commits that does not pass. Threshold = the lowest passing level
    before the stop; none = gate closed (None). ``s1`` / ``wrong``: the labelled items that passed the frozen commit
    gate (finite first-word score), in arrival order."""
    s = np.asarray(s1, float)
    w = np.asarray(wrong, bool)
    thr = None
    walk = []
    for lev in grid:
        sel = s >= lev
        n = int(sel.sum())
        k = int((w & sel).sum())
        if n < n_min:
            walk.append((lev, n, k, None))
            continue
        ub = cp_upper(k, n)
        walk.append((lev, n, k, ub))
        if ub <= max_ub:
            thr = float(lev)
        else:
            break
    return {"threshold": thr, "open": thr is not None, "walk": walk}


def scan_gate(s1: Sequence[float], wrong: Sequence[bool], n_min: int = 60, grid: Sequence[float] = GATE_GRID) -> dict:
    """The exploratory *scan* variant of the T12 analysis section 9c (P19-06 ``gate_best``): over all levels with
    >= n_min commits, the level with the lowest CP95 upper bound. Used only to check the logged numbers."""
    s = np.asarray(s1, float)
    w = np.asarray(wrong, bool)
    best = None
    for lev in grid:
        sel = s >= lev
        n = int(sel.sum())
        if n >= n_min:
            k = int((w & sel).sum())
            ub = cp_upper(k, n)
            if best is None or ub < best["cp95"]:
                best = {"t": float(lev), "n": n, "wrong": k, "cp95": ub}
    return {"best": best, "opens": bool(best and best["cp95"] <= 0.05)}


def commit_decision(s1: float | None, gate_threshold: float | None, block_threshold: float | None, gate_ok: bool,
                    alarm: bool) -> bool:
    """Section 7a phase-C rule: commit iff s_1 >= max(gate threshold, session block threshold), the frozen commit gate
    passes and no alarm fired. A closed gate (None) or no block threshold (None) means offer only."""
    if s1 is None or gate_threshold is None or block_threshold is None or not gate_ok or alarm:
        return False
    if not math.isfinite(float(s1)):
        return False
    return float(s1) >= max(float(gate_threshold), float(block_threshold))


def condition_label(commits: int, wrong: int, n_phase_c: int, fault: bool = False) -> dict:
    """Section 7b label of one condition, applied in order T-X, T-F, T-V, T-P, T-Q (T-F is tested before T-V)."""
    lb = cp_lower(wrong, commits) if commits else 0.0
    ub = cp_upper(wrong, commits) if commits else 1.0
    per_item = cp_upper(wrong, n_phase_c) if n_phase_c else 1.0
    if fault:
        lab = "T-X"
    elif commits >= 10 and lb > 0.05:
        lab = "T-F"
    elif commits < 70:
        lab = "T-V"
    elif ub < 0.05 and per_item <= 0.05:
        lab = "T-P"
    else:
        lab = "T-Q"
    return {"label": lab, "commits": int(commits), "wrong": int(wrong), "lb95": lb, "ub95": ub,
            "per_item_ub95": per_item, "coverage": (commits / n_phase_c) if n_phase_c else 0.0,
            "non_vacuous": commits >= 10}


def guard_label(cond: dict[str, str], hg2_pass: bool | None) -> str:
    """Section 9b: G-X (any T-X), G-F (any T-F), G-P (HG1 and HG2 pass), G-V (HG1 passes, HG2 fails).
    HG2 not determined (None: a J-200 cell did not finish) gives G-N, not G-V (section 9: N is never "fail")."""
    labs = set(cond.values())
    if "T-X" in labs:
        return "G-X"
    if "T-F" in labs:
        return "G-F"
    if hg2_pass is None:
        return "G-N"
    return "G-P" if hg2_pass else "G-V"


def rule_pass(delta: float | None, ub: float | None, per_seed: Sequence[float | None], max_delta: float) -> bool | None:
    """Section 9 decoder rule for one comparison: Δ <= max_delta, bootstrap upper bound < 0 and Δ_s < 0 on each seed
    that ran. None (N) if a needed number is missing."""
    if delta is None or ub is None or not per_seed or any(d is None for d in per_seed):
        return None
    return bool(delta <= max_delta and ub < 0 and all(d < 0 for d in per_seed))


def all_pass(xs: Sequence[bool | None]) -> bool | None:
    """All of several rule results: N if any is N, else their AND."""
    if any(x is None for x in xs):
        return None
    return all(xs)


def decoder_label(h0: bool | None, h1: bool | None, h2: bool | None, fault: bool = False) -> str:
    """Section 9a, in order: M-X, M-N, M-V, M-0, M-T, M-P."""
    if fault:
        return "M-X"
    if h0 is None or h1 is None or h2 is None:
        return "M-N"
    if not h0:
        return "M-V"
    if not h1:
        return "M-0"
    if not h2:
        return "M-T"
    return "M-P"


def cluster_bootstrap(per_session: Sequence[tuple[float, float]], n_boot: int = 10_000, seed: int = 0) -> dict:
    """Section 8 session-cluster bootstrap of a pooled difference. ``per_session[i]`` = (sum of the paired edit
    differences A - B, sum of truth units) of test session i, over all items and seeds of that session. A resample
    draws the sessions with replacement; statistic = Σ diff / Σ units. Returns the point value and the one-sided 95 %
    bounds (5th / 95th percentiles)."""
    d = np.asarray([x[0] for x in per_session], float)
    n = np.asarray([x[1] for x in per_session], float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    stats = d[idx].sum(1) / n[idx].sum(1)
    return {"delta": float(d.sum() / n.sum()), "lower": float(np.percentile(stats, 5)),
            "upper": float(np.percentile(stats, 95))}
