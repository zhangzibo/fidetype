"""Generated-only KT split for the unregistered whole-run draft.

An independent verifier must pin all 16 Run records and the current tuple
of additional reserved run numbers with digest(). Verify physical identity,
permissions, prior use, audit/transfer/calibration holds and kt_session clock
and sample assumptions upstream. A hash cannot establish any of them.
The latest run is an internal holdout with historical exposure. Supply only
its metadata, no labels or noise pin. Never derive authority from the input.

paired() requests read_labels(number) -> kt_labels.Session only for training.
read_packets(source_sha256) follows kt_session.prepare. Noise pins use
kt_noise's chronological training ordinals. No held reader or evaluation.
"""

from dataclasses import astuple, dataclass
from hashlib import sha256
import json
import re

from . import kt_labels, kt_noise, kt_sampler, kt_session


# Exclude the full guard pool (14-16, 19, 22-23) and SDK calibration/test (21-29).
_CANDIDATES = frozenset((*range(1, 14), 17, 18, 20))


@dataclass(frozen=True, repr=False)
class Run:
    number: int
    role: str
    cleared: bool
    origin_us: int
    n_samples: int
    source_sha256: str
    samples_sha256: str
    labels_sha256: str | None = None
    noise_sha256: str | None = None


def digest(runs: tuple[Run, ...], *, reserved: tuple[int, ...]) -> str:
    """Canonical private commitment independent of metadata delivery order."""
    rows = [astuple(r) for r in sorted(runs, key=lambda r: r.number)]
    return sha256(json.dumps(["kt-split-v1", rows, sorted(reserved)], separators=(",", ":")).encode()).hexdigest()


def _pin(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def split(runs, *, reserved, expected_sha256):
    """Return chronological training metadata and the last run, or refuse."""
    if (not _pin(expected_sha256) or type(reserved) is not tuple
            or any(type(i) is not int or not 1 <= i <= 29 for i in reserved)
            or len(set(reserved)) != len(reserved) or not _CANDIDATES.isdisjoint(reserved)
            or type(runs) is not tuple or len(runs) != 16
            or any(type(r) is not Run or type(r.number) is not int or r.cleared is not True
                   or type(r.role) is not str or type(r.origin_us) is not int or r.origin_us < 0
                   or type(r.n_samples) is not int or r.n_samples < kt_session.WIN
                   or not _pin(r.source_sha256) or not _pin(r.samples_sha256) for r in runs)
            or {r.number for r in runs} != _CANDIDATES
            or len({r.source_sha256 for r in runs}) != 16):
        raise ValueError("invalid KT candidates or reservations")

    ordered = tuple(sorted(runs, key=lambda r: r.origin_us))
    train, held = ordered[:-1], ordered[-1]
    if (any(a.origin_us + 500 * a.n_samples > b.origin_us for a, b in zip(train, ordered[1:]))
            or held.role != "holdout" or held.labels_sha256 is not None or held.noise_sha256 is not None
            or any(r.role != "train" or r.n_samples < kt_session.WIN + kt_session.HOP * kt_sampler.WINDOW
                   or not _pin(r.labels_sha256) or not _pin(r.noise_sha256) for r in train)
            or len({r.labels_sha256 for r in train}) != 15
            or len({r.samples_sha256 for r in runs} | {r.noise_sha256 for r in train}) != 31
            or digest(runs, reserved=reserved) != expected_sha256):
        raise ValueError("inconsistent KT split")
    return train, held


def paired(runs, read_labels, read_packets, *, reserved, expected_sha256):
    train, _ = split(runs, reserved=reserved, expected_sha256=expected_sha256)
    sessions = []
    for r in train:
        try:
            s = read_labels(r.number)
            kt_labels.labels(s, expected_sha256=r.labels_sha256)
        except Exception:
            pass
        else:
            if (s.source_sha256, s.origin_us, s.n_samples) == (r.source_sha256, r.origin_us, r.n_samples):
                sessions.append(s)
                continue
        raise ValueError("unverified KT training session")

    roster = tuple(kt_session.Pin(r.source_sha256, r.n_samples, r.labels_sha256, r.samples_sha256)
                   for r in train)
    return kt_noise.paired(tuple(sessions), read_packets, roster=roster,
                           expected_sha256=kt_session.roster_digest(roster),
                           noise_sha256=tuple(r.noise_sha256 for r in train))
