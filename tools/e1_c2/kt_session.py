"""In-memory generated KT training sessions for P11-06 / P15-08.

Supply an independently frozen train-only tuple of Pins in pooling order and
its separately held roster_digest. Each Pin binds the original source identity
and row count to kt_labels.digest and SHA-256 of every 32-channel row (C-order
little-endian float32, including the tail). read_packets(source_sha256) yields
(observed_source_sha256, start_sample, rows) in order. No file discovery.

Upstream must verify physical identity, split exclusions, roster completeness
and order, channel layout, units, continuity and all kt_labels clock and press
assumptions. Matching bytes cannot establish these facts or permission.
Use frames and targets with the same zero-based roster position and half-open
frame bounds. Frames are already normalized. Never use events at inference.
"""

from dataclasses import dataclass
from hashlib import sha256
import json
import re

import numpy as np

from tools.causal_emg.kt_power import CHANNELS, HOP, WIN, StreamingPower
from . import kt_labels


_BLOCK = (262_144 - WIN) // HOP + 1  # P11-01 prep.session_features
_SHAPE = (CHANNELS, 12)


@dataclass(frozen=True, repr=False)
class Pin:
    source_sha256: str
    n_samples: int
    labels_sha256: str
    samples_sha256: str


def roster_digest(roster: tuple[Pin, ...]) -> str:
    rows = [(p.source_sha256, p.n_samples, p.labels_sha256, p.samples_sha256) for p in roster]
    return sha256(json.dumps(["kt-train-v1", rows], separators=(",", ":")).encode("ascii")).hexdigest()


@dataclass(frozen=True, repr=False)
class Training:
    mean: np.ndarray
    std: np.ndarray
    _cache: tuple[np.ndarray, ...]
    _labels: tuple[kt_labels.Labels, ...]

    @property
    def lengths(self):
        return tuple(len(x) for x in self._cache)

    def _check(self, index, start, stop):
        if not (type(index) is int and 0 <= index < len(self._cache)
                and type(start) is int and type(stop) is int and 0 <= start < stop <= len(self._cache[index])):
            raise ValueError("invalid training range")

    def frames(self, index, start, stop):
        self._check(index, start, stop)
        return (self._cache[index][start:stop].astype(np.float32) - self.mean) / self.std

    def targets(self, index, start, stop):
        self._check(index, start, stop)
        return self._labels[index].window(start, stop)


def _stream(pin, count, read_packets):
    power = StreamingPower(sample_rate_hz=2000)
    cache = np.empty((count, *_SHAPE), np.float16)
    block = np.empty((min(count, _BLOCK), *_SHAPE), np.float32)
    sums = np.zeros(_SHAPE, np.float64)
    squares = np.zeros_like(sums)
    used = 0

    def emit(_, frame):
        nonlocal used
        block[used % _BLOCK] = frame
        used += 1
        if used % _BLOCK == 0 or used == count:
            chunk = block[:(used - 1) % _BLOCK + 1]
            sums[:] += chunk.sum(axis=0, dtype=np.float64)
            squares[:] += np.square(chunk, dtype=np.float64).sum(axis=0)
            cache[used - len(chunk):used] = chunk

    digest = sha256()
    for source, start, rows in read_packets(pin.source_sha256):
        if (type(source) is not str or source != pin.source_sha256 or type(start) is not int
                or type(rows) is not np.ndarray or rows.dtype != np.dtype("<f4")
                or rows.ndim != 2 or rows.shape[1] != CHANNELS or start + len(rows) > pin.n_samples):
            raise ValueError("invalid training packet")
        owned = rows.copy(order="C")
        digest.update(owned)
        power.push(owned, start_sample=start, emit=emit)
    power.finish(n_samples=pin.n_samples)
    if used != count or digest.hexdigest() != pin.samples_sha256:
        raise ValueError("training signal mismatch")
    cache.flags.writeable = False
    return cache, sums, squares


def prepare(sessions: tuple[kt_labels.Session, ...], read_packets, *,
            roster: tuple[Pin, ...], expected_sha256: str) -> Training:
    """Authenticate all metadata before requesting the first packet."""
    if (type(roster) is not tuple or not roster or type(sessions) is not tuple
            or len(sessions) != len(roster) or type(expected_sha256) is not str
            or any(type(p) is not Pin or type(p.n_samples) is not int
                   or any(type(h) is not str or not re.fullmatch("[0-9a-f]{64}", h)
                          for h in (p.source_sha256, p.labels_sha256, p.samples_sha256)) for p in roster)
            or len({p.source_sha256 for p in roster}) != len(roster)
            or len({p.samples_sha256 for p in roster}) != len(roster)
            or roster_digest(roster) != expected_sha256):
        raise ValueError("invalid training roster")
    labels = tuple(kt_labels.labels(s, expected_sha256=p.labels_sha256) for s, p in zip(sessions, roster))
    if any(s.source_sha256 != p.source_sha256 or s.n_samples != p.n_samples
           for s, p in zip(sessions, roster)):
        raise ValueError("inconsistent training identities")

    cache = []
    sums = np.zeros(_SHAPE, np.float64)
    squares = np.zeros_like(sums)
    for pin, lab in zip(roster, labels):
        try:
            frames, first, second = _stream(pin, lab.n_frames, read_packets)
        except Exception:
            pass
        else:
            cache.append(frames)
            sums += first
            squares += second
            continue
        raise ValueError("unverified KT training stream")
    n = sum(map(len, cache))
    mean = sums / n
    std = np.sqrt(np.maximum(squares / n - mean**2, 1e-8))
    mean, std = mean.astype(np.float32), std.astype(np.float32)
    mean.flags.writeable = std.flags.writeable = False
    return Training(mean, std, tuple(cache), labels)
