"""F7.2.12 Ozdemir 2022 rows (prereg 8.4; report only, label-free). Our own code, Apache-2.0.

Ozdemir stores no gesture labels, so no decoder is fit and no call is scored. Per person: seconds 0-128 are the
calibration part, 128-640 the test part, in 5 s segments (25 and 102). Phase-2 choices (freeze.json N1):
  segment RMS     median over channels of the RMS of the device-filtered segment
  baseline b_c    ei_core.baseline over the windows of the 2 lowest-RMS calibration segments
  active-like     segment RMS > 2 x median_c(b_c)  (prereg 8.4; replaces the decoder rule)
  span            no decoder picks a span: the span of the 5-window moving mean of the median-channel log window
                  RMS with the largest value (the ei_core.decide geometry with activity in place of 1 - p_rest)
  fits            pooled over the 40 people's calibration active-like segments: the F6.2.10 one-class model with
                  theta at the 99.5th percentile of d2 on the same pooled set (no K people here), and the F6.2.11 M3b
                  floors and ceiling at q 0.5 %
  hard flags      missing, flat, implausible (no rail rule: the ADC range is not stated)
  rail stand-in   the no-signal kinds NS3, NS8, NS9, NS-r need a rail value: the max |x| of the person's
                  calibration part at that rate
Only the `data` and `fs` variables are read from each file. The smoke run uses synthetic signals only.
"""
from __future__ import annotations

import time

import numpy as np

import fe_common as C
import fe_core as K

OZ_NAMES = ("c1", "c2", "c3", "c4")


def files() -> list:
    fs = sorted(C.OZ_DIR.glob("*_raw.mat"), key=lambda p: int(p.name.split("_")[0]))
    if len(fs) != 40:
        raise SystemExit(f"Ozdemir: {len(fs)} files, not 40")
    return fs


def synthetic(i: int) -> np.ndarray:
    """Smoke only: a synthetic 4-channel 640 s recording at 2,000 Hz (noise floor with 2 s bursts every 5 s)."""
    g = np.random.default_rng(1000 + i)
    n = int(K.OZ_TEST_S[1] * K.OZ_FS)
    x = g.normal(0.0, 0.005, (4, n))
    t = np.arange(n) / K.OZ_FS
    env = ((t % 5.0) > 1.5) & ((t % 5.0) < 3.5)
    return x + env * g.normal(0.0, 0.05, (4, n))


def sources(smoke: bool) -> list:
    """(person key, loader). Real: the 40 files (person key = file number). Smoke: 3 synthetic recordings."""
    if smoke:
        return [(i, (lambda i=i: synthetic(i))) for i in (1, 2, 3)]
    return [(int(f.name.split("_")[0]), (lambda f=f: K.oz_read(f))) for f in files()]


def span_lo_activity(F: np.ndarray, Cn: int) -> int:
    CORE = C.Earlier.CORE
    r = np.log(np.median(CORE.window_rms(F, Cn), axis=1) + 1e-9)
    nw = len(r)
    c = np.concatenate([[0.0], np.cumsum(r)])
    lo_i = np.clip(np.arange(nw) - 2, 0, nw)
    hi_i = np.clip(np.arange(nw) + 3, 0, nw)
    abar = (c[hi_i] - c[lo_i]) / (hi_i - lo_i)
    return CORE.span_lo(int(np.argmax(abar)), nw)


def seg_row(x: np.ndarray, logb, V) -> dict | None:
    """Span, flat ratio, plausibility features, detector features of one segment (None if missing)."""
    E = C.Earlier
    CORE, F10, N = E.CORE, E.F10, E.N
    bs = CORE.block_stats(x, V.dev)
    if bs is None:
        return None
    F = CORE.window_features(bs, V.dev.step)
    lo = span_lo_activity(F, V.C)
    fr = CORE.span_stats(bs, lo, V.dev.step, logb)[0] if logb is not None else 1.0
    y = F10.filtered(x, V.dev.sos, V.dev.step)
    pf = F10.plaus_features(y, lo, logb, V.gdev) if logb is not None else None
    feat = N.feature_row(N.g_features(x, lo, V.cdev), pf) if pf is not None else None
    rms = float(np.median(np.sqrt(bs["sq"].astype(np.float64).sum(0) / (bs["sq"].shape[0] * V.dev.step))))
    return dict(F=F, lo=lo, fr=fr, pf=pf, feat=feat, rms=rms)


