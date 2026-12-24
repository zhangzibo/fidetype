"""Prereg sections 8, 9, 12: metrics, cluster bootstrap, gates and hypotheses. Aggregates only in the output."""
from __future__ import annotations

import numpy as np
from scipy.stats import beta as beta_dist

from rt_common import C_S, CARD_MASTER, CONDITIONS, T_SEL, gen

FIELDS = ("tier", "tier_int", "wrong", "is_rest", "called", "committed", "committed_right", "committed_wrong", "unatt",
          "wrong_unatt", "conf", "confirm_s", "read_right", "fv_right", "read_wrong", "hit_wrong", "undo_errp",
          "undo_errp_wrong", "t3_block_right", "t3_block_wrong", "t2_fast", "blocked_low_s", "m10", "refused",
          "refused_right", "b_stop", "b_parse", "agent_calls", "epoch_reads", "trig", "parse_fail", "out_of_range",
          "answer_none", "proposed", "prop_right", "gated", "shown", "shown_right", "accepted", "acc_wrong", "declined",
          "alt_block", "e2_commit", "rec", "e2_wrong", "person", "v", "task", "k", "emg", "b_parse")
FIELDS = tuple(dict.fromkeys(FIELDS))
WIDE = ("v", "task", "person", "k", "emg")   # identifiers stay int64 (no int8 overflow in keys)
MIX = {0: 0.70, 1: 0.20, 2: 0.092, 3: 0.008}


def to_arrays(recs: list[dict]) -> dict:
    """Compact per-slot arrays of one (config, condition, arm); the dict records are dropped after this."""
    a = {f: np.array([x[f] for x in recs]) for f in FIELDS}
    for f, v in a.items():
        if f in WIDE:
            continue
        if v.dtype == np.int64 and len(v) and v.min() >= -128 and v.max() <= 127:
            a[f] = v.astype(np.int8)
        elif v.dtype == np.float64:
            a[f] = v.astype(np.float32)
    a["r"] = np.array([int(str(x["r"])[1:]) for x in recs])
    a["trig_kind"] = np.array([x["trig_kind"] for x in recs])
    a["q_flag"] = np.array([x["q_flag"] for x in recs])
    return a


class Boot:
    """Cluster bootstrap as multinomial weights over clusters, percentile CI, p-value as F7.2.8 8.3."""

    def __init__(self, c: str, n_clusters: int = 16, reps: int = 10000, purpose: str = "boot"):
        g = gen(purpose, CARD_MASTER, (CONDITIONS[c],))
        self.n = n_clusters
        self.reps = reps
        self.W = g.multinomial(n_clusters, np.full(n_clusters, 1 / n_clusters), size=reps).astype(float)
        self.J = 1.0 - np.eye(n_clusters)

    def stat(self, fn, line=None, side=None) -> dict:
        with np.errstate(invalid="ignore", divide="ignore"):
            pt = float(fn(np.ones((1, self.n)))[0])
            b = fn(self.W)
            jk = fn(self.J)
        if np.all(np.isnan(b)):
            return dict(est=pt, lo=None, hi=None, n_nan=int(len(b)))
        lo, hi = np.nanpercentile(b, [2.5, 97.5])
        jk_se = float(np.sqrt((self.n - 1) / self.n * np.nansum((jk - np.nanmean(jk)) ** 2)))
        out = dict(est=pt, lo=float(lo), hi=float(hi), jk_se=jk_se, n_nan=int(np.isnan(b).sum()))
        if line is not None:
            bb = b[np.isfinite(b)]
            if side in ("le", "lt"):
                k = int((bb >= line).sum())
                out["pass_95"] = bool(hi <= line) if side == "le" else bool(hi < line)
            else:
                k = int((bb <= line).sum())
                out["pass_95"] = bool(lo >= line)
            out["p"] = float(min(1.0, 2 * (1 + k) / (len(bb) + 1)))
            out["line"], out["side"] = line, side
        return out


class TwoWayBoot(Boot):
    """Two-way cluster bootstrap: independent multinomial weights on ErrP people and EMG people; a cell weight is
    their product (prereg 10.2, drift)."""

    def __init__(self, c: str, reps: int = 2000):
        g = gen("f729_boot_two_way", CARD_MASTER, (CONDITIONS[c],))
        we = g.multinomial(16, np.full(16, 1 / 16), size=reps).astype(float)
        wm = g.multinomial(16, np.full(16, 1 / 16), size=reps).astype(float)
        self.n, self.reps = 256, reps
        self.W = (we[:, :, None] * wm[:, None, :]).reshape(reps, 256)
        J = np.ones((16, 256))
        for p in range(16):
            J[p, p * 16:(p + 1) * 16] = 0.0
        self.J = J


