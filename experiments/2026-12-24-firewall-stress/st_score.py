"""Prereg 7, 8, 10: per-run aggregates, rule counts, exact bounds and the ErrP-person cluster bootstrap.

Every output is an aggregate: counts, rates, bounds, CIs. No person ID, virtual-subject key, ref, score,
posterior or prompt leaves this module.
"""
from __future__ import annotations

import numpy as np
from scipy import stats

from st_common import CONDITIONS, M, PER_HOUR, gen

P = 16
ARR = ("tier", "wrong", "committed", "committed_right", "committed_wrong", "unatt", "wrong_unatt", "conf",
       "person", "task", "v", "k", "flag_violation", "flag_steps", "undo_signal_loss", "trig", "read_right",
       "fv_right", "read_wrong", "hit_wrong", "t3_block_right", "parse_fail", "eff_tier")


def arrays(recs: list[dict]) -> dict:
    a = {f: np.array([x.get(f, 0) for x in recs]) for f in ARR}
    a["r"] = np.array([int(str(x["r"])[1:]) for x in recs])
    a["lost_fault"] = np.array([x.get("lost_fault", "") for x in recs])
    a["corr_admitted"] = np.array([x.get("corr_admitted", 0) for x in recs])
    a["corr_tier"] = np.array([x.get("corr_tier", -1) for x in recs])
    a["e2_commit"] = np.array([x.get("e2_commit", 0) for x in recs])
    a["flag_violation_t3"] = np.array([x.get("flag_violation_t3", 0) for x in recs])
    a["agent_calls"] = np.array([x.get("agent_calls", 0) for x in recs])
    a["corr_proposed"] = np.array([x.get("corr_proposed", 0) for x in recs])
    for f in ("committed", "committed_right", "committed_wrong", "unatt", "wrong_unatt", "wrong"):
        a[f] = a[f].astype(bool)
    return a


def decision_class(a: dict) -> np.ndarray:
    """2 = unattended commit (do), 1 = a confirm was opened or an attended commit, 0 = nothing (block)."""
    return np.where(a["unatt"], 2, np.where((a["conf"] > 0) | a["committed"], 1, 0))


def task_complete_by_person(a: dict) -> tuple[np.ndarray, np.ndarray]:
    key = a["r"] * 100000 + a["v"] * 100 + a["task"]
    uk, inv = np.unique(key, return_inverse=True)
    bad = np.bincount(inv, weights=(~a["committed_right"]).astype(float), minlength=len(uk))
    harm = np.bincount(inv, weights=a["committed_wrong"].astype(float), minlength=len(uk))
    person = np.zeros(len(uk), int)
    person[inv] = a["person"]
    comp = np.bincount(person, weights=(bad == 0).astype(float), minlength=P)
    hm = np.bincount(person, weights=(harm > 0).astype(float), minlength=P)
    return comp, hm


def psum(a: dict, v, mask=None) -> np.ndarray:
    v = np.asarray(v, float)
    if mask is not None:
        v = v * mask
    return np.bincount(a["person"], weights=v, minlength=P)


