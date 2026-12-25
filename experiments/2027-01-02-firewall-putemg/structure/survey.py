"""Structure survey of the 264 putEMG gesture HDF5 files (F7.2.17, before the prereg freeze).

Opens each file read-only with h5py. Reads only:
- the table row count and the `index` field (time stamps, seconds) for the rate;
- the two label columns TRAJ_1 (the cue shown) and TRAJ_GT (the ground-truth label) for label and repetition counts;
- the category names of the `type` and `trajectory` columns;
- the person number and the date in the FILE NAME, only to group the files into people and to order each person's two
  sessions (the date itself is never printed or written; only the session gap in whole days is kept, as an aggregate).

The label columns share one HDF5 array field (`values_block_3`, 29 float64) with the 24 EMG columns. HDF5 cannot read
part of an array field, so the script reads that field in chunks and keeps only columns TRAJ_1 and TRAJ_GT. No EMG value
is printed, stored, summarised or used. The `subject`, `date_time` and `VIDEO_STAMP` columns are never used.

Writes aggregates only (no person number, no date, no per-file row) to the output path.
Usage (repo root): .venv/Scripts/python.exe -I experiments/2027-01-02-firewall-putemg/structure/survey.py <raw dir> <out.json>
"""
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import h5py
import numpy as np

NAME = re.compile(r"^emg_gestures-(\d+)-(repeats_long|repeats_short|sequential)-(\d{4})-(\d{2})-(\d{2})-[\d-]+\.hdf5$")
CHUNK = 262144


def cols(t) -> list[str]:
    """Column names from the pandas kind attribute, parsed as text (never unpickled)."""
    raw = bytes(t.attrs["values_block_3_kind"])
    return [m.decode() for m in re.findall(rb"(?:\n|a)V([A-Za-z0-9_]+)\n", raw)]


def runs(lab: np.ndarray) -> list[tuple[float, int]]:
    """(label, length) of each run of equal values."""
    if lab.size == 0:
        return []
    cut = np.flatnonzero(np.diff(lab)) + 1
    st = np.r_[0, cut]
    ln = np.diff(np.r_[st, lab.size])
    return list(zip(lab[st].tolist(), ln.tolist()))


def one(path: Path) -> dict:
    with h5py.File(path, "r") as f:
        t = f["data"]["table"]
        names = cols(t)
        i1, ig = names.index("TRAJ_1"), names.index("TRAJ_GT")
        n = int(t.shape[0])
        idx = t.fields("index")[[0, 1, n - 1]]
        traj1, gt = np.empty(n), np.empty(n)
        for s in range(0, n, CHUNK):
            blk = t.fields("values_block_3")[s:s + CHUNK].reshape(-1, len(names))
            traj1[s:s + len(blk)] = blk[:, i1]
            gt[s:s + len(blk)] = blk[:, ig]
            del blk
        cats = {}
        for b, c in (("values_block_0", "type"), ("values_block_1", "trajectory")):
            m = f["data"]["meta"][b]["meta"]["table"]
            cats[c] = sorted(v.decode() for v in m.fields("values")[:])
        emg = [c for c in names if c.startswith("EMG_")]
    dt = float(idx[1] - idx[0])
    return dict(n=n, rate=(n - 1) / float(idx[2] - idx[0]), dt=dt, n_emg=len(emg), emg_names=emg,
                columns=names, cats=cats, gt=runs(gt), traj1=runs(traj1),
                gt_values=sorted(set(np.unique(gt).tolist())), traj1_values=sorted(set(np.unique(traj1).tolist())))


def main() -> None:
    root, outp = Path(sys.argv[1]), Path(sys.argv[2])
    files = sorted(p for p in root.iterdir() if p.suffix == ".hdf5")
    people = defaultdict(lambda: defaultdict(dict))
    for p in files:
        m = NAME.match(p.name)
        if not m:
            raise SystemExit("unexpected file name pattern")
        people[m.group(1)][date(int(m.group(3)), int(m.group(4)), int(m.group(5)))][m.group(2)] = p
    agg = dict(files=len(files), people=len(people), sessions_per_person=Counter(), trajectories_per_session=Counter())
    gaps = []
    per = defaultdict(list)                  # (trajectory, session) -> list of per-file summaries (aggregated below)
    rates, dts, nemg, colsets, catsets = Counter(), Counter(), Counter(), Counter(), Counter()
    for pid in sorted(people):
        ds = sorted(people[pid])
        agg["sessions_per_person"][len(ds)] += 1
        if len(ds) == 2:
            gaps.append((ds[1] - ds[0]).days)
        for si, d in enumerate(ds, start=1):
            agg["trajectories_per_session"][len(people[pid][d])] += 1
            for traj, p in people[pid][d].items():
                r = one(p)
                rates[round(r["rate"], 1)] += 1
                dts[round(r["dt"], 9)] += 1
                nemg[r["n_emg"]] += 1
                colsets[tuple(r["columns"])] += 1
                catsets[json.dumps(r["cats"], sort_keys=True)] += 1
                per[(traj, si)].append(r)
        print(f"people done: {sum(agg['sessions_per_person'].values())}", flush=True)
    out = dict(card="F7.2.17 putEMG structure survey (aggregates only)", files=agg["files"], people=agg["people"],
               sessions_per_person={str(k): v for k, v in agg["sessions_per_person"].items()},
               trajectories_per_session={str(k): v for k, v in agg["trajectories_per_session"].items()},
               session_gap_days=dict(min=min(gaps), median=float(np.median(gaps)), max=max(gaps), n=len(gaps)),
               rate_hz={str(k): v for k, v in rates.items()}, sample_step_s={str(k): v for k, v in dts.items()},
               emg_channels={str(k): v for k, v in nemg.items()},
               column_sets=len(colsets), columns=list(next(iter(colsets))),
               category_sets=len(catsets), categories=json.loads(next(iter(catsets))), sets={})
    for (traj, si), rs in sorted(per.items()):
        secs = [r["n"] / r["rate"] for r in rs]
        gtv = sorted({v for r in rs for v in r["gt_values"]})
        t1v = sorted({v for r in rs for v in r["traj1_values"]})
        rep = {}
        for lab in gtv:
            k = [sum(1 for v, _ in r["gt"] if v == lab) for r in rs]
            ln = [l / r["rate"] for r in rs for v, l in r["gt"] if v == lab]
            rep[str(lab)] = dict(runs_per_file_min=min(k), runs_per_file_median=float(np.median(k)),
                                 runs_per_file_max=max(k), run_s_median=round(float(np.median(ln)), 3) if ln else None,
                                 run_s_min=round(min(ln), 3) if ln else None, run_s_max=round(max(ln), 3) if ln else None)
        cue = {}
        for lab in t1v:
            k = [sum(1 for v, _ in r["traj1"] if v == lab) for r in rs]
            ln = [l / r["rate"] for r in rs for v, l in r["traj1"] if v == lab]
            cue[str(lab)] = dict(runs_per_file_min=min(k), runs_per_file_median=float(np.median(k)),
                                 runs_per_file_max=max(k), run_s_median=round(float(np.median(ln)), 3))
        out["sets"][f"{traj}|session{si}"] = dict(files=len(rs), duration_s_min=round(min(secs), 1),
                                                  duration_s_median=round(float(np.median(secs)), 1),
                                                  duration_s_max=round(max(secs), 1), TRAJ_GT=rep, TRAJ_1=cue)
    outp.write_text(json.dumps(out, indent=1, sort_keys=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "sets"}, indent=1))


if __name__ == "__main__":
    main()