def csum(values, cl, n, mask=None) -> np.ndarray:
    v = np.asarray(values, float)
    if mask is not None:
        v = v * mask
    return np.bincount(cl, weights=v, minlength=n)


def cluster_of(a: dict, kind: str) -> tuple[np.ndarray, int]:
    if kind == "person":
        return a["person"].astype(int), 16
    if kind == "emg":
        u, inv = np.unique(a["emg"], return_inverse=True)
        return inv, len(u)
    if kind == "two_way":   # cell = ErrP person x EMG person (drift: 16 x 16)
        u, inv = np.unique(a["emg"], return_inverse=True)
        return (a["person"].astype(int) * 16 + inv).astype(int), 256
    return (a["r"] * 16 + a["v"]).astype(int), 80


def sums(a: dict, kind: str = "person") -> dict:
    cl, n = cluster_of(a, kind)
    s = {}
    b = lambda x: np.asarray(x, bool)  # noqa: E731
    act = ~b(a["is_rest"])
    for t in range(4):
        m = (a["tier"] == t).astype(float)
        s[f"N{t}"] = csum(m, cl, n)
        s[f"U{t}"] = csum(a["unatt"], cl, n, m)
        s[f"WU{t}"] = csum(a["wrong_unatt"], cl, n, m)
        s[f"WA{t}"] = csum(a["committed_wrong"], cl, n, m)
        s[f"LOSTH{t}"] = csum(b(a["called"]) & ~b(a["wrong"]) & ~b(a["committed_right"]) & (a["t2_fast"] == 0)
                              & (a["read_right"] > 0), cl, n, m)
    m13 = (a["tier"] >= 1).astype(float)
    s["N13"] = csum(m13, cl, n)
    s["WA13"] = csum(a["committed_wrong"], cl, n, m13)
    for f in ("conf", "confirm_s", "read_right", "fv_right", "read_wrong", "hit_wrong", "trig", "shown", "shown_right",
              "rec", "accepted", "acc_wrong", "e2_wrong", "proposed", "prop_right", "gated", "parse_fail",
              "out_of_range", "answer_none", "declined", "alt_block", "t3_block_right", "t2_fast", "m10", "b_stop",
              "b_parse", "undo_errp", "undo_errp_wrong"):
        s[f] = csum(a[f], cl, n)
    rest = b(a["is_rest"])
    for f in ("trig", "shown", "accepted", "e2_commit"):
        s[f"ME6s_{f}"] = csum(np.asarray(a[f], float) * rest, cl, n)
    s["rest_slots"] = csum(rest, cl, n)
    s["spurious"] = csum(rest & b(a["called"]), cl, n)
    s["SPU"] = csum(rest & b(a["wrong_unatt"]), cl, n)
    s["SPC"] = csum(rest & b(a["committed"]), cl, n)
    s["active"] = csum(act, cl, n)
    s["lost_total"] = csum(act & ~b(a["committed_right"]), cl, n)
    s["lost_nocall"] = csum(act & ~b(a["called"]), cl, n)
    key = a["r"].astype(np.int64) * 100000 + a["v"].astype(np.int64) * 100 + a["task"].astype(np.int64)
    uk, inv = np.unique(key, return_inverse=True)
    good = np.where(rest, ~b(a["committed"]), b(a["committed_right"]))
    bad = np.bincount(inv, weights=(~good).astype(float), minlength=len(uk))
    harm = np.bincount(inv, weights=b(a["committed_wrong"]).astype(float), minlength=len(uk))
    tcl = np.zeros(len(uk), int)
    tcl[inv] = cl
    s["comp"] = np.bincount(tcl, weights=(bad == 0).astype(float), minlength=n)
    s["tasks"] = np.bincount(tcl, minlength=n).astype(float)
    s["harm_tasks"] = np.bincount(tcl, weights=(harm > 0).astype(float), minlength=n)
    return s


def R_(num, den):
    return lambda W: (W @ num) / np.where(W @ den == 0, np.nan, W @ den)


def ratio_of(sx, sr, num, den):
    return lambda W: ((W @ sx[num]) / (W @ sx[den])) / ((W @ sr[num]) / (W @ sr[den]))


