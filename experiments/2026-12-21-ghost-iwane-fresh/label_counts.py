"""Label-only counts for the Iwane fresh-test prereg (G1.1.10 / G1.1.11).

Reads only the per-run behaviour .txt files (state column + rotation angle). Never reads EEG.
Prints, per person: S1 fit / calibration sizes, and for S2 and S3 the top-up set T (first 20 %)
and the scoring set R (last 60 %) with error counts; plus decoder-feedback timing (state bit 8)
relative to the marker (state bit 2 rise). Data root: FIDETYPE_BCI_DATA, else ~/bci-data.

    .venv/Scripts/python.exe -I experiments/2026-12-21-ghost-iwane-fresh/label_counts.py
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np

RAW = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data"))) / "raw"
TOP, R_START, SMALL = 0.20, 0.40, 20.0


def base() -> Path:
    full = RAW / "iwane2023" / "extracted" / "data"
    return full if (full / "a1_20190403").exists() else RAW / "iwane2023-peek"


def date_key(name: str) -> tuple[str, str, str]:
    d = name.split("_")[1]  # YYYYDDMM
    return d[:4], d[6:8], d[4:6]


def run_trials(txt: Path) -> list[tuple[float, float | None, bool]]:
    """Per trial: (rotation deg, feedback onset ms after marker or None, flag before marker)."""
    rows = [ln.split() for ln in txt.read_text(encoding="ascii").splitlines() if ln.strip()]
    t = np.asarray([float(r[0]) for r in rows])
    st = np.asarray([int(float(r[1])) for r in rows])
    ang = np.asarray([float(r[2]) for r in rows])
    starts = list(np.flatnonzero((st[1:] & 1) & ~(st[:-1] & 1)) + 1)
    if st[0] & 1:
        starts = [0] + starts
    out = []
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else len(st)
        seg = st[s:e]
        if not np.any(seg & 2):
            continue  # no marker in this trial; the run loader must skip it too
        k3 = int(np.flatnonzero(seg & 2)[0])
        a = ang[s:e]
        nz = a[np.abs(a) > 1e-9]
        rot = round(float(np.degrees(nz[0])), 1) if len(nz) else 0.0
        k8 = np.flatnonzero(seg & 8)
        fb = None if not len(k8) or k8[0] < k3 else float(t[s + k8[0]] - t[s + k3])
        out.append((rot, fb, bool(len(k8) and k8[0] < k3)))
    return out


def sessions(pid: str, b: Path) -> list[list[list[tuple[float, float | None, bool]]]]:
    out = []
    for sd in sorted(b.glob(f"{pid}_*"), key=lambda p: date_key(p.name)):
        runs = [run_trials(t) for t in sorted(sd.glob("*/*.txt"))]
        out.append([r for r in runs if r])  # drop runs with 0 trials
    return out


def main() -> int:
    b = base()
    people = sorted({p.name.split("_")[0] for p in b.glob("[ab][0-9]_*")})
    res, fb_all = {}, {"S2": [], "S3": []}
    for pid in people:
        s1, s2, s3 = sessions(pid, b)
        fit = [x for r in s1[:-2] for x in r]
        cal = [x for r in s1[-2:] for x in r]
        row = {"S1_runs": len(s1), "fit": [len(fit), sum(x[0] != 0 for x in fit)],
               "cal": [len(cal), sum(x[0] != 0 for x in cal)]}
        for name, ss in (("S2", s2), ("S3", s3)):
            tr = [x for r in ss for x in r]
            if name == "S3":
                tr = [x for x in tr if x[0] == 0 or abs(x[0]) >= SMALL]
            n = len(tr)
            t_end, r0 = math.ceil(TOP * n), math.ceil(R_START * n)
            T, R = tr[:t_end], tr[r0:]
            row[name] = {"n": n, "T": [len(T), sum(x[0] != 0 for x in T)], "R": [len(R), sum(x[0] != 0 for x in R)],
                         "R_fb_lt_700ms": sum(x[1] is not None and x[1] < 700 for x in R),
                         "R_fb_lt_800ms": sum(x[1] is not None and x[1] < 800 for x in R),
                         "R_fb_before_marker": sum(x[2] for x in R)}
            fb_all[name] += [(x[0] != 0, x[1]) for x in R if x[1] is not None]
        res[pid] = row
    print(json.dumps(res, indent=1, default=int))
    for name in ("S2", "S3"):
        tot = {k: sum(res[p][name][k][i] for p in people) for k in ("T", "R") for i in (0,)}
        err = {k: sum(res[p][name][k][1] for p in people) for k in ("T", "R")}
        print(name, "T", tot["T"], err["T"], "R", tot["R"], err["R"],
              "R fb<700", sum(res[p][name]["R_fb_lt_700ms"] for p in people),
              "fb<800", sum(res[p][name]["R_fb_lt_800ms"] for p in people),
              "fb before marker", sum(res[p][name]["R_fb_before_marker"] for p in people))
    print("fit", sum(res[p]["fit"][0] for p in people), sum(res[p]["fit"][1] for p in people),
          "cal", sum(res[p]["cal"][0] for p in people), sum(res[p]["cal"][1] for p in people))
    return 0


if __name__ == "__main__":
    sys.exit(main())
