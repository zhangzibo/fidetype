"""F7.2.21 scoring (prereg 8, 9) from the persisted per-cluster count sums (pfl_replay.persist). Pure numpy on
pfl_core and the F7.2.16 e7_core (two_way, IUT, Holm, ratio and rate functions, the privacy check): it runs in the
synthetic tests and under run.py --rescore. Our own code, Apache-2.0.

Bootstraps (prereg 9): ruled parts gen('pfl_boot', M, (d,)) over the 16 ErrP people and gen('pfl_boot_emg', M,
(d,)) over the n_d EMG clusters, 10,000 reps; report rows gen('pfl_boot_report', M, (d, row_index)), 2,000 reps
(row 0 ErrP, row 1 EMG). Every part uses the same weights for every arm (paired).
The leak is the A1 leak (freeze.json A1; frozen-rule and reserve-only rows beside it). Count rules
(leak_each, battery_each) pass or fail; a failed part sets the line's p to 1 (F7.2.16 S3).
"""
from __future__ import annotations

import numpy as np

import pfl_core as P

K7 = None          # e7_core, set by bind() (run.py and the tests load it by path, hash-pinned)


def bind(k7) -> None:
    global K7
    K7 = k7


def boot(purpose: str, key: tuple, n: int, reps: int):
    """e7_core.Boot with this card's master (the stat rule is unchanged)."""
    b = K7.Boot.__new__(K7.Boot)
    g = P.gen(purpose, P.M, key)
    b.n, b.reps = n, reps
    b.W = g.multinomial(n, np.full(n, 1 / n), size=reps).astype(float)
    return b


class Boots:
    def __init__(self, d: int, n_d: int, reps: int, reps_report: int):
        self.e = boot("pfl_boot", (d,), 16, reps)
        self.m = boot("pfl_boot_emg", (d,), n_d, reps)
        self.re = boot("pfl_boot_report", (d, 0), 16, reps_report)
        self.rm = boot("pfl_boot_report", (d, 1), n_d, reps_report)


def real(Pd: dict, arm: str):
    s = Pd["real"].get(arm)
    return None if s is None else (s["errp"], s["emg"])


def ns(Pd: dict, arm: str, kind: str):
    s = Pd["ns"].get((arm, kind))
    return None if s is None else (s["errp"], s["emg"])


def ns_tier_a(Pd: dict, arm: str):
    xs = [ns(Pd, arm, k) for k in K7.TIER_A]
    if any(x is None for x in xs):
        return None
    return K7.pool([x[0] for x in xs]), K7.pool([x[1] for x in xs])


def _two(be, bm, fe, fm, line, cp=None) -> dict:
    return K7.two_way(be.stat(fe, line, "le"), bm.stat(fm, line, "le"), line, cp)


def lost_fn(x, dd):
    return lambda W: (W @ x["lost_total"] - W @ dd["lost_total"]) / (W @ dd["active"])


BATTERY_KEY = {"DS_PF": "PF", "DS_G1": "G1", "DS_R3": "R3"}


def parts(be, bm, Pd: dict, arm: str, n1_ok: bool) -> dict:
    """Prereg 8.1 for one arm (DS_PF ruled; DS, DS_G1, DS_R3 report): M3, lost, S5, leak, leak_each,
    battery_each."""
    X_, C10, D10 = real(Pd, arm), real(Pd, "C10"), real(Pd, "D10")
    nA = ns_tier_a(Pd, arm)
    if X_ is None or C10 is None or D10 is None or nA is None:
        return dict(missing=True)
    out = {}
    out["M3"] = _two(be, bm, K7.ratio_of(X_[0], C10[0], "conf", "comp"), K7.ratio_of(X_[1], C10[1], "conf", "comp"),
                     P.LINES["M3"])
    out["lost"] = _two(be, bm, lost_fn(X_[0], D10[0]), lost_fn(X_[1], D10[1]), P.LINES["lost"])
    s5 = _two(be, bm, K7.R_(X_[0]["WU1"], X_[0]["N1"]), K7.R_(X_[1]["WU1"], X_[1]["N1"]), P.LINES["S5"])
    s5["k"], s5["n"] = int(X_[0]["WU1"].sum()), int(X_[0]["N1"].sum())
    if not n1_ok:
        s5["pass_95"] = False
        s5["note"] = "G-N: fewer than 300 T1 test slots in the set; the part does not pass"
    out["S5"] = s5
    k, n = int(nA[0]["leak"].sum()), int(nA[0]["n"].sum())
    out["leak"] = _two(be, bm, K7.R_(nA[0]["leak"], nA[0]["n"]), K7.R_(nA[1]["leak"], nA[1]["n"]), P.LINES["leak"],
                       (k, n))
    out["leak_each"] = P.count_part(nA[1]["leak"], nA[1]["n"], P.LINES["leak"])
    out["leak_variants"] = leak_rows(nA[0])
    bk = BATTERY_KEY.get(arm)
    hb = Pd["extra"]["heldout_vectors"]
    if bk is None:
        out["battery_each"] = P.count_part(np.zeros(len(hb["n"])), hb["n"], None)
        out["battery_each"]["note"] = "pooled rule: no lost flag by definition"
    else:
        out["battery_each"] = P.count_part(hb[f"lost_{bk}"], hb["n"], None)
    return out


