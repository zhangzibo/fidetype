"""Aggregate-only preset check for one pinned public Hyser WFDB recording."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np

from fidetype.signal import preset


STEM = "maintenance_raw_sample1"
FILES = {
    STEM + ".hea": (19227, "fa987ba34b90eea06c93d8117e9e2ec218c209fb6b94a1ec0523f228a1507fa3"),
    STEM + ".dat": (4194304, "90f213f9db6b6c3db9c13f0843da0037394543532d6af3f16271f0909f815f47"),
    "label_maintenance.txt": (186, "357f4d3d45d9dc99c114dbcc066f1c2cad4f4f208bf5ace8bac449eebad474bd"),
}


def read_record(folder):
    """Decode only the pinned, single-segment multiplexed WFDB format 16 record."""
    for name, (size, digest) in FILES.items():
        path = folder / name
        if path.stat().st_size != size or sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"unexpected bytes in {name}")
    lines = (folder / (STEM + ".hea")).read_text(encoding="ascii").splitlines()
    name, n_ch, fs, n = lines[0].split()
    if (name, n_ch, fs, n) != (STEM, "256", "2048", "8192") or len(lines) != 257:
        raise ValueError("unexpected header dimensions")
    digital = np.fromfile(folder / (STEM + ".dat"), dtype="<i2").reshape(8192, 256)
    gains, baselines, grids = [], [], {}
    for col, line in enumerate(lines[1:]):
        filename, fmt, scale, _, _, initial, checksum, _, sensor = line.split()
        match = re.fullmatch(r"([0-9.]+)\((-?\d+)\)/V", scale)
        if filename != STEM + ".dat" or fmt != "16" or not match:
            raise ValueError("unexpected sample format or physical calibration")
        if digital[0, col] != int(initial) or (int(digital[:, col].sum()) - int(checksum)) % 65536:
            raise ValueError("WFDB initial value or checksum mismatch")
        gains.append(float(match[1]))
        baselines.append(int(match[2]))
        grid, row, column = sensor.split("-")
        grids.setdefault(grid, {})[(int(row), int(column))] = col
    positions = {(r, c) for r in range(1, 9) for c in range(1, 9)}
    if len(grids) != 4 or any(set(g) != positions for g in grids.values()):
        raise ValueError("expected four complete 8 by 8 grids")
    volts = (digital.astype(np.float64) - baselines) / gains
    volts[digital == -32768] = np.nan
    return volts, [list(g.values()) for g in grids.values()]


def summarize(folder, chunk_size):
    volts, grids = read_record(folder)
    energy = {key: 0.0 for key in ("car_on", "car_off", "mean_on", "mean_off", "change")}
    counts = dict(flat=0, clipped=0, line_noisy=0, nonfinite=0, any_flag=0)
    blocks = grid_blocks_flagged = 0
    for columns in grids:
        on = preset("hd-emg", 2048, len(columns), unit="V", line_hz=50)
        off = preset("hd-emg", 2048, len(columns), unit="V", line_hz=50, car=False)
        for start in range(0, len(volts), chunk_size):
            segment = volts[start:start + chunk_size, columns]
            y, z = on.process(segment), off.process(segment)
            for key, values in (("car_on", y), ("car_off", z), ("change", y - z),
                                ("mean_on", y.mean(axis=1)), ("mean_off", z.mean(axis=1))):
                energy[key] += float(np.square(values).sum())
        reports = on.flags()
        reference_reports = off.flags()
        if len(reports) != 4 or len(reference_reports) != 4:
            raise ValueError("expected four complete one-second flag reports per grid")
        for a, b in zip(reports, reference_reports):
            if a.as_dict() != b.as_dict() or a.partial or a.n != 2048:
                raise ValueError("the matched comparison must use identical upstream flags")
            flags = (a.flat, a.clipped, a.line_noisy, a.nonfinite > 0)
            union = np.logical_or.reduce(flags)
            for key, mask in zip(("flat", "clipped", "line_noisy", "nonfinite", "any_flag"), (*flags, union)):
                counts[key] += int(mask.sum())
            grid_blocks_flagged += int(union.any())
            blocks += 1
    rms = {key: float(np.sqrt(value / (volts.size if not key.startswith("mean_") else len(volts) * len(grids))))
           for key, value in energy.items()}
    return {"samples": len(volts), "channels": volts.shape[1], "grids": len(grids), "sample_rate_hz": 2048,
            "grid_blocks": blocks, "channel_blocks": blocks * 64, "flagged_grid_blocks": grid_blocks_flagged,
            "flagged_channel_blocks": counts, "quality_labelled_channel_blocks": 0, "false_flag_rate": None,
            "output_rms": rms}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="directory containing the three pinned PhysioNet files")
    parser.add_argument("--chunk-samples", type=int, default=257)
    args = parser.parse_args()
    if not 1 <= args.chunk_samples <= 8192:
        parser.error("--chunk-samples must be between 1 and 8192")
    print(json.dumps(summarize(args.folder, args.chunk_samples), indent=2, sort_keys=True, allow_nan=False))
