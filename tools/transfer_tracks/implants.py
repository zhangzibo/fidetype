"""Prospective P15-09 implant training inputs. No file discovery or held reader."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from . import tracks as t, windows as w


@dataclass(frozen=True, repr=False)
class Trial:
    """Independent split role and native [start, stop) bounds for a whole sentence."""
    key: t.Key
    role: str
    bin_ms: int
    start: int
    stop: int
    bins: int  # Stated writing length for Willett, full trial length for T15.


@dataclass(frozen=True, repr=False)
class Sentence:
    observed: Trial
    frames: np.ndarray
    transcript: str


def _check(trial):
    if (type(trial) is not Trial or w._key(trial.key).split != "train"
            or trial.key.dataset not in ("willett", "t15")
            or type(trial.role) is not str or trial.role != "train"):
        raise ValueError("expected an implant training trial")
    handwriting = trial.key.dataset == "willett"
    if (any(type(v) is not int for v in (trial.bin_ms, trial.start, trial.stop, trial.bins))
            or trial.bin_ms != (10 if handwriting else 20)
            or trial.start < 0 or trial.stop - trial.start != trial.bins
            or trial.bins < (2 if handwriting else 1) or (not handwriting and trial.start)):
        raise ValueError("invalid sentence timing")


def _example(trial, sentence):
    if type(sentence) is not Sentence:
        raise ValueError("expected one sentence")
    _check(sentence.observed)
    if sentence.observed != trial:
        raise ValueError("unexpected sentence identity or bounds")
    key = trial.key
    x, text = sentence.frames, sentence.transcript
    if (type(x) is not np.ndarray or x.shape != (trial.bins, t.CHANNELS[key.dataset])
            or x.dtype.kind not in "fiu" or type(text) is not str):
        raise ValueError("invalid sentence payload")
    if key.dataset == "willett":
        # Both operands and their sum must be exact in float64.
        if x.dtype.kind not in "iu" or x.min() < 0 or int(x.max()) > 2**52:
            raise ValueError("invalid handwriting counts")
        pairs = x[:trial.bins // 2 * 2].reshape(-1, 2, 192)
        frames = pairs.sum(axis=1, dtype=np.float64)
        text = text.replace(">", " ")
    else:
        frames = x.astype(np.float64)
        if not np.isfinite(frames).all():
            raise ValueError("nonfinite speech features")
    labels = tuple(w.LABELS[c] for c in text if c in w.LABELS)
    if (not labels or len(labels) + sum(a == b for a, b in zip(labels, labels[1:])) > len(frames)):
        raise ValueError("empty or unalignable sentence")
    return t.Example(key, frames, labels)


def reader(plan: t.Plan, approved: tuple[Trial, ...],
           load_train: Callable[[t.Key, int, int], Sentence]) -> t.Reader:
    """Bind an independently supplied training roster before the first payload read."""
    if (type(plan) is not t.Plan or type(plan.target) is not str or type(plan.source) is not tuple
            or type(approved) is not tuple or not callable(load_train)):
        raise ValueError("invalid implant binding")
    for key in plan.source:
        w._key(key)
    t._check(plan)
    for trial in approved:
        _check(trial)
    if tuple(s.key for s in approved) != tuple(k for k in plan.source if k.split == "train"):
        raise ValueError("implant roster mismatch")
    ends = {}
    for trial in sorted(approved, key=lambda s: s.start):
        if trial.key.dataset == "willett":
            session = trial.key.person, trial.key.session
            if trial.start < ends.get(session, 0):
                raise ValueError("overlapping writing intervals")
            ends[session] = trial.stop

    pending = iter(approved)
    expected = next(pending)

    def read(key):
        nonlocal expected
        if expected is None or w._key(key) != expected.key:
            raise ValueError("unexpected implant request")
        trial, expected = expected, None  # Block reentry and retries on a failed read.
        try:
            sentence = load_train(key, trial.start, trial.stop)
        except Exception:
            raise ValueError("implant read failed") from None
        result = _example(trial, sentence)
        expected = next(pending, None)
        return result

    return read
