"""Stretch counts for the F5.2.1 prereg (ErrP false alarms per hour). Never reads EEG values.

Reads, per run: the behaviour .txt (labels, through the frozen G1.1.10 `label_counts.py`), the GDF header
(sampling rate, number of samples) and the GDF `trigger:1` channel only (the script requests that one
channel; it never accesses any EEG or EOG value). Per calibration GDF: header and `trigger:1` only.

Computes, per person and session, the eligible "no error" time for the sliding evaluation of the prereg
(section 4): window 358 samples (0.70 s at 512 Hz), step 32 samples (62.5 ms), exclusion zones around error
trials and online feedback. Prints JSON (one object), then a totals line. Output is frozen by hash.

    .venv/Scripts/python.exe -I experiments/2026-12-23-firewall-errp-false-alarms/stretch_counts.py \
        > <bci-data>/derived/2026-12-23-firewall-errp-false-alarms/stretch_counts.txt
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
RAW = DATA / "raw" / "iwane2023" / "extracted" / "data"
FS = 512
WIN = 358  # round(0.70 * 512), as G1.1.10
STEP = 32  # 62.5 ms; a multiple of the decimation factor 8
PAD = 512  # 1.0 s
SMALL = 20.0


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


lc = _load("label_counts", EXP / "2026-12-21-ghost-iwane-fresh" / "label_counts.py")  # frozen trial definition


def read_trigger(path: Path) -> tuple[np.ndarray, float]:
    import mne

    raw = mne.io.read_raw_gdf(path, preload=False, verbose="ERROR")
    if raw.ch_names[32] != "trigger:1":
        raise RuntimeError(f"unexpected channel order in {path}")
    trig = np.rint(raw.get_data(picks=["trigger:1"])[0]).astype(int)
    return trig, float(raw.info["sfreq"])


def rises(b: np.ndarray) -> np.ndarray:
    return np.flatnonzero(b[1:] & ~b[:-1]) + 1


def intervals(b: np.ndarray) -> list[tuple[int, int]]:
    """[start, stop) runs where b is True."""
    d = np.diff(np.r_[0, b.astype(int), 0])
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def eligible_starts(n: int, zones: list[tuple[int, int]]) -> np.ndarray:
    """Window starts s (step STEP) with s + WIN <= n and [s, s + WIN) disjoint from every zone."""
    bad = np.zeros(n + 1, dtype=np.int64)
    for a, b in zones:
        a, b = max(a, 0), min(b, n)
        if b > a:
            bad[a] += 1
            bad[b] -= 1
    cbad = np.r_[0, np.cumsum(np.cumsum(bad)[:-1] > 0)]  # cbad[k] = bad samples in [0, k)
    s = np.arange(0, n - WIN + 1, STEP)
    return s[(cbad[s + WIN] - cbad[s]) == 0]


def run_counts(gdf: Path, trials) -> dict:
    trig, fs = read_trigger(gdf)
    assert fs == FS, fs
    n = len(trig)
    mk = rises((trig & 2) > 0)
    ok = len(mk) == len(trials)
    if not ok:
        return {"I2_ok": False, "markers": int(len(mk)), "txt_trials": len(trials)}
    b1 = (trig & 1) > 0
    ends = []
    for m in mk:
        z = np.flatnonzero(~b1[m:])
        ends.append(int(m + z[0]) if len(z) else n)
    fb = intervals((trig & 8) > 0)
    rot = np.array([t[0] for t in trials])
    err = rot != 0
    fbz = [(a, b + PAD) for a, b in fb]
    strict = fbz + [(m - PAD, e + PAD) for m, e, er in zip(mk, ends, err) if er]
    loose = fbz + [(m - PAD, m + PAD) for m, er in zip(mk, err) if er]
    out = {"I2_ok": True, "n_samples": n, "seconds": n / FS, "trials": len(mk), "errors": int(err.sum()),
           "errors_ge20": int((np.abs(rot) >= SMALL).sum()), "errors_small": int(((np.abs(rot) > 0) & (np.abs(rot) < SMALL)).sum()),
           "fb_intervals": len(fb), "fb_seconds": float(sum(b - a for a, b in fb) / FS),
           "trial_len_s_median": float(np.median((np.array(ends) - mk) / FS))}
    for name, zones in (("strict", strict), ("loose", loose), ("nofb", [(m - PAD, e + PAD) for m, e, er in zip(mk, ends, err) if er])):
        s = eligible_starts(n, zones)
        out[f"windows_{name}"] = int(len(s))
    # trial-locked correct epochs [m, m + WIN) inside the run and outside every strict zone
    s_ok = set(eligible_starts_exact(n, strict, mk[~err]))
    out["correct_epochs"] = int((~err).sum())
    out["correct_epochs_eligible"] = int(len(s_ok))
    out["error_epochs_ge20_no_fb_before_0p70"] = int(sum(
        1 for m, r in zip(mk, rot) if abs(r) >= SMALL and not any(a < m + WIN and b > m for a, b in fb)))
    return out


def eligible_starts_exact(n: int, zones: list[tuple[int, int]], starts: np.ndarray) -> list[int]:
    good = []
    for s in starts:
        if s + WIN > n:
            continue
        if any(a < s + WIN and b > s for a, b in zones):
            continue
        good.append(int(s))
    return good


def session_dirs(pid: str) -> list[Path]:
    return sorted(RAW.glob(f"{pid}_*"), key=lambda p: lc.date_key(p.name))


def main() -> int:
    people = sorted({p.name.split("_")[0] for p in RAW.glob("[ab][0-9]_*")})
    res: dict = {"constants": {"fs": FS, "win": WIN, "step": STEP, "pad": PAD}, "people": {}}
    keys = ("seconds", "trials", "errors", "fb_intervals", "fb_seconds", "windows_strict", "windows_loose", "windows_nofb",
            "correct_epochs", "correct_epochs_eligible", "error_epochs_ge20_no_fb_before_0p70")
    tot = {f"S{k}": {key: 0.0 for key in keys} for k in (1, 2, 3)}
    tot["S1cal"] = {key: 0.0 for key in keys}
    caltot = {"files": 0, "seconds": 0.0, "windows": 0}
    i2_all = True
    for pid in people:
        prow = {}
        for si, sd in enumerate(session_dirs(pid), 1):
            runs = [(t.parent, lc.run_trials(t)) for t in sorted(sd.glob("*/*.txt"))]
            runs = [(r, tr) for r, tr in runs if tr]
            rr = []
            for ri, (rd, trials) in enumerate(runs, 1):
                c = run_counts(rd / f"{rd.name}.gdf", trials)
                i2_all &= c["I2_ok"]
                c["run_index"] = ri
                c["part"] = "cal" if (si == 1 and ri > len(runs) - 2) else ("fit" if si == 1 else "test")
                rr.append(c)
            srow = {key: float(sum(c.get(key, 0) for c in rr)) for key in keys}
            srow["runs"] = len(rr)
            if si == 1:
                srow["cal"] = {key: float(sum(c.get(key, 0) for c in rr if c["part"] == "cal")) for key in keys}
                for key in keys:
                    tot["S1cal"][key] += srow["cal"][key]
            for key in keys:
                tot[f"S{si}"][key] += srow[key]
            cals = sorted(sd.glob("*_calibration/*.gdf"))
            cl = []
            for cf in cals:
                trig, fs = read_trigger(cf)
                n = len(trig)
                fbz = [(a, b + PAD) for a, b in intervals((trig & 8) > 0)]
                w = int(len(eligible_starts(n, fbz)))
                cl.append({"file": cf.name, "seconds": n / fs, "trigger_values": sorted(int(v) for v in np.unique(trig)), "windows": w})
                caltot["files"] += 1
                caltot["seconds"] += n / fs
                caltot["windows"] += w
            srow["calibration_gdf"] = cl
            srow["hours_strict"] = srow["windows_strict"] * STEP / FS / 3600
            prow[f"S{si}"] = srow
        res["people"][pid] = prow
    res["I2_all"] = bool(i2_all)
    for k, v in tot.items():
        v["hours_strict"] = v["windows_strict"] * STEP / FS / 3600
        v["hours_loose"] = v["windows_loose"] * STEP / FS / 3600
        v["hours_recorded"] = v["seconds"] / 3600
    res["totals"] = tot
    caltot["hours"] = caltot["windows"] * STEP / FS / 3600
    res["calibration_gdf_totals"] = caltot
    print(json.dumps(res, indent=1, default=float))
    print("TOTALS " + json.dumps({k: {kk: round(vv, 4) for kk, vv in v.items()} for k, v in tot.items()}) + " CAL " + json.dumps(caltot))
    return 0


if __name__ == "__main__":
    sys.exit(main())