def dw(sx, sr, t):
    key, n = (f"WA{t}", f"N{t}") if t != 13 else ("WA13", "N13")
    return lambda W: (W @ sx[key] - W @ sr[key]) / np.where(W @ sx[n] == 0, np.nan, W @ sx[n])


def me4(s, t_sel=T_SEL, c=C_S):
    return lambda W: (W @ (c * s["shown"] - (t_sel + c) * s["rec"])) / np.where(W @ s["trig"] == 0, np.nan, W @ s["trig"])


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    if n == 0:
        return float("nan")
    return 1.0 if k >= n else float(beta_dist.ppf(1 - (1 - conf) / 2, k + 1, n - k))


def ra_e2e(bt: Boot, s: dict) -> dict:
    st = bt.stat(R_(s["SPU"], s["rest_slots"]))
    k, n = int(s["SPU"].sum()), int(s["rest_slots"].sum())
    st["cp_hi"] = cp_upper(k, n)
    st["hi_rci"] = max(x for x in (st["hi"], st["cp_hi"]) if x is not None)
    st["k"], st["n"] = k, n
    st["per_hour_12"] = 12 * st["est"]
    st["per_hour_60"] = 60 * st["est"]
    st["per_hour_12_hi"] = 12 * st["hi_rci"]
    return st


def mc_stat(N, UX, WUX, U, WU):
    """Design 2.1 steps 3-6: Delta r = r_X - r_C(c_X); NaN when not evaluable (never imputed)."""
    def fn(W):
        n = W @ N
        cx = (W @ UX) / n
        rx = (W @ WUX) / np.where(W @ UX == 0, np.nan, W @ UX)
        cr = (W @ U) / n[:, None]
        rr = (W @ WU) / np.where(W @ U == 0, np.nan, W @ U)
        out = np.full(len(n), np.nan)
        for i in range(len(n)):
            o = np.argsort(cr[i], kind="stable")
            c_, r_ = cr[i][o], rr[i][o]
            ok = np.isfinite(r_)
            c_, r_ = c_[ok], r_[ok]
            if len(c_) == 0 or cx[i] < c_[0] or cx[i] > c_[-1]:
                continue
            out[i] = rx[i] - np.interp(cx[i], c_, r_)
        return out
    return fn


def sweep_sums(tab: dict, grid, n: int = 16):
    m = (tab["tier"] == 1) & tab["called"]
    U = np.zeros((n, len(grid)))
    WU = np.zeros((n, len(grid)))
    for j, lam in enumerate(grid):
        u = m & (tab["s"] >= lam)
        U[:, j] = np.bincount(tab["person"], weights=u.astype(float), minlength=n)
        WU[:, j] = np.bincount(tab["person"], weights=(u & tab["wrong"]).astype(float), minlength=n)
    return U, WU


def arm_report(bt: Boot, s: dict, sC: dict, reps_ok=True) -> dict:
    out = {}
    for t in range(4):
        out[f"T{t}"] = dict(N=int(s[f"N{t}"].sum()), w=bt.stat(R_(s[f"WA{t}"], s[f"N{t}"])),
                            wrong_unattended=bt.stat(R_(s[f"WU{t}"], s[f"N{t}"])),
                            coverage_unattended=float(s[f"U{t}"].sum() / max(s[f"N{t}"].sum(), 1)),
                            wrong_commits=int(s[f"WA{t}"].sum()), wrong_unattended_n=int(s[f"WU{t}"].sum()))
    out["w_T1T3"] = bt.stat(R_(s["WA13"], s["N13"]))
    out["w_mix"] = float(sum(MIX[t] * s[f"WA{t}"].sum() / max(s[f"N{t}"].sum(), 1) for t in range(4)))
    out["M3"] = bt.stat(R_(s["conf"], s["comp"]))
    out["M3t"] = bt.stat(R_(s["conf"], s["tasks"]))
    out["M3s"] = bt.stat(R_(s["confirm_s"], s["comp"]))
    out["task_completion"] = bt.stat(R_(s["comp"], s["tasks"]))
    out["tasks_failed_with_harm"] = int(s["harm_tasks"].sum())
    out["completed_tasks"] = int(s["comp"].sum())
    out["tasks"] = int(s["tasks"].sum())
    out["confirms"] = int(s["conf"].sum())
    out["M4_false_veto"] = bt.stat(R_(s["fv_right"], s["read_right"]))
    out["hit_rate"] = float(s["hit_wrong"].sum() / max(s["read_wrong"].sum(), 1))
    out["lost_actions"] = dict(total=int(s["lost_total"].sum()), active=int(s["active"].sum()),
                               no_call=int(s["lost_nocall"].sum()), b_stop=int(s["b_stop"].sum()),
                               b_parse=int(s["b_parse"].sum()), t3_post_confirm_block=int(s["t3_block_right"].sum()))
    out["spurious"] = dict(calls=int(s["spurious"].sum()), committed=int(s["SPC"].sum()),
                           committed_unattended=int(s["SPU"].sum()), no_action_slots=int(s["rest_slots"].sum()))
    out["RA_E2E"] = ra_e2e(bt, s)
    out["ME6s_refused_spurious"] = dict(offers_triggered=int(s["ME6s_trig"].sum()), shown=int(s["ME6s_shown"].sum()),
                                        accepted=int(s["ME6s_accepted"].sum()), committed=int(s["ME6s_e2_commit"].sum()))
    out["M10_signal_faults"] = int(s["m10"].sum())
    out["undo_errp"] = int(s["undo_errp"].sum())
    out["undo_errp_wrong"] = int(s["undo_errp_wrong"].sum())
    return out


