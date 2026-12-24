"""F7.2.13 lines (prereg 4, 6-8): pooled person sums, G-N, H1-H3 with Holm, the W check, the report rows and the
cause readings. Pure numpy on the sums; no slot and no person id leaves this module. Our own code, Apache-2.0.

acc[(cond, test, fold, arm)] = {EMG person: ho_core row}. cond: C1-out, C1-in, C2, C3-w, C3-28, FX1, FX2;
test: 'h' (held-out run H_j), '23' (sessions 2-3), '3' (FX2: session 3 / day 29); fold 0-4, or -1 (FX2).
"""
from __future__ import annotations

import numpy as np

import ho_core as H

T1, T0 = 1, 0
# Report rows, in the order that fixes their bootstrap key gen("ho_boot_report", M, (0, i)) (Delta_people also
# (1, i) for the Rg side, as it is not paired). The T0 version of row i uses i + 100; arm A uses i + 200 (T1).
REPORT = (("R_1h C1-out", "flow", ("C1-out", "h")), ("R_23 C1-out", "flow", ("C1-out", "23")),
          ("R_23 C1-in", "flow", ("C1-in", "23")), ("R_23 C2", "flow", ("C2", "23")),
          ("Delta_P", "flow", (("C1-out", "23"), ("C2", "23"))), ("R_23 C3-w", "rg", ("C3-w", "23")),
          ("R_23 C3-28", "rg", ("C3-28", "23")), ("Delta_people", "both", (("C1-out", "23"), ("C3-w", "23"))),
          ("FX1 R_23", "flow", ("FX1", "23")), ("FX2 R_3 Flow", "flow", ("FX2", "3", "C10", -1)),
          ("FX2 R_29 Rg", "rg", ("FX2", "3", "C10", -2)), ("R_1h C3-w", "rg", ("C3-w", "h")), ("R_1h C3-28", "rg", ("C3-28", "h")),
          ("R_1h C1-in", "flow", ("C1-in", "h")), ("R_1h C2", "flow", ("C2", "h")),
          ("Delta_O share of excess", "flow", (("C1-in", "23"), ("C1-out", "23"))))


def pooled(acc: dict, cond: str, test: str, arm: str = "C10", fold: int | None = None) -> dict:
    return H.merge(*[v for (c, t, f, a), v in acc.items() if c == cond and t == test and a == arm
                     and (fold is None or f == fold)])


def X(acc, people, cond, test, arm="C10", fold=None) -> np.ndarray:
    return H.matrix(pooled(acc, cond, test, arm, fold), people)


def g_n(acc: dict, flow_people, rg_people) -> dict:
    """G-N (prereg 5): T1 called slots, held-out >= 150, sessions 2-3 >= 300 (per line; a miss means not read)."""
    out = {}
    for cond, ppl in (("C1-out", flow_people), ("C1-in", flow_people), ("C3-w", rg_people), ("C3-28", rg_people)):
        for test, need in (("h", H.G_N["held"]), ("23", H.G_N["s23"])):
            n = int(X(acc, ppl, cond, test)[:, 8 + T1].sum())
            out[f"{cond}|{test}"] = dict(called_T1=n, need=need, ok=bool(n >= need))
    return out


def lines(acc: dict, flow_people, rg_people, reps: int = H.REPS) -> dict:
    """H1-H3 (paired, one-sided, 10,000 reps; keys (h, 0)) and Holm. A line whose G-N inputs miss is not read."""
    gn = g_n(acc, flow_people, rg_people)
    nf, nr = len(flow_people), len(rg_people)
    spec = dict(H1=(flow_people, ("C1-out", "23"), ("C1-out", "h"), 1, ("C1-out|23", "C1-out|h")),
                H2=(flow_people, ("C1-in", "23"), ("C1-out", "23"), 2, ("C1-in|23", "C1-out|23")),
                H3=(rg_people, ("C3-w", "23"), ("C3-28", "23"), 3, ("C3-w|23", "C3-28|23")))
    out, ps = {}, {}
    for name, (ppl, a, b, h, need) in spec.items():
        Xa, Xb = X(acc, ppl, *a), X(acc, ppl, *b)
        W = H.weights("ho_boot", (h, 0), len(ppl), reps)
        est, rr = H.contrast(Xa, Xb, T1, W)
        r = H.one_sided(est, rr)
        r["read"] = bool(all(gn[k]["ok"] for k in need))
        r["counts"] = dict(a=H.counts(Xa, T1), b=H.counts(Xb, T1))
        out[name] = r
        ps[name] = r["p"] if r["read"] else 1.0
    out["holm"] = H.holm(ps)
    out["G_N"] = gn
    out["clusters"] = dict(flow=nf, rg=nr)
    return out


