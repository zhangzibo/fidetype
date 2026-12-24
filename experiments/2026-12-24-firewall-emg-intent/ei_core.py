"""F6.2.8 signal, decoder, calibration and metric code (prereg sections 4-7). Our own code, Apache-2.0.

Reuses our helpers by import: `LogRegDecoder` and `_lbfgs` (src/fidetype/decoders/keystroke.py) and
`shift_features` (src/fidetype/ghost/detectors/emg_confirm.py). No third-party model code.

Layout: a trial is cut into blocks of `step` samples. A window is 6 consecutive blocks (EPN: 60 samples =
300 ms; GRABMyo: 612 samples, deviation D2). Per block and channel we keep sums, so window features and the
10-block decision span (windows w*-2 ... w*+2) come out exactly.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import signal, stats

from fidetype.decoders.keystroke import LogRegDecoder, _lbfgs, _log_softmax
from fidetype.ghost.detectors.emg_confirm import shift_features

WIN_BLOCKS = 6
SPAN_WIN = 5
EPS = 1e-9
FLAGS = ("good", "bad", "saturated", "flat", "missing")  # q codes 0..4


@dataclass(frozen=True)
class Device:
    name: str
    fs: float
    step: int
    sos: np.ndarray
    rail: float
    gt_window_s: tuple[float, float] | None  # GRABMyo: active label window (s); EPN uses groundTruthIndex


def make_device(name: str, fs: float, step: int, band: tuple[float, float] | None, hp: float | None,
                rail: float, gt_window_s=None) -> Device:
    if band is not None:
        sos = signal.butter(4, band, "bandpass", fs=fs, output="sos")
    else:
        sos = signal.butter(4, hp, "highpass", fs=fs, output="sos")
    b, a = signal.iirnotch(60.0, 30.0, fs=fs)
    sos = np.vstack([sos, signal.tf2sos(b, a)])
    return Device(name, fs, step, sos, rail, gt_window_s)


# ---------------------------------------------------------------- per-trial block statistics

def block_stats(x: np.ndarray, dev: Device, sat_src: np.ndarray | None = None) -> dict | None:
    """x: (C, n) raw. Returns block sums, or None if the trial is missing (NaN/inf or < 10 blocks).
    sat_src: optional raw ADC values for the saturation count (GRABMyo); default x."""
    C, n = x.shape
    nb = n // dev.step
    if nb < WIN_BLOCKS + SPAN_WIN - 1 or not np.isfinite(x).all():
        return None
    y = signal.sosfilt(dev.sos, x, axis=1)
    m = nb * dev.step
    y = y[:, :m]
    xr = (x if sat_src is None else sat_src)[:, :m]
    d = np.abs(np.diff(y, axis=1, prepend=y[:, :1]))  # pair ending at i; pair 0 is (y0, y0) = 0
    sg = np.signbit(y)
    zc = np.concatenate([np.zeros((C, 1), bool), sg[:, 1:] != sg[:, :-1]], axis=1)
    r = lambda a: a.reshape(C, nb, dev.step)  # noqa: E731
    out = dict(
        sq=r(y * y).sum(2).T, ab=r(np.abs(y)).sum(2).T, wl=r(d).sum(2).T, wl0=r(d)[:, :, 0].T,
        zc=r(zc).sum(2).T.astype(np.float32), zc0=r(zc)[:, :, 0].T.astype(np.float32),
        sat=r(np.abs(xr) >= dev.rail).sum(2).T.astype(np.float32))
    return {k: v.astype(np.float32) for k, v in out.items()}


def window_features(bs: dict, step: int) -> np.ndarray:
    """(n_win, C * 3): log RMS, log MAV, log WL per sample, channel-major (the emg_confirm layout, n_sub = 1)."""
    N = WIN_BLOCKS * step
    cs = {k: np.cumsum(np.vstack([np.zeros((1, bs[k].shape[1])), bs[k].astype(np.float64)]), 0)
          for k in ("sq", "ab", "wl")}
    nb = bs["sq"].shape[0]
    nw = nb - WIN_BLOCKS + 1
    win = lambda k: cs[k][WIN_BLOCKS:WIN_BLOCKS + nw] - cs[k][:nw]  # noqa: E731
    rms = np.sqrt(win("sq") / N)
    mav = win("ab") / N
    wl = (win("wl") - bs["wl0"][:nw].astype(np.float64)) / N
    F = np.stack([np.log(rms + EPS), np.log(mav + EPS), np.log(np.maximum(wl, 0) + EPS)], axis=2)  # (nw, C, 3)
    return F.reshape(nw, -1).astype(np.float32)


def window_rms(F: np.ndarray, C: int) -> np.ndarray:
    return np.exp(F.reshape(len(F), C, 3)[:, :, 0])


def baseline(feats_list: list[np.ndarray], C: int) -> np.ndarray:
    """b_c = median over the baseline trials' windows of the channel RMS (prereg 4.1). Returns log b_c."""
    R = np.vstack([window_rms(F, C) for F in feats_list])
    return np.log(np.median(R, axis=0) + EPS)


