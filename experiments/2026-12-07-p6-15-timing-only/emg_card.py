"""Prepare local paired decoder evidence for benchmark score --timing-evidence."""
from __future__ import annotations

import argparse
from collections import defaultdict
import contextlib
import hashlib
import importlib.util
import json
from pathlib import Path
from tempfile import mkdtemp

import numpy as np

from fidetype.adapters import kt_semg as K
from fidetype.benchmark import tracks
from fidetype.benchmark.scorecard import load_manifest
from fidetype.benchmark.timing_evidence import ReferenceDigest, SCHEMA, run_binding
from fidetype.benchmark.timing_only import noise_samples


HERE = Path(__file__).resolve().parent
TORONTO = HERE.parent / "2026-11-11-emg-toronto"


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def checked_units(split, root, **options):
    units = tracks.local_units(split["track"], root, **options)
    report = tracks.verify_units(split, units)
    if not report.ok or report.extra or report.skipped_sets or len(units) != len(split["entries"]):
        raise ValueError("input roster differs from the registered split")
    return units


def kt_alignment(run, samples):
    # Parse and fingerprint the same immutable bytes, with the adapter's input limits.
    def read(field, limit):
        with Path(run.ref[field]).open("rb") as src:
            data = src.read(limit + 1)
        if len(data) > limit:
            raise ValueError("oversized KT alignment input")
        return data

    log = read("keys", 50_000_000)
    timestamp = read("ts", 1000)
    keys = K.parse_keys(log)
    start = K.parse_start_time(timestamp.decode("ascii", errors="replace"))
    clock = np.array([k.unix_s for k in keys])
    offset = K.infer_utc_offset_hours(start, clock, samples / K.SAMPLE_RATE_HZ)
    times = clock - K.start_unix(start, offset)
    labels = np.array([K.key_class(k.char) if K.key_class(k.char) is not None else -1 for k in keys])
    return times, labels, offset, (hashlib.sha256(log).hexdigest(), hashlib.sha256(timestamp).hexdigest())


def kt_features(run, ordinal):
    recording = K.read_emg_csv(run.ref["csv"])
    times, labels, _, _ = kt_alignment(run, recording.n_samples)
    features = K.standardize_run(K.window_features(recording.emg, times))
    samples, channels = recording.emg.shape
    del recording
    timing = noise_samples(ordinal, 0, samples, channels)
    return labels, (features, K.standardize_run(K.window_features(timing, times)))


def kt_counts(root, split, references, *, feature_reader=kt_features, expected_train_keys=None,
              scored_sizes=None):
    """Return historical in-vocabulary counts. Optionally also bind the full benchmark code stream."""
    units = checked_units(split, root)
    bursts = defaultdict(list)
    for segment in tracks.select_units(split, units, "test", "segment"):
        bursts[segment.ref["run"]].append(segment)
    train = []
    test = []
    for ordinal, run in enumerate(u for u in units if u.set == "run"):
        if run.split not in {"train", "test"}:
            continue
        labels, arms = feature_reader(run, ordinal)
        indices = np.arange(len(labels))
        if run.split == "test" and not bursts[run.id]:
            continue
        if run.split == "test":
            selected = []
            if scored_sizes is not None:
                codes = [K.key_code(k.char) or "?" for k in K.read_keys(run.ref["keys"])]
                if len(codes) != len(labels) or any(
                    (K.KEY_VOCAB[y] != code if y >= 0 else code in K.KEY_VOCAB)
                    for y, code in zip(labels, codes)
                ):
                    raise ValueError("KT key labels changed during extraction")
            for segment in bursts[run.id]:
                rows = indices[slice(*segment.ref["key_range"])]
                if scored_sizes is None:
                    text = " ".join(K.KEY_VOCAB[y] if y >= 0 else "?" for y in labels[rows])
                else:
                    text = " ".join(codes[i] for i in rows)
                    if text != segment.payload:
                        raise ValueError("KT burst differs from split")
                references.add(tracks.id_hash("kt-semg", segment.id), tracks.group_hash("kt-semg", segment.group), text)
                selected.append(rows)
            indices = np.concatenate(selected)
            if scored_sizes is not None:
                scored_sizes.append(sum(codes[i] != "?" for i in indices))
        indices = indices[labels[indices] >= 0]
        target = train if run.split == "train" else test
        target.append((labels[indices], *(x[indices] for x in arms)))
    y, real, timing = (np.concatenate(values) for values in zip(*train))
    if expected_train_keys is not None and len(y) != expected_train_keys:
        raise ValueError("training key count differs from the historical fit")
    models = [K.LdaKeyDecoder.fit(x, y, shrinkage=0.1) for x in (real, timing)]
    return [(len(y), *(int(np.sum(m.predict_log_proba(x).argmax(1) == y))
                       for m, x in zip(models, arms))) for y, *arms in test]


