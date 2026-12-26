"""P14-12 draft writing-only metadata gate. No MAT reader or fit permission.

Upstream independently authenticate ordered originals, permissions, unique headers,
timings (10 ms), channel order, SDK fingerprints from truth and duration, and
the private manifest. Supply separate trusted training pins over unpadded C-order
uint8 bytes after checking raw counts are real, finite integers in [0, 255].
Never infer evidence from the split or the loader. Keep later releases isolated
and independently pin their bytes at release. No text or held payloads enter here.
"""
from collections.abc import Callable
from dataclasses import dataclass
import re

import numpy as np

from . import prepare
from .windows import _check, _FIELDS, _roles


@dataclass(frozen=True, repr=False)
class Session:
    """SDK session name, neural matrix header shape and seven MAT vectors only."""
    name: str
    shape: tuple[int, int]
    fields: dict[str, np.ndarray]


@dataclass(frozen=True, repr=False)
class Cut:
    """Zero-based original index and start. All roles declare n_write and frames.

    Only training carries a digest here. Its trial.sha256 must agree with
    train_pins[trial.h] from an independent source before any loader call.
    """
    index: int
    start: int
    trial: prepare.VerifiedTrial


def _vector(v, flags):
    _check(type(v) is np.ndarray and v.size > 0
           and (v.ndim == 1 or (v.ndim == 2 and 1 in v.shape))
           and v.dtype.kind in ("biuf" if flags else "iuf"), "metadata_vector")
    _check(np.isfinite(v).all() and v.min() >= (0 if flags else 1)
           and v.max() <= (1 if flags else 2**31 - 1)
           and (v.dtype.kind != "f" or np.equal(v, np.floor(v)).all()), "metadata_value")
    return v.ravel().astype(np.int64, copy=False)


def _bounds(session):
    fields = session.fields
    _check(type(fields) is dict and fields.keys() == set(_FIELDS), "metadata_fields")
    go, end, length, label, flags, delay, blocks = (
        _vector(fields[k], k == "excludedSentences") for k in _FIELDS)
    _check(type(session.shape) is tuple and all(type(n) is int for n in session.shape)
           and session.shape == (len(blocks), 192), "signal_extent")
    _check(all(len(v) == len(flags) for v in (go, end, length, label, delay)), "trial_count")
    _check((delay <= go).all() and (end <= len(blocks)).all()
           and np.array_equal(end - go, length), "writing_bounds")

    # Zero-based writing [go-1, end-1). Protect [delay-1, end) including
    # the other end marker, in both directions and regardless of trial order.
    for i, (a, b) in enumerate(zip(go - 1, end - 1)):
        _check((blocks[a:b] == label[i]).all(), "writing_block")
        hit = (a < end) & (delay - 1 < b)
        hit[i] = False
        _check(not hit.any(), "trial_overlap")
    return go - 1, length, flags


def verify(sessions: tuple[Session, ...], manifest: tuple[Cut, ...],
           train_pins: dict[str, str]) -> tuple[prepare.VerifiedTrial, ...]:
    """Check all boundaries and SDK-ordered rows before any training byte request."""
    entries = prepare._entries()
    train = {e["h"] for e in entries if e["s"] == "train"}
    _check(type(sessions) is tuple and len(sessions) == 10 and type(manifest) is tuple
           and len(manifest) == len(entries) == 967, "roster")
    _check(type(train_pins) is dict and train_pins.keys() == train
           and all(type(h) is str and type(d) is str and re.fullmatch("[0-9a-f]{64}", d)
                   for h, d in train_pins.items()), "training_pins")
    sdk = iter(entries)
    rows = []
    excluded = 0
    for k, session in enumerate(sessions):
        _check(type(session) is Session and type(session.name) is str, "session")
        starts, lengths, flags = _bounds(session)
        roles = _roles(session.name, k, flags, sdk)
        for i, role in enumerate(roles):
            if role == "excluded":
                excluded += 1
                continue
            cut, entry = manifest[len(rows)], entries[len(rows)]
            _check(type(cut) is Cut and type(cut.index) is int and cut.index == i
                   and type(cut.start) is int and cut.start == starts[i], "cut_identity")
            row = cut.trial
            _check(type(row) is prepare.VerifiedTrial and type(row.session_index) is int
                   and row.session_index == k and all(type(getattr(row, key)) is str
                   and getattr(row, key) == entry[key] for key in ("u", "h", "g", "fp", "s")), "sdk_entry")
            _check(type(row.n_write) is int and type(row.frames) is int
                   and row.n_write == row.frames == lengths[i], "writing_length")
            if role == "train":
                _check(type(row.sha256) is str and row.sha256 == train_pins[row.h], "training_pin")
            else:
                _check(row.sha256 is None, "held_pin")
            rows.append(row)
    _check(next(sdk, None) is None and excluded == 33, "roster")
    return tuple(rows)


def prepare_training(sessions: tuple[Session, ...], manifest: tuple[Cut, ...],
                     train_pins: dict[str, str],
                     load_train: Callable[[str], tuple[str, np.ndarray]]) -> prepare.Prepared:
    """Compute training moments. load_train(hash) returns observed ID and uint8 counts."""
    rows = verify(sessions, manifest, train_pins)
    return prepare.prepare(rows, load_train)
