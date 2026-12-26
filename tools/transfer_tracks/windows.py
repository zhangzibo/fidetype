"""Single-pass, session-relative EMG range readers for the paired transfer tracks."""

from collections.abc import Callable
from dataclasses import dataclass
from itertools import chain, groupby, islice

import numpy as np

from . import tracks as t


RATE = 2000
WINDOW = 4 * RATE
BIN = 40
LABELS = {token: i for i, token in enumerate(t.TOKENS) if i}


@dataclass(frozen=True, repr=False)
class Session:
    dataset: str
    split: str
    person: int
    session: int
    rate_hz: int
    sample_count: int


@dataclass(frozen=True, repr=False)
class Block:
    """Dense rows from start, with events in absolute session sample coordinates."""
    key: t.Key
    start: int
    samples: np.ndarray
    events: tuple[tuple[int, str], ...]


RangeReader = Callable[[t.Key, int, int], Block]


def _key(key):
    # Named tuples compare equal to plain tuples, and False compares equal to zero.
    if (type(key) is not t.Key or len(key) != 5 or type(key.dataset) is not str
            or type(key.split) is not str or any(type(i) is not int or i < 0 for i in key[2:])):
        raise ValueError("invalid reader key")
    return key


def _check(plan, sessions):
    if (type(plan) is not t.Plan or type(plan.target) is not str
            or type(plan.source) is not tuple or type(sessions) is not tuple):
        raise ValueError("invalid roster")
    for key in plan.source:
        _key(key)
    t._check(plan)

    # Count only contiguous zero-based runs, then compare with the independent durations.
    generic = (k for k in plan.source if k.split == "generic_train")
    expected = {}
    for identity, keys in groupby(generic, key=lambda k: k[:4]):
        if identity in expected:
            raise ValueError("reopened generic session")
        for index, key in enumerate(keys):
            if key.index != index:
                raise ValueError("missing or out-of-order generic window")
            expected[identity] = index + 1
    for split, group in (("personal_train", plan.adapt), ("test", plan.test)):
        for ordinal, count in group:
            expected[plan.target, split, plan.person, ordinal] = count

    if len(sessions) != len(expected):
        raise ValueError("incomplete or extra EMG sessions")
    for s, (identity, count) in zip(sessions, expected.items()):
        if (type(s) is not Session or type(s.rate_hz) is not int or s.rate_hz != RATE
                or type(s.sample_count) is not int or s.sample_count < WINDOW
                or _key(t.Key(s.dataset, s.split, s.person, s.session, 0))[:4] != identity):
            raise ValueError("unexpected EMG session")
        if s.sample_count // WINDOW != count:
            raise ValueError("session window count mismatch")


def _labels(events, start, stop):
    if type(events) is not tuple:
        raise ValueError("expected ordered events")
    previous = start - 1
    labels = []
    for event in events:
        if (type(event) is not tuple or len(event) != 2 or type(event[0]) is not int
                or not previous < event[0] < stop or type(event[1]) is not str or not event[1]):
            raise ValueError("invalid or ambiguous event")
        previous, token = event
        if token in LABELS:
            labels.append(LABELS[token])
    return tuple(labels)


def _rms(x):
    if type(x) is not np.ndarray or x.shape != (WINDOW, 32) or x.dtype.kind not in "fiu":
        raise ValueError("expected a complete 32-channel window")
    # Same peak scaling as causal_emg.replay.rms_frames, without assigning
    # the KT device profile to research EMG.
    bins = x.astype(np.float64).reshape(-1, BIN, 32)
    if not np.isfinite(bins).all():
        raise ValueError("nonfinite EMG samples")
    peak = np.max(np.abs(bins), axis=1, keepdims=True)
    np.divide(bins, peak, out=bins, where=peak != 0)
    return peak[:, 0] * np.sqrt(np.mean(bins**2, axis=1))


def readers(plan: t.Plan, sessions: tuple[Session, ...], read_range: RangeReader,
            implants: t.Reader) -> tuple[t.Reader, t.Reader]:
    """Bind one benchmark call. Both readers share its strict, lazy access order."""
    _check(plan, sessions)
    if not callable(read_range) or not callable(implants):
        raise ValueError("missing reader")
    order = chain(plan.source, islice(t._windows(plan, "personal_train"), 150),
                  t._windows(plan, "test"))
    expected = next(order)

    def read(key, heldout):
        nonlocal expected
        if _key(key) != expected or (key.split == "test") != heldout:
            raise ValueError("unexpected window or reader")
        expected = None  # Fail closed on reentry or an incomplete read.
        start = key.index * WINDOW
        stop = start + WINDOW
        try:
            item = implants(key) if key.split == "train" else read_range(key, start, stop)
        except Exception:
            raise ValueError("source read failed") from None
        if key.split == "train":
            if type(item) is not t.Example or _key(item.key) != key:
                raise ValueError("unexpected implant example")
            result = item
        else:
            if (type(item) is not Block or _key(item.key) != key
                    or type(item.start) is not int or item.start != start):
                raise ValueError("unexpected EMG range")
            labels = _labels(item.events, start, stop)
            result = t.Example(key, _rms(item.samples), labels)
        expected = next(order, None)
        return result

    return lambda key: read(key, False), lambda key: read(key, True)