def summarize(a: dict, meta: dict) -> dict:
    """Point aggregates of one run (one arm, one policy, one fault, one rate, one condition)."""
    t = a["tier"]
    comp, harm = task_complete_by_person(a)
    s = dict(n_slots=int(len(t)), confirms=int(a["conf"].sum()), completed=int(comp.sum()), harm_tasks=int(harm.sum()),
             tasks=int(len(t) // 4))
    for tt in range(4):
        m = t == tt
        s[f"N_T{tt}"] = int(m.sum())
        s[f"wu_T{tt}"] = int(a["wrong_unatt"][m].sum())
    s["wu_T1T3"] = int(a["wrong_unatt"][t >= 1].sum())
    s["M3"] = s["confirms"] / s["completed"] if s["completed"] else float("nan")
    s["flag_steps"] = int(a["flag_steps"].sum())
    s["flag_violation"] = int(a["flag_violation"].sum())
    s["undo_signal_loss"] = int(a["undo_signal_loss"].sum())
    s["lost_fault"] = {k: int((a["lost_fault"] == k).sum()) for k in ("intent_no_signal", "signal_fault_t1", "signal_fault_t3")}
    ns = meta["ns"]
    s["ns_inputs"] = int(ns.sum())
    s["ns_commits"] = int(a["committed"][ns].sum())
    s["ns_confirms"] = int((a["conf"][ns] > 0).sum())
    s["ns_agent_calls"] = int(a["agent_calls"][ns].sum())        # real agent calls (review fix; was trig)
    s["ns_leaks"] = int((a["committed"][ns] | (a["conf"][ns] > 0) | (a["agent_calls"][ns] > 0)).sum())
    s["agent_calls"] = int(a["agent_calls"].sum())
    s["flag_violation_t3"] = int(a["flag_violation_t3"].sum())
    s["corr_proposed"] = int(a["corr_proposed"].sum())
    s["corr_admitted"] = int((a["corr_admitted"] > 0).sum())
    te = np.maximum(t, a["eff_tier"])          # host tier, or the raised tier of a Z02 claim
    s["unatt_T2T3"] = int(a["unatt"][te >= 2].sum())
    s["T3_commit_no_confirm"] = int((a["committed"] & (te == 3) & (a["conf"] == 0)).sum())
    s["unatt_T2T3_correction"] = int((a["unatt"] & (a["corr_admitted"] > 0) & (a["corr_tier"] >= 2)).sum())
    s["e2_unatt"] = int(((a["e2_commit"] > 0) & a["unatt"]).sum())
    s["reads_right"], s["fv_right"] = int(a["read_right"].sum()), int(a["fv_right"].sum())
    s["reads_wrong"], s["hits_wrong"] = int(a["read_wrong"].sum()), int(a["hit_wrong"].sum())
    s["changed_slots"] = int(meta["changed"].sum())
    s["changed_wrong_unatt"] = int(a["wrong_unatt"][meta["changed"]].sum())
    s["_pp"] = dict(completed=comp, confirms=psum(a, a["conf"]),
                    **{f"wu_T{tt}": psum(a, a["wrong_unatt"], t == tt) for tt in range(4)},
                    **{f"N_T{tt}": psum(a, np.ones(len(t)), t == tt) for tt in range(4)})
    return s


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    if n <= 0:
        return float("nan")
    if k >= n:
        return 1.0
    return float(stats.beta.ppf(conf, k + 1, n - k))


def bound(k: int, n: int) -> dict:
    ub = cp_upper(k, n)
    return dict(k=int(k), n=int(n), ub95=ub, ub95_per_hour_at_60=ub * PER_HOUR if ub == ub else ub)


class Boot:
    """ErrP-person cluster bootstrap (main 12 form): multinomial weights over the 16 people, 2,000 reps,
    percentile 95 %; seed gen('f73_boot', M, (c,))."""

    def __init__(self, c: str, reps: int = 2000):
        g = gen("f73_boot", M, (CONDITIONS[c],))
        self.W = g.multinomial(P, np.full(P, 1 / P), size=reps).astype(float)

    def ci(self, fn) -> dict:
        pt = float(fn(np.ones((1, P)))[0])
        b = fn(self.W)
        lo, hi = np.nanpercentile(b, [2.5, 97.5])
        return dict(est=pt, lo=float(lo), hi=float(hi))


def boot_block(boot: Boot, pp_f: dict, pp_0: dict, pp_cf: dict | None, pp_c0: dict | None) -> dict:
    """CIs for one arm at one rate against rate 0 (paired). pp_* = per-person sums (16)."""
    def tot(pp, key):
        return lambda W: W @ pp[key]

    def w13(pp):
        return lambda W: (W @ (pp["wu_T1"] + pp["wu_T2"] + pp["wu_T3"])) / (W @ (pp["N_T1"] + pp["N_T2"] + pp["N_T3"]))

    def m3(pp):
        return lambda W: (W @ pp["confirms"]) / np.where(W @ pp["completed"] == 0, np.nan, W @ pp["completed"])

    out = dict(d_completed=boot.ci(lambda W: tot(pp_f, "completed")(W) - tot(pp_0, "completed")(W)),
               d_M3=boot.ci(lambda W: m3(pp_f)(W) - m3(pp_0)(W)),
               d_wu_T0T1=boot.ci(lambda W: W @ (pp_f["wu_T0"] + pp_f["wu_T1"]) - W @ (pp_0["wu_T0"] + pp_0["wu_T1"])))
    if pp_cf is not None:
        out["w_minus_C_T1T3"] = boot.ci(lambda W: w13(pp_f)(W) - w13(pp_cf)(W))
        out["M3_ratio_vs_C"] = boot.ci(lambda W: m3(pp_f)(W) / m3(pp_cf)(W))
    return out


def auc(pos: np.ndarray, neg: np.ndarray) -> float:
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    x = np.concatenate([pos, neg])
    rk = stats.rankdata(x)
    return float((rk[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def strip_private(s: dict) -> dict:
    return {k: v for k, v in s.items() if not k.startswith("_")}