def shifted(F: np.ndarray, logb: np.ndarray) -> np.ndarray:
    return shift_features(F, logb, 1).astype(np.float32)


# ---------------------------------------------------------------- trial decision (prereg 4.3)

def span_lo(wstar: int, nw: int) -> int:
    return int(min(max(wstar - 2, 0), nw - SPAN_WIN))


def decide(logp_w: np.ndarray) -> tuple[np.ndarray, int]:
    """logp_w: (n_win, K) window log-posteriors (class 0 = rest). Returns (trial logits z, span start lo)."""
    a = 1.0 - np.exp(logp_w[:, 0])
    nw = len(a)
    c = np.concatenate([[0.0], np.cumsum(a)])
    lo_i = np.clip(np.arange(nw) - 2, 0, nw)
    hi_i = np.clip(np.arange(nw) + 3, 0, nw)
    abar = (c[hi_i] - c[lo_i]) / (hi_i - lo_i)
    wstar = int(np.argmax(abar))
    lo = span_lo(wstar, nw)
    return logp_w[lo:lo + SPAN_WIN].mean(0), lo


def span_stats(bs: dict, lo: int, step: int, logb: np.ndarray) -> tuple[float, float, float]:
    """Decision span = windows lo..lo+4 = blocks lo..lo+9. Returns (median-channel RMS / median baseline RMS,
    max channel saturated share, median-channel zero-crossing rate per sample)."""
    nbk = WIN_BLOCKS + SPAN_WIN - 1
    sl = slice(lo, lo + nbk)
    n = nbk * step
    rms = np.sqrt(bs["sq"][sl].sum(0) / n)
    flat_ratio = float(np.median(rms) / (np.median(np.exp(logb)) + EPS))
    sat = float((bs["sat"][sl].sum(0) / n).max())
    zc = float(np.median((bs["zc"][sl].sum(0) - bs["zc0"][lo]) / n))
    return flat_ratio, sat, zc


def q_flag(flat_ratio: float, sat: float, zc: float, z_hi: float | None) -> int:
    if flat_ratio < 0.1:
        return 3
    if sat >= 0.05:
        return 2
    if z_hi is not None and zc > z_hi:
        return 1
    return 0


def softmax_T(z: np.ndarray, T: float) -> np.ndarray:
    v = z / T
    v = v - v.max(-1, keepdims=True)
    e = np.exp(v)
    return e / e.sum(-1, keepdims=True)


def restrict(p_full: np.ndarray, menu: np.ndarray) -> np.ndarray:
    """menu: gesture indices (0-based over the active classes). Returns [rest, g1..g4] renormalised."""
    idx = np.concatenate([[0], 1 + np.sort(menu)])
    q = p_full[..., idx]
    return q / q.sum(-1, keepdims=True)


# ---------------------------------------------------------------- models

