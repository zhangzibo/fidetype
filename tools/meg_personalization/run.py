"""Compare three synchronous MEG key decoders. The CLI generates all inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections.abc import Iterable

import numpy as np
from numpy.typing import NDArray

from fidetype.data.preprocess import assign_split
from fidetype.data.spanishbcbl import EXCLUDED_SUBJECTS, N_TRAINING_TRIALS, participant_id
from fidetype.decoders.keystroke import (
    N_BINS,
    N_CLASSES,
    KeyTrial,
    key_class,
    trials_from_segments,
)
from fidetype.streams.vocab import normalize_text

Matrix = NDArray[np.float64]
Labels = NDArray[np.int64]
STEPS = 40


def require(valid: bool) -> None:
    if not valid:
        raise ValueError("invalid trial, split or numerical input")


def person(subject: str) -> str:
    require(type(subject) is str and re.fullmatch(r"S[1-9][0-9]?", subject) is not None)
    number = int(subject[1:])
    require(number <= 25 and number not in EXCLUDED_SUBJECTS)
    return participant_id(number)


def check_unique(rows: Matrix, seen: set[bytes]) -> None:
    """Canonicalize signed zeros in the owned matrix, including zeros from division."""
    rows[rows == 0] = 0.0
    for row in rows:
        digest = hashlib.sha256(row.tobytes()).digest()
        require(digest not in seen)
        seen.add(digest)


class Roster:
    """Snapshot one role at a time. Never retain prompts or output trial identities."""

    def __init__(self) -> None:
        self.trials: set[str] = set()
        self.raw_keys: set[bytes] = set()
        self.normalized_keys: set[bytes] = set()
        self.width = 0

    def collect(self, trials: Iterable[KeyTrial], subjects: tuple[str, ...],
                session: str, split: str, count: int | None = None) -> tuple[Matrix, Labels]:
        seen: set[str] = set()
        last: dict[str, tuple[str, int]] = {}
        features, labels = [], []
        for t in trials:
            require(count is None or len(features) < count)
            require(t.subject in subjects and t.session == session and t.block in ("block1", "block2"))
            require(t.is_training is False and type(t.trial_idx) is int and t.trial_idx >= N_TRAINING_TRIALS)
            require(t.trial_id not in self.trials)
            position = (t.block, t.trial_idx)
            require(position > last.get(t.subject, ("", -1)))
            last[t.subject] = position
            self.trials.add(t.trial_id)
            seen.add(t.subject)
            require(bool(normalize_text(t.target_text)) and assign_split(t.target_text) == t.split == split)

            x, y, times = map(np.asarray, (t.features, t.labels, t.key_times))
            require(x.dtype.kind in "fiu" and y.dtype.kind in "iu" and times.dtype.kind in "fiu")
            require(x.ndim == 2 and len(x) > 0 and y.shape == times.shape == (len(x),))
            self.width = self.width or x.shape[1]
            require(x.shape[1] == self.width and 0 < self.width <= 306 * N_BINS and self.width % N_BINS == 0)
            require(bool(np.isfinite(times).all() and times[0] >= 0 and (times[1:] >= times[:-1]).all()))
            require(y.tolist() == [key_class(ch) for ch in t.key_chars])
            x = np.array(x, dtype="<f8", order="C", copy=True)
            require(bool(np.isfinite(x).all()))
            check_unique(x, self.raw_keys)
            features.append(x)
            labels.append(y.astype(np.int64, copy=True))
        require(seen == set(subjects) and (count is None or len(features) == count))
        # Per-key normalization has no fitted state to share across arms or trials.
        data = np.vstack(features)
        norm = np.linalg.norm(data, axis=1, keepdims=True)
        require(bool(np.isfinite(norm).all() and (norm > 0).all()))
        normalized = data / norm
        check_unique(normalized, self.normalized_keys)
        return normalized, np.concatenate(labels)


def fit(x: Matrix, y: Labels, initial: Matrix | None = None) -> Matrix:
    """Full-batch gradient descent on mean softmax cross-entropy, unit step."""
    require(len(np.unique(y)) >= 2)
    weights = np.zeros((x.shape[1], N_CLASSES)) if initial is None else initial.copy()
    for _ in range(STEPS):
        scores = x @ weights
        p = np.exp(scores - scores.max(axis=1, keepdims=True))
        p /= p.sum(axis=1, keepdims=True)
        p[np.arange(len(y)), y] -= 1
        weights -= x.T @ p / len(y)
    require(bool(np.isfinite(weights).all()))
    return weights


def compare(pool: Iterable[KeyTrial], calibration: Iterable[KeyTrial], test: Iterable[KeyTrial],
            *, sources: tuple[str, ...], target: str, shots: int, test_trials: int) -> dict[str, object]:
    """Use separate people for pretraining and separate sessions for adaptation and scoring."""
    require(type(sources) is tuple and len(sources) >= 2)
    require(len({person(s) for s in (*sources, target)}) == len(sources) + 1)
    require(type(shots) is int and shots > 0 and type(test_trials) is int and test_trials > 0)
    roster = Roster()
    with np.errstate(invalid="raise", divide="raise", over="raise"):
        px, py = roster.collect(pool, sources, "ses1", "train")
        frozen = fit(px, py)
        pool_trials = len(roster.trials)
        ax, ay = roster.collect(calibration, (target,), "ses1", "train", shots)
        personal = fit(ax, ay, frozen)
        scratch = fit(ax, ay)
        # No access to the evaluation iterable until all three models are fixed.
        tx, ty = roster.collect(test, (target,), "ses2", "test", test_trials)
        scores = {}
        for name, weights in (("frozen", frozen), ("personal", personal), ("target_only", scratch)):
            errors = int(np.count_nonzero((tx @ weights).argmax(axis=1) != ty))
            scores[name] = {"errors": errors, "key_error_rate": errors / len(ty)}
    return {
        "source_people": len(sources), "pool_trials": pool_trials, "pool_keys": len(py),
        "calibration_trials": shots, "calibration_keys": len(ay), "test_trials": test_trials,
        "test_keys": len(ty), "classes": N_CLASSES, "steps_per_fit": STEPS, "arms": scores,
    }


def generated(subject: str, session: str, count: int, seed: int) -> Iterable[KeyTrial]:
    """Exercise the SDK window extractor with invented channels, onsets and prompts."""
    rng = np.random.default_rng(seed)
    split = "train" if session == "ses1" else "test"
    for index in range(count):
        for _ in range(1024):
            keys = rng.choice(list("abcdefgh"), size=6, replace=False).tolist()
            if assign_split("".join(keys)) == split:
                break
        else:
            raise RuntimeError("could not generate the requested sentence split")
        centres = [25 + 55 * i for i in range(len(keys))]
        data = rng.normal(0, 0.4, (12, centres[-1] + 35))
        for c, key in zip(centres, keys, strict=True):
            k = ord(key) - ord("a")
            data[k, c:c + 10] += 1.5
            # The target uses a different mapping in the remaining channels.
            data[8 + (k + int(subject == "S1")) % 4, c:c + 10] += 2
        segment = dict(start_sample=0, key_samples=centres, key_chars=keys, trial_idx=index + N_TRAINING_TRIALS,
                       split=split, is_training=False, target_text="".join(keys), typed_text="".join(keys))
        sidecar = dict(subject=subject, session=session, block="block1", segments=[segment])
        yield from trials_from_segments(data, 100.0, sidecar)


def demo(shots: int) -> dict[str, object]:
    sources = ("S2", "S3")
    pool = (t for seed, s in enumerate(sources, 1) for t in generated(s, "ses1", 8, seed))
    result = compare(pool, generated("S1", "ses1", shots, 3), generated("S1", "ses2", 6, 4),
                     sources=sources, target="S1", shots=shots, test_trials=6)
    return {"input": "generated", "timing": "oracle_key_onsets", **result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--demo", action="store_true", required=True)
    parser.add_argument("--shots", type=int, choices=range(1, 9), default=3, help="target training trials")
    print(json.dumps(demo(parser.parse_args().shots), allow_nan=False))
