"""Paired decoder-level timing controls. See plan.md before using recorded data."""
from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import replace
import json
from pathlib import Path

import numpy as np

from fidetype.benchmark.timing_only import noise_samples, paired_accuracy


def meg(root):
    from fidetype.data.preprocess import load_cached_block
    from fidetype.decoders.keystroke import fit_logreg_cv, trials_from_segments

    by_subject = defaultdict(list)
    index = json.loads((root / "_index.json").read_bytes())
    seen = set()
    for ordinal, row in enumerate(index["blocks"]):
        path = (root / row["npz"]).resolve(strict=True)
        if path in seen:
            raise ValueError("duplicate recording in MEG index")
        seen.add(path)
        by_subject[row["subject"]].append((ordinal, path))
    counts = defaultdict(lambda: np.zeros(3, dtype=np.int64))
    for subject, blocks in by_subject.items():
        arms = [[], []]
        people = set()
        for ordinal, path in blocks:
            block = load_cached_block(path)
            if block.sidecar["subject"] != subject:
                raise ValueError("MEG index and block disagree on participant")
            people.add(block.sidecar.get("participant", subject))
            channels, samples = block.data.shape
            for trials, signal in zip(arms, (block.data, noise_samples(ordinal, 0, samples, channels).T)):
                trials.extend(trials_from_segments(signal, block.sfreq, block.sidecar))
        if len(people) != 1 or not all(people):
            raise ValueError("inconsistent MEG participant")
        correct = []
        for trials in arms:
            train = [t for t in trials if t.split == "train" and not t.is_training and t.n_keys]
            test = [t for t in trials if t.split == "test" and not t.is_training and t.n_keys]
            x = np.concatenate([t.features for t in train])
            y = np.concatenate([t.labels for t in train])
            folds = np.repeat(np.arange(len(train)), [t.n_keys for t in train])
            model, _ = fit_logreg_cv(x, y, folds, seed=0)
            correct.append(sum(int(np.sum(model.predict(t.features) == t.labels)) for t in test))
        counts[people.pop()] += (sum(t.n_keys for t in test), *correct)
    return [tuple(map(int, row)) for row in counts.values()]


def emg_session(path, ordinal, *, test, on_prompt=None):
    from fidetype.adapters import emg2qwerty as E, kt_semg as K
    from fidetype.benchmark.scorecard import E2Q_MIN_KEYS

    with E.Session(path) as session:
        events = [e for e in E.key_events(session) if E.key_class(e.key) is not None]
        centres = [e.sample for e in events]
        labels = np.array([E.key_class(e.key) for e in events], dtype=np.int64)
        arms = []
        for read in (session.read_emg, lambda lo, hi: noise_samples(ordinal, lo, hi, E.N_CHANNELS)):
            arms.append(K.standardize_run(E.session_features(session, centres, read_samples=read)))
        if test:
            pos = {id(e): i for i, e in enumerate(events)}
            indices = []
            for prompt in session.prompts:
                keys = E.prompt_events(session, prompt, events)
                if len(keys) >= E2Q_MIN_KEYS:
                    rows = [pos[id(e)] for e in keys]
                    indices.extend(rows)
                    if on_prompt is not None:
                        on_prompt(prompt.index, " ".join(E.KEY_VOCAB[y] for y in labels[rows]))
            labels = labels[indices]
            arms = [x[indices] for x in arms]
    return labels, arms


