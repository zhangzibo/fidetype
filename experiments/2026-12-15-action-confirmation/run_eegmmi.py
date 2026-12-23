"""One offline CPU frontier. See plan.md for the review and registration gate."""
import argparse
from collections import Counter
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys

import numpy as np

import fidetype
from fidetype.adapters.edf import read_edf
from fidetype.decoders._paths import data_directory

if __name__ == "__main__":  # -I omits the script directory
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from frontier import frontier_report
from producer import Cue, Gates, Window, fit, labeled_trial, split


SUBJECTS = range(1, 110)
RUNS = (4, 8, 12)
RATE, OFFSET, SAMPLES = 160, 80, 320
PER_RUN = 15
GATES = Gates(0.5, None, None)


def _run(subject, run, record, channels):
    """Check the protocol without distinguishing left from right for selection."""
    x = record["signal"]
    if (record["format"] != "EDF+C" or len(channels) != 64 or len(set(channels)) != 64
            or not all(channels) or tuple(record["labels"]) != channels
            or record["units"] != ["uV"] * 64 or x.ndim != 2 or x.shape[1] != 64):
        raise ValueError("unexpected EEG format, channel order or units")
    markers = record["markers"]
    if any(tag not in ("T0", "T1", "T2") or not np.isfinite(t) or t < 0
           for t, tag in markers):
        raise ValueError("unexpected EEG annotation")
    if record["sample_rate"] != RATE:
        return "rate", []
    times = [round(t * RATE) for t, _ in markers]
    active = [i for i, (_, tag) in enumerate(markers) if tag != "T0"]
    if len(active) != PER_RUN:
        return "cue_count", []
    if any(a >= b for a, b in zip(times, times[1:])):
        return "timing", []
    rows = []
    for j, i in enumerate(active):
        start = times[i] + OFFSET
        stop = start + SAMPLES
        if i + 1 < len(times) and stop > times[i + 1]:
            return "timing", []
        cue = Cue(subject, run * 100 + j, run, start)
        signal = x[start:stop]
        available = stop <= len(x) and np.isfinite(signal).all()
        window = Window(cue, channels, signal.copy() if available else None, cue, True, None)
        rows.append((window, markers[i][1]))
    return None, rows


def _inventory(source):
    channels = None
    windows, annotations, excluded = {}, {}, {}
    for subject in SUBJECTS:
        name = f"S{subject:03d}"
        rows = []
        reason = None
        for run in RUNS:
            record = read_edf(source / name / f"{name}R{run:02d}.edf")
            if channels is None:
                channels = tuple(record["labels"])
            issue, cues = _run(subject, run, record, channels)
            reason = reason or issue
            rows.extend(cues)
        if reason:
            excluded[subject] = reason
            continue
        for window, tag in rows:
            windows[window.cue] = window
            annotations[window.cue] = tag
    return channels, windows, annotations, excluded


def _save(path, values):
    with path.open("x", encoding="utf-8") as out:
        json.dump(values, out, indent=2, allow_nan=False)


def run_study(source, output):
    if output.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("study output must stay outside the repository")
    if output.exists():
        raise FileExistsError("study output already exists")
    channels, windows, annotations, excluded = _inventory(source)
    roster = tuple(windows)
    train, calibration, test = split(roster, SAMPLES)
    output.mkdir(parents=True)
    _save(output / "inventory.json", dict(
        excluded=excluded, channels=channels,
        fit=list(map(asdict, train)), calibration=list(map(asdict, calibration)),
        test=list(map(asdict, test))))

    def labels(group):
        return tuple(labeled_trial(c, annotations[c]) for c in group)

    model = fit(roster, map(windows.__getitem__, train), labels(train),
                channels=channels, samples=SAMPLES, gates=GATES)
    cal_scores = model.score("calibration", map(windows.__getitem__, calibration))
    test_scores = model.score("test", map(windows.__getitem__, test))
    _save(output / "scores.json", dict(calibration=list(map(asdict, cal_scores)),
                                       test=list(map(asdict, test_scores))))
    report, svg = frontier_report(fit_subjects=model.fit_subjects,
                                  calibration=labels(calibration), calibration_scores=cal_scores,
                                  test=labels(test), test_scores=test_scores)
    report.update(fit_subjects=len(model.fit_subjects), excluded=Counter(excluded.values()),
                  candidates=len(SUBJECTS), cues_per_subject=PER_RUN * len(RUNS))
    (output / "frontier.svg").write_text(svg, encoding="utf-8")
    _save(output / "frontier.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", required=True,
                        help="run once after independent review and commit")
    parser.parse_args()
    if (sys.version_info[:3] != (3, 12, 16) or np.__version__ != "2.5.4"
            or fidetype.__version__ != "0.2.0"):
        parser.error("expected the registered Python, NumPy and Fidetype versions")
    for key, value in (("HIP_VISIBLE_DEVICES", "-1"), ("CUDA_VISIBLE_DEVICES", "-1"),
                       ("OMP_NUM_THREADS", "1"), ("OPENBLAS_NUM_THREADS", "1"),
                       ("MKL_NUM_THREADS", "1")):
        if os.environ.get(key) != value:
            parser.error(f"set {key}={value}")
    run_study(Path(data_directory("raw", "eegmmidb", "extracted", "files")),
              Path(data_directory("derived", "2026-12-15-action-confirmation")))


if __name__ == "__main__":
    main()
