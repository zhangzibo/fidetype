"""F6.2.11 no-signal detector: candidate features g1-g8 (prereg 4.1), floors and ceilings (4.2), the candidate
menu (5.1), the pick on K (5.2), C4 energy check (4.3), tau_off (6), adversarial kinds (7.5).
Our own code, Apache-2.0. Pure functions; tested on synthetic data only.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from fidetype.ghost.detectors.p300 import ledoit_wolf

EPS = 1e-9
SPAN_BLOCKS = 10  # decision span = blocks lo .. lo + 9

# Flag codes of this card (prereg 1): missing > flat > railed > no-signal > implausible > good.
Q_GOOD, Q_IMPL, Q_NOSIG, Q_RAIL, Q_FLAT, Q_MISS = 0, 1, 2, 3, 4, 5
FLAG_NAMES = ("good", "implausible", "no-signal", "railed", "flat", "missing")
# F6.2.10 flag codes (eg_feat): good 0, implausible 1, railed 2, flat 3, missing 4.
F10_TO_11 = np.array([Q_GOOD, Q_IMPL, Q_RAIL, Q_FLAT, Q_MISS])

# Feature vector of this card: g1..g8 (new), then f2, f4 (F6.2.10 features, from its pf columns 1 and 3).
G_NAMES = ("g1", "g2", "g3", "g4", "g5", "g6", "g7", "g8", "f2", "f4")
GI = {n: i for i, n in enumerate(G_NAMES)}
N_G = 8

# Row layout of one evaluated input (per arm): see row_of().
R_Q, R_U, R_S, R_UF, R_F5 = 0, 1, 2, 3, 4
R_G = 5  # 10 feature columns follow
ROW_LEN = R_G + len(G_NAMES)


@dataclass(frozen=True)
class CtxDev:
    name: str
    fs: float
    step: int        # samples per block (decision-span block and envelope block)
    lag1: int        # g1 lag in samples
    ctx_s: float     # context length in seconds (2.0)
    band: tuple[float, float]

    @property
    def span(self) -> int:
        return SPAN_BLOCKS * self.step

    @property
    def ctx(self) -> int:
        return int(round(self.ctx_s * self.fs))


EPN_C = CtxDev("epn", 200.0, 10, 1, 2.0, (5.0, 95.0))
GRAB_C = CtxDev("grab", 2048.0, 102, 10, 2.0, (20.0, 450.0))

# ---------------------------------------------------------------- features (4.1)


def context(x: np.ndarray, lo: int, d: CtxDev) -> np.ndarray:
    """The d.ctx samples that end at the span end, clamped at the trial start; mean removed per channel."""
    e = min((lo + SPAN_BLOCKS) * d.step, x.shape[1])
    a = max(0, e - d.ctx)
    c = np.asarray(x[:, a:e], np.float64)
    return c - c.mean(1, keepdims=True)


def _acf(c: np.ndarray, k: int) -> np.ndarray:
    """Per row: sum x_t x_{t+k} / sum x_t^2 (mean already removed); 0 if undefined."""
    den = (c ** 2).sum(1)
    if c.shape[1] <= k:
        return np.zeros(len(c))
    num = (c[:, k:] * c[:, :-k]).sum(1)
    return np.where(den > 0, num / np.where(den > 0, den, 1.0), 0.0)


def _corr_offdiag(c: np.ndarray) -> np.ndarray:
    """Off-diagonal Pearson r of the rows; a zero-variance row gives r = 0 for its pairs."""
    C, L = c.shape
    z = c - c.mean(1, keepdims=True)
    sd = np.sqrt((z ** 2).mean(1))
    ok = sd > 0
    Z = np.where(ok[:, None], z / np.where(ok, sd, 1.0)[:, None], 0.0)
    R = Z @ Z.T / max(L, 1)
    return R[~np.eye(C, dtype=bool)]


def g_features(x: np.ndarray, lo: int, d: CtxDev) -> np.ndarray:
    """g1..g8 of one input on its context (prereg 4.1). x: (C, n) raw (EPN) or physical (GRABMyo) values."""
    c = context(x, lo, d)
    C, L = c.shape
    out = np.zeros(N_G)
    if L < 4:
        return out
    out[0] = float(np.median(_acf(c, d.lag1)))
    out[1] = float(np.median(_acf(c, 2 * d.lag1)))
    w = np.hanning(L)
    P = np.abs(np.fft.rfft(c * w, axis=1)) ** 2
    fr = np.fft.rfftfreq(L, 1 / d.fs)
    m = (fr >= d.band[0]) & (fr <= d.band[1])
    if m.sum() >= 2:
        Pb = P[:, m] + EPS
        flat = np.exp(np.log(Pb).mean(1)) / Pb.mean(1)
        out[2] = float(np.median(flat))
        lf = np.log(fr[m])
        lf = lf - lf.mean()
        lp = np.log(Pb)
        slope = ((lp - lp.mean(1, keepdims=True)) * lf).sum(1) / (lf ** 2).sum()
        out[3] = float(np.median(slope))
    if C > 1:
        out[4] = float(np.abs(_corr_offdiag(c)).mean())
    nb = L // d.step
    if nb >= 3:
        rb = np.sqrt((c[:, :nb * d.step].reshape(C, nb, d.step) ** 2).mean(2))
        mu = rb.mean(1)
        out[5] = float(np.median(np.where(mu > 0, rb.std(1) / np.where(mu > 0, mu, 1.0), 0.0)))
        lr = np.log(rb + EPS)
        if C > 1:
            out[6] = float(_corr_offdiag(lr).mean())
        out[7] = float(np.median(_acf(lr - lr.mean(1, keepdims=True), 1)))
    return out


def feature_row(g: np.ndarray, pf: np.ndarray) -> np.ndarray:
    """10 detector features: g1..g8 then f2, f4 from the F6.2.10 plausibility vector pf (f1..f7)."""
    return np.concatenate([g, [pf[1], pf[3]]])


# ---------------------------------------------------------------- menu (5.1)

# floors: feature names; ceilings: feature names; kind 'floor' or 'oneclass' or 'union'
MENU = (
    ("M1a", "floor", ("f2", "f4"), (), 0.1),
    ("M1b", "floor", ("f2", "f4"), (), 0.5),
    ("M2a", "floor", ("g6", "g7", "g8"), (), 0.1),
    ("M2b", "floor", ("g6", "g7", "g8"), (), 0.5),
    ("M3a", "floor", ("g1", "g2", "g5", "g6", "g7", "g8"), ("g3",), 0.1),
    ("M3b", "floor", ("g1", "g2", "g5", "g6", "g7", "g8"), ("g3",), 0.5),
    ("M4a", "oneclass", (), (), 99.9),
    ("M4b", "oneclass", (), (), 99.5),
    ("M5a", "floor", ("f2", "f4", "g1", "g2", "g5", "g6", "g7", "g8"), ("g3",), 0.1),
    ("M5b", "floor", ("f2", "f4", "g1", "g2", "g5", "g6", "g7", "g8"), ("g3",), 0.5),
)
MENU_NAMES = tuple(m[0] for m in MENU)


def fit_oneclass(G: np.ndarray) -> dict:
    mu, sd = G.mean(0), G.std(0)
    sd = np.where(sd > 0, sd, 1.0)
    Z = (G - mu) / sd
    S = ledoit_wolf(Z - Z.mean(0))
    return dict(mu=mu, sd=sd, zmu=Z.mean(0), prec=np.linalg.inv(S), n=int(len(G)))


def d2(model: dict, G: np.ndarray) -> np.ndarray:
    Z = (np.atleast_2d(G) - model["mu"]) / model["sd"] - model["zmu"]
    return np.einsum("ij,jk,ik->i", Z, model["prec"], Z)


def fit_menu(FT: np.ndarray, FK: np.ndarray) -> dict:
    """FT: (n, 10) features of the T active-like spans; FK: of the K active-like spans (theta_g of M4 only).
    Returns the fitted rule of every candidate."""
    out = {}
    oc = fit_oneclass(FT[:, :N_G])
    dk = d2(oc, FK[:, :N_G]) if len(FK) else np.zeros(0)
    for name, kind, floors, ceils, q in MENU:
        if kind == "oneclass":
            out[name] = dict(kind=kind, model=oc, theta=float(np.percentile(dk, q)), q=q)
        else:
            out[name] = dict(kind=kind, q=q,
                             floors={f: float(np.percentile(FT[:, GI[f]], q)) for f in floors},
                             ceils={f: float(np.percentile(FT[:, GI[f]], 100.0 - q)) for f in ceils})
    return out


def nosignal(rule: dict, Fm: np.ndarray) -> np.ndarray:
    """True where the candidate sets the no-signal flag. Fm: (n, 10) feature rows."""
    Fm = np.atleast_2d(Fm)
    if rule["kind"] == "oneclass":
        return d2(rule["model"], Fm[:, :N_G]) > rule["theta"] if len(Fm) else np.zeros(0, bool)
    out = np.zeros(len(Fm), bool)
    for f, v in rule["floors"].items():
        out |= Fm[:, GI[f]] < v
    for f, v in rule["ceils"].items():
        out |= Fm[:, GI[f]] > v
    return out


def single_feature_rules(FT: np.ndarray, q: float = 0.1) -> dict:
    """Report row (prereg 8): each feature alone at q (floor; g3 ceiling)."""
    out = {}
    for f in G_NAMES:
        if f == "g3":
            out[f] = dict(kind="floor", q=q, floors={}, ceils={f: float(np.percentile(FT[:, GI[f]], 100 - q))})
        else:
            out[f] = dict(kind="floor", q=q, floors={f: float(np.percentile(FT[:, GI[f]], q))}, ceils={})
    return out


# ---------------------------------------------------------------- decisions

def final_flags(q10: np.ndarray, ns: np.ndarray) -> np.ndarray:
    """q10: F6.2.10 flag codes (eg_feat). ns: no-signal flag of the candidate (ignored where missing, flat, railed).
    Returns the codes of this card (missing > flat > railed > no-signal > implausible > good)."""
    q = F10_TO_11[np.asarray(q10, int)]
    hard = np.isin(q, (Q_MISS, Q_FLAT, Q_RAIL))
    q = np.where(~hard & np.asarray(ns, bool), Q_NOSIG, q)
    return q


def calls(q: np.ndarray, u: np.ndarray, f5: np.ndarray, tau: float, e_min: float | None) -> tuple[np.ndarray, np.ndarray]:
    """Returns (called, low_energy). C4 withdraws a call (good flags, u > tau) with f5 < e_min."""
    pre = (q == Q_GOOD) & (u > tau)
    low = pre & (f5 < e_min) if e_min is not None else np.zeros(len(pre), bool)
    return pre & ~low, low


def tau_off_ok(q10: np.ndarray) -> np.ndarray:
    """Prereg 6: the loss counts a rest trial unless it is missing, flat or railed (no-signal, implausible and
    low-energy are ignored)."""
    return ~np.isin(np.asarray(q10, int), (2, 3, 4))


def crc_tau(u: np.ndarray, ok: np.ndarray, alpha: float) -> tuple[float, int]:
    """F6.2.7 section 5 CRC: smallest tau in {0} u sort(u) u {1 + 1e-9} with
    (n / (n + 1)) R(tau) + 1 / (n + 1) <= alpha, loss 1[ok and u > tau]."""
    n = len(u)
    grid = np.concatenate([[0.0], np.sort(u), [1.0 + 1e-9]])
    uo = np.sort(u[ok])
    for t in grid:
        k = len(uo) - np.searchsorted(uo, t, side="right")
        if (n / (n + 1)) * (k / n) + 1 / (n + 1) <= alpha:
            return float(t), int(k)
    return float(grid[-1]), 0


# ---------------------------------------------------------------- pick on K (5.2)

TIER_A = ("NS1", "NS2", "NS3", "NS4", "NS5", "NS6", "NS7", "NS8", "NS9", "NSr")
TIER_B = ("NS11", "NS12")
ADV_KINDS = ("NS13", "NS14", "NS15", "NS16", "NS5q", "NS6q")


def pick(table: list[dict], limit: float = 0.006) -> dict:
    """table rows (menu order): candidate, tierA_calls_X, tierA_calls_P, extra_block_share.
    Eligible: 0 tier-A calls under X and P and extra block share <= limit; D* = smallest share, ties lower index.
    Fallback: fewest tier-A calls (X + P), then smaller share, then lower index."""
    elig = [(r["extra_block_share"], i) for i, r in enumerate(table)
            if r["tierA_calls_X"] == 0 and r["tierA_calls_P"] == 0 and r["extra_block_share"] <= limit]
    if elig:
        i = min(elig)[1]
        return dict(index=i, candidate=table[i]["candidate"], fallback=False)
    i = min(range(len(table)), key=lambda j: (table[j]["tierA_calls_X"] + table[j]["tierA_calls_P"],
                                              table[j]["extra_block_share"], j))
    return dict(index=i, candidate=table[i]["candidate"], fallback=True)


# ---------------------------------------------------------------- adversarial kinds (7.5)

def block_shuffle(x: np.ndarray, blk: int, rng: np.random.Generator, common: bool) -> np.ndarray:
    """Permute whole blocks of `blk` samples (independently per channel, or one permutation for all channels).
    A tail shorter than one block stays in place."""
    C, n = x.shape
    nb = n // blk
    out = x.copy()
    if nb < 2:
        return out
    head = x[:, :nb * blk].reshape(C, nb, blk)
    if common:
        out[:, :nb * blk] = head[:, rng.permutation(nb)].reshape(C, nb * blk)
    else:
        for c in range(C):
            out[c, :nb * blk] = head[c, rng.permutation(nb)].reshape(-1)
    return out


def phase_surrogate(x: np.ndarray, rng: np.random.Generator, common: bool) -> np.ndarray:
    """rFFT amplitude kept, phases uniform (DC and Nyquist bins keep their phase). common=True adds one random
    phase vector to all channels (keeps the cross-spectrum); else independent per channel."""
    C, n = x.shape
    X = np.fft.rfft(x, axis=1)
    nf = X.shape[1]
    ph = rng.uniform(0, 2 * np.pi, (1 if common else C, nf))
    ph[:, 0] = 0.0
    if n % 2 == 0:
        ph[:, -1] = 0.0
    return np.fft.irfft(X * np.exp(1j * ph), n, axis=1)


def quantise(xr: np.ndarray, rail: float) -> np.ndarray:
    return np.clip(np.round(xr), -rail, rail)


def adv_input(kind: str, x: np.ndarray, raw: np.ndarray, b_lin: np.ndarray, rng: np.random.Generator,
              rail: float, gain: np.ndarray, base: np.ndarray, blk: int, rail_lo: float | None = None
              ) -> tuple[np.ndarray, np.ndarray]:
    """Returns (physical, raw). EPN: gain 1, base 0, raw == physical. rail_lo: lower clip of the stored values
    (default -rail)."""
    g, b = gain[:, None], base[:, None]
    lo = -rail if rail_lo is None else rail_lo
    if kind in ("NS13", "NS16"):
        p = block_shuffle(x, blk, rng, common=(kind == "NS16"))
        return p, p * g + b
    if kind in ("NS14", "NS15"):
        p = phase_surrogate(x - x.mean(1, keepdims=True), rng, common=(kind == "NS15")) + x.mean(1, keepdims=True)
        return p, p * g + b
    if kind in ("NS5q", "NS6q"):
        k = 3.0 if kind == "NS5q" else 10.0
        p = rng.normal(0.0, 1.0, x.shape) * (k * b_lin)[:, None]
        r = np.clip(np.round(p * g + b), lo, rail)
        return (r - b) / g, r
    raise ValueError(kind)


# ---------------------------------------------------------------- rows

def row_of(q10: int, u5: float, s: float, ufull: float, f5: float, feat: np.ndarray) -> np.ndarray:
    r = np.zeros(ROW_LEN, np.float64)
    r[R_Q], r[R_U], r[R_S], r[R_UF], r[R_F5] = q10, u5, s, ufull, f5
    r[R_G:] = feat
    return r