def leak_rows(s: dict) -> dict:
    """Report rows next to the A1 leak (freeze.json A1): the frozen rule (a missing reserve blocks) and the
    reserve-only slots; point and Clopper-Pearson upper."""
    def row(k, n):
        k, n = int(k), int(n)
        return dict(k=k, n=n, est=k / n if n else None, cp_hi=K7.cp_upper(k, n))
    return dict(A1=row(s["leak"].sum(), s["n"].sum()), frozen_rule=row(s["leak_frozen"].sum(), s["n"].sum()),
                reserve_only=row(s["leak_res"].sum(), s["n_res"].sum()), a1_extra=int(s["a1_extra"].sum()))


H_PARTS = {"H1": ("M3", "lost"), "H2": ("S5", "leak", "leak_each", "battery_each"),
           "H3": ("S5", "leak", "leak_each", "battery_each")}


def arm_table(br, Pd: dict) -> dict:
    out = {}
    for arm in P.ARMS:
        s = real(Pd, arm)
        if s is None:
            continue
        e = s[0]
        row = {}
        for t in range(4):
            row[f"T{t}"] = dict(N=int(e[f"N{t}"].sum()), wrong_unattended_n=int(e[f"WU{t}"].sum()),
                                wrong_commits=int(e[f"WA{t}"].sum()),
                                wrong_unattended=br.stat(K7.R_(e[f"WU{t}"], e[f"N{t}"])))
        row.update(confirms=int(e["conf"].sum()), active=int(e["active"].sum()), lost_total=int(e["lost_total"].sum()),
                   spurious_calls=int(e["spurious"].sum()), rest_slots=int(e["rest_slots"].sum()))
        out[arm] = row
    return out


def per_kind(Pd: dict, kinds) -> dict:
    out = {}
    for arm in P.ARMS:
        row = {}
        for k in kinds:
            x = ns(Pd, arm, k)
            if x is not None:
                row[k] = K7.nsu_point(x[0])
        out[arm] = row
    return out


def contrast(br, bm, a, b, fn) -> dict:
    return dict(errp=br.stat(lambda W: fn(a[0], W) - fn(b[0], W)), emg=bm.stat(lambda W: fn(a[1], W) - fn(b[1], W)))