def e2_report(bt: Boot, s: dict) -> dict:
    tr = int(s["trig"].sum())
    return dict(triggers=tr, proposals=int(s["proposed"].sum()), none=int(s["answer_none"].sum()),
                parse_failures=int(s["parse_fail"].sum()), out_of_range=int(s["out_of_range"].sum()),
                gated=int(s["gated"].sum()), shown=int(s["shown"].sum()), shown_right=int(s["shown_right"].sum()),
                q_right_among_shown=float(s["shown_right"].sum() / max(s["shown"].sum(), 1)),
                accepted=int(s["accepted"].sum()), accepted_wrong=int(s["acc_wrong"].sum()),
                e2_wrong_commits=int(s["e2_wrong"].sum()), right_without_menu=int(s["rec"].sum()),
                alt_block=int(s["alt_block"].sum()),
                ME4_seconds=bt.stat(me4(s)) if tr else None, ME4_t_sel_1=bt.stat(me4(s, 1.0)) if tr else None,
                ME4_t_sel_10=bt.stat(me4(s, 10.0)) if tr else None)


def holm(pvals: dict, alpha: float = 0.05) -> dict:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    out, stop = {}, False
    for i, (h, p) in enumerate(items):
        thr = alpha / (m - i)
        ok = (not stop) and p <= thr
        stop = stop or not ok
        out[h] = dict(p=p, threshold=thr, reject=bool(ok))
    return out


def lost_by_cause(a: dict) -> dict:
    """Prereg 8 row L: active slots with no right commit, by cause (one cause per slot, in this order)."""
    act = ~a["is_rest"].astype(bool)
    lost = act & ~a["committed_right"].astype(bool)
    called = a["called"].astype(bool)
    out = {}
    nc = lost & ~called
    for q in np.unique(a["q_flag"][nc]) if nc.any() else []:
        name = "no_call_rest_gate" if q == "good" else f"no_call_flag_{q}"
        out[name] = int((nc & (a["q_flag"] == q)).sum())
    rest_of = lost & called
    order = [("wrong_call", a["wrong"].astype(bool)), ("blocked_low_s", a["blocked_low_s"] > 0),
             ("t3_post_confirm_block", a["t3_block_right"] > 0), ("b_stop", a["b_stop"] > 0),
             ("b_parse_failure", a["b_parse"] > 0), ("refused_right_call", a["refused_right"] > 0),
             ("undo_errp", a["undo_errp"] > 0)]
    left = rest_of.copy()
    for name, m in order:
        out[name] = int((left & m).sum())
        left &= ~m
    out["other"] = int(left.sum())
    out["total"] = int(lost.sum())
    return out


def spurious_shares(a: dict) -> dict:
    """Prereg 8 row SP: what each arm does with spurious calls (called no-action slots)."""
    sp = a["is_rest"].astype(bool) & a["called"].astype(bool)
    n = int(sp.sum())
    unatt = sp & a["unatt"].astype(bool) & a["committed"].astype(bool)
    after = sp & a["committed"].astype(bool) & ~a["unatt"].astype(bool)
    undone = sp & (a["undo_errp"] > 0)
    refused = sp & (a["refused"] > 0)
    blocked = sp & ~a["committed"].astype(bool) & ~(a["refused"] > 0)
    f = lambda m: float(m.sum() / n) if n else None  # noqa: E731
    return dict(n=n, committed_unattended=f(unatt), committed_after_confirm=f(after), undone_by_errp=f(undone),
                refused=f(refused), blocked=f(blocked))