def fit_x(X: np.ndarray, y: np.ndarray, n_classes: int, lam: float, max_iter: int = 300) -> LogRegDecoder:
    m = LogRegDecoder(lam=lam, n_classes=n_classes, max_iter=max_iter)
    return m.fit(X, y)


def window_logloss(m: LogRegDecoder, X: np.ndarray, y: np.ndarray) -> float:
    lp = m.predict_log_proba(X)
    return float(-lp[np.arange(len(y)), y].mean())


def fit_p(mx: LogRegDecoder, X: np.ndarray, y: np.ndarray, lam_p: float, max_iter: int = 200) -> LogRegDecoder:
    """MAP personal model: mean CE + lam_p/2 ||W - W_X||^2 (bias free), same z-score and rotation as X."""
    Z = np.ascontiguousarray(mx.transform(X), dtype=np.float64)
    W0, b0 = mx.W.astype(np.float64), mx.b.astype(np.float64)
    p, K = W0.shape
    n = len(y)

    def fg(x):
        W = x[:p * K].reshape(p, K)
        b = x[p * K:]
        lp = _log_softmax(Z @ W + b)
        f = -lp[np.arange(n), y].mean() + 0.5 * lam_p * float(((W - W0) ** 2).sum())
        P = np.exp(lp)
        P[np.arange(n), y] -= 1.0
        P /= n
        return f, np.concatenate([(Z.T @ P + lam_p * (W - W0)).ravel(), P.sum(0)])

    x = _lbfgs(fg, np.concatenate([W0.ravel(), b0]), max_iter=max_iter)
    mp = LogRegDecoder(lam=mx.lam, n_classes=mx.n_classes, max_iter=mx.max_iter)
    mp.mu, mp.sd, mp.rot = mx.mu, mx.sd, mx.rot
    mp.W = x[:p * K].reshape(p, K).astype(np.float32)
    mp.b = x[p * K:].astype(np.float32)
    return mp


T_GRID = np.exp(np.linspace(np.log(0.25), np.log(4.0), 200))


def fit_temperature(Z: np.ndarray, y: np.ndarray) -> float:
    best, bt = np.inf, 1.0
    for T in T_GRID:
        v = Z / T
        lse = np.log(np.exp(v - v.max(1, keepdims=True)).sum(1)) + v.max(1)
        nll = float((lse - v[np.arange(len(y)), y]).mean())
        if nll < best:
            best, bt = nll, float(T)
    return bt


def crc_tau(u: np.ndarray, ok: np.ndarray, alpha: float) -> tuple[float, int]:
    """Prereg 5: smallest tau in {0} U sort(u) U {1+1e-9} with (n/(n+1)) R(tau) + 1/(n+1) <= alpha.
    Loss_i(tau) = 1[ok_i and u_i > tau] over the n calibration rest trials. Returns (tau, exceedances)."""
    n = len(u)
    grid = np.concatenate([[0.0], np.sort(u), [1.0 + 1e-9]])
    uo = np.sort(u[ok])
    for t in grid:
        k = len(uo) - np.searchsorted(uo, t, side="right")
        if (n / (n + 1)) * (k / n) + 1 / (n + 1) <= alpha:
            return float(t), int(k)
    return float(grid[-1]), 0


# ---------------------------------------------------------------- metrics