def cal_part(x: np.ndarray, V) -> dict:
    """Calibration rows of one person, its baseline, threshold, rail stand-in and spectrum contribution."""
    cal, _test = K.oz_segments(x, V.fs)
    r0 = [seg_row(s, None, V) for s in cal]
    ok = [i for i, r in enumerate(r0) if r is not None]
    order = sorted(ok, key=lambda i: r0[i]["rms"])[:2]
    logb = C.Earlier.CORE.baseline([r0[i]["F"] for i in order], V.C)
    thr = 2.0 * float(np.median(np.exp(logb)))
    calr = [seg_row(s, logb, V) for s in cal]
    spec, nsp = np.zeros(V.gdev.span // 2 + 1), 0
    for r, s in zip(calr, cal):
        if r is None or r["rms"] <= thr:
            continue
        a = r["lo"] * V.gdev.step
        seg = s[:, a:a + V.gdev.span]
        seg = seg - seg.mean(1, keepdims=True)
        spec += (np.abs(np.fft.rfft(seg, axis=1)) ** 2).mean(0)
        nsp += 1
    for r in calr:
        if r is not None:
            r.pop("F")
    return dict(logb=logb, thr=thr, cal=calr, rail=float(np.max(np.abs(np.concatenate(cal, axis=1)))), spec=spec,
                nsp=nsp)


def flags(rows: list, fit: dict) -> tuple[np.ndarray, np.ndarray]:
    """(hard flag code, M3b no-signal flag) per row; hard = F6.2.10 new_flags without the rail rule."""
    E = C.Earlier
    n = len(rows)
    miss = np.array([r is None for r in rows], bool)
    fr = np.array([1.0 if r is None else r["fr"] for r in rows])
    pf = np.array([np.zeros(7) if r is None else r["pf"] for r in rows]).reshape(n, 7)
    q = E.F10.new_flags(miss, fr, np.zeros((n, 3)), pf, None, fit["plaus"], fit["theta"], use_rail=False)
    feat = np.array([np.zeros(len(E.N.G_NAMES)) if r is None else r["feat"] for r in rows]).reshape(n, -1)
    ns = E.N.nosignal(fit["rule"], feat) & ~miss
    return q, ns


def oz_rows(smoke: bool = False) -> dict:
    E = C.Earlier
    fl = sources(smoke)
    out = {}
    t0 = time.time()
    for rate, q in K.OZ_RATES.items():
        V = C.Variant(OZ_NAMES, rate, base_fs=K.OZ_FS, q=q)
        per = [cal_part(K.decimate(ld(), q), V) for _pid, ld in fl]
        al = [r for d in per for r in d["cal"] if r is not None and r["rms"] > d["thr"]]
        PF = np.vstack([r["pf"] for r in al])
        pm = E.F10.fit_oneclass(PF)
        theta = float(np.percentile(E.F10.d2(pm, PF), 99.5))
        FT = np.vstack([r["feat"] for r in al])
        rule = E.N.fit_menu(FT, FT)["M3b"]
        fit = dict(plaus=pm, theta=theta, rule=rule)
        spec = sum(d["spec"] for d in per) / max(sum(d["nsp"] for d in per), 1)
        nrq = nfh = nfm = 0
        ns = {kd: [0, 0, 0] for kd in K.TIER_A}     # inputs, pass hard, pass hard + M3b
        for d, (pid, ld) in zip(per, fl):
            x = K.decimate(ld(), q)
            _cal, test = K.oz_segments(x, V.fs)
            if smoke:
                test = test[:2]
            q_, n_ = flags([seg_row(s, d["logb"], V) for s in test], fit)
            nrq += len(q_)
            nfh += int((q_ != 0).sum())
            nfm += int(((q_ != 0) | n_).sum())
            b_lin = np.exp(d["logb"])
            one, zero = np.ones(V.C), np.zeros(V.C)
            for kd in K.TIER_A:
                rng = K.gen("fe_oz", K.M, (K.KINDS.index(kd), pid))
                rows = []
                for s in test:
                    xp, _xr = E.F10.ns_new(kd, s, s, b_lin, rng, d["rail"], one, zero, spec, V.fs)
                    rows.append(seg_row(xp, d["logb"], V))
                qq, nn = flags(rows, fit)
                ns[kd][0] += len(rows)
                ns[kd][1] += int((qq == 0).sum())
                ns[kd][2] += int(((qq == 0) & ~nn).sum())
            del x, test
        out[rate] = dict(
            RO1={kd: dict(inputs=v[0], pass_hard=v[1], pass_hard_M3b=v[2],
                          share_pass_hard=v[1] / v[0] if v[0] else None,
                          share_pass_hard_M3b=v[2] / v[0] if v[0] else None) for kd, v in ns.items()},
            RO2=dict(segments=nrq, flagged_hard=nfh, flagged_hard_or_M3b=nfm,
                     share_hard=nfh / nrq if nrq else None, share_hard_or_M3b=nfm / nrq if nrq else None),
            fit=dict(n_cal_active_like=int(len(al)), theta=theta, M3b=dict(floors=rule["floors"], ceils=rule["ceils"]),
                     n_files=len(fl), step=V.dev.step, fs=V.fs))
        C.log(f"Ozdemir {rate} Hz: RO2 {out[rate]['RO2']}; fit on {len(al)} segments "
              f"({time.time() - t0:.0f} s, peak RAM {C.peak_gb():.2f} GB)")
        C.check_time(f"Ozdemir {rate}")
    return out