def toronto_arm(prep, trainer, root, split, corpus, work, regime, timing, references):
    from fidetype.adapters import toronto_semg as T

    prep.RAW, prep.CACHE = root, work / "cache"
    order = {rec.key: i for i, rec in enumerate(T.list_recordings(root / "CleanData"))}

    def replacement(rec, shape):
        channels, samples = shape
        return noise_samples(order[rec.key], 0, samples, channels).T

    prep.main(replace_samples=replacement if timing else None)
    units = checked_units(split, root, cache=str(prep.CACHE), sentences=str(corpus))
    sentences = tracks.select_units(split, units, "test", "sentence")
    trainer.CACHE, trainer.RUNS = prep.CACHE, work / "fits"
    trainer.RUNS.mkdir()
    trainer.LOGF = trainer.RUNS / "train.log"
    samples, y, file_idx, files = trainer.load()
    folds, _ = trainer.splits(files, file_idx)
    runs = {"cross-session": ["xsession"], "session-calibrated": ["calib_a"],
            "cross-subject": [k for k in folds if k.startswith("xsubject_f")]}[regime]
    predictions = np.full(len(y), -1, dtype=np.int64)
    data = trainer.torch.from_numpy(samples)
    for name in runs:
        trainer.run_one(name, folds[name], data, y, files, file_idx, trainer.torch.device("cpu"))
        with np.load(trainer.RUNS / name / "preds.npz", allow_pickle=False) as archive:
            indices, logits = archive["idx"], archive["logits"]
            if (not np.array_equal(indices, folds[name][2]) or logits.shape != (len(indices), 27)
                    or not np.isfinite(logits).all() or (predictions[indices] >= 0).any()):
                raise ValueError("Toronto predictions do not cover their registered fold")
            predictions[indices] = logits.argmax(1)
    # toronto_trials identifies a press by its ordinal among the retained windows of its recording.
    positions = defaultdict(int)
    lookup = {}
    for i, fi in enumerate(file_idx):
        key = files[fi]["key"]
        lookup[f"{key}#{positions[key]}"] = i
        positions[key] += 1
    by_user = defaultdict(list)
    for sentence in sentences:
        indices = [lookup[k] for k in sentence.ref["presses"]]
        by_user[sentence.group].extend(indices)
        text = "".join(T.KEY_CHARS[label] for label in y[indices])
        references.add(tracks.id_hash("toronto-semg", sentence.id),
                       tracks.group_hash("toronto-semg", sentence.group), text)
    counts = {}
    for user, indices in by_user.items():
        if (predictions[indices] < 0).any():
            raise ValueError("composed press lacks a held-out prediction")
        counts[user] = (len(indices), int(np.sum(predictions[indices] == y[indices])))
    with np.load(prep.CACHE / "windows.npz", allow_pickle=False) as z:
        alignment = hashlib.sha256((prep.CACHE / "files.json").read_bytes())
        for field in ("file_idx", "label", "t", "press_idx"):
            alignment.update(z[field].tobytes())
    return counts, alignment.digest()


def toronto_counts(root, split, corpus, regime, work, references):
    prep = module(TORONTO / "prep.py")
    trainer = module(TORONTO / "train.py")
    # Each arm has a fresh private directory; the historical trainer can only resume inside it.
    tmp = Path(mkdtemp(dir=work, prefix="timing-"))
    with (tmp / "local.log").open("w", encoding="utf-8") as log, contextlib.redirect_stdout(log):
        paired_refs = ReferenceDigest()
        real, left = toronto_arm(prep, trainer, root, split, corpus, tmp / "real", regime, False, references)
        timing, right = toronto_arm(prep, trainer, root, split, corpus, tmp / "timing", regime, True, paired_refs)
    if (left != right or references.digest() != paired_refs.digest() or real.keys() != timing.keys()
            or any(real[k][0] != timing[k][0] for k in real)):
        raise ValueError("Toronto arm alignments differ")
    return [(n, hits, timing[k][1]) for k, (n, hits) in real.items()]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submission", required=True, type=Path, help="original v0.2 oracle decoder submission")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--sentences", type=Path, help="Toronto composition corpus")
    parser.add_argument("--work", type=Path, help="existing private Toronto scratch directory")
    args = parser.parse_args(argv)
    if args.out.resolve().is_relative_to(HERE.parents[1]) or (
        args.work and args.work.resolve().is_relative_to(HERE.parents[1])
    ):
        parser.error("choose private evidence and working paths outside the checkout")
    manifest = load_manifest(args.submission)
    track = manifest.track
    regime = manifest.regime
    split = tracks.load_split(track)
    binding = run_binding(args.submission, split)
    references = ReferenceDigest()
    if args.out.exists() or args.out.is_symlink():
        raise FileExistsError("choose a new evidence file")
    if track == "toronto-semg":
        if args.sentences is None or args.work is None or not args.work.is_dir():
            parser.error("Toronto requires --sentences and an existing private --work directory")
        counts = toronto_counts(args.data, split, args.sentences, regime, args.work, references)
    elif track == "kt-semg":
        counts = kt_counts(args.data, split, references)
    else:
        counts = module(HERE / "run.py").emg(args.data, references=references)
    if run_binding(args.submission, split) != binding:
        raise ValueError("submission changed during the paired fit")
    payload = json.dumps(dict(schema=SCHEMA, binding=binding, reference_sha256=references.digest(), counts=counts),
                         allow_nan=False) + "\n"
    with args.out.open("x", encoding="utf-8") as dst:
        dst.write(payload)


if __name__ == "__main__":
    main()