def ece_hce(cnt: np.ndarray, sp: np.ndarray, sy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Bin sums (..., 10). ECE over bins 0-9, HCE over bins 5-9 (C1, C2)."""
    c = np.maximum(cnt, 1)
    gap = np.where(cnt > 0, np.abs(sp / c - sy / c), 0.0)
    ece = (cnt * gap).sum(-1) / np.maximum(cnt.sum(-1), 1)
    hc = cnt[..., 5:]
    hce = np.where(hc.sum(-1) > 0, (hc * gap[..., 5:]).sum(-1) / np.maximum(hc.sum(-1), 1), np.nan)
    return ece, hce


def bin_of(s: np.ndarray) -> np.ndarray:
    return np.minimum((np.asarray(s) * 10).astype(int), 9)


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    if n == 0:
        return float("nan")
    return 1.0 if k >= n else float(stats.beta.ppf(1 - (1 - conf) / 2, k + 1, n - k))


def cp_lower(k: int, n: int, conf: float = 0.95) -> float:
    return 0.0 if k == 0 else float(stats.beta.ppf((1 - conf) / 2, k, n - k + 1))


def boot_index(g: np.random.Generator, n: int, reps: int, chunk: int = 1000):
    done = 0
    while done < reps:
        r = min(chunk, reps - done)
        yield g.integers(0, n, size=(r, n))
        done += r


def rate_ci(k: np.ndarray, n: np.ndarray, g: np.random.Generator, reps: int = 10000) -> dict:
    """Pooled rate; R-CI: upper = max(bootstrap 97.5th pct, CP upper); lower = min(bootstrap 2.5th, CP lower)."""
    bs = np.concatenate([k[i].sum(1) / np.maximum(n[i].sum(1), 1) for i in boot_index(g, len(k), reps)])
    K, N = int(k.sum()), int(n.sum())
    return dict(k=K, n=N, rate=K / N if N else float("nan"),
                lo=min(float(np.percentile(bs, 2.5)), cp_lower(K, N)),
                hi=max(float(np.percentile(bs, 97.5)), cp_upper(K, N)),
                boot_hi=float(np.percentile(bs, 97.5)), cp_hi=cp_upper(K, N))


def mean_ci(v: np.ndarray, g: np.random.Generator, reps: int = 10000) -> dict:
    bs = np.concatenate([v[i].mean(1) for i in boot_index(g, len(v), reps)])
    return dict(mean=float(v.mean()), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)),
                p_le0=float((bs <= 0).mean()), n_people=int(len(v)))


def calib_ci(cnt: np.ndarray, sp: np.ndarray, sy: np.ndarray, g: np.random.Generator, reps: int = 10000,
             line: float | None = None) -> dict:
    e, h = ece_hce(cnt.sum(0), sp.sum(0), sy.sum(0))
    be, bh = [], []
    for i in boot_index(g, len(cnt), reps):
        x, y = ece_hce(cnt[i].sum(1), sp[i].sum(1), sy[i].sum(1))
        be.append(x)
        bh.append(y)
    be, bh = np.concatenate(be), np.concatenate(bh)
    out = dict(ece=float(e), ece_lo=float(np.percentile(be, 2.5)), ece_hi=float(np.percentile(be, 97.5)),
               hce=float(h), hce_lo=float(np.nanpercentile(bh, 2.5)), hce_hi=float(np.nanpercentile(bh, 97.5)),
               n_calls=int(cnt.sum()), n_high=int(cnt[:, 5:].sum()),
               reliability=[dict(bin=j, n=int(cnt[:, j].sum()),
                                 mean_s=float(sp[:, j].sum() / max(cnt[:, j].sum(), 1)),
                                 acc=float(sy[:, j].sum() / max(cnt[:, j].sum(), 1))) for j in range(10)])
    if line is not None:
        out["ece_hi95_one_sided"] = float(np.percentile(be, 95))
        out["p_ece_ge_line"] = float((be >= line).mean())
    return out


def auc(s: np.ndarray, y: np.ndarray) -> float:
    s, y = np.asarray(s, float), np.asarray(y, bool)
    if y.all() or (~y).all():
        return float("nan")
    r = stats.rankdata(s)
    n1 = y.sum()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * (~y).sum()))


def holm(pvals: dict, alpha: float = 0.05) -> dict:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    out, stop = {}, False
    for i, (k, p) in enumerate(items):
        thr = alpha / (m - i)
        rej = (not stop) and p <= thr
        stop = stop or not rej
        out[k] = dict(p=float(p), threshold=thr, reject=bool(rej))
    return out
