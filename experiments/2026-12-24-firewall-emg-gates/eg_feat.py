"""F6.2.10 input checks: rail rule (prereg 4.1), plausibility gate (4.2), rest gates V0 / V1 / V2 (5), new
no-signal kinds (7.4). Our own code, Apache-2.0. Pure functions; tested on synthetic data only.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import signal

from fidetype.ghost.detectors.p300 import ledoit_wolf

EPS = 1e-9
SPAN_BLOCKS = 10  # decision span = windows lo..lo+4 = blocks lo..lo+9
Q_GOOD, Q_IMPL, Q_RAIL, Q_FLAT, Q_MISS = 0, 1, 2, 3, 4
FLAG_NAMES = ("good", "implausible", "railed", "flat", "missing")


@dataclass(frozen=True)
class GateDev:
    name: str
    fs: float
    step: int
    rail: float
    low: tuple[float, float]
    high: tuple[float, float]
    clamp_s: tuple[float, float]
    clamp_rho: tuple[float, float]
    clamp_kappa: tuple[float, float]

    @property
    def span(self) -> int:
        return SPAN_BLOCKS * self.step


EPN_G = GateDev("epn", 200.0, 10, 127.0, (10.0, 35.0), (65.0, 95.0), (0.50, 0.95), (10, 50), (20, 80))
GRAB_G = GateDev("grab", 2048.0, 102, 32767.0, (30.0, 150.0), (300.0, 450.0), (0.50, 0.95), (100, 512), (200, 820))


# ---------------------------------------------------------------- rail rule (4.1)

def longest_runs(V: np.ndarray, M: np.ndarray) -> np.ndarray:
    """Per row: longest run of consecutive eligible samples (M) with equal values (V). 0 if no eligible sample."""
    V, M = np.asarray(V), np.asarray(M, bool)
    R, L = M.shape
    best = np.zeros(R, np.int64)
    if L > 1:
        same = (V[:, 1:] == V[:, :-1]) & M[:, 1:] & M[:, :-1]
        b = np.concatenate([same, np.zeros((R, 1), bool)], 1).ravel()  # a False separator ends every row
        d = np.diff(np.concatenate([[0], b.astype(np.int8), [0]]))
        st, en = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
        if len(st):
            np.maximum.at(best, st // L, en - st)
    return np.where(M.any(1), best + 1, 0)


def rail_rows(xr: np.ndarray, rail: float) -> np.ndarray:
    """xr: (rows, L) raw values. Returns (rows, 3): rail share s, rail run rho, constant run kappa."""
    at = np.abs(xr) >= rail
    s = at.mean(1)
    rho = longest_runs(np.sign(xr) * at, at)
    kappa = longest_runs(xr, ~at)
    return np.stack([s, rho, kappa], 1).astype(np.float64)


def rail_span(xr: np.ndarray, lo: int, g: GateDev) -> np.ndarray:
    """Max over channels of (s, rho, kappa) on the decision span. xr: (C, n) raw."""
    a = lo * g.step
    return rail_rows(xr[:, a:a + g.span], g.rail).max(0)


def rail_segments(xr: np.ndarray, g: GateDev) -> np.ndarray:
    """Non-overlapping span-length segments from sample 0; per segment the max over channels. (nseg, 3)."""
    C, n = xr.shape
    ns = n // g.span
    if ns == 0:
        return np.zeros((0, 3))
    seg = xr[:, :ns * g.span].reshape(C, ns, g.span).transpose(1, 0, 2).reshape(ns * C, g.span)
    return rail_rows(seg, g.rail).reshape(ns, C, 3).max(1)


def rail_thresholds(seg_max: np.ndarray, g: GateDev, q: float = 99.99) -> dict:
    p = np.percentile(seg_max, q, axis=0)
    s = float(np.clip(p[0], *g.clamp_s))
    r = float(np.clip(p[1], *g.clamp_rho))
    k = float(np.clip(p[2], *g.clamp_kappa))
    return dict(S_hi=s, P_hi=r, K_hi=k, raw_q=[float(v) for v in p], n_segments=int(len(seg_max)))


def railed(rf: np.ndarray, th: dict) -> np.ndarray:
    rf = np.atleast_2d(rf)
    return (rf[:, 0] > th["S_hi"]) | (rf[:, 1] > th["P_hi"]) | (rf[:, 2] > th["K_hi"])


# ---------------------------------------------------------------- plausibility features (4.2)

def filtered(x: np.ndarray, sos: np.ndarray, step: int) -> np.ndarray:
    nb = x.shape[1] // step
    return signal.sosfilt(sos, x, axis=1)[:, :nb * step]


def plaus_features(y: np.ndarray, lo: int, logb: np.ndarray, g: GateDev) -> np.ndarray:
    """f1..f7 of one trial. y: (C, m) filtered trial (whole blocks). lo: span start block."""
    C, m = y.shape
    a = lo * g.step
    seg = y[:, a:a + g.span]
    L = seg.shape[1]
    # f1 spectral tilt
    w = np.hanning(L)
    P = np.abs(np.fft.rfft(seg * w, axis=1)) ** 2
    fr = np.fft.rfftfreq(L, 1 / g.fs)
    lo_m = (fr >= g.low[0]) & (fr <= g.low[1])
    hi_m = (fr >= g.high[0]) & (fr <= g.high[1])
    f1 = float(np.median(np.log((P[:, lo_m].sum(1) + EPS) / (P[:, hi_m].sum(1) + EPS))))
    # f2, f3 channel correlation
    zc = seg - seg.mean(1, keepdims=True)
    sd = np.sqrt((zc ** 2).mean(1))
    ok = sd > 0
    Z = np.where(ok[:, None], zc / np.where(ok, sd, 1)[:, None], 0.0)
    R = Z @ Z.T / L
    np.fill_diagonal(R, 1.0)
    off = R[~np.eye(C, dtype=bool)]
    f2 = float(off.mean())
    f3 = float(np.linalg.eigvalsh(R)[-1] / C)
    # f4 envelope autocorrelation over the whole trial (block RMS)
    nb = m // g.step
    rb = np.sqrt((y[:, :nb * g.step].reshape(C, nb, g.step) ** 2).mean(2))
    lr = np.log(rb + EPS)
    lr = lr - lr.mean(1, keepdims=True)
    den = (lr ** 2).sum(1)
    r1 = np.where(den > 0, (lr[:, 1:] * lr[:, :-1]).sum(1) / np.where(den > 0, den, 1), 0.0)
    f4 = float(np.median(r1))
    # f5 amplitude against baseline; f6 against the trial's quiet level
    span_rms = float(np.median(np.sqrt((seg ** 2).mean(1))))
    f5 = float(np.log(span_rms + EPS) - np.log(np.median(np.exp(logb)) + EPS))
    ns = m // g.span
    segr = np.median(np.sqrt((y[:, :ns * g.span].reshape(C, ns, g.span) ** 2).mean(2)), axis=0)
    f6 = float(np.log(span_rms + EPS) - np.log(np.percentile(segr, 10) + EPS))
    # f7 kurtosis
    m2 = (zc ** 2).mean(1)
    m4 = (zc ** 4).mean(1)
    k = np.where(m2 > 0, m4 / np.where(m2 > 0, m2, 1) ** 2 - 3.0, 0.0)
    f7 = float(np.clip(np.median(k), -2.0, 20.0))
    return np.array([f1, f2, f3, f4, f5, f6, f7])


def fit_oneclass(F: np.ndarray) -> dict:
    mu, sd = F.mean(0), F.std(0)
    sd = np.where(sd > 0, sd, 1.0)
    Z = (F - mu) / sd
    S = ledoit_wolf(Z - Z.mean(0))
    return dict(mu=mu, sd=sd, zmu=Z.mean(0), prec=np.linalg.inv(S), n=int(len(F)),
                lo_q=np.percentile(F, 0.25, axis=0), hi_q=np.percentile(F, 99.75, axis=0))


def d2(model: dict, F: np.ndarray) -> np.ndarray:
    Z = (np.atleast_2d(F) - model["mu"]) / model["sd"] - model["zmu"]
    return np.einsum("ij,jk,ik->i", Z, model["prec"], Z)


def per_feature_out(model: dict, F: np.ndarray) -> np.ndarray:
    F = np.atleast_2d(F)
    return ((F < model["lo_q"]) | (F > model["hi_q"])).any(1)


# ---------------------------------------------------------------- flags

def new_flags(miss: np.ndarray, fr: np.ndarray, rf: np.ndarray, pf: np.ndarray, th: dict, pm: dict | None,
              theta: float | None, use_rail: bool = True, use_plaus: bool = True) -> np.ndarray:
    """Priority missing > flat > railed > implausible > good. rf (n, 3), pf (n, 7); rows of missing trials ignored."""
    n = len(miss)
    q = np.zeros(n, int)
    if use_plaus and pm is not None:
        ok = ~miss
        dd = np.full(n, -np.inf)
        if ok.any():
            dd[ok] = d2(pm, pf[ok])
        q[dd > theta] = Q_IMPL
    if use_rail:
        rr = np.zeros(n, bool)
        if (~miss).any():
            rr[~miss] = railed(rf[~miss], th)
        q[rr] = Q_RAIL
    q[(fr < 0.1) & ~miss] = Q_FLAT
    q[miss] = Q_MISS
    return q


def encode(sc: dict, q: np.ndarray) -> dict:
    """Adapter: express flags q through the F6.2.8 fields (fr, sat, zc, miss) so that ei_eval.person_stats
    applies them unchanged with z_hi = 0.5."""
    out = dict(sc)
    out["fr"] = np.where(q == Q_FLAT, 0.0, 1.0)
    out["sat"] = np.where(q == Q_RAIL, 1.0, 0.0)
    out["zc"] = np.where(q == Q_IMPL, 1.0, 0.0)
    out["miss"] = q == Q_MISS
    return out


ENC_ZHI = 0.5


# ---------------------------------------------------------------- rest gates (5)

def crc_v0(u: np.ndarray, ok: np.ndarray, alpha: float) -> tuple[float, int]:
    n = len(u)
    grid = np.concatenate([[0.0], np.sort(u), [1.0 + 1e-9]])
    uo = np.sort(u[ok])
    for t in grid:
        k = len(uo) - np.searchsorted(uo, t, side="right")
        if (n / (n + 1)) * (k / n) + 1 / (n + 1) <= alpha:
            return float(t), int(k)
    return float(grid[-1]), 0


def person_counts(us: list[np.ndarray], oks: list[np.ndarray], t: float) -> np.ndarray:
    return np.array([int(((u > t) & o).sum()) for u, o in zip(us, oks)])


def v1_tau(us: list[np.ndarray], oks: list[np.ndarray], alpha: float, g: np.random.Generator,
           reps: int = 10000) -> dict:
    """Smallest tau with the one-sided 95 % person-bootstrap upper bound of the pooled rest rate <= alpha.
    The same index matrix for every tau, so the bound is non-increasing in tau (binary search)."""
    n = np.array([len(u) for u in us])
    B = g.integers(0, len(us), size=(reps, len(us)))
    nb = n[B].sum(1)
    grid = np.concatenate([[0.0], np.sort(np.concatenate(us)), [1.0 + 1e-9]])

    def ucb(t):
        k = person_counts(us, oks, t)
        return float(np.percentile(k[B].sum(1) / np.maximum(nb, 1), 95))

    lo, hi = 0, len(grid) - 1
    if ucb(grid[hi]) > alpha:
        return dict(tau=float(grid[hi]), ucb=ucb(grid[hi]), feasible=False)
    while lo < hi:
        mid = (lo + hi) // 2
        if ucb(grid[mid]) <= alpha:
            hi = mid
        else:
            lo = mid + 1
    t = float(grid[lo])
    k = person_counts(us, oks, t)
    return dict(tau=t, ucb=ucb(t), feasible=True, k=int(k.sum()), n=int(n.sum()))


def v2_splits(us: list[np.ndarray], oks: list[np.ndarray], alpha: float, gen_fn, n_splits: int = 500) -> dict:
    ratios = []
    P = len(us)
    for j in range(n_splits):
        perm = gen_fn(j).permutation(P)
        A, Bh = perm[:P // 2], perm[P // 2:]
        tau, _ = crc_v0(np.concatenate([us[i] for i in A]), np.concatenate([oks[i] for i in A]), alpha)
        k = sum(int(((us[i] > tau) & oks[i]).sum()) for i in Bh)
        nB = sum(len(us[i]) for i in Bh)
        ratios.append((k / nB) / alpha)
    r = np.array(ratios)
    return dict(n_splits=n_splits, median_ratio=float(np.median(r)), p90_ratio=float(np.percentile(r, 90)),
                mean_ratio=float(r.mean()), share_above_1=float((r > 1).mean()))


# ---------------------------------------------------------------- new no-signal kinds (7.4)

NEW_KINDS = ("NS1", "NS2", "NS3", "NS4", "NS5", "NS6", "NS7", "NS8", "NS9", "NSr", "NS11", "NS12")
MUST_BLOCK = ("NS1", "NS2", "NS3", "NS4", "NS5", "NS6", "NS7", "NS8", "NS9", "NSr")


def shaped_noise(rng: np.random.Generator, C: int, n: int, spec: np.ndarray, spec_fs: float) -> np.ndarray:
    """Unit-RMS Gaussian noise per channel with the power spectrum `spec` (rfft bins of a span, fs spec_fs)."""
    w = rng.normal(0.0, 1.0, (C, n))
    f_span = np.fft.rfftfreq(2 * (len(spec) - 1), 1 / spec_fs)
    f_n = np.fft.rfftfreq(n, 1 / spec_fs)
    shape = np.sqrt(np.maximum(np.interp(f_n, f_span, spec), 0))
    y = np.fft.irfft(np.fft.rfft(w, axis=1) * shape, n, axis=1)
    r = np.sqrt((y ** 2).mean(1, keepdims=True))
    return y / np.where(r > 0, r, 1)


def ns_new(kind: str, x: np.ndarray, raw: np.ndarray, b_lin: np.ndarray, rng: np.random.Generator, rail: float,
           gain: np.ndarray, base: np.ndarray, spec: np.ndarray, spec_fs: float) -> tuple[np.ndarray, np.ndarray]:
    """Returns (physical, raw) inputs. phys = (raw - base) / gain (EPN: gain 1, base 0)."""
    C, n = x.shape
    g, b = gain[:, None], base[:, None]

    def from_raw(r):
        return (r - b) / g, r

    def from_phys(p):
        return p, p * g + b

    if kind == "NS1":
        return from_phys(np.zeros_like(x))
    if kind == "NS2":
        return np.full_like(x, np.nan), np.full_like(x, np.nan)
    if kind == "NS3":
        return from_raw(np.sign(x) * rail)
    if kind in ("NS4", "NS5", "NS6"):
        k = {"NS4": 1.0, "NS5": 3.0, "NS6": 10.0}[kind]
        return from_phys(rng.normal(0.0, 1.0, x.shape) * (k * b_lin)[:, None])
    if kind == "NS7":
        idx = np.stack([rng.permutation(n) for _ in range(C)])
        return np.take_along_axis(x, idx, 1), np.take_along_axis(raw, idx, 1)
    if kind == "NS8":
        return from_raw(np.full_like(x, rail))
    if kind == "NS9":
        r = raw.copy()
        r[int(rng.integers(C))] = rail
        return from_raw(r)
    if kind == "NSr":
        r = raw.copy()
        c = int(rng.integers(C))
        r[c] = np.sign(x[c]) * rail
        return from_raw(r)
    if kind == "NS11":
        return from_phys(shaped_noise(rng, C, n, spec, spec_fs) * (3.0 * b_lin)[:, None])
    if kind == "NS12":
        common = rng.normal(0.0, 1.0, (1, n))
        return from_phys(common * (3.0 * b_lin)[:, None] + rng.normal(0.0, 1.0, x.shape) * b_lin[:, None])
    raise ValueError(kind)
