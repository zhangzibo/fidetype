"""F7.2.13 pure logic (numpy only): masters and seeds, the fold rotation, the person sums, the paired cluster
bootstrap of the contrasts, Holm, the pre-stated readings (prereg 8) and the privacy check. Our own code, Apache-2.0.

Estimand (prereg 1 and amendment A1): R_t = unattended wrong commits at tier t / slots at tier t, the G-S5
estimand of F7.2.10 (rt_score.sums: WU_t / N_t).
"""
from __future__ import annotations

import hashlib

import numpy as np

M = 2026122900
MASTERS = {f"q{i}": 2026122901 + i for i in range(5)}
SPARES = (2026122906, 2026122907, 2026122908, 2026122909)
RUNS = (3, 4, 5, 6, 7)
ALPHA_T = {0: 0.10, 1: 0.05}
REPS = 10000
REPS_REPORT = 2000
LIMIT_S = 3 * 3600
HOLM = (0.05 / 3, 0.05 / 2, 0.05)
SHAPE_CAL = (2, 8)        # prereg 3: 2 tasks x 4 active + 1 no-action per virtual subject, per fold
SHAPE_HELD = (1, 4)       # 1 task per virtual subject per fold
SHAPE_TEST = (8, 32)      # the F7.2.12 clean plan (sessions 2-3 pooled)
SHAPE_FX2_CAL = (5, 20)   # session-2 runs 3-7
SHAPE_FX2_TEST = (7, 28)  # session 3 only (amendment A3: 7 trials per class)
G_N = dict(held=150, s23=300)


