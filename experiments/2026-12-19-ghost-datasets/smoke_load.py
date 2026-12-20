"""Smoke load: open one recording of each local Ghost Phase 0 dataset.

Prints shape, sampling rate and channel names. Reads files only; it never
runs anything from the data folders. Data root: FIDETYPE_BCI_DATA, else
~/bci-data. Run from the repo root:

    OMP_NUM_THREADS=1 .venv/Scripts/python.exe -I \
        experiments/2026-12-19-ghost-datasets/smoke_load.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data"))) / "raw"


def rel(p: Path) -> str:
    return "<bci-data>/raw/" + p.relative_to(ROOT).as_posix()


def show_channels(names: list[str]) -> str:
    head = ", ".join(names[:8])
    return f"{len(names)} [{head}{', ...' if len(names) > 8 else ''}]"


def edf(path: Path) -> None:
    import mne

    raw = mne.io.read_raw_edf(path, preload=False, verbose="ERROR")
    data = raw.get_data(start=0, stop=min(raw.n_times, int(raw.info["sfreq"] * 2)))
    print(f"  file: {rel(path)}")
    print(f"  fs: {raw.info['sfreq']} Hz; samples: {raw.n_times} ({raw.n_times / raw.info['sfreq']:.1f} s)")
    print(f"  channels: {show_channels(raw.ch_names)}")
    eeg = [c for c in raw.ch_names if c.upper().startswith("EEG_")]
    if eeg:
        print(f"  EEG_ channels: {len(eeg)}; other channels (stimulus / state): {len(raw.ch_names) - len(eeg)}")
    print(f"  first 2 s array: {data.shape}; annotations: {len(raw.annotations)}")
    descs = sorted({str(d) for d in raw.annotations.description})
    print(f"  annotation labels: {descs[:10]}{' ...' if len(descs) > 10 else ''}")


def bigp3bci() -> None:
    files = sorted((ROOT / "bigp3bci" / "bigP3BCI-data").rglob("*.edf"))
    print(f"  edf files present: {len(files)}")
    edf(files[0])


def eegmmi() -> None:
    files = sorted((ROOT / "eegmmidb").rglob("S001R04.edf"))
    allf = list((ROOT / "eegmmidb").rglob("*.edf"))
    print(f"  edf files present: {len(allf)}")
    edf(files[0])


def bnci_013_2015() -> None:
    import scipy.io as sio

    path = ROOT / "bnci-013-2015" / "Subject01_s1.mat"
    m = sio.loadmat(path, squeeze_me=True, struct_as_record=False)
    keys = [k for k in m if not k.startswith("__")]
    print(f"  file: {rel(path)}; top-level keys: {keys}")

    def describe(name: str, obj, depth: int = 0) -> None:
        pad = "    " * (depth + 1)
        if depth > 3:
            return
        if hasattr(obj, "_fieldnames"):
            print(f"{pad}{name}: struct fields {obj._fieldnames}")
            for f in obj._fieldnames:
                describe(f, getattr(obj, f), depth + 1)
        elif isinstance(obj, np.ndarray) and obj.dtype == object:
            print(f"{pad}{name}: cell {obj.shape}")
            if obj.size:
                describe(f"{name}[0]", obj.flat[0], depth + 1)
        elif isinstance(obj, np.ndarray):
            print(f"{pad}{name}: array {obj.shape} {obj.dtype}")
        else:
            print(f"{pad}{name}: {type(obj).__name__} = {str(obj)[:80]}")

    for k in keys:
        describe(k, m[k])
    runs = np.atleast_1d(m["run"])
    h = runs[0].header
    typ = np.concatenate([np.atleast_1d(r.header.EVENT.TYP) for r in runs])
    codes, counts = np.unique(typ, return_counts=True)
    print(f"  runs: {len(runs)}; fs: {h.SampleRate} Hz; run 0 eeg: {runs[0].eeg.shape} (samples x channels)")
    print(f"  labels: {len(h.Label)} (last = {h.Label[-1]!r})")
    print(f"  event TYP codes over all runs: {dict(zip(codes.tolist(), counts.tolist()))}")


def kt_semg() -> None:
    path = ROOT / "kt-semg" / "run1.csv"
    with path.open("r", encoding="utf-8") as fh:
        header = fh.readline().rstrip("\n").split("\t")
        rows = [fh.readline().rstrip("\n").split("\t") for _ in range(4000)]
    arr = np.asarray(rows, dtype=float)
    n_rows_est = path.stat().st_size / (sum(len("\t".join(r)) + 1 for r in rows) / len(rows))
    print(f"  file: {rel(path)}")
    print("  fs: 2000 Hz (dataset paper; the adapter uses row index / 2000)")
    print(f"  columns: {len(header)} = Time + {show_channels(header[1:])}")
    print(f"  first 2 s array: {arr[:, 1:].shape}; est. rows in file: {n_rows_est:.0f} (~{n_rows_est / 2000:.0f} s)")


def main() -> int:
    sets = [
        ("bigP3BCI (Study A subset)", bigp3bci),
        ("PhysioNet EEGMMI", eegmmi),
        ("BNCI 013-2015 ErrP", bnci_013_2015),
        ("KT-sEMG", kt_semg),
    ]
    failed = 0
    for name, fn in sets:
        print(f"== {name}")
        try:
            fn()
        except Exception as exc:  # report and continue with the next set
            failed += 1
            print(f"  FAILED: {type(exc).__name__}: {exc}")
    print("== not local: EEGEyeNet (OSF download links dead), STEW (IEEE DataPort login)")
    print(f"result: {len(sets) - failed}/{len(sets)} loaded")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