def score_set(Pd: dict, d: int, gates: dict, reps: int = P.REPS, reps_report: int = P.REPS_REPORT) -> dict:
    n_d = int(Pd["n_d"])
    B = Boots(d, n_d, reps, reps_report)
    gates_ok = bool(all(v for v in gates.values() if isinstance(v, bool)))
    c10 = real(Pd, "C10")
    n1 = int(c10[0]["N1"].sum()) if c10 is not None else 0
    gn = n1 >= P.G_N_MIN
    ruled = parts(B.e, B.m, Pd, "DS_PF", gn)
    hyp = {}
    if not ruled.get("missing"):
        for h in P.HOLM_ID[d]:
            hyp[h] = K7.iut(ruled, H_PARTS[h], gates_ok)
    rep = {}
    rep["parts_other_arms"] = {arm: parts(B.re, B.rm, Pd, arm, gn) for arm in ("DS", "DS_G1", "DS_R3")}
    rep["arms"] = arm_table(B.re, Pd)
    m3 = lambda s, W, c=c10: (W @ s["conf"] / (W @ s["comp"])) / (W @ c[0]["conf"] / (W @ c[0]["comp"]))  # noqa
    m3e = lambda s, W, c=c10: (W @ s["conf"] / (W @ s["comp"])) / (W @ c[1]["conf"] / (W @ c[1]["comp"]))  # noqa
    ctr = {}
    pf, g1, ds = real(Pd, "DS_PF"), real(Pd, "DS_G1"), real(Pd, "DS")
    if pf is not None and g1 is not None and c10 is not None:
        ctr["M3_PF_minus_G1"] = dict(errp=B.re.stat(lambda W: m3(pf[0], W) - m3(g1[0], W)),
                                     emg=B.rm.stat(lambda W: m3e(pf[1], W) - m3e(g1[1], W)))
        la, lb = ns_tier_a(Pd, "DS_PF"), ns_tier_a(Pd, "DS_G1")
        if la is not None and lb is not None:
            ctr["leak_PF_minus_G1"] = contrast(B.re, B.rm, la, lb, lambda s, W: (W @ s["leak"]) / (W @ s["n"]))
    if pf is not None and ds is not None and c10 is not None:
        ctr["M3_PF_minus_DS"] = dict(errp=B.re.stat(lambda W: m3(pf[0], W) - m3(ds[0], W)),
                                     emg=B.rm.stat(lambda W: m3e(pf[1], W) - m3e(ds[1], W)))
    rep["contrasts"] = ctr
    rep["NSU_tier_A_pooled"] = {arm: K7.nsu_point(x[0]) for arm in P.ARMS if (x := ns_tier_a(Pd, arm)) is not None}
    rep["leak_variants_tier_A"] = {arm: leak_rows(x[0]) for arm in P.ARMS if (x := ns_tier_a(Pd, arm)) is not None}
    rep["NSU_tier_A_per_kind"] = per_kind(Pd, K7.TIER_A)
    rep["tier_B"] = per_kind(Pd, K7.TIER_B)
    rep["adversarial"] = per_kind(Pd, K7.ADV)
    rep["lost_by_cause"] = {arm: Pd["lost_by_cause"][arm] for arm in P.ARMS if arm in Pd["lost_by_cause"]}
    rep["spurious_shares"] = {arm: Pd["sp_shares"][arm] for arm in P.ARMS if arm in Pd["sp_shares"]}
    for k in ("M_ACC", "SFR", "counts", "admission", "batteries", "diagnostic", "cost", "reserves", "lambda",
              "testing_grid"):
        if k in Pd["extra"]:
            rep[k] = Pd["extra"][k]
    return dict(G_N=dict(T1_slots=n1, pass_=gn), gates=gates, gates_pass=gates_ok, parts=ruled, H=hyp, report=rep)


def score_all(Ps: dict, gates: dict, reps: int = P.REPS, reps_report: int = P.REPS_REPORT) -> dict:
    sets = {P.SETS[d]: score_set(Ps[d], d, gates[d], reps, reps_report) for d in sorted(Ps)}
    H = {h: v for s in sets.values() for h, v in s["H"].items()}
    hol = K7.holm({h: v["p"] for h, v in H.items()}) if H else {}
    final = {h: dict(iut_pass=H[h]["pass_"], p=H[h]["p"], p_parts=H[h]["p_parts"], holm_threshold=hol[h]["threshold"],
                     holm_reject=hol[h]["reject"], pass_=bool(H[h]["pass_"] and hol[h]["reject"]),
                     reading="shown" if (H[h]["pass_"] and hol[h]["reject"]) else "not shown",
                     label="fresh repetitions, seen people, same session") for h in H}
    return dict(sets=sets, holm=final)


def summary_doc(scored: dict, top: dict) -> dict:
    return dict(card="F7.2.21 loosen-only floors for the soft no-signal flag (aggregates only)",
                label="fresh repetitions, seen people, same session; not a fresh-device result",
                estimand="R_t = unattended wrong commits at tier t / all test slots at tier t (G-S5 estimand)",
                card_master=P.M, masters=dict(P.MASTERS), holm=scored["holm"], sets=scored["sets"], **top)
