"""P15-67 stage zero on generated H2 metadata only. No neural input or fitting.

An independent verifier must establish the held-in calibration release, file
identities, complete 20 ms clocks and stable start-time order. Assign opaque
globally unique integer uids to original trials (local NWB indices can repeat).
Pin metadata_digest and reference_digest separately upstream. Each reference
digest covers ordered (observed Key, raw cue) pairs, date then row, for one
role only. Supply the source vocabulary from that same admitted preparation.
These checks bind observations to the pins, without proving their provenance.
"""

from hashlib import sha256
import json
import re
from typing import NamedTuple

import numpy as np

from .session_sampler import VOCAB

_DATES = ("20220603", "20220606", "20220613", "20220615", "20220622")
_COUNTS = (48, 47, 48, 36, 48)
_BUDGETS = (3, 12, 24)
_MAP = str.maketrans({">": " ", "~": "."})
_TOKENS = {c: i for i, c in enumerate(VOCAB)}


class Key(NamedTuple):
    date: str
    row: int
    uid: int


class Trial(NamedTuple):
    key: Key
    start: float
    stop: float


class Session(NamedTuple):
    date: str
    timestamps: np.ndarray
    trials: tuple[Trial, ...]


class Pins(NamedTuple):
    metadata: str
    training: str


def _encode(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False).encode("ascii")


def metadata_digest(sessions):
    h = sha256(b"h2-metadata-v1")
    for session in sessions:
        ts = session.timestamps
        h.update(_encode((session.date, session.trials, ts.dtype.str, ts.shape)))
        h.update(ts.tobytes())
    return h.hexdigest()


def reference_digest(rows):
    return sha256(_encode(("h2-references-v1", rows))).hexdigest()


def _pin(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value)


def _key(k):
    return (type(k) is Key and type(k.date) is str and type(k.row) is int
            and type(k.uid) is int and k.uid >= 0)


def _layout(sessions, pins):
    if (type(pins) is not Pins or not _pin(pins.metadata) or not _pin(pins.training)
            or type(sessions) is not tuple or len(sessions) != len(_DATES)):
        raise ValueError("expected pinned H2 metadata")
    by_date, lengths, seen = {}, {}, set()
    for session, date, count in zip(sessions, _DATES, _COUNTS):
        if (type(session) is not Session or type(session.date) is not str or session.date != date
                or type(session.trials) is not tuple or len(session.trials) != count):
            raise ValueError("unexpected session order or count")
        ts = session.timestamps
        if (type(ts) is not np.ndarray or ts.ndim != 1 or ts.dtype != np.float64 or not ts.size
                or not np.isfinite(ts).all() or not (ts[1:] > ts[:-1]).all()):
            raise ValueError("invalid bin timestamps")
        keys, spans = [], []
        previous = -np.inf
        for i, trial in enumerate(session.trials):
            if (type(trial) is not Trial or not _key(trial.key) or trial.key.date != date
                    or trial.key.row != i or trial.key.uid in seen
                    or any(type(t) not in (float, np.float64) or not np.isfinite(t)
                           for t in (trial.start, trial.stop))
                    or not previous < trial.start < trial.stop):
                raise ValueError("invalid trial identity or timing")
            previous = trial.start
            seen.add(trial.key.uid)
            keys.append(trial.key)
            lo, hi = map(int, np.searchsorted(ts, (trial.start, trial.stop), side="left"))
            if lo >= hi:
                raise ValueError("empty trial interval")
            spans.append((lo, hi))
            if i < 24:
                lengths[trial.key] = 2 * (hi - lo)
        if max(hi for _, hi in spans[:24]) > spans[-10][0]:
            raise ValueError("shared train/test bins")
        by_date[date] = keys
    if metadata_digest(sessions) != pins.metadata:
        raise ValueError("metadata pin mismatch")
    return by_date, lengths


def _references(keys, read, expected):
    rows = []
    for key in keys:
        observed, cue = read(key)
        if not _key(observed) or observed != key or type(cue) is not str or not cue:
            raise ValueError("unexpected trial or empty reference")
        rows.append((observed, cue))
    if reference_digest(rows) != expected:
        raise ValueError("reference pin mismatch")
    try:
        return {k: tuple(_TOKENS[c] for c in raw.translate(_MAP)) for k, raw in rows}
    except KeyError:
        raise ValueError("unsupported H2 symbol") from None


def _pool(by_date, b):
    return [k for keys in by_date.values() for k in keys[:b]]


def _test(by_date):
    return [k for keys in by_date.values() for k in keys[-10:]]


def admit(sessions, read_train, *, pins, vocab, controls):
    """Validate all training assignments. Inject the reviewed controls module."""
    if (type(vocab) not in (tuple, list) or any(type(v) is not str for v in vocab)
            or len(vocab) != 98 or tuple(vocab) != tuple(_TOKENS)):
        raise ValueError("unexpected source vocabulary")
    by_date, lengths = _layout(sessions, pins)
    targets = _references(_pool(by_date, 24), read_train, pins.training)
    pools, test = controls.prepare_trials("emg", by_date, lengths, targets)
    if test != _test(by_date) or set(pools) != set(_BUDGETS):
        raise ValueError("unexpected held roles or budgets")
    draws = {None} | {(s, j) for s in range(60, 65) for j in range(3)}
    result = {}
    for b in _BUDGETS:
        ids, orders = pools[b]
        if ids != _pool(by_date, b) or set(orders) != draws:
            raise ValueError("unexpected training pool or incomplete C2 schedule")
        frames = sum(lengths[k] for k in ids)
        chars = sum(len(targets[k]) for k in ids)
        result[b] = dict(trials=len(ids), frames=frames, characters=chars, frames_per_character=frames / chars)
    return result


def audit_overlap(sessions, read_train, read_test, *, pins, test_sha256):
    """Isolated recurrence audit. Release counts only, never references to fitting."""
    if not _pin(test_sha256):
        raise ValueError("expected independent audit pin")
    by_date, _ = _layout(sessions, pins)
    train = _references(_pool(by_date, 24), read_train, pins.training)
    test = _references(_test(by_date), read_test, test_sha256)
    counts = {}
    for b in _BUDGETS:
        # Frozen overlap_counts counts test trials, even for duplicate mapped cues.
        texts = {train[k] for k in _pool(by_date, b)}
        counts[b] = sum(y in texts for y in test.values())
    if counts != {3: 0, 12: 0, 24: 1}:
        raise ValueError("historical recurrence mismatch")
    return counts
