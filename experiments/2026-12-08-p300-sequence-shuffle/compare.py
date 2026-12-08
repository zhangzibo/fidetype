"""Aggregate-only, paired Study A calibration diagnostic. See plan.md."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from fidetype import trust as ft
from fidetype.adapters import bigp3bci
from fidetype.demo import p300_speller as demo


MANIFEST = Path(__file__).resolve().parents[2] / (
    "src/fidetype/benchmark/hub/manifests/bigp3bci-physionet-1.0.0-study-a-rc.json")
MANIFEST_SHA = "495ebdfa92b3b7d770a0d80487fcac15b942ac28e9c5d1fe074bf349d3d09b29"
SEEDS = range(10)


def calibration_subjects(root):
    raw = MANIFEST.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA:
        raise ValueError("Study A manifest differs")
    people = {}
    for row in sorted(json.loads(raw)["files"], key=lambda row: row["name"]):
        rel = Path(row["name"])
        if rel.parts[-3] == "Train":
            people.setdefault(rel.parts[-5], []).append((root / rel, row["sha256"]))
    if len(people) != 13 or any(len(rows) != 5 for rows in people.values()):
        raise ValueError("incomplete calibration roster")
    for person, rows in people.items():
        runs = []
        for path, digest in rows:
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError("calibration recording digest differs")
            runs.append(bigp3bci.read_run(path))
        yield demo.Subject(person, runs, [])


def collect(subjects, *, recorded):
    real = {2: [], 3: []}
    null = {n: [[] for _ in SEEDS] for n in real}
    rng = {n: np.random.default_rng(0) for n in real}
    shuffles = {n: [np.random.default_rng([0, 1, k]) for k in SEEDS] for n in real}
    labels, users = [], []
    for subject in subjects:
        if subject.test:
            raise ValueError("calibration-only inputs required")
        expected = [run.item_labels[t] for run in subject.train for t in run.trial_target if t >= 0]
        if recorded and len(expected) != 36:
            raise ValueError("calibration character count differs")
        fitted = {}
        for n in real:
            decoded = demo.decode_subject(subject, n, 5, rng[n], shuffles[n])
            fitted[n] = decoded.weights_sha256
            if decoded.cal_texts != expected or len(decoded.cal_nbest) != len(expected):
                raise ValueError("calibration item order differs")
            real[n].extend(decoded.cal_nbest)
            for k in SEEDS:
                batch = decoded.nulls[f"sequence-shuffle#{k}"]
                if len(batch) != len(expected):
                    raise ValueError("incomplete shuffled batch")
                null[n][k].extend(batch)
        if fitted[2] != fitted[3]:
            raise ValueError("different fold models across sequence counts")
        users.extend([subject.name] * len(expected))
        labels.extend(expected)
    if recorded and (len(set(users)) != 13 or len(labels) != 468):
        raise ValueError("incomplete calibration population")
    return real, null, users, labels


def control(real, labels, users, shuffled):
    try:
        guard = ft.calibrate(real, labels, null_inputs=shuffled, alpha=0.05, delta=0.1,
                             decoder_name="fidetype-p300-lda-baseline", modality="eeg", null_trials=300,
                             users=users if len(set(users)) > 1 else None, seed=0)
        rows = guard.sheet.controls
    except ft.NullControlError as refusal:
        rows = refusal.report
    supplied = [row for row in rows if row.name == "shuffled"]
    if len(supplied) != 1 or supplied[0].n != len(labels) or supplied[0].allowed != len(labels) // 20:
        raise ValueError("missing or incompatible supplied shuffle control")
    return supplied[0].n_commit, [row.name for row in rows if row.name != "shuffled" and not row.passed]


def distribution(batch):
    if any(len(nb) < 2 for nb in batch):
        raise ValueError("two ranked hypotheses required to measure the margin")
    def quartiles(values):
        return np.quantile(values, [0.25, 0.5, 0.75], method="linear").tolist()
    return {"n": len(batch), "no_selection_first": sum(nb[0][0] == "" for nb in batch),
            "top_posterior_quartiles": quartiles([math.exp(nb[0][1]) for nb in batch]),
            "top_two_log_margin_quartiles": quartiles([nb[0][1] - nb[1][1] for nb in batch])}


def contrasts(counts):
    a, b, c, d = (np.asarray(counts[k]) for k in ("22", "23", "32", "33"))
    series = {"null_3_minus_2_at_fit_2": b-a, "null_3_minus_2_at_fit_3": d-c,
              "fit_3_minus_2_at_null_2": c-a, "fit_3_minus_2_at_null_3": d-b,
              "interaction": (d-c)-(b-a)}
    return {key: {"min": int(x.min()), "median": float(np.median(x)), "max": int(x.max())}
            for key, x in series.items()}


def analyze(subjects, *, recorded):
    real, null, users, labels = collect(subjects, recorded=recorded)
    counts, failures = {}, []
    for r in real:
        for s in real:
            cell = f"{r}{s}"
            counts[cell] = []
            for k in SEEDS:
                count, failed = control(real[r], labels, users, null[s][k])
                counts[cell].append(count)
                if failed:
                    failures.append({"cell": cell, "seed": k, "controls": failed})
    limit = len(labels) // 20
    matches = None
    if recorded:
        def diagonal(key):
            x = counts[key]
            return min(x), float(np.median(x)), max(x), sum(v <= limit for v in x)
        matches = diagonal("22") == (5, 11.5, 15, 10) and diagonal("33") == (27, 31.5, 36, 0)
    return {"source": "Study A calibration" if recorded else "generated",
            "participants": len(set(users)), "items_per_seed": len(labels), "allowed": limit,
            "commits_by_seed": counts, "automatic_failures": failures, "historical_diagonals_match": matches,
            "paired_contrasts": contrasts(counts) if not failures and matches is not False else None,
            "real_scores": {n: distribution(batch) for n, batch in real.items()},
            "shuffle_scores_by_seed": {n: [distribution(batch) for batch in batches] for n, batches in null.items()}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--generated", action="store_true")
    mode.add_argument("--study-root", type=Path, help="download directory containing bigP3BCI-data")
    args = parser.parse_args(argv)
    subjects = (demo.synthetic_subjects(n_subjects=2, n_cal=5, n_test=0) if args.generated
                else calibration_subjects(args.study_root))
    report = analyze(subjects, recorded=not args.generated)
    print(json.dumps(report, indent=2, allow_nan=False))
    return int(report["paired_contrasts"] is None)


if __name__ == "__main__":
    raise SystemExit(main())