def emg(root, references=None):
    from fidetype.adapters.kt_semg import LdaKeyDecoder
    from fidetype.benchmark import tracks

    units = tracks.local_units("emg2qwerty", root)
    verification = tracks.verify_units(tracks.load_split("emg2qwerty"), units)
    if not verification.ok or verification.extra:
        raise ValueError("session roster differs from the registered track")
    by_user = defaultdict(list)
    for ordinal, unit in enumerate(units):
        by_user[unit.group].append((ordinal, unit))
    counts = []
    for sessions in by_user.values():
        tests = [(i, u) for i, u in sessions if u.split == "test"]
        if not tests:
            continue
        (test_i, test), = tests
        fit_i, fit = max(((i, u) for i, u in sessions if u.split == "train"), key=lambda pair: pair[1].id)
        y_train, train_arms = emg_session(fit.ref["file"], fit_i, test=False)
        def add_prompt(index, codes):
            key = f"{tracks.id_hash('emg2qwerty', test.id)}#{int(index)}"
            references.add(key, tracks.group_hash("emg2qwerty", test.group), codes)

        y_test, test_arms = emg_session(test.ref["file"], test_i, test=True,
                                        on_prompt=add_prompt if references is not None else None)
        correct = []
        for x, z in zip(train_arms, test_arms):
            model = LdaKeyDecoder.fit(x, y_train, shrinkage=0.1)
            correct.append(int(np.sum(model.predict_log_proba(z).argmax(1) == y_test)))
        counts.append((len(y_test), *correct))
    return counts


def eeg(root):
    from fidetype.adapters import bigp3bci as P
    from fidetype.benchmark import hub
    from fidetype.benchmark.hub.cli import sha256_file
    from fidetype.demo import p300_speller as speller

    base = root.resolve()
    if (base / "bigP3BCI-data").is_dir():
        base = base / "bigP3BCI-data"
    study = base if base.name == "StudyA" else base / "StudyA"
    if not study.is_dir() or study.resolve().name != "StudyA":
        raise ValueError("expected the registered bigP3BCI StudyA directory")
    participants = {path.parents[2].name for path in study.glob("*/SE*/*/RC")
                    if path.is_dir() and path.parent.name.lower() in {"train", "test"}}
    runs = P.find_runs(study, "A", "RC")
    if not participants or participants != set(runs):
        raise ValueError("each StudyA RC participant needs both training and test recordings")
    manifest = hub.load_manifest("manifests/bigp3bci-physionet-1.0.0-study-a-rc.json")
    prefix = Path("bigP3BCI-data", "StudyA")
    expected = {study / Path(row["name"]).relative_to(prefix): row for row in manifest["files"]}
    found = {p for recordings in runs.values() for phase in recordings.values() for p in phase}
    if found != expected.keys():
        raise ValueError("StudyA RC roster differs from the registered file manifest")
    for path, row in expected.items():
        if path.stat().st_size != row["bytes"] or sha256_file(path) != row["sha256"]:
            raise ValueError("StudyA RC recording differs from its registered checksum")

    counts = []
    ordinal = 0
    for name, files in runs.items():
        arms = []
        for phase in ("train", "test"):
            real, timing = [], []
            for path in files[phase]:
                run = P.read_run(path)
                real.append(run)
                samples, channels = run.eeg.shape
                timing.append(replace(run, eeg=noise_samples(ordinal, 0, samples, channels)))
                ordinal += 1
            arms.append((real, timing))
        correct = []
        for train, test in zip(*arms):
            outputs = speller.decode_subject(speller.Subject(name, train, test), None, 5, np.random.default_rng(0))
            hits = total = 0
            for run, log_post, _ in outputs.test_runs:
                known = run.trial_target >= 0
                hits += int(np.sum(log_post.argmax(1)[known] == run.trial_target[known]))
                total += int(known.sum())
            correct.append(hits)
        counts.append((total, *correct))
    return counts


TRACKS = {"spanishbcbl-sync-lr": meg, "emg2qwerty-oracle-lda": emg, "bigp3bci-rc-lda": eeg}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track", choices=TRACKS)
    parser.add_argument("--data", type=Path, required=True, help="registered input root for the selected track")
    args = parser.parse_args(argv)
    card = paired_accuracy(TRACKS[args.track](args.data))
    print(json.dumps(dict(track=args.track, metric="held-out top-1 accuracy", cluster="participant",
                          control="continuous-timing-only", seed=0, **card), indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
