"""P4-31 (gap 339): check the signal presets on real public recordings that are already on this PC.

Runs each preset of :mod:`fidetype.signal.presets` offline (chunk by chunk, as a live stream) on a few
recordings per dataset and measures:

- the share of 1 s channel-blocks flagged clipped, flat and line-noisy, on all blocks and on "clean"
  blocks (a label-free robust criterion on the detrended raw block, independent of the flags);
- the output scale after the z-score (per-channel std and mean against the target 1 and 0, the share
  of samples at the clamp);
- the signal size in the declared input unit and in the working unit (is the unit default right?);
- the pass-band effect: the median-over-channels spectrum before and after, as gains in dB relative to
  the pass band;
- EMG: the agreement with the repository preprocessing (``kt_semg.window_features`` +
  ``standardize_run`` at the key presses; ``toronto_clean`` envelopes);
- intracortical: the agreement with ``b2t24_normalise``.

Data are read only (~/bci-data, or $FIDETYPE_BCI_DATA); the per-recording JSON goes to
<data>/derived/p4-31-preset-validation/ (local only). The repository gets aggregate
numbers only (``results/summary.json``). No text, no per-trial data.

Follow-up (same day): the line flag is measured on the residual after the notch and band-pass (the old raw
ratio is kept as ``line_noisy_raw``), and every preset runs with the plain and the robust (median / IQR)
z-score (variants ``z=plain`` and ``z=robust``). ``wrong-line`` runs set the notch to the other mains
frequency (a notch failure on real mains), to check that the residual flag finds it.

Run (CPU only):
    HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 .venv/Scripts/python.exe -I \
        experiments/2026-12-01-p4-31-preset-validation/validate.py [--only kt,toronto,...]

Our own code (Apache-2.0).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))

from fidetype.signal import presets as PR  # noqa: E402
from fidetype.signal.stages import ArtifactFlags, RunningZScore  # noqa: E402

CLIP_SWEEP = (0.02, 0.05, 0.1)
LINE_SWEEP = (0.5, 0.7, 0.8, 0.9)
RESID_SWEEP = (0.1, 0.2, 0.3, 0.5)
Z_VARIANTS = (("z=plain", {"z_robust": False}), ("z=robust", {"z_robust": True}))

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data"))
OUT = DATA / "derived" / "p4-31-preset-validation"
SKIP_S = 5.0  # seconds left out at the start of every measurement (filter and z-score start)


# --- helpers ------------------------------------------------------------------------------------------------


def line_detect(f: np.ndarray, psd: np.ndarray) -> dict:
    """Prominence (dB) of a peak at 50 and 60 Hz in a median spectrum; the mains frequency if one is clear."""
    out = {}
    for f0 in (50.0, 60.0):
        if f0 > f[-1] - 6:
            out[f"prom_{int(f0)}_db"] = None
            continue
        pk = psd[np.abs(f - f0) <= 0.6].max()
        ref = np.median(psd[(np.abs(f - f0) >= 2.0) & (np.abs(f - f0) <= 5.0)])
        out[f"prom_{int(f0)}_db"] = float(10 * np.log10(pk / ref))
    p50, p60 = out["prom_50_db"] or -99, out["prom_60_db"] or -99
    out["line_hz"] = 50.0 if p50 >= 3 and p50 > p60 else (60.0 if p60 >= 3 and p60 > p50 else None)
    return out


class Spec:
    """Mean periodogram per channel (Hann, segments of seg_s, no overlap), from SKIP_S on."""

    def __init__(self, fs: float, channels: int, seg_s: float):
        self.fs, self.n = fs, int(round(seg_s * fs))
        self.w = np.hanning(self.n)
        self.acc = np.zeros((self.n // 2 + 1, channels))
        self.k, self.buf, self.seen = 0, np.zeros((0, channels)), 0

    def add(self, x: np.ndarray) -> None:
        skip = int(SKIP_S * self.fs)
        if self.seen + len(x) <= skip:
            self.seen += len(x)
            return
        x = x[max(0, skip - self.seen):]
        self.seen = max(self.seen, skip) + len(x)
        b = np.concatenate([self.buf, x])
        i = 0
        while len(b) - i >= self.n:
            s = b[i:i + self.n]
            s = (s - s.mean(0)) * self.w[:, None]
            self.acc += np.abs(np.fft.rfft(s, axis=0)) ** 2
            self.k += 1
            i += self.n
        self.buf = b[i:]

    def median(self) -> tuple[np.ndarray, np.ndarray]:
        f = np.fft.rfftfreq(self.n, 1 / self.fs)
        p = self.acc / max(self.k, 1)
        good = p[1:].sum(0) > 0  # leave out dead channels
        return f, np.median(p[:, good], axis=1) if good.any() else p.mean(1)


def gains(fb, pb, fa, pa, low, high, line_hz, fs_out) -> dict:
    """Gain after/before (dB), relative to the median gain in the pass band."""
    top = min(fa[-1], fb[-1])
    grid = fa[(fa > 0) & (fa <= top)]
    b = np.interp(grid, fb, pb)
    a = np.interp(grid, fa, pa)
    g = 10 * np.log10(np.maximum(a, 1e-300) / np.maximum(b, 1e-300))
    lines = np.zeros(len(grid), bool)
    if line_hz:
        for k in range(1, 20):
            lines |= np.abs(grid - k * line_hz) <= 2.0
    lo = low if low else grid[0]
    hi = high if high else top
    pas = (grid >= 2 * lo) & (grid <= 0.8 * hi) & ~lines
    ref = float(np.median(g[pas])) if pas.any() else 0.0
    g = g - ref

    def band(m):
        return float(np.median(g[m])) if m.any() else None

    def at(f0):
        return float(g[np.argmin(np.abs(grid - f0))]) if f0 and grid[0] <= f0 <= grid[-1] else None

    out = {"passband_ripple_db": float(np.percentile(g[pas], 95) - np.percentile(g[pas], 5)) if pas.any() else None,
           "at_low_edge_db": at(low), "at_high_edge_db": at(high) if high and high < top else None,
           "below_band_db": band((grid <= lo / 2) & ~lines) if low else None,
           "above_band_db": band((grid >= 1.3 * hi) & (grid <= top) & ~lines) if high and 1.3 * high < top else None}
    if line_hz:
        ls = [k * line_hz for k in range(1, 10) if k * line_hz < min(top, (high or top))]
        out["line_db"] = [at(f0) for f0 in ls]
        out["line_hz_checked"] = ls
    # raw power shares
    tot = pb[1:].sum()
    out["raw_share_below_band"] = float(pb[(fb > 0) & (fb < lo)].sum() / tot) if low else None
    if line_hz:
        lm = np.zeros(len(fb), bool)
        for k in range(1, 10):
            lm |= np.abs(fb - k * line_hz) <= 1.0
        out["raw_share_line"] = float(pb[lm & (fb > 0)].sum() / tot)
    return out


def clean_mask(block: np.ndarray, ref_sd: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
    """Per channel: detrended block std; clean when within [ref/3, 3 ref] and the peak is below 8 ref."""
    t = np.arange(len(block)) - (len(block) - 1) / 2
    b = block - block.mean(0)
    b = b - np.outer(t, (t @ b) / (t @ t))
    sd = b.std(0)
    if ref_sd is None:
        return sd, np.ones(block.shape[1], bool)
    pk = np.abs(b).max(0)
    return sd, (sd >= ref_sd / 3) & (sd <= 3 * ref_sd) & (pk <= 8 * ref_sd) & (ref_sd > 0)


def run_preset(name: str, fs: float, chunks, channels: int, opts: dict, seg_s: float, ref_sd=None,
               keep: bool = False, groups: dict | None = None, variant: str = "default") -> dict:
    """Run a preset chunk by chunk. ``chunks`` yields raw arrays in the file unit (lengths: whole blocks)."""
    pipe = PR.preset(name, fs, channels, **opts)
    zi = next(i for i, s in enumerate(pipe.stages) if isinstance(s, RunningZScore))
    fi = next((i for i, s in enumerate(pipe.stages) if isinstance(s, ArtifactFlags)), None)
    sweep = {}
    if fi is not None:
        f0 = pipe.stages[fi]
        for cf in CLIP_SWEEP:
            sweep[cf] = ArtifactFlags(block_s=f0.block_s, clip_level=f0.clip_level, clip_fraction=cf,
                                      flat_std=f0.flat_std, line_hz=None).setup(fs, channels)
            sweep[cf].reset()
    sweep_rep = {cf: [] for cf in sweep}
    fs_out = pipe.fs_out
    sp_in, sp_out = Spec(fs, channels, seg_s), Spec(fs_out, channels, seg_s)
    block_n = int(round(pipe.stages[[type(s).__name__ for s in pipe.stages].index("ArtifactFlags")].block_s * fs)) \
        if opts.get("flags", True) else None
    sds, cleans, reports = [], [], []
    warm_after = int((pipe.stages[zi].warmup_s + SKIP_S) * fs_out)
    z = {"n": 0, "s1": np.zeros(channels), "s2": np.zeros(channels), "clamp": 0}
    zall = {"n": 0, "s1": np.zeros(channels), "s2": np.zeros(channels), "clamp": 0}
    pre_rms = {"n": 0, "s2": np.zeros(channels)}
    raw_rms = {"n": 0, "s2": np.zeros(channels)}
    kept_pre, kept_z, z_tail = [], [], []
    n_out = n_in = 0
    clip = pipe.stages[zi].clip
    for x in chunks:
        x = np.asarray(x, dtype=np.float64)
        if block_n:
            for i in range(0, len(x) - block_n + 1, block_n):
                sd, _ = clean_mask(x[i:i + block_n], None)
                sds.append(sd)
        if n_in >= SKIP_S * fs:
            xc = x - x.mean(0)
            raw_rms["s2"] += (xc ** 2).sum(0)
            raw_rms["n"] += len(x)
        sp_in.add(x)
        y = x
        for i, s in enumerate(pipe.stages):
            if i == fi:
                for cf, st in sweep.items():
                    st.process(y)
                    sweep_rep[cf] += st.drain()
            if i == zi:
                pre = y
            y = s.process(y)
        reports += pipe.flags()
        sp_out.add(y)
        idx = n_out + np.arange(len(y))
        mw = idx >= warm_after
        if mw.any():
            z_tail.append(y[mw].astype(np.float32))
        for acc, m in ((z, idx >= warm_after), (zall, idx >= SKIP_S * fs_out)):
            if m.any():
                yy = y[m]
                acc["n"] += len(yy)
                acc["s1"] += yy.sum(0)
                acc["s2"] += (yy ** 2).sum(0)
                if clip:
                    acc["clamp"] += int((np.abs(yy) >= clip - 1e-9).sum())
        m = idx >= SKIP_S * fs_out
        if m.any():
            pre_rms["s2"] += ((pre[m] - pre[m].mean(0)) ** 2).sum(0)
            pre_rms["n"] += int(m.sum())
        if keep:
            kept_pre.append(pre.astype(np.float32))
            kept_z.append(y.astype(np.float32))
        n_out += len(y)
        n_in += len(x)
    res = {"preset": name, "fs_in": fs, "fs_out": fs_out, "channels": channels, "duration_s": n_in / fs,
           "options": {k: v for k, v in opts.items() if k != "unit" or isinstance(v, str)}}
    # flags
    if reports:
        sds = np.array(sds)
        ref = np.median(sds, axis=0) if ref_sd is None else ref_sd
        cl = (sds >= ref / 3) & (sds <= 3 * ref) & (ref > 0)
        C = np.array([r.clipped for r in reports])
        F = np.array([r.flat for r in reports])
        L = np.array([r.line_noisy for r in reports])
        LR = np.array([r.line_ratio for r in reports])
        RS = np.array([r.line_residual if r.line_residual is not None else np.full(channels, np.nan)
                       for r in reports])
        k = min(len(C), len(cl))
        C, F, L, LR, RS, cl = C[:k], F[:k], L[:k], LR[:k], RS[:k], cl[:k]
        LRAW = LR >= PR.FLAG_LINE_RATIO  # the old flag (raw ratio)
        res["flags"] = {
            "blocks": int(k), "channel_blocks": int(C.size), "clean_channel_blocks": int(cl.sum()),
            "clipped": float(C.mean()), "flat": float(F.mean()), "line_noisy": float(L.mean()),
            "clipped_clean": float(C[cl].mean()) if cl.any() else None,
            "flat_clean": float(F[cl].mean()) if cl.any() else None,
            "line_noisy_clean": float(L[cl].mean()) if cl.any() else None,
            "blocks_any": float((C | F | L).any(axis=1).mean()),
            "line_ratio_median": float(np.median(LR)), "line_ratio_p95": float(np.percentile(LR, 95)),
            "line_ratio_p99": float(np.percentile(LR, 99)), "line_ratio_max": float(LR.max()),
            "channels_ever_flat": int(F.any(0).sum()), "channels_ever_clipped": int(C.any(0).sum()),
            "channels_mostly_clipped": int((C.mean(0) > 0.5).sum()),
            "line_noisy_raw": float(LRAW.mean()),
            "line_noisy_raw_clean": float(LRAW[cl].mean()) if cl.any() else None,
            "line_residual_median": float(np.nanmedian(RS)) if np.isfinite(RS).any() else None,
            "line_residual_p95": float(np.nanpercentile(RS, 95)) if np.isfinite(RS).any() else None,
            "line_residual_p99": float(np.nanpercentile(RS, 99)) if np.isfinite(RS).any() else None,
            "line_residual_max": float(np.nanmax(RS)) if np.isfinite(RS).any() else None,
            "line_residual_at": {str(t): float((RS >= t).mean()) for t in RESID_SWEEP},
            "line_noisy_at": {str(t): float((LR >= t).mean()) for t in LINE_SWEEP},
            "line_noisy_clean_at": {str(t): float((LR[cl] >= t).mean()) for t in LINE_SWEEP} if cl.any() else None,
            "clipped_at": {str(cf): float(np.array([r.clipped for r in sweep_rep[cf]])[:k].mean()) for cf in sweep},
            "clipped_clean_at": {str(cf): float(np.array([r.clipped for r in sweep_rep[cf]])[:k][cl].mean())
                                 for cf in sweep} if cl.any() else None,
        }
    # z-score output
    for key, acc in (("z_after_warmup", z), ("z_all", zall)):
        if acc["n"]:
            mu = acc["s1"] / acc["n"]
            sd = np.sqrt(np.maximum(acc["s2"] / acc["n"] - mu ** 2, 0))
            res[key] = {"samples": int(acc["n"]), "std_median": float(np.median(sd)),
                        "std_p05": float(np.percentile(sd, 5)), "std_p95": float(np.percentile(sd, 95)),
                        "abs_mean_median": float(np.median(np.abs(mu))),
                        "clamp_share": (acc["clamp"] / (acc["n"] * channels)) if clip else None}
    if z_tail:
        zt = np.concatenate(z_tail)
        q25, q75 = np.percentile(zt, [25, 75], axis=0)
        iq = (q75 - q25) / 1.3489795
        res.setdefault("z_after_warmup", {})["iqr_scale_median"] = float(np.median(iq))
        res["z_after_warmup"]["iqr_scale_p05"] = float(np.percentile(iq, 5))
        res["z_after_warmup"]["iqr_scale_p95"] = float(np.percentile(iq, 95))
        del zt, z_tail
    res["variant"] = variant
    # units
    groups = groups or {"all": np.arange(channels)}
    res["size"] = {}
    for g, ix in groups.items():
        rr = np.sqrt(raw_rms["s2"][ix] / max(raw_rms["n"], 1))
        pr = np.sqrt(pre_rms["s2"][ix] / max(pre_rms["n"], 1))
        res["size"][g] = {"raw_rms_median_file_unit": float(np.median(rr)),
                          "band_rms_median_working_unit": float(np.median(pr)),
                          "band_rms_p05": float(np.percentile(pr, 5)), "band_rms_p95": float(np.percentile(pr, 95))}
    fb, pb = sp_in.median()
    fa, pa = sp_out.median()
    o = pipe.stages
    res["line_detect_raw"] = line_detect(fb, pb)
    res["line_detect_out"] = line_detect(fa, pa) if fa[-1] > 56 else None
    res["spectrum"] = gains(fb, pb, fa, pa, opts_get(name, opts, "low_hz"), opts_get(name, opts, "high_hz"),
                            opts_get(name, opts, "line_hz"), fs_out)
    res["describe"] = [s.describe() for s in o]
    if keep:
        res["_pre"] = np.concatenate(kept_pre)
        res["_z"] = np.concatenate(kept_z)
    return res


def opts_get(name, opts, k):
    return opts.get(k, PR.PRESET_OPTIONS[name].get(k))


def chunked(x: np.ndarray, n: int):
    for i in range(0, len(x) - n + 1, n):
        yield x[i:i + n]


def corr_cols(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a = a - a.mean(0)
    b = b - b.mean(0)
    d = np.sqrt((a * a).sum(0) * (b * b).sum(0))
    return np.where(d > 0, (a * b).sum(0) / np.where(d > 0, d, 1), np.nan)


def raw_spectrum_line(x: np.ndarray, fs: float) -> dict:
    sp = Spec(fs, x.shape[1], 2.0)
    sp.add(x)
    return line_detect(*sp.median())


# --- datasets -----------------------------------------------------------------------------------------------


def kt_semg(n_runs: int, dur_s: float) -> list[dict]:
    from fidetype.adapters import kt_semg as K
    root = DATA / "raw" / "kt-semg"
    runs = [r for r in K.list_runs(root) if r.run in (2, 3, 26)][:n_runs]
    out = []
    for r in runs:
        rec = K.read_emg_csv(r.csv)
        x = rec.emg[: int(dur_s * 2000)].astype(np.float64)
        keys = K.read_keys(r.keys)
        st = K.read_start_time(r.ts)
        off = K.infer_utc_offset_from_keys(st, [k.unix_s for k in keys])
        ev = K.key_events(keys, K.start_unix(st, off), len(x) / 2000, margin_s=0.2)
        ld = raw_spectrum_line(x, 2000.0)
        line = ld["line_hz"] or 50.0
        wrong = 60.0 if line == 50.0 else 50.0
        out.append(dict(run_preset("wrist-semg", 2000.0, chunked(x, 2000), x.shape[1], {"line_hz": wrong}, 0.5,
                                   variant="wrong-line"), dataset="kt-semg", recording=f"run{r.run}", line_used=wrong))
        t = np.array([e.t for e in ev])
        t = t[t >= 70.0]  # after the 60 s warm-up (+ margin)
        for v, zo in Z_VARIANTS:
            out.append(_emg_agree(K, x, t, line, zo, v, "kt-semg", f"run{r.run}"))
    return out


def _emg_agree(K, x, t, line, zo, v, ds, rec) -> dict:
    """wrist-semg run + key-press feature agreement at times ``t`` (KT-sEMG / emg2qwerty)."""
    if True:
        res = run_preset("wrist-semg", 2000.0, chunked(x, 2000), x.shape[1], {"line_hz": line, **zo}, 0.5, keep=True,
                         variant=v)
        res["dataset"], res["recording"] = ds, rec
        res["line_used"] = line
        fr = K.standardize_run(K.window_features(x, t))
        fp = K.standardize_run(K.window_features(res.pop("_z"), t))
        fpre = K.standardize_run(K.window_features(res.pop("_pre"), t))
        res["agreement"] = {"what": "kt_semg.window_features + standardize_run at key presses after 70 s: "
                                    "file signal vs preset output", "keys": int(len(t)),
                            "corr_z_median": float(np.nanmedian(corr_cols(fr, fp))),
                            "corr_z_p05": float(np.nanpercentile(corr_cols(fr, fp), 5)),
                            "corr_prez_median": float(np.nanmedian(corr_cols(fr, fpre)))}
        if len(t) < 20:  # too few key presses after the warm-up for a correlation
            res["agreement"] = {"what": res["agreement"]["what"], "keys": int(len(t))}
        return res


def emg2qwerty(n_sess: int, dur_s: float) -> list[dict]:
    from fidetype.adapters import emg2qwerty as E
    from fidetype.adapters import kt_semg as K
    ss = E.list_sessions(DATA / "raw" / "emg2qwerty" / "extracted" / "emg2qwerty-data-2021-08")
    out, users = [], set()
    for p in ss[::37]:
        if len(users) >= n_sess:
            break
        with E.Session(p) as s:
            if s.user in users or s.duration_s < dur_s + 60:
                continue
            users.add(s.user)
            lo = int(60 * 2000)
            x = s.read_emg(lo, lo + int(dur_s * 2000)).astype(np.float64)
            kt = np.array([k.start for k in s.keystrokes])
            t = (s.sample_index(kt) - lo) / 2000.0
        t = t[(t >= 70.0) & (t <= dur_s - 0.2)]
        ld = raw_spectrum_line(x, 2000.0)
        line = ld["line_hz"] or 50.0
        rec = f"session{len(users)}"
        for v, zo in Z_VARIANTS:
            out.append(_emg_agree(K, x, t, line, zo, v, "emg2qwerty", rec))
    return out


def toronto(n_part: int, per: int) -> list[dict]:
    from fidetype.adapters import toronto_semg as T
    from fidetype.pretrained.readers import toronto_clean
    recs = T.list_recordings(DATA / "raw" / "toronto-semg" / "extracted" / "CleanData")
    parts = sorted({r.participant for r in recs}, key=lambda s: int(s[1:]))
    pick = parts[:: max(1, len(parts) // n_part)][:n_part]
    out = []
    for p in pick:
        rs = [r for r in recs if r.participant == p][:: 7][:per]
        for r in rs:
            x = T.read_rhd(r.path).amplifier_uv.T.astype(np.float64)
            x = x[: (len(x) // 2000) * 2000]
            for v, zo in Z_VARIANTS:
                res = run_preset("wrist-semg", 2000.0, chunked(x, 2000), x.shape[1], {"line_hz": 60.0, **zo}, 0.5,
                                 keep=True, variant=v)
                res["dataset"], res["recording"] = "toronto-semg", f"{p}-{len(out) // 2}"
                res["line_used"] = 60.0
                ref = toronto_clean(x.T).T.astype(np.float64)  # (N/2, C), zero phase, 1 kHz
                pre = res.pop("_pre")[::2][: len(ref)]
                zz = res.pop("_z")[::2][: len(ref)]
                w = 50  # 50 ms RMS envelope at 1 kHz
                def env(a):
                    n = (len(a) // w) * w
                    return np.sqrt((a[:n].reshape(-1, w, a.shape[1]) ** 2).mean(1))
                s0 = int(SKIP_S * 1000) // w
                er, ep, ez = env(ref)[s0:], env(pre)[s0:], env(zz)[s0:]
                gain = np.median(np.sqrt((pre[int(SKIP_S * 1000):] ** 2).mean(0)) / np.sqrt((ref[int(SKIP_S * 1000):] ** 2).mean(0)))
                res["agreement"] = {"what": "50 ms RMS envelopes: toronto_clean (zero phase) vs preset before / after the "
                                            "z-score, from 5 s", "corr_prez_median": float(np.nanmedian(corr_cols(er, ep))),
                                    "corr_z_median": float(np.nanmedian(corr_cols(er, ez))),
                                    "corr_z_p05": float(np.nanpercentile(corr_cols(er, ez), 5)),
                                    "rms_ratio_prez_median": float(gain)}
                out.append(res)
    return out


def meg(n_rec: int, dur_s: float) -> list[dict]:
    import mne
    root = DATA / "SpanishBCBL" / "MEG" / "FIF"
    subs = sorted(d for d in root.iterdir() if d.is_dir() and "__" not in d.name)
    out = []
    for sd in subs[:: max(1, len(subs) // n_rec)][:n_rec]:
        fifs = sorted(f for f in sd.rglob("*.fif") if "tapping" not in f.name.lower() and "-" not in f.stem)
        if not fifs:
            continue
        f = fifs[0]
        raw = mne.io.read_raw_fif(f, allow_maxshield=True, preload=False, verbose="ERROR")
        picks = mne.pick_types(raw.info, meg=True, exclude=[])
        types = raw.get_channel_types(picks=picks)
        units = ["T" if t == "mag" else "T/m" for t in types]
        fs = float(raw.info["sfreq"])
        bn = int(round(fs))
        t0 = int(30 * fs)
        n = min(int(dur_s * fs), raw.n_times - t0)
        n = (n // (5 * bn)) * 5 * bn

        def chunks():
            for i in range(t0, t0 + n, 5 * bn):
                yield raw.get_data(picks=picks, start=i, stop=i + 5 * bn).T.astype(np.float32)

        line = float(raw.info.get("line_freq") or 50.0)
        groups = {"mag (fT)": np.array([i for i, t in enumerate(types) if t == "mag"]),
                  "grad (fT/m)": np.array([i for i, t in enumerate(types) if t == "grad"])}
        rec = f"sub{len(out) // 2 + 1}"
        for v, zo in Z_VARIANTS:
            res = run_preset("meg", fs, chunks(), len(picks), {"unit": units, "line_hz": line, **zo}, 4.0,
                             groups=groups, variant=v)
            res["dataset"], res["recording"] = "spanishbcbl-meg", rec
            res["line_used"] = line
            res["fif_highpass_hz"] = float(raw.info["highpass"])
            res["fif_lowpass_hz"] = float(raw.info["lowpass"])
            out.append(res)
    return out


def eeg() -> list[dict]:
    from fidetype.adapters import edf, openbci_gui
    out = []
    for fn in ("S001R01.edf", "S001R04.edf"):
        r = edf.read_edf(DATA / "raw" / "p4-16" / "physionet-eegmmidb" / fn)
        x = r["signal"].astype(np.float64)
        fs = float(r["sample_rate"])
        x = x[: (len(x) // int(fs)) * int(fs)]
        unit = sorted(set(r["units"]))
        ld = raw_spectrum_line(x, fs)
        line = ld["line_hz"] or 50.0
        for name in ("eeg-research", "eeg-consumer"):
            for v, zo in Z_VARIANTS:
                res = run_preset(name, fs, chunked(x, int(fs)), x.shape[1], {"line_hz": line, "unit": unit[0], **zo},
                                 4.0, variant=v)
                res["dataset"], res["recording"] = "physionet-eegmmidb", fn.split(".")[0]
                res["line_used"], res["file_units"] = line, unit
                out.append(res)
    files = [("openbci-gui-sample", DATA / "raw" / "p4-16" / "openbci-gui-samples" / "OpenBCI_GUI-v6-blinks-jawClench-alpha.txt"),
             ("mendeley-cp586sfzrt", DATA / "raw" / "p4-18" / "mendeley-cp586sfzrt" / "OpenBCI-RAW-2026-05-07_14-48-12.txt")]
    for ds, p in files:
        r = openbci_gui.read_openbci_gui(p)
        x = np.asarray(r["signal"], dtype=np.float64)
        fs = float(r["sample_rate"])
        x = x[: min(len(x), int(180 * fs))]
        x = x[: (len(x) // int(fs)) * int(fs)]
        ld = raw_spectrum_line(x, fs)
        line = ld["line_hz"] or 50.0
        wrong = 60.0 if line == 50.0 else 50.0
        runs = [(v, {**zo}, line) for v, zo in Z_VARIANTS]
        runs += [("clip_level=rail", {"clip_level": 187500.0 * 0.999}, line), ("wrong-line", {}, wrong)]
        for v, extra, lh in runs:
            res = run_preset("eeg-consumer", fs, chunked(x, int(fs)), x.shape[1], {"line_hz": lh, "unit": "uV", **extra},
                             4.0, variant=v)
            res["dataset"], res["recording"] = ds, p.stem[:12]
            res["line_used"] = lh
            res["raw_abs_max_uv"] = float(np.abs(x).max())
            res["raw_dc_median_uv"] = float(np.median(np.abs(x.mean(0))))
            out.append(res)
    return out


def intracortical(n_sess: int) -> list[dict]:
    from fidetype.pretrained.readers import _load_mat, b2t24_normalise
    files = sorted((DATA / "raw" / "b2t24" / "extracted" / "competitionData" / "train").glob("t12.*.mat"))
    out = []
    for p in files[:: max(1, len(files) // n_sess)][:n_sess]:
        feats, _texts = _load_mat(p)
        del _texts
        ref = np.concatenate(b2t24_normalise(feats)).astype(np.float64)
        x = np.concatenate(feats).astype(np.float64)
        for v, zo in Z_VARIANTS:
            pipe = PR.preset("intracortical", 50.0, x.shape[1], **zo)
            y = np.concatenate([pipe.process(c) for c in chunked(x, 50)])
            n = len(y)
            w = int((60 + SKIP_S) * 50)
            yy, rr = y[w:], ref[w:n]
            sd = yy.std(0)
            c = corr_cols(yy, rr)
            q25, q75 = np.percentile(yy, [25, 75], axis=0)
            iq = (q75 - q25) / 1.3489795
            out.append({"preset": "intracortical", "dataset": "b2t24-t12", "recording": f"session{len(out) // 2 + 1}",
                        "variant": v,
                        "trials": len(feats), "channels": int(x.shape[1]), "duration_s": n / 50,
                        "z_after_warmup": {"std_median": float(np.median(sd)), "std_p05": float(np.percentile(sd, 5)),
                                           "std_p95": float(np.percentile(sd, 95)),
                                           "abs_mean_median": float(np.median(np.abs(yy.mean(0)))),
                                           "clamp_share": float((np.abs(yy) >= 10 - 1e-9).mean()),
                                           "iqr_scale_median": float(np.median(iq))},
                        "ref_b2t24_normalise": {"std_median": float(np.median(rr.std(0))),
                                                "clamp_share": float((np.abs(rr) >= 10 - 1e-3).mean())},
                        "agreement": {"what": "per-channel correlation with b2t24_normalise output after warm-up",
                                      "corr_median": float(np.nanmedian(c)), "corr_p05": float(np.nanpercentile(c, 5))}})
    return out


# --- aggregation --------------------------------------------------------------------------------------------


def agg(rows: list[dict]) -> dict:
    """Per (dataset, preset, variant): mean / min / max of the main numbers over the recordings."""
    keys = {}
    for r in rows:
        v = r.get("variant", "default")
        keys.setdefault((r["dataset"], r["preset"], v), []).append(r)
    out = []

    def pick(rs, path):
        vals = []
        for r in rs:
            d = r
            for p in path:
                d = d.get(p) if isinstance(d, dict) else None
                if d is None:
                    break
            if isinstance(d, (int, float)):
                vals.append(float(d))
        return {"mean": float(np.mean(vals)), "min": float(np.min(vals)), "max": float(np.max(vals))} if vals else None

    paths = {"flags." + k: ("flags", k) for k in
             ("clipped", "flat", "line_noisy", "clipped_clean", "flat_clean", "line_noisy_clean", "blocks_any",
              "line_ratio_median", "line_ratio_p95", "line_ratio_p99", "line_ratio_max", "channels_ever_flat",
              "channels_mostly_clipped", "line_noisy_raw", "line_noisy_raw_clean", "line_residual_median",
              "line_residual_p95", "line_residual_p99", "line_residual_max")}
    paths.update({f"flags.line_residual_at.{t}": ("flags", "line_residual_at", str(t)) for t in RESID_SWEEP})
    paths.update({f"{z}.{k}": (z, k) for z in ("z_after_warmup", "z_all")
                  for k in ("std_median", "std_p05", "std_p95", "abs_mean_median", "clamp_share",
                            "iqr_scale_median", "iqr_scale_p05", "iqr_scale_p95")})
    paths.update({"spectrum." + k: ("spectrum", k) for k in
                  ("passband_ripple_db", "at_low_edge_db", "at_high_edge_db", "below_band_db", "above_band_db",
                   "raw_share_below_band", "raw_share_line")})
    paths.update({"agreement." + k: ("agreement", k) for k in
                  ("corr_z_median", "corr_z_p05", "corr_prez_median", "rms_ratio_prez_median", "corr_median", "corr_p05")})
    paths.update({"line_detect_raw.prom_50_db": ("line_detect_raw", "prom_50_db"),
                  "line_detect_raw.prom_60_db": ("line_detect_raw", "prom_60_db"),
                  "line_detect_out.prom_50_db": ("line_detect_out", "prom_50_db"),
                  "line_detect_out.prom_60_db": ("line_detect_out", "prom_60_db")})
    for (ds, pr, v), rs in sorted(keys.items()):
        a = {"dataset": ds, "preset": pr, "variant": v, "recordings": len(rs),
             "seconds": float(sum(r.get("duration_s", 0) for r in rs)),
             "line_used": sorted({r.get("line_used") for r in rs if r.get("line_used")})}
        for k, p in paths.items():
            s = pick(rs, p)
            if s is not None:
                a[k] = s
        sizes = {}
        for r in rs:
            for g, d in (r.get("size") or {}).items():
                sizes.setdefault(g, []).append(d)
        a["size"] = {g: {k: float(np.median([d[k] for d in ds_])) for k in ds_[0]} for g, ds_ in sizes.items()}
        ld = [r["spectrum"].get("line_db") for r in rs if r.get("spectrum", {}).get("line_db")]
        if ld:
            m = min(len(v_) for v_ in ld)
            a["spectrum.line_db_mean"] = [float(np.mean([v_[i] for v_ in ld if v_[i] is not None])) for i in range(m)]
            a["spectrum.line_hz_checked"] = rs[0]["spectrum"]["line_hz_checked"][:m]
        out.append(a)
    return {"rows": out}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="kt,e2q,toronto,meg,eeg,icort")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--suffix", default="-v2", help="file name suffix of the local per-recording JSON (the first "
                                                     "run, before the follow-up, has no suffix)")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = {"kt": lambda: kt_semg(3, 180.0), "e2q": lambda: emg2qwerty(3, 180.0),
            "toronto": lambda: toronto(4, 2), "meg": lambda: meg(3, 150.0), "eeg": eeg,
            "icort": lambda: intracortical(3)}
    for k in a.only.split(","):
        t = time.time()
        rows = jobs[k]()
        (out / f"{k}{a.suffix}.json").write_text(json.dumps(rows, indent=1, default=float))
        print(f"{k}: {len(rows)} runs, {time.time() - t:.0f} s", flush=True)
    rows = []
    for k in jobs:
        f = out / f"{k}{a.suffix}.json"
        if f.exists():
            rows += json.loads(f.read_text())
    s = agg(rows)
    (out / f"summary{a.suffix}.json").write_text(json.dumps(s, indent=1))
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "summary.json").write_text(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