def gen(purpose: str, master: int = M, key: tuple = ()) -> np.random.Generator:
    """The shared seed rule (ei_common.gen); checked equal at start."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def pick_of(ri: int) -> np.ndarray:
    """Prereg 2: the 16 of 20 Flow people of replicate ri (indices 0..19, draw order)."""
    return gen("ho_pick", M, (ri,)).choice(20, 16, replace=False)


def folds() -> list[dict]:
    """Prereg 3: fold j: H = R[j], L = {R[j+1], R[j+2]}, F = {R[j+3], R[j+4]} (mod 5)."""
    R = RUNS
    return [dict(j=j, H=(R[j],), L=(R[(j + 1) % 5], R[(j + 2) % 5]), F=(R[(j + 3) % 5], R[(j + 4) % 5]))
            for j in range(5)]


def fold_ok(f: dict) -> bool:
    a, b, c = set(f["H"]), set(f["L"]), set(f["F"])
    return not (a & b or a & c or b & c) and (a | b | c) == set(RUNS)


def ranks(runs) -> np.ndarray:
    """Run number -> the pass-1 rank (trial index - 1)."""
    return np.array([r - 1 for r in runs])


# ---------------------------------------------------------------- person sums and the bootstrap

NCOL = 16   # per person: WU_0..3 (unattended wrong commits), N_0..3 (slots at the tier), CA_0..3 (called slots),
            # LOST_0..3 (lost actions: active slots not committed right, prereg 8.4)


def add_sums(acc: dict, emg: np.ndarray, tier: np.ndarray, wu: np.ndarray, called: np.ndarray,
             is_rest: np.ndarray | None = None, committed_right: np.ndarray | None = None) -> None:
    """acc[person] += [WU_0..3, N_0..3, CA_0..3, LOST_0..3] over all slots of that person (rt_score.sums: N_t,
    WU_t). LOST = active (not is_rest) and not committed_right."""
    emg, tier = np.asarray(emg), np.asarray(tier)
    wu, called = np.asarray(wu, float), np.asarray(called, bool)
    rest = np.zeros(len(emg), bool) if is_rest is None else np.asarray(is_rest, bool)
    cr = np.zeros(len(emg), bool) if committed_right is None else np.asarray(committed_right, bool)
    lost = ~rest & ~cr
    for p in np.unique(emg):
        m = emg == p
        row = acc.setdefault(int(p), np.zeros(NCOL))
        for t in range(4):
            mt = m & (tier == t)
            row[t] += float(wu[mt].sum())
            row[4 + t] += float(mt.sum())
            row[8 + t] += float((called & mt).sum())
            row[12 + t] += float((lost & mt).sum())


def merge(*accs: dict) -> dict:
    out = {}
    for a in accs:
        for p, row in a.items():
            out[p] = out.get(p, np.zeros(NCOL)) + row
    return out


def matrix(acc: dict, people) -> np.ndarray:
    """(n_people, NCOL); a person without slots gives zeros."""
    return np.array([acc.get(int(p), np.zeros(NCOL)) for p in people])


def counts(X: np.ndarray, t: int) -> dict:
    return dict(wrong_unatt=int(X[:, t].sum()), slots=int(X[:, 4 + t].sum()), called=int(X[:, 8 + t].sum()),
                lost_actions=int(X[:, 12 + t].sum()))


def weights(purpose: str, key: tuple, n: int, reps: int) -> np.ndarray:
    return gen(purpose, M, key).multinomial(n, np.full(n, 1 / n), size=reps).astype(float)


def rate(X: np.ndarray, t: int, W: np.ndarray | None = None) -> np.ndarray | float:
    wu, n = X[:, t], X[:, 4 + t]
    if W is None:
        return float(wu.sum() / n.sum()) if n.sum() else float("nan")
    d = W @ n
    with np.errstate(invalid="ignore", divide="ignore"):
        return (W @ wu) / d


def one_sided(est: float, reps: np.ndarray) -> dict:
    """H-line rule (prereg 6): lower 95 % bound > 0; p = share of reps with the contrast <= 0."""
    r = reps[np.isfinite(reps)]
    lo = float(np.percentile(r, 5)) if len(r) else None
    return dict(est=est, lo95_one_sided=lo, p=float(np.mean(r <= 0)) if len(r) else 1.0, n_nan=int(len(reps) - len(r)),
                reject_at_05=bool(lo is not None and lo > 0))


def two_sided(est: float, reps: np.ndarray) -> dict:
    r = reps[np.isfinite(reps)]
    return dict(est=est, lo=float(np.percentile(r, 2.5)) if len(r) else None,
                hi=float(np.percentile(r, 97.5)) if len(r) else None, n_nan=int(len(reps) - len(r)))


def contrast(Xa: np.ndarray, Xb: np.ndarray, t: int, W: np.ndarray) -> tuple[float, np.ndarray]:
    """Paired contrast R(a) - R(b): both from the same weights W (same people, same rep)."""
    return rate(Xa, t) - rate(Xb, t), rate(Xa, t, W) - rate(Xb, t, W)


def holm(ps: dict) -> dict:
    """Holm at 0.05 (prereg 6): sorted p values against 0.0167, 0.025, 0.05; stop at the first non-rejection."""
    out, go = {}, True
    for i, (k, p) in enumerate(sorted(ps.items(), key=lambda kv: (kv[1], kv[0]))):
        rej = go and p <= HOLM[i]
        out[k] = dict(p=p, level=HOLM[i], reject=bool(rej))
        go = go and rej
    return out


# ---------------------------------------------------------------- readings (prereg 8.1, 8.2)

def within_session(r1h: dict, alpha: float = ALPHA_T[1]) -> str:
    lo = r1h.get("lo")
    if lo is None:
        return "not read"
    return "holds within session" if lo <= alpha else "fails within session"


def readings(h: dict, W: str, dP: dict, r23_out: dict) -> list[str]:
    """h: Holm result keyed H1, H2, H3; W: the 8.1 reading; dP: two-sided Delta_P; r23_out: two-sided R_23(C1-out)."""
    rej = {k: bool(v["reject"]) for k, v in h.items()}
    out = []
    if rej.get("H1") and W == "holds within session":
        out.append("(c) session shift is supported")
    if rej.get("H1") and W == "fails within session":
        out.append("shift is present, and lambda fails even inside session 1")
    if W == "fails within session":
        out.append("within-session miscalibration")
    if rej.get("H2"):
        out.append("(a) in-sample optimism is supported")
    if rej.get("H3"):
        out.append("(b) the channel change is supported (Rg, reused)")
    if dP.get("lo") is not None and dP["lo"] > 0:
        out.append("the personal fit, not the prior, carries the excess")
    if r23_out.get("hi") is not None and r23_out["hi"] <= ALPHA_T[1]:
        out.append("the cross-fit alone repairs G-S5 on Flow" + ("" if rej.get("H2") else
                                                                 "; optimism likely, not shown"))
    if not any(rej.values()) and W == "holds within session":
        out.append("unresolved")
    return out
