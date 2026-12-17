"""Fixed-chunk causal MEG regression. See meg-prefix-protocol.md."""
from __future__ import annotations

import argparse
import json
import os
import warnings
from collections import Counter
from dataclasses import fields
from pathlib import Path

if __name__ == "__main__":
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["HIP_VISIBLE_DEVICES"] = os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import numpy as np

from fidetype.signal import preset


def require(ok):
    if not ok:
        raise ValueError("incomplete MEG check")


def exact(value):
    """Freeze an array or nested flag field without rounding."""
    if isinstance(value, np.ndarray):
        require(np.isfinite(value).all())
        return value.shape, value.dtype.str, value.tobytes()
    if isinstance(value, dict):
        return {k: exact(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value), tuple(map(exact, value))
    if isinstance(value, (float, np.floating)):
        require(np.isfinite(value))
    return type(value), value


def replay(x, fs, units, line):
    pipe = preset("meg", fs, len(units), unit=units, line_hz=line)
    require(pipe.fs_out == 100 and pipe.src_index(299) < 3 * fs <= pipe.src_index(300))
    outputs, flags = [], []
    for start in (0, 2 * fs):
        y = pipe.process(x[start:start + 2 * fs].copy())
        require(y.shape == (200, len(units)))
        outputs.extend(map(exact, y))
        reports = pipe.flags()
        require(len(reports) == 2)
        for i, report in enumerate(reports):
            require(report.start == start + i * fs and report.n == fs and not report.partial)
            flags.append({f.name: exact(getattr(report, f.name)) for f in fields(report)})
    return outputs, flags


def compare(x, fs, units, line):
    require(fs in (1000, 2048) and x.shape == (4 * fs, len(units)))
    require(np.isfinite(x).all() and np.any(x[3 * fs:]))
    real, reports = replay(x, fs, units, line)
    changed = x.copy()
    changed[3 * fs:] = 0
    other, controls = replay(changed, fs, units, line)
    rows = [a != b for a, b in zip(real, other, strict=True)]
    flags = [a != b for a, b in zip(reports, controls, strict=True)]
    return Counter(pairs=1, prefix_rows=len(rows[:300]), prefix_reports=len(flags[:3]),
                   prefix_rows_changed=sum(rows[:300]), prefix_reports_changed=sum(flags[:3]),
                   tail_rows_changed=sum(rows[300:]), tail_reports_changed=sum(flags[3:]))


def selected(root):
    dirs = sorted(d for d in root.iterdir() if d.is_dir() and "__" not in d.name)
    chosen = dirs[::max(1, len(dirs) // 3)][:3]
    require(len(chosen) == 3)
    for folder in chosen:
        files = sorted(f for f in folder.rglob("*.fif") if "tapping" not in f.name.lower() and "-" not in f.stem)
        require(bool(files))
        yield files[0]


def measure(path, mne):
    with mne.io.read_raw_fif(path, allow_maxshield=True, preload=False, verbose="ERROR") as raw:
        picks = mne.pick_types(raw.info, meg=True, exclude=[])
        types = raw.get_channel_types(picks=picks)
        require(len(types) == 306 and set(types) == {"mag", "grad"})
        units = ["T" if t == "mag" else "T/m" for t in types]
        require(raw.info["sfreq"] in (1000, 2048))
        fs = int(raw.info["sfreq"])
        require(raw.n_times >= 34 * fs)
        line = float(raw.info.get("line_freq") or 50.0)
        x = raw.get_data(picks=picks, start=30 * fs, stop=34 * fs).T.astype(np.float32)
    return compare(x, fs, units, line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public-meg", required=True, action="store_true")
    parser.parse_args()
    totals = Counter()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            import mne

            root = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
            with mne.use_log_level("ERROR"):
                for path in selected(root / "SpanishBCBL" / "MEG" / "FIF"):
                    totals.update(measure(path, mne))
        require((totals["pairs"], totals["prefix_rows"], totals["prefix_reports"]) == (3, 900, 9))
    except Exception:
        # Reader messages may contain private file names.
        print(json.dumps(dict(totals, status="incomplete")))
        return 2
    failed = bool(totals["prefix_rows_changed"] or totals["prefix_reports_changed"])
    print(json.dumps(dict(totals, status="fail" if failed else "pass")))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
