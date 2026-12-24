"""F6.2.8 scoring of persons, calibration on K, per-person sufficient statistics (prereg 4.3, 5, 6)."""
from __future__ import annotations

import numpy as np

from ei_core import (SPAN_WIN, baseline, bin_of, crc_tau, decide, fit_temperature, q_flag, restrict, shifted,
                     softmax_T, span_stats)


def rest_order(rec: dict, blk: int) -> np.ndarray:
    """Trial indices of the rest trials of a block, in rank order."""
    idx = np.where((rec["label"] == 0) & (rec["blk"] == blk))[0]
    return idx[np.argsort(rec["rank"][idx], kind="stable")]


def baseline_of(rec: dict, idx: np.ndarray, C: int) -> np.ndarray:
    feats = [rec["feats"][i] for i in idx if rec["feats"][i] is not None]
    return baseline(feats, C)


def train_windows(rec: dict, logb: np.ndarray, trials: np.ndarray, step: int, rng: np.random.Generator,
                  n_classes: int, labels: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Prereg 4.2. labels: optional permuted trial labels (null model: every window takes the trial label)."""
    Xs, ys = [], []
    for j, i in enumerate(trials):
        F = rec["feats"][i]
        if F is None:
            continue
        lab = int(rec["label"][i]) if labels is None else int(labels[j])
        if labels is not None or lab == 0:
            keep = np.ones(len(F), bool)
        else:
            s, e = rec["gt"][i]
            if s < 0:
                continue
            centre1 = (np.arange(len(F)) + 3) * step + 1
            keep = (centre1 >= s) & (centre1 <= e)
        Xs.append(shifted(F[keep], logb))
        ys.append(np.full(int(keep.sum()), lab))
    if not Xs:
        return np.zeros((0, 0), np.float32), np.zeros(0, int)
    X, y = np.vstack(Xs), np.concatenate(ys)
    cnt = np.bincount(y, minlength=n_classes)
    m = int(cnt[cnt > 0].min())
    sel = np.concatenate([np.sort(rng.choice(np.where(y == c)[0], m, replace=False)) for c in range(n_classes)
                          if cnt[c] > 0])
    return X[sel], y[sel]


def score(model, rec: dict, logb: np.ndarray, trials: np.ndarray, step: int, with_span: bool = True) -> dict:
    """Trial logits z (mean window log-posterior over the span), span start, span stats, missing flag."""
    K = model.n_classes
    n = len(trials)
    Z = np.zeros((n, K))
    lo = np.zeros(n, int)
    fr = np.ones(n)
    sat = np.zeros(n)
    zc = np.zeros(n)
    miss = np.zeros(n, bool)
    ok = [j for j, i in enumerate(trials) if rec["feats"][i] is not None]
    for j, i in enumerate(trials):
        if rec["feats"][i] is None:
            miss[j] = True
    if ok:
        Fs = [shifted(rec["feats"][trials[j]], logb) for j in ok]
        lens = np.cumsum([0] + [len(F) for F in Fs])
        LP = model.predict_log_proba(np.vstack(Fs))
        for t, j in enumerate(ok):
            z, l0 = decide(LP[lens[t]:lens[t + 1]])
            Z[j], lo[j] = z, l0
            if with_span:
                bs = rec["bs"][trials[j]]
                fr[j], sat[j], zc[j] = span_stats(bs, l0, step, logb)
    return dict(Z=Z, lo=lo, fr=fr, sat=sat, zc=zc, miss=miss, label=rec["label"][trials].copy(),
                trials=np.asarray(trials))


def flags(sc: dict, z_hi: float | None) -> np.ndarray:
    q = np.array([q_flag(f, s, z, z_hi) for f, s, z in zip(sc["fr"], sc["sat"], sc["zc"])], dtype=int)
    q[sc["miss"]] = 4
    return q


def post5(sc: dict, T: float, menu: np.ndarray) -> np.ndarray:
    return restrict(softmax_T(sc["Z"], T), menu)


def calibrate(scs: list[dict], menus: list[np.ndarray], alpha: float, label_rest: int = 0) -> dict:
    """Prereg 5 on calibration people: T (full-class NLL), then tau_R by CRC on rest trials, then z_hi."""
    Zs = np.vstack([s["Z"][~s["miss"]] for s in scs])
    ys = np.concatenate([s["label"][~s["miss"]] for s in scs])
    T = fit_temperature(Zs, ys)
    u_all, ok_all = [], []
    for s, m in zip(scs, menus):
        p = post5(s, T, m)
        q = flags(s, None)
        r = s["label"] == label_rest
        u_all.append(1 - p[r, 0])
        ok_all.append(q[r] == 0)
    u, ok = np.concatenate(u_all), np.concatenate(ok_all)
    tau, k = crc_tau(u, ok, alpha)
    zs = []
    for s, m in zip(scs, menus):
        p = post5(s, T, m)
        q = flags(s, None)
        act = (q == 0) & (1 - p[:, 0] > tau)
        zs.append(s["zc"][act])
    zz = np.concatenate(zs)
    z_hi = float(np.percentile(zz, 99.9)) if len(zz) else float("inf")
    return dict(T=T, tau=tau, exceed=k, n_rest=int(len(u)), z_hi=z_hi, alpha=alpha, n_zhi=int(len(zz)))


def person_stats(sc: dict, menu: np.ndarray, op: dict, mask: np.ndarray | None = None, n_classes: int = 6) -> dict:
    """Sufficient statistics of one person (prereg 6). Trials of gestures outside the menu are not scored."""
    p = post5(sc, op["T"], menu)
    q = flags(sc, op["z_hi"])
    u = 1 - p[:, 0]
    called = (q == 0) & (u > op["tau"])
    lab = sc["label"]
    msort = np.sort(menu)
    cls_of_pos = 1 + msort  # class id of the 4 menu positions
    inmenu = np.isin(lab, np.concatenate([[0], cls_of_pos]))
    sel = inmenu if mask is None else (inmenu & mask)
    top = np.argmax(p[:, 1:], axis=1)
    top_cls = cls_of_pos[top]
    s = p[np.arange(len(p)), 1 + top]
    rest = sel & (lab == 0)
    act = sel & (lab > 0)
    corr = act & called & (top_cls == lab)
    ci = sel & called
    cc = ci & (top_cls == lab)
    b = bin_of(s[ci])
    cnt = np.bincount(b, minlength=10).astype(float)
    sp = np.bincount(b, weights=s[ci], minlength=10)
    sy = np.bincount(b, weights=cc[ci].astype(float), minlength=10)
    # five-class report: argmax over rest + 4 menu gestures
    a5 = np.argmax(p, axis=1)
    pred5 = np.where(a5 == 0, 0, cls_of_pos[np.maximum(a5 - 1, 0)])
    c5 = sel & (pred5 == lab)
    m5 = p.max(1)
    b5 = bin_of(m5[sel])
    cnt5 = np.bincount(b5, minlength=10).astype(float)
    sp5 = np.bincount(b5, weights=m5[sel], minlength=10)
    sy5 = np.bincount(b5, weights=c5[sel].astype(float), minlength=10)
    dec = np.where(called, top_cls, 0)
    conf = np.zeros((n_classes, n_classes))
    np.add.at(conf, (lab[sel], dec[sel]), 1)
    lost = act & ~called
    return dict(n_rest=int(rest.sum()), k_ra=int((rest & called).sum()), n_act=int(act.sum()),
                n_corr=int(corr.sum()), lost_gate=int((lost & (q == 0)).sum()),
                lost_flag=[int((lost & (q == f)).sum()) for f in (1, 2, 3, 4)],
                rest_flag=[int((rest & (q == f)).sum()) for f in (1, 2, 3, 4)],
                cnt=cnt, sp=sp, sy=sy, s_calls=s[ci], y_calls=cc[ci], n5=int(sel.sum()), c5=int(c5.sum()),
                cnt5=cnt5, sp5=sp5, sy5=sy5, conf=conf)


def stack(stats: list[dict]) -> dict:
    out = {}
    for k in stats[0]:
        v = [s[k] for s in stats]
        if k in ("s_calls", "y_calls"):
            out[k] = np.concatenate(v)
        else:
            out[k] = np.array(v)
    return out


def span_windows(sc: dict) -> list[np.ndarray]:
    return [np.arange(lo, lo + SPAN_WIN) for lo in sc["lo"]]


def p_windows(rec: dict, sc: dict, logb: np.ndarray, sel: np.ndarray, step: int) -> tuple[np.ndarray, np.ndarray]:
    """Personal calibration windows (prereg 4.4): rest trials all windows; active trials the 5 span windows of X."""
    Xs, ys = [], []
    for j in np.where(sel)[0]:
        i = sc["trials"][j]
        F = rec["feats"][i]
        if F is None:
            continue
        lab = int(rec["label"][i])
        W = F if lab == 0 else F[sc["lo"][j]:sc["lo"][j] + SPAN_WIN]
        Xs.append(shifted(W, logb))
        ys.append(np.full(len(W), lab))
    return np.vstack(Xs), np.concatenate(ys)


def trial_nll(sc: dict, T: float = 1.0) -> np.ndarray:
    p = softmax_T(sc["Z"][~sc["miss"]], T)
    y = sc["label"][~sc["miss"]]
    return -np.log(p[np.arange(len(y)), y] + 1e-12)


_ = (decide, calibrate)
