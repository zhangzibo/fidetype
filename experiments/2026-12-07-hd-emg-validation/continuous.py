"""Measure the published 65-second HDsEMG CSV prefix on a masked CPU."""

import argparse
from hashlib import file_digest
from itertools import islice
import json
from pathlib import Path

import numpy as np

from fidetype.signal import preset


FS = 2048
CHANNELS = 126
PREFIX_SHA256 = "5d6016bd168b6c3b718cf83c40929d7fa6640e05b42e5529669d2acef747d5d7"


def measure(path):
    with path.open("rb") as f:
        if file_digest(f, "sha256").hexdigest() != PREFIX_SHA256:
            raise ValueError("expected header and first 133120 unmodified sample rows of version 1")
    on, off = [preset("hd-emg", FS, CHANNELS, unit="uV", line_hz=60, car=car)
               for car in (True, False)]
    counts = dict(flat=0, clipped=0, line_noisy=0, nonfinite=0, any_flag=0)
    energy = np.zeros((2, 2))
    with path.open("rb") as f:
        header = f.readline().decode("ascii").strip().split(",")
        names = [f"M{letter}{row}" for letter in "ABCDEFGHIJKLMN" for row in range(1, 10)]
        if header[:127] != ["Time", *names] or len(header) != 134:
            raise ValueError("unexpected grid layout")
        for second in range(65):
            block = np.loadtxt(islice(f, FS), delimiter=",", usecols=range(127))
            times = (second + np.arange(FS) / FS) * 1000
            if block.shape != (FS, 127) or not np.allclose(block[:, 0], times, rtol=0, atol=0.000051):
                raise ValueError("missing, duplicated or mistimed sample")
            y, z = on.process(block[:, 1:]), off.process(block[:, 1:])
            a, = on.flags()
            b, = off.flags()
            if a.as_dict() != b.as_dict() or a.partial or a.n != FS:
                raise ValueError("unmatched upstream flag blocks")
            if second < 60:
                continue
            masks = (a.flat, a.clipped, a.line_noisy, a.nonfinite > 0)
            for name, mask in zip(counts, (*masks, np.logical_or.reduce(masks)), strict=True):
                counts[name] += int(np.count_nonzero(mask))
            for i, values in enumerate((y, z)):
                energy[i] += (np.square(values).mean(), np.square(values.mean(axis=1)).mean())
        if f.read(1):
            raise ValueError("unexpected additional rows")
    rms = np.sqrt(energy / 5)
    return {"warmup_seconds": 60, "scored_seconds": 5, "channel_seconds": 630,
            "flagged_channel_seconds": counts, "independently_labelled_channel_seconds": 0,
            "false_flag_rate": None,
            "rms": {key: {"all_electrodes": row[0], "grid_mean": row[1]}
                    for key, row in zip(("car_on", "car_off"), rms)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path)
    print(json.dumps(measure(parser.parse_args().prefix), indent=2, allow_nan=False))
