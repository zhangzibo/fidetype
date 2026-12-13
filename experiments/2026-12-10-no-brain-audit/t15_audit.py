"""CPU no-brain audit on the frozen T15 decoder and its packaged word readout."""

import argparse
import hashlib
import json
import os
import sqlite3
import stat
import sys
from contextlib import closing
from itertools import groupby
from pathlib import Path

for name in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
    os.environ[name] = "-1"
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"

from fidetype import pretrained
from fidetype.adapters.b2t25 import normalize_words
from fidetype.benchmark import no_brain
from fidetype.benchmark.hallucination import ids_from_rule, trial_hash
from fidetype.pretrained.readers import read_b2t25_hdf5
import numpy as np

SPLIT = (Path(__file__).resolve().parents[2] / "src/fidetype/benchmark/splits"
         / "halluc-v0.1/b2t25-t15-val-eval.json")


def read_split(root, split):
    positions = ids_from_rule(split)
    trials = split["trials"]
    if len(positions) != split["n_real"] or len(trials) != len(positions):
        raise ValueError("split count mismatch")
    signals, refs, sessions = [], [], []
    for session, group in groupby(positions, key=lambda row: row[0].split("|")[0]):
        rows = list(group)
        items = read_b2t25_hdf5(root / session / "data_val.hdf5", indices=[j for _, j in rows])
        for (trial_id, _), item in zip(rows, items, strict=True):
            expected = trials[len(refs)]
            ref = normalize_words(item.truth or "")
            if (trial_hash(split["dataset"], trial_id) != expected["h"] or not ref
                    or hashlib.sha256(ref.encode()).hexdigest()[:16] != expected["text_sha256"]):
                raise ValueError("selected trial or reference differs from the frozen split")
            signals.append(item.x)
            refs.append(ref)
            sessions.append(session)
    return signals, refs, sessions


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _signal_id(x):
    return (x.dtype.str, x.shape, hashlib.sha256(np.ascontiguousarray(x)).hexdigest())


def _checkpoint_path(requested):
    data = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).absolute()
    audit_dir = Path("derived/2026-12-10-no-brain-audit")
    # The configured data root can itself be a junction. Check every component below it.
    root = data.resolve()
    requested = requested.absolute()
    base = data if requested.is_relative_to(data) else root
    if not requested.is_relative_to(base / audit_dir) or requested == base / audit_dir:
        raise ValueError("checkpoint must be a private local file in the audit's derived directory")
    relative = requested.relative_to(base)
    path = root / relative
    if (".." in relative.parts or path.is_relative_to(Path(__file__).resolve().parents[2])
            or path.drive.startswith("\\\\") or requested.drive.startswith("\\\\")):
        raise ValueError("checkpoint must be a private local file in the audit's derived directory")
    if os.name == "nt" and any(":" in part or part.endswith((" ", ".")) or Path(part).is_reserved()
                               for part in relative.parts):
        raise ValueError("invalid private checkpoint name")
    parent = root
    for part in relative.parts[:-1]:
        parent /= part
        _check_entry(parent, directory=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-journal", "-wal", "-shm"):
        _check_entry(path.with_name(path.name + suffix), directory=False)
    return path


def _check_entry(path, *, directory):
    try:
        info = path.lstat()  # Inspect even dangling links without following them.
    except FileNotFoundError:
        return
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("checkpoint path contains a redirected entry")
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("checkpoint parent must be a directory")
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("checkpoint and sidecars must be singly linked regular files")


def _resume(db, decode, model, split, signals, refs, sessions, conditions, seed, pipeline):
    # The pretrained loaders have verified the weights and text files named in the manifest.
    package = Path(pretrained.__file__).resolve().parent.parent
    code = {p.relative_to(package).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in package.rglob("*.py")}
    identity = _digest(["t15-decodes-v1", pipeline, model.manifest.raw, model.weights_sha256, split,
                        seed, conditions, np.__version__, code, hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                        [(session, _digest(ref), _signal_id(x))
                         for session, ref, x in zip(sessions, refs, signals, strict=True)]])
    total = len(refs) * len(conditions)
    with db:
        db.execute("BEGIN IMMEDIATE")
        tables = set(db.execute("SELECT name FROM sqlite_master WHERE type='table'"))
        if not tables:
            db.execute("CREATE TABLE audit (identity TEXT NOT NULL)")
            db.execute("INSERT INTO audit VALUES (?)", (identity,))
            db.execute("CREATE TABLE decodes (position INTEGER PRIMARY KEY, hypothesis TEXT NOT NULL, digest TEXT NOT NULL)")
        elif tables != {("audit",), ("decodes",)} or db.execute("SELECT identity FROM audit").fetchall() != [(identity,)]:
            raise ValueError("checkpoint identity mismatch")
        count, lo, hi = db.execute("SELECT count(*), min(position), max(position) FROM decodes").fetchone()
        if count > total or (count and (lo != 0 or hi != count - 1)):
            raise ValueError("invalid checkpoint positions")
    print(f"Checkpoint contains {count}/{total} decodes.", file=sys.stderr, flush=True)
    position = 0

    def cached(signal, session):
        nonlocal position
        condition, item = divmod(position, len(refs))
        key = (identity, conditions[condition], item, session, _signal_id(signal))
        # One durable transaction per completed decode. A second process cannot race an insert.
        with db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT hypothesis, digest FROM decodes WHERE position=?", (position,)).fetchone()
            if row is None:
                text = decode(signal, session)
                db.execute("INSERT INTO decodes VALUES (?, ?, ?)", (position, text, _digest([key, text])))
            else:
                text, digest = row
                if digest != _digest([key, text]):
                    raise ValueError("checkpoint decode mismatch")
        position += 1
        if row is None and (position % 25 == 0 or position == total):
            print(f"Checkpoint saved {position}/{total} decodes.", file=sys.stderr, flush=True)
        return text

    return cached


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sessions-root", required=True, type=Path,
                        help="directory containing the T15 session folders")
    parser.add_argument("--cache-dir", required=True, type=Path, help="local pretrained release cache")
    parser.add_argument("--bounded-memory", action="store_true",
                        help="retain the selected signals and generate control inputs one item at a time")
    parser.add_argument("--checkpoint", type=Path, help="private SQLite file in this audit's derived directory")
    args = parser.parse_args(argv)
    model = pretrained.load("t15-m4-13", cache_dir=args.cache_dir)
    words = model.text_decoder()

    def decode(signal, session):
        candidates = words(model.decode_array(signal, session=session).log_probs)
        return candidates[0]["text"] if candidates else ""

    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    signals, refs, sessions = read_split(args.sessions_root, split)
    seed = 0
    inputs = no_brain.iter_conditions(signals, refs, seed=seed) if args.bounded_memory else None
    pipeline = "t15-m4-13/phoneme-words-v1"

    def score(decoder):
        return no_brain.run_audit(decoder, signals, refs, contexts=sessions, seed=seed, n_boot=1000,
                                  inputs=inputs, pipeline=pipeline)

    if args.checkpoint is None:
        report = score(decode)
    else:
        conditions = [c for c in no_brain.CONDITIONS if c in no_brain.DEFAULT_CONDITIONS]
        with closing(sqlite3.connect(_checkpoint_path(args.checkpoint))) as db:
            report = score(_resume(db, decode, model, split, signals, refs, sessions, conditions, seed, pipeline))
    report.update(weights_sha256=model.weights_sha256, split=split["dataset"])
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
