"""Smoke load: open one recording of each local Ghost Phase 0, C6 and G2 / G3 dataset.

Optional arguments select sets by a name substring, e.g. ``smoke_load.py ds009147 ATTLAPSE``.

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
    files = sorted((ROOT / "bigp3bci" / "bigP3BCI-data" / "StudyA").rglob("*.edf"))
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


def tsv_head(path: Path, n: int = 2000) -> tuple[list[str], list[list[str]], int]:
    """Header, first n rows and total row count of a tab-separated file."""
    with path.open("r", encoding="utf-8-sig") as fh:
        header = fh.readline().rstrip("\n").split("\t")
        rows, total = [], 0
        for line in fh:
            total += 1
            if len(rows) < n:
                rows.append(line.rstrip("\n").split("\t"))
    return header, rows, total


def ds006593() -> None:
    import mne

    base = ROOT / "ds006593"
    vhdrs = sorted(base.rglob("*_eeg.vhdr"))
    ets = sorted(base.rglob("*_eyetracking.tsv"))
    print(f"  subjects: {len(list(base.glob('sub-*')))}; EEG runs (.vhdr): {len(vhdrs)}; eye files: {len(ets)}")
    vhdr = vhdrs[0]
    raw = mne.io.read_raw_brainvision(vhdr, preload=False, verbose="ERROR")
    data = raw.get_data(start=0, stop=int(raw.info["sfreq"] * 2))
    print(f"  file: {rel(vhdr)}")
    print(f"  fs: {raw.info['sfreq']} Hz; samples: {raw.n_times} ({raw.n_times / raw.info['sfreq']:.1f} s)")
    print(f"  channels: {show_channels(raw.ch_names)}; first 2 s array: {data.shape}")
    ev = Path(str(vhdr).replace("_eeg.vhdr", "_events.tsv"))
    header, rows, total = tsv_head(ev, n=10**6)
    col = header.index("trial_type")
    kinds = [r[col] for r in rows]
    print(f"  events.tsv: {total} rows; target: {kinds.count('target')}; nontarget: {kinds.count('nontarget')}"
          f"; other rows (symbol shown): {total - kinds.count('target') - kinds.count('nontarget')}")
    et = ets[0]
    header, rows, total = tsv_head(et)
    ts = np.asarray([float(r[header.index("lsl_timestamp")]) for r in rows])
    rate = (len(ts) - 1) / (ts[-1] - ts[0])
    print(f"  eye file: {rel(et)}")
    print(f"  eye columns: {header}")
    print(f"  eye rows: {total}; rate from lsl_timestamp (first {len(ts)} rows): {rate:.1f} Hz")


def bigp3bci_study(study: str) -> None:
    files = sorted((ROOT / "bigp3bci" / "bigP3BCI-data" / f"Study{study}").rglob("*.edf"))
    print(f"  edf files present: {len(files)}")
    test = [f for f in files if "/Test/" in f.as_posix()]
    path = (test or files)[0]
    edf(path)
    import mne

    raw = mne.io.read_raw_edf(path, preload=False, verbose="ERROR")
    eye = [c for c in raw.ch_names if c.upper().startswith("ET") or "EYE" in c.upper() or "PUPIL" in c.upper()]
    print(f"  eye-tracker channels: {len(eye)} {eye}")
    keys = [c for c in ("SelectedTarget", "CurrentTarget", "DisplayResults", "FakeFeedback") if c in raw.ch_names]
    print(f"  selection / feedback channels present: {keys}")


def eye_bci_p300() -> None:
    import mne

    base = ROOT / "eye-bci-p300-4letter"
    zips = sorted((base / "zips").glob("S*.zip"))
    print(f"  zips present: {len(zips)} of 31")
    bdfs = sorted((base / "extracted").rglob("*.bdf"))
    if not bdfs:
        raise FileNotFoundError("no extracted .bdf yet (download still running?)")
    path = bdfs[0]
    raw = mne.io.read_raw_bdf(path, preload=False, verbose="ERROR")
    data = raw.get_data(start=0, stop=int(raw.info["sfreq"] * 2))
    print(f"  extracted BDF files (S01, no video): {len(bdfs)}")
    print(f"  file: {rel(path)}")
    print(f"  fs: {raw.info['sfreq']} Hz; samples: {raw.n_times} ({raw.n_times / raw.info['sfreq']:.1f} s)")
    print(f"  channels: {show_channels(raw.ch_names)}; first 2 s array: {data.shape}")
    for suffix in ("_sync.csv", "_tobii.csv"):
        side = path.with_name(path.stem + suffix)
        if not side.exists():
            print(f"  {suffix}: missing")
            continue
        with side.open("r", encoding="utf-8-sig", errors="replace") as fh:
            head = fh.readline().strip()
            n = sum(1 for _ in fh)
        print(f"  {side.name}: {n} rows; header: {head[:200]}")


def count_col(path: Path, *cols: str) -> dict[str, int]:
    """Counts of the joined values of the given columns in a tab-separated file."""
    header, rows, _ = tsv_head(path, n=10**7)
    idx = [header.index(c) for c in cols]
    out: dict[str, int] = {}
    for r in rows:
        key = " / ".join(r[i] for i in idx)
        out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items()))


def ds009147() -> None:
    """G2a: production effect, remember/know (OpenNeuro ds009147, CC0)."""
    import mne

    base = ROOT / "ds009147"
    vhdrs = sorted(base.glob("sub-*/eeg/*_eeg.vhdr"))
    print(f"  subjects: {len(list(base.glob('sub-*')))}; EEG recordings (.vhdr): {len(vhdrs)}")
    vhdr = base / "sub-02" / "eeg" / "sub-02_task-productioneffect_eeg.vhdr"
    raw = mne.io.read_raw_brainvision(vhdr, preload=False, verbose="ERROR")
    data = raw.get_data(start=0, stop=int(raw.info["sfreq"] * 2))
    print(f"  file: {rel(vhdr)}")
    print(f"  fs: {raw.info['sfreq']} Hz; samples: {raw.n_times} ({raw.n_times / raw.info['sfreq']:.1f} s)")
    print(f"  channels: {show_channels(raw.ch_names)}; first 2 s array: {data.shape}")
    ev = vhdr.with_name("sub-02_task-productioneffect_events.tsv")
    print(f"  trial_type counts: {count_col(ev, 'trial_type')}")
    counts = count_col(ev, "trial_type", "subsequent_memory")
    print(f"  study words by later memory: { {k: v for k, v in counts.items() if k.startswith('study')} }")


def attlapse() -> None:
    """G3: SART with thought probes, EOG (Zenodo 17314289 ATTLAPSE, CC BY 4.0)."""
    import mne

    full = ROOT / "attlapse" / "extracted" / "BIDS"
    peek = ROOT / "attlapse-peek" / "BIDS"  # P01 + all small files, read from the zip by HTTP range
    base = full if (full / "sub-P01").exists() else peek
    print(f"  source: {rel(base)}; subjects with events.tsv: {len(list(base.glob('sub-*/eeg/*_events.tsv')))}")
    eeg = base / "sub-P01" / "eeg"
    ev = eeg / "sub-P01_task-sart_events.tsv"
    print(f"  events.tsv trial_type counts: {count_col(ev, 'trial_type')}")
    beh = eeg / "sub-P01_task-sart_beh.tsv"
    # beh.tsv is not tab-separated: comma header, semicolon rows padded with commas.
    with beh.open("r", encoding="utf-8-sig") as fh:
        cols = fh.readline().strip().split(",")
        rows = [ln.split(",")[0].split(";") for ln in fh if ln.strip()]
    probe = [r for r in rows if r[cols.index("att_state_score")] not in ("0", "")]
    print(f"  beh.tsv: {len(rows)} trial rows, {len(cols)} columns; rows with a probe score: {len(probe)}")
    print(f"  beh columns: {cols}")
    bdf = eeg / "sub-P01_task-sart_eeg.bdf"
    if not bdf.exists():
        raise FileNotFoundError(f"{rel(bdf)} not local yet (download still running?)")
    raw = mne.io.read_raw_bdf(bdf, preload=False, verbose="ERROR")
    data = raw.get_data(start=0, stop=int(raw.info["sfreq"] * 2))
    print(f"  file: {rel(bdf)}")
    print(f"  fs: {raw.info['sfreq']} Hz; samples: {raw.n_times} ({raw.n_times / raw.info['sfreq']:.1f} s)")
    print(f"  channels: {show_channels(raw.ch_names)}; first 2 s array: {data.shape}")
    print(f"  non-EEG channels: {raw.ch_names[64:]}")


# Iwane et al. 2023 (Zenodo 6415455): GDF channels are unnamed (eeg:1..32). Montage from the paper
# (iScience 26:107524, methods): 16 EEG in this order is our assumption; channels 17-19 = EOG, 20-32 unused.
IWANE_EEG = ["Fz", "FC3", "FC1", "FCz", "FC2", "FC4", "C3", "C1", "Cz", "C2", "C4", "CP3", "CP1", "CPz", "CP2", "CP4"]


def iwane_txt(path: Path) -> list[float]:
    """Rotation angle (degrees, 0 = correct trial) per trial from a run's behaviour .txt.

    Columns: ms within trial, state (same bits as trigger:1), rotation (rad), cursor x, y,
    target x, y, joystick x, y. A trial starts when state bit 1 rises.
    """
    rows = [ln.split() for ln in path.read_text(encoding="ascii").splitlines() if ln.strip()]
    st = np.asarray([int(float(r[1])) for r in rows])
    ang = np.asarray([float(r[2]) for r in rows])
    starts = list(np.flatnonzero((st[1:] & 1) & ~(st[:-1] & 1)) + 1)
    if st[0] & 1:
        starts = [0] + starts
    out = []
    for i, s in enumerate(starts):
        a = ang[s : (starts[i + 1] if i + 1 < len(starts) else len(st))]
        nz = a[np.abs(a) > 1e-9]
        out.append(round(float(np.degrees(nz[0])), 1) if len(nz) else 0.0)
    return out


def iwane2023() -> None:
    """G1.1.9: cursor-rotation ErrP, 3 sessions on different days (Zenodo 6415455, CC BY 4.0). Person a1."""
    import mne

    full = ROOT / "iwane2023" / "extracted" / "data"
    peek = ROOT / "iwane2023-peek"  # a1 files + all .txt, read from the zip by HTTP range
    base = full if (full / "a1_20190403").exists() else peek
    # Folder dates are YYYYDDMM (a1_20192005 = 2019-05-20), so sort by (year, month, day).
    sessions = sorted(base.glob("a1_*"), key=lambda p: (p.name[3:7], p.name[9:11], p.name[7:9]))
    print(f"  source: {rel(base)}; a1 sessions in date order: {[p.name for p in sessions]}")
    for k, sess in enumerate(sessions, 1):
        print(f"  S{k}:", end="")
        txts = sorted(p for p in sess.glob("*/*.txt"))
        angles = [a for t in txts for a in iwane_txt(t)]
        rot = sum(1 for a in angles if a != 0)
        sizes = sorted({abs(a) for a in angles if a != 0})
        print(f"  {sess.name}: runs {len(txts)}; trials {len(angles)}; rotated {rot} ({100 * rot / max(len(angles), 1):.1f} %);"
              f" |rotation| sizes {sizes[:6]}{' ...' if len(sizes) > 6 else ''}")
    run = sessions[0] / "a1_Asynchronous_20190403141043"
    gdf = run / f"{run.name}.gdf"
    raw = mne.io.read_raw_gdf(gdf, preload=True, verbose="ERROR")
    fs = raw.info["sfreq"]
    trig = raw.get_data(picks=["trigger:1"])[0].astype(int)
    # Rotation onset (boundary crossing) = trigger:1 step 1 -> 3 (bit 2 rises); same marker on correct trials.
    onsets = np.flatnonzero(((trig[1:] & 2) > 0) & ((trig[:-1] & 2) == 0)) + 1
    angles = iwane_txt(run / f"{run.name}.txt")
    print(f"  file: {rel(gdf)}")
    print(f"  fs: {fs} Hz; samples: {raw.n_times} ({raw.n_times / fs:.1f} s); channels: {show_channels(raw.ch_names)}")
    print(f"  GDF physical unit field: '?' (values look like uV; MNE reads them as V)")
    print(f"  trigger:1 values: {dict(zip(*[x.tolist() for x in np.unique(trig, return_counts=True)]))}")
    print(f"  rotation-onset markers: {len(onsets)}; txt trials: {len(angles)}; rotated: {sum(a != 0 for a in angles)}")
    eeg = raw.get_data(picks=list(range(16)))
    print(f"  EEG 1-16 as {IWANE_EEG[:4]}...; array {eeg.shape}; EOG = channels 17-19")


def main() -> int:
    sets = [
        ("bigP3BCI (Study A subset)", bigp3bci),
        ("PhysioNet EEGMMI", eegmmi),
        ("BNCI 013-2015 ErrP", bnci_013_2015),
        ("KT-sEMG", kt_semg),
        ("OpenNeuro ds006593 (cBCI Matrix Multimodal)", ds006593),
        ("bigP3BCI Study H (eye tracker)", lambda: bigp3bci_study("H")),
        ("bigP3BCI Study C (ErrP)", lambda: bigp3bci_study("C")),
        ("Eye-BCI P300 Speller 4-letter (S01)", eye_bci_p300),
        ("OpenNeuro ds009147 (production effect, remember/know; G2a)", ds009147),
        ("ATTLAPSE SART + thought probes (P01; G3)", attlapse),
        ("Iwane 2023 cursor-rotation ErrP (a1; G1.1.9)", iwane2023),
    ]
    only = sys.argv[1:]
    if only:
        sets = [s for s in sets if any(o.lower() in s[0].lower() for o in only)]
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