def _row(acc, kind, what, people_of, t, W_of, arm="C10") -> dict:
    if kind != "both" and isinstance(what[0], str):
        cond, test = what[:2]
        fold = what[3] if len(what) > 3 else None           # FX2: Flow cells fold -1, Rg cells fold -2
        Xa = X(acc, people_of[kind], cond, test, arm=arm, fold=fold)
        W = W_of(kind)
        return dict(H.two_sided(H.rate(Xa, t), H.rate(Xa, t, W)), counts=H.counts(Xa, t))
    a, b = what
    if kind == "both":
        Xa, Xb = X(acc, people_of["flow"], *a, arm=arm), X(acc, people_of["rg"], *b, arm=arm)
        est = H.rate(Xa, t) - H.rate(Xb, t)
        return dict(H.two_sided(est, H.rate(Xa, t, W_of("flow")) - H.rate(Xb, t, W_of("rg"))),
                    counts=dict(a=H.counts(Xa, t), b=H.counts(Xb, t)))
    Xa, Xb = X(acc, people_of[kind], *a, arm=arm), X(acc, people_of[kind], *b, arm=arm)
    W = W_of(kind)
    if a[0] == "C1-in" and b[0] == "C1-out":         # Delta_O / (R_23(C1-in) - alpha_T)
        alpha = H.ALPHA_T[t]
        with np.errstate(invalid="ignore", divide="ignore"):
            est = (H.rate(Xa, t) - H.rate(Xb, t)) / (H.rate(Xa, t) - alpha)
            rr = (H.rate(Xa, t, W) - H.rate(Xb, t, W)) / (H.rate(Xa, t, W) - alpha)
        return dict(H.two_sided(float(est), rr), counts=dict(a=H.counts(Xa, t), b=H.counts(Xb, t)))
    est, rr = H.contrast(Xa, Xb, t, W)
    return dict(H.two_sided(est, rr), counts=dict(a=H.counts(Xa, t), b=H.counts(Xb, t)))


def report(acc: dict, flow_people, rg_people, reps: int = H.REPS_REPORT) -> dict:
    people_of = dict(flow=flow_people, rg=rg_people)
    out = {}
    for i, (name, kind, what) in enumerate(REPORT):
        for t, off, arm in ((T1, 0, "C10"), (T0, 100, "C10"), (T1, 200, "A")):
            def W_of(k, ii=i + off):
                return H.weights("ho_boot_report", (0 if k == "flow" else 1, ii), len(people_of[k]), reps)
            out[f"{name} | T{t} | {arm}"] = _row(acc, kind, what, people_of, t, W_of, arm)
    per_fold = {}
    for j in range(5):
        Xj = X(acc, flow_people, "C1-out", "h", fold=j)
        per_fold[f"fold {j}"] = dict(R_1h_T1=H.rate(Xj, T1), counts=H.counts(Xj, T1))
    out["per-fold R_1h C1-out (point values)"] = per_fold
    return out


def read_all(ln: dict, rep: dict) -> dict:
    """W is gated on the held-out G-N of C1-out (T1 called slots >= 150); a miss reads 'not read'."""
    W = (H.within_session(rep["R_1h C1-out | T1 | C10"]) if ln["G_N"]["C1-out|h"]["ok"] else "not read")
    hol = ln["holm"]
    return dict(W=W, readings=H.readings(hol, W, rep["Delta_P | T1 | C10"], rep["R_23 C1-out | T1 | C10"]))
