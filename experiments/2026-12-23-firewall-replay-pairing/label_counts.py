"""Card F2.2.2: pool sizes for the replay pairing prereg (labels only).

Reads only the label arrays (person, session, run, rot) of the parent epoch cache
<bci-data>/derived/2026-12-21-ghost-iwane-fresh/epochs_cache.npz. It never loads the "x" array
(EEG) and never scores an epoch. Output: <bci-data>/derived/2026-12-23-firewall-replay-pairing/label_counts.txt.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-23-firewall-replay-pairing/label_counts.py
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
CACHE = DATA / "derived" / "2026-12-21-ghost-iwane-fresh" / "epochs_cache.npz"
OUT = DATA / "derived" / "2026-12-23-firewall-replay-pairing"
MASTERS = {f"r{i}": 2026122300 + i for i in range(5)}
COND = {"clean": 0, "drift": 1, "xperson": 2}
SMALL = 20.0


def gen(purpose: str, master: int, key: tuple[int, ...] = ()) -> np.random.Generator:
    """Harness seed table 2.4: SHA-256 of 'fidetype.f2.v1|<purpose>|<master>', leading 8 bytes, PCG64."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    ss = np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)
    return np.random.Generator(np.random.PCG64(ss))


def clean_cal_runs(master: int, p: int, runs: np.ndarray) -> np.ndarray:
    """Clean condition: half A (calibration) = 5 of the 10 S2 runs, by seed; half B (test) = the other 5."""
    perm = gen("split_errp", master, (COND["clean"], p)).permutation(len(runs))
    return np.sort(runs[perm[: len(runs) // 2]])


def main() -> int:
    z = np.load(CACHE, allow_pickle=False)
    P, S, R, rot = z["person"], z["session"], z["run"], z["rot"]
    y = (rot != 0).astype(int)
    ar = np.abs(rot)
    out: dict = {"sessions": {}, "per_person": {}, "pools": {}}
    for s in (1, 2, 3):
        m = S == s
        out["sessions"][f"S{s}"] = {"trials": int(m.sum()), "errors": int(y[m].sum()),
                                    "errors_ge20": int((m & (ar >= SMALL)).sum()), "errors_3_17": int((m & (ar > 0) & (ar < SMALL)).sum())}
    for p in range(16):
        d = {}
        for s in (2, 3):
            m = (P == p) & (S == s)
            d[f"S{s}"] = {"trials": int(m.sum()), "errors": int(y[m].sum()), "errors_ge20": int((m & (ar >= SMALL)).sum()),
                          "runs": int(len(np.unique(R[m])))}
        out["per_person"][p] = d
    for rk, master in MASTERS.items():
        pr = {}
        for p in range(16):
            s2 = (P == p) & (S == 2)
            runs = np.unique(R[s2])
            cal = clean_cal_runs(master, p, runs)
            inA = s2 & np.isin(R, cal)
            inB = s2 & ~np.isin(R, cal)
            s3 = (P == p) & (S == 3) & ((ar == 0) | (ar >= SMALL))
            pr[p] = {"clean_cal": [int(inA.sum()), int(y[inA].sum())], "clean_test": [int(inB.sum()), int(y[inB].sum())],
                     "clean_cal_runs": cal.tolist(),
                     "drift_cal": [int(s2.sum()), int(y[s2].sum())], "drift_test": [int(s3.sum()), int(y[s3].sum())]}
        out["pools"][rk] = pr
    mins = {}
    for c in ("clean_test", "drift_test"):
        mins[c] = {"min_errors": min(v[p][c][1] for v in out["pools"].values() for p in v),
                   "min_correct": min(v[p][c][0] - v[p][c][1] for v in out["pools"].values() for p in v)}
    out["min_over_people_and_replicates"] = mins
    OUT.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(out, indent=1)
    (OUT / "label_counts.txt").write_text(txt, encoding="utf-8")
    print(json.dumps({"sessions": out["sessions"], "min": mins}, indent=1))
    print("sha256", hashlib.sha256(txt.encode("utf-8")).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
