"""Fit on earlier runs, replay held-out EEG into a new private work log."""
from __future__ import annotations

import argparse
from collections import Counter
from getpass import getpass
import json
import os
from pathlib import Path
import sys
from time import perf_counter
from uuid import uuid4

import numpy as np

from fidetype.ghost.io.pipeline import replay_marker
from fidetype.ghost.io.recordings import sessions

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "ghost-worklog"))
try:
    from worklog import open_log
finally:
    sys.path.pop(0)

LICENCE = {"errp": "internal benchmark", "p300": "CC BY 4.0"}


def distribution(values):
    return dict(zip(("min", "median", "p95", "max"), np.percentile(values, [0, 50, 95, 100]).tolist()))


def replay_dataset(root, dataset, log, offset=0):
    licence = LICENCE[dataset]
    expected, marker = ("error", "ai_action") if dataset == "errp" else ("surprise", "cue")
    counts = Counter(dict(subjects=0, runs=0, fit=0, calibration=0, dropped=0,
                          events=0, abstained=0, offers=0))
    processing, elapsed, through_log = [], [], []
    origin = 0.
    for fit in sessions(root, dataset):
        detector = fit.detector
        if detector.state != expected or tuple(detector.sources) != ("eeg",):
            raise ValueError("unexpected detector")
        counts.update(subjects=1, fit=fit.n_fit, calibration=fit.n_cal)
        for run in fit.runs:
            counts.update(runs=1, dropped=run.dropped)
            for index in run.indices:
                number = offset + counts["events"] + 1
                start = perf_counter()
                result = replay_marker(detector, run.data, run.fs, run.channels, origin,
                                       int(index), marker, log.consent,
                                       {"licence": licence, "ordinal": str(number)})
                if result.event.abstain and result.decision != "ABSTAIN":
                    raise RuntimeError("abstention bypass")
                log.record_replay(result.event, result.decision, result.marker_to_guard_ms)
                saved = 1000 * (perf_counter() - start)
                through_log.append(1000 * max(0., detector.window[1]) + saved)
                counts.update(events=1, abstained=int(result.event.abstain),
                              offers=int(result.decision == "OFFER"))
                processing.append(result.delay_ms)
                elapsed.append(result.marker_to_guard_ms)
            origin += run.data.shape[1] / run.fs
        print(f"{licence} {expected} | completed {counts['subjects']} subjects", flush=True)
    if not elapsed:
        raise ValueError("no complete epochs")
    log.vault.save_delays(licence, offset, through_log)
    return {"licence": licence, "state": expected, **counts,
            "processing_ms": distribution(processing), "marker_to_guard_ms": distribution(elapsed),
            "marker_to_work_log_ms": distribution(through_log)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=[*LICENCE, "both"], default="both")
    parser.add_argument("--allow-eeg", action="store_true", required=True)
    parser.add_argument("--password-stdin", action="store_true", help="pass a secret via a local pipe")
    args = parser.parse_args()
    root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve(strict=True)
    parent = (root / "derived" / "ghost-replay").resolve()
    if not parent.is_relative_to(root) or parent.is_relative_to(ROOT):
        parser.error("use a separate local data root")
    if args.password_stdin and sys.stdin.isatty():
        parser.error("use a pipe or omit --password-stdin")
    password = sys.stdin.readline().rstrip("\r\n") if args.password_stdin else getpass("New log passphrase: ")
    folder = parent / uuid4().hex
    folder.mkdir(parents=True, exist_ok=False)
    log = open_log(folder, password, {"eeg"})
    datasets = list(LICENCE) if args.dataset == "both" else [args.dataset]
    summaries = []
    count = 0
    for name in datasets:
        result = replay_dataset(root, name, log, count)
        count += result["events"]
        summaries.append(result)
        print(json.dumps(result), flush=True)
    reopened = open_log(folder, password, {"eeg"}, read_only=True)
    rows = reopened.search("all")
    if len(rows) != count or any("marker to log=" not in row.scores for row in rows):
        raise RuntimeError("incomplete work log")
    for summary in summaries:
        if sum(row.kind == summary["state"] for row in rows) != summary["events"]:
            raise RuntimeError("unsearchable work log")
    with (folder / "summary.json").open("x", encoding="utf8") as out:
        json.dump(summaries, out, allow_nan=False, indent=2)
    print(" / ".join(LICENCE[n] for n in datasets), "verified archive", folder.name)


if __name__ == "__main__":
    main()
