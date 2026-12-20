"""POST-HOC diagnostics for Stage 1 (not pre-registered; they do not change any verdict).

Question: does the Stage 1 ErrP EEG block carry any error information at all?
Uses the cached features of run.py (<bci-data>/derived/2026-12-20-ghost-deciding/stage1_features.npz).
Writes aggregate numbers only to results/diagnostics.json.

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-20-ghost-deciding/diagnostics.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("c6run", HERE / "run.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)  # reuse helpers; run.main() is not called


def lopo_block_auc(X, y, person) -> dict:
    """Block alone: LDA fitted on the other people, AUC per test person, plus the pooled z-scored score AUC."""
    per, pooled_s = [], np.empty(len(y))
    for t in np.unique(person):
        tr, te = person != t, person == t
        s = R.lda_scores(X[tr], y[tr], [X[te]])[0]
        pooled_s[te] = (s - s.mean()) / (s.std() + 1e-12)
        if 0 < y[te].sum() < te.sum():
            per.append(R.auc(s, y[te]))
    return {"pooled_auc": R.auc(pooled_s, y), "mean_person_auc": float(np.mean(per)), "n_people": len(per)}


def within_block_auc(X, y, person, min_err=8) -> dict:
    """Block alone: 5-fold CV inside each person with >= min_err errors (folds by row order)."""
    out = []
    for t in np.unique(person):
        m = np.flatnonzero(person == t)
        if y[m].sum() < min_err:
            continue
        fold = np.arange(len(m)) % 5
        s = np.empty(len(m))
        for k in range(5):
            tr, te = m[fold != k], m[fold == k]
            s[fold == k] = R.lda_scores(X[tr], y[tr], [X[te]])[0]
        out.append(R.auc(s, y[m]))
    return {"mean_person_auc": float(np.mean(out)) if out else float("nan"), "n_people": len(out),
            "person_aucs": [round(a, 3) for a in out]}


def diff_wave(X, y, person, chans, n_bins=8) -> dict:
    """Per person mean(error) - mean(correct) of each bin feature; t over people (people with >= 3 errors)."""
    d = []
    for t in np.unique(person):
        m = person == t
        if y[m].sum() < 3:
            continue
        d.append(X[m & (y == 1)].mean(0) - X[m & (y == 0)].mean(0))
    d = np.asarray(d)
    t = d.mean(0) / (d.std(0, ddof=1) / np.sqrt(len(d)) + 1e-12)
    out = {}
    for ci, c in enumerate(chans):
        out[c] = [round(float(v), 2) for v in t[ci * n_bins:(ci + 1) * n_bins]]
    return {"n_people": len(d), "t_by_100ms_bin": out, "max_abs_t": round(float(np.abs(t).max()), 2)}


ANCHOR_OFFSETS = (-0.5, 0.0, 0.35, 0.6875, 1.0, 1.5, 2.0)


def anchor_scan() -> dict:
    """EEG-only (ErrP channels, 1-10 Hz, 0.8 s, 8 bins) AUC with the window start at DisplayResults edge + offset."""
    feats = {o: [] for o in ANCHOR_OFFSETS}
    ys, ps = [], []
    for pi, subj in enumerate(sorted(p for p in R.H_DIR.glob("H_*") if p.is_dir())):
        for f in sorted(subj.glob("SE001/Test/*/*.edf")):
            run, sig, lab, fs = R._read_h(f)
            n = int(round(0.8 * fs))
            G = lambda nm: sig[:, lab.index(nm)].astype(float)
            st, ct = G("SelectedTarget"), G("CurrentTarget")
            ef = R._eeg_filtered(run, 1.0, 10.0, fs)
            names = [c[4:] if c.startswith("EEG_") else c for c in run.channel_names]
            idx = [names.index(c) for c in R.ERRP_CH]
            for o in R._rising(G("DisplayResults")):
                nxt = np.flatnonzero(np.diff(st[o:]) != 0)
                if not len(nxt):
                    continue
                t_fb = o + int(nxt[0]) + 1
                starts = [o + int(round(off * fs)) for off in ANCHOR_OFFSETS]
                if min(starts) < 0 or max(starts) + n > len(st) or t_fb - n < 0 or t_fb + n > len(st):
                    continue
                for off, s0 in zip(ANCHOR_OFFSETS, starts):
                    feats[off].append(R.bin_features(ef[idx, s0:s0 + n], fs, (0.0, 0.8), 8)[0])
                ys.append(int(int(round(st[t_fb])) != int(round(ct[o - 1]))))
                ps.append(pi)
    y, person = np.asarray(ys), np.asarray(ps)
    out = {}
    for off in ANCHOR_OFFSETS:
        X = np.asarray(feats[off])
        Xz = np.empty_like(X)
        for t in np.unique(person):
            Xz[person == t] = R.zfill(X[person == t])
        out[f"{off:+.4f}s"] = {"lopo_pooled_auc": round(lopo_block_auc(Xz, y, person)["pooled_auc"], 4),
                               "within_person_mean_auc": round(within_block_auc(Xz, y, person)["mean_person_auc"], 4)}
    return {"n_rows": int(len(y)), "n_errors": int(y.sum()), "by_offset_from_DisplayResults_edge": out}


def stage2_fixed_lag(lag: float) -> dict:
    """Stage 2 on all people, with one fixed eye-to-EEG lag (the median verified lag) instead of the per-person check."""
    R.DERIVED = R.DERIVED / "posthoc-fixed-lag"
    R.DERIVED.mkdir(parents=True, exist_ok=True)
    R.sync_check = lambda *a, **k: {"lag": lag, "r": float("nan"), "lag_h1": lag, "lag_h2": lag, "pass": True}
    res = R.stage2(rebuild=False)
    keep = ("n_people_used", "n_flashes", "n_targets", "contrasts", "verdict")
    out = {k: res[k] for k in keep}
    out["models_auc"] = {m: res["models"][m]["auc"] for m in R.MODELS}
    out["lag_s"] = lag
    return out


def main() -> int:
    if "--stage2-fixed-lag" in sys.argv:
        agg = json.loads((HERE / "results" / "aggregate.json").read_text(encoding="utf-8"))
        lag = agg["stage2_targets_ds006593"]["sync"]["lag_median_s"]
        path = HERE / "results" / "diagnostics.json"
        d = json.loads(path.read_text(encoding="utf-8"))
        d["stage2_all_people_fixed_lag"] = stage2_fixed_lag(lag)
        path.write_text(json.dumps(d, indent=2), encoding="utf-8", newline="\n")
        print(json.dumps(d["stage2_all_people_fixed_lag"], indent=1))
        return 0
    z = np.load(R.DERIVED / "stage1_features.npz")
    y, person = z["y"].astype(int), z["person"].astype(int)
    out = {"note": "POST-HOC diagnostics, not pre-registered; verdicts in aggregate.json are unchanged."}
    for blk in ("eeg", "pre", "art"):
        X = z[blk]
        out[blk] = {"lopo": lopo_block_auc(X, y, person), "within_person": within_block_auc(X, y, person)}
    out["eeg"]["diff_wave_post_feedback"] = diff_wave(z["eeg"], y, person, R.ERRP_CH)
    out["pre"]["diff_wave_pre_feedback"] = diff_wave(z["pre"], y, person, R.ERRP_CH)
    # B alone (no machine features) for scale
    out["B_only_lopo_lda"] = lopo_block_auc(z["B"], y, person)
    out["anchor_scan"] = anchor_scan()
    (HERE / "results" / "diagnostics.json").write_text(json.dumps(out, indent=2), encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
