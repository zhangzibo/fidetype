"""F7.2.17 putEMG reader (whitelist; prereg 7 G-E). Our own code, Apache-2.0.

Opens one gesture HDF5 file read-only with h5py. Reads only the `/data/table` fields `index` (two time stamps, for
the rate) and `values_block_3`, plus the column-name attribute of that field (parsed as text; never unpickled).
`values_block_3` holds 29 float64 columns in one HDF5 array field, and HDF5 cannot read part of an array field, so
the field is read in chunks and only EMG_1 ... EMG_8 (the elbow band), TRAJ_1 (the cue) and TRAJ_GT (for report
row 8 only) are kept; every other column of the chunk is dropped at once. No other field, group or attribute is
read. The run checks this file with p17_core.reader_check before any data file is opened.
"""
from __future__ import annotations

import re

import h5py
import numpy as np

KEEP = ("EMG_1", "EMG_2", "EMG_3", "EMG_4", "EMG_5", "EMG_6", "EMG_7", "EMG_8", "TRAJ_1", "TRAJ_GT")
CHUNK = 262144
NAMES = re.compile(rb"(?:\n|a)V([A-Za-z0-9_]+)\n")


def columns(t) -> list:
    """Column names of values_block_3 from the pandas kind attribute, parsed as text."""
    raw = bytes(t.attrs["values_block_3_kind"])
    return [m.decode() for m in NAMES.findall(raw)]


def read_file(path) -> dict:
    """emg (n, 8) float64 as stored, traj1 (n,), traj_gt (n,), n, rate (Hz, from the first and last time stamp),
    and the column names (for the G-E column check)."""
    with h5py.File(path, "r") as f:
        t = f["data"]["table"]
        names = columns(t)
        keep = [names.index(c) for c in KEEP]
        n = int(t.shape[0])
        ts = np.asarray(t.fields("index")[[0, n - 1]], np.float64)
        emg = np.empty((n, 8), np.float64)
        traj1 = np.empty(n, np.float64)
        traj_gt = np.empty(n, np.float64)
        for s in range(0, n, CHUNK):
            blk = t.fields("values_block_3")[s:s + CHUNK].reshape(-1, len(names))
            m = len(blk)
            emg[s:s + m] = blk[:, keep[:8]]
            traj1[s:s + m] = blk[:, keep[8]]
            traj_gt[s:s + m] = blk[:, keep[9]]
            del blk
    rate = (n - 1) / float(ts[1] - ts[0]) if n > 1 and ts[1] > ts[0] else np.nan
    return dict(emg=emg, traj1=traj1, traj_gt=traj_gt, n=n, rate=rate, names=names)
