"""POST-HOC diagnostic for Stage 3 (not pre-registered; it does not change the verdict).

Question: are the flash onsets of the parser (``_sync.csv`` ``Cues`` times, amendment
2026-12-20) aligned with the EEG samples of the BDF? Test: a target-minus-non-target
t-value of the mean parietal signal (Pz, CPz, POz, Cz, P3, P4; 0.5-10 Hz) in
[0.25, 0.55] s after onset, with all onsets shifted by a common lag from -8 to +8 s
(25 ms steps). A P300 should peak near lag 0 if the alignment is right.

This uses labels, so a lag found here is NOT a valid alignment rule for the primary
analysis. It only tests whether the parser's onsets are plausible.

Writes group numbers only to results/diagnostics_stage3.json. Raw members are copied
to a temporary folder under <bci-data>/derived/2026-12-20-ghost-deciding/ and deleted.

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-20-ghost-deciding/diagnostics_stage3.py
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("c6run", HERE / "run.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)  # reuse helpers; run.main() is not called

LAGS = np.arange(-8000, 8001, 25)
PAR = ("Pz", "CPz", "POz", "Cz", "P3", "P4")


def session_t(zpath: Path, members: dict) -> np.ndarray | None:
    import mne

    tmp = Path(tempfile.mkdtemp(prefix="diag3_tmp_", dir=R.DERIVED))
    try:
        with zipfile.ZipFile(zpath) as zf:
            for k, name in (("bdf", "x.bdf"), ("sync", "x_sync.csv")):
                with zf.open(members[k]) as src, (tmp / name).open("wb") as out:
                    shutil.copyfileobj(src, out, 1 << 20)
        sy = R._eb_sync(tmp / "x_sync.csv")
        raw = mne.io.read_raw_bdf(tmp / "x.bdf", preload=True, verbose="ERROR")
        fs = float(raw.info["sfreq"])
        ch = list(raw.ch_names)
        x = raw.get_data(picks=[ch.index(c) for c in PAR]) * 1e6
        del raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not sy["trials"] or fs != 1000.0:
        return None
    sos = signal.butter(4, [0.5, 10.0], btype="bandpass", fs=fs, output="sos")
    par = signal.sosfiltfilt(sos, x.mean(0))
    on = np.array([int(round(t * fs)) - 1 for tr in sy["trials"] for t, _ in tr["fl"]])
    y = np.array([tr["tgt"] in g for tr in sy["trials"] for _, g in tr["fl"]])
    out = np.full(len(LAGS), np.nan)
    for i, lag in enumerate(LAGS):
        s = on + lag
        ok = (s > 100) & (s + 600 < len(par))
        if ok.sum() < 0.8 * len(s) or y[ok].all() or not y[ok].any():
            continue
        m = par[s[ok][:, None] + np.arange(250, 550)].mean(1) - par[s[ok][:, None] + np.arange(-100, 0)].mean(1)
        yy = y[ok]
        out[i] = (m[yy].mean() - m[~yy].mean()) / np.sqrt(m[yy].var() / yy.sum() + m[~yy].var() / (~yy).sum())
    return out


def main() -> int:
    R.DERIVED.mkdir(parents=True, exist_ok=True)
    T = []
    for z in sorted(R.EB_DIR.glob("S*.zip")):
        with zipfile.ZipFile(z) as zf:
            sess = R._eb_members(zf)
        for name, m in sess:
            t = session_t(z, m)
            if t is not None and np.isfinite(t).any():
                T.append(t)
                R.log(f"diag3: {z.stem}/{name} t@0 {t[LAGS == 0][0]:.2f} best lag {int(LAGS[np.nanargmax(t)])} ms")
    T = np.asarray(T)
    pooled = np.nansum(T, 0) / np.sqrt(np.sum(np.isfinite(T), 0))
    best = np.nanargmax(T, axis=1)
    near = np.abs(LAGS[best] - (-3950)) <= 250
    i0 = int(np.flatnonzero(LAGS == 0)[0])
    top = np.argsort(-pooled)[:5]
    out = {
        "note": "POST-HOC, label-using alignment check; not a valid alignment rule for the primary analysis",
        "n_sessions": int(len(T)),
        "window": "mean Pz/CPz/POz/Cz/P3/P4, 0.5-10 Hz, [0.25, 0.55] s minus [-0.1, 0] s; target minus non-target t",
        "lags_ms": [int(LAGS[0]), int(LAGS[-1]), 25],
        "pooled_t_at_lag0": float(pooled[i0]),
        "pooled_top_lags": [{"lag_ms": int(LAGS[i]), "pooled_t": float(pooled[i])} for i in top],
        "median_session_t_at_lag0": float(np.nanmedian(T[:, i0])),
        "median_session_t_at_pooled_best": float(np.nanmedian(T[:, top[0]])),
        "n_sessions_best_lag_within_250ms_of_-3950": int(near.sum()),
        "n_sessions_t_gt_3_at_pooled_best": int(np.sum(T[:, top[0]] > 3)),
        "n_sessions_t_gt_3_at_lag0": int(np.sum(T[:, i0] > 3)),
    }
    p = HERE / "results" / "diagnostics_stage3.json"
    p.write_text(json.dumps(out, indent=2), encoding="utf-8", newline="\n")
    R.log(f"wrote {p.name}: pooled t at 0 = {out['pooled_t_at_lag0']:.2f}; best {out['pooled_top_lags'][0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
