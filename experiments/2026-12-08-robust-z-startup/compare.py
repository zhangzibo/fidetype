"""Paired, aggregate-only startup measurements for the registered EEG and EMG presets."""

import argparse
import copy
import hashlib
import itertools
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np

from fidetype.adapters import edf, toronto_semg
from fidetype.signal import stages
from fidetype.signal.presets import preset


CELLS = tuple(itertools.product((0.5, 1.0, 2.0), repeat=2))
REFERENCE = (1.0, 1.0)
INTERVALS = ((2, 4), (4, 6))
METRICS = ("absolute_median", "absolute_scaled_iqr_departure")
# From the original Borealis v1 ZIP directory, using the earlier validation stride.
TORONTO_ROSTER_SHA256 = "17c22fb53d38a0e8dc397c5d6725d3d15ea70f795e3def220e18f87f0ff526ff"


def recordings(root, dataset):
    """Use the prior public subset, in its original order. Yield signals, never labels."""
    if dataset == "EEGMMIDB":
        for filename in ("S001R01.edf", "S001R04.edf"):
            record = edf.read_edf(root / "raw" / "p4-16" / "physionet-eegmmidb" / filename)
            yield record["signal"], record["sample_rate"], record["units"]
        return
    if dataset != "Toronto sEMG":
        raise ValueError("unknown dataset")
    clean = root / "raw" / "toronto-semg" / "extracted" / "CleanData"
    roster = toronto_semg.list_recordings(clean)
    people = sorted({r.participant for r in roster}, key=lambda p: int(p[1:]))
    selected = people[::max(1, len(people) // 4)][:4]
    if len(selected) != 4:
        raise ValueError("incomplete registered Toronto roster")
    items = []
    for person in selected:
        pair = [r for r in roster if r.participant == person][::7][:2]
        if len(pair) != 2:
            raise ValueError("incomplete registered Toronto pair")
        items.extend(pair)
    keys = "".join(item.path.relative_to(clean).as_posix() + "\n" for item in items)
    if hashlib.sha256(keys.encode("utf-8")).hexdigest() != TORONTO_ROSTER_SHA256:
        raise ValueError("Toronto selection differs from the registered archive roster")
    for item in items:
        record = toronto_semg.read_rhd(item.path)
        yield record.amplifier_uv.T, record.sample_rate, "uV"


def metrics(samples):
    q25, q50, q75 = np.quantile(samples, (0.25, 0.5, 0.75), axis=0)
    return np.array([np.median(np.abs(q50)), np.median(np.abs((q75 - q25) / 1.349 - 1))])


def recording_scores(samples, fs, unit, name, chunk=None):
    """Return a cell x interval x metric array. No individual result is persisted."""
    data = np.asarray(samples)
    if not np.isfinite(fs) or fs <= 0 or data.ndim != 2 or not data.shape[1]:
        raise ValueError("invalid sample rate or channel layout")
    data = data[:round(6 * fs)]
    if not np.isfinite(data).all():
        raise ValueError("invalid recording samples")
    if len(data) < round(6 * fs):
        return None
    chunk = round(fs) if chunk is None else chunk
    options = dict(unit=unit, line_hz=60, z_robust=True)
    pipe = preset(name, fs, data.shape[1], **options)
    normalizer = pipe.stages[-1]
    if not isinstance(normalizer, stages.RobustZScore) or normalizer.fs != fs:
        raise ValueError("registered preset must end in a robust z-score at the input rate")
    filtered = []
    expected = []
    ordinary = preset(name, fs, data.shape[1], **options)
    for i in range(0, len(data), chunk):
        block = data[i:i + chunk]
        expected.append(ordinary.process(block))
        for stage in pipe.stages[:-1]:
            block = stage.process(block)
        filtered.append(block)
    expected = np.concatenate(expected)
    scores = []
    gains = stages._TAU_GAIN
    for window, gain in CELLS:
        z = copy.deepcopy(normalizer)
        z.init_s = window
        z.setup(fs, normalizer.channels)
        if z.init_n > round(INTERVALS[0][0] * fs):
            raise ValueError("start window overlaps the registered scoring interval")
        # This standalone single-thread process varies only the three production update gains.
        with patch.object(stages, "_TAU_GAIN", gains * gain):
            output = np.concatenate([z.process(block) for block in filtered])
        if (window, gain) == REFERENCE and not np.array_equal(output, expected):
            raise ValueError("reference cell differs from the ordinary preset")
        if not np.isfinite(output).all():
            raise ValueError("nonfinite normalization output")
        scores.append([metrics(output[round(a * fs):round(b * fs)]) for a, b in INTERVALS])
    return np.asarray(scores)


def summarize(roster, name):
    scores = []
    selected = 0
    for samples, fs, unit in roster:
        selected += 1
        row = recording_scores(samples, fs, unit, name)
        if row is not None:
            scores.append(row)
    if not scores:
        raise ValueError("no eligible paired recording")
    data = np.stack(scores)
    median = np.median(data, axis=0)
    differences = np.median(data - data[:, [CELLS.index(REFERENCE)]], axis=0)
    rows = []
    for index, (window, gain) in enumerate(CELLS):
        rows.append(dict(init_s=window, gain_multiplier=gain, median=median[index].tolist(),
                         median_paired_difference=differences[index].tolist()))
    return dict(selected=selected, too_short=selected - len(data), analyzed=len(data), cells=rows)


def comparison(root):
    datasets = {dataset: summarize(recordings(root, dataset), name)
                for dataset, name in (("EEGMMIDB", "eeg-research"), ("Toronto sEMG", "wrist-semg"))}
    candidates = []
    for index, (window, gain) in enumerate(CELLS):
        if all(np.all(np.array(d["cells"][index]["median_paired_difference"]) < 0) for d in datasets.values()):
            candidates.append(dict(init_s=window, gain_multiplier=gain))
    return dict(intervals_s=INTERVALS, metrics=METRICS, datasets=datasets, replication_candidates=candidates)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = comparison(args.data_root)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Comparison stopped ({type(exc).__name__}). Check the registered inputs and presets.\n")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
