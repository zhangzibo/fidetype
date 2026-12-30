"""Bind independently verified T12 train-file metadata to the draft windows.

The caller authenticates original file bytes and positions, block chronology,
20 ms unpadded bins, tx1 then spikePow, SDK aliases and text fingerprints
outside this label-free adapter. origin is an independently assigned physical
trial digest stable across copies. Repeated origins or identical raw byte
digests stop admission. The verifier must also exclude overlapping cuts and
reuse across partitions. Distinct hashes alone cannot prove disjointness.
Permission for the entire requested raw support and pin custody are external.

Supply the independently held SHA-256 of compact ASCII JSON
["t12-source-v1", [row, ...]], rows as arrays in Position field order.
Use lowercase hex and the SDK session stem, zero-based index and blockIdx.
raw_sha256 covers the exact little-endian float32 bytes in the declared
contiguous order, which also determines the historical reduction layout.
"""
import hashlib
from itertools import groupby
import json
import re
from typing import NamedTuple

import numpy as np
from fidetype.benchmark import tracks

from . import normalize, selection


_TRACK = "b2t24-t12"


class Position(NamedTuple):
    session: str
    file_sha256: str
    index: int
    block: int
    bins: int
    origin: str
    unit: str
    fingerprint: str
    order: str
    raw_sha256: str


def _bind(inventory, expected_sha256):
    if type(inventory) is not tuple or type(expected_sha256) is not str:
        raise ValueError("missing ordered source inventory or pin")
    for p in inventory:
        if (type(p) is not Position
                or any(type(v) is not int or v < 0 for v in (p.index, p.block, p.bins))
                or not p.bins or type(p.session) is not str or type(p.unit) is not str
                or type(p.fingerprint) is not str or type(p.order) is not str or p.order not in ("C", "F")
                or any(type(v) is not str or not re.fullmatch("[0-9a-f]{64}", v)
                       for v in (p.file_sha256, p.origin, p.raw_sha256))):
            raise ValueError("invalid source position")
    data = json.dumps(["t12-source-v1", inventory], separators=(",", ":")).encode("ascii")
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError("source inventory pin mismatch")

    split = tracks.load_split(_TRACK)
    registry = json.dumps(split, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(registry).hexdigest() != selection._REGISTRY:
        raise ValueError("unexpected ordered registry")
    entries = [e for e in split["entries"] if e["s"] in ("train", "cal")]
    if len(entries) != len(inventory):
        raise ValueError("incomplete train-file inventory")
    for attr in ("origin", "raw_sha256", "unit"):
        if len({getattr(p, attr) for p in inventory}) != len(inventory):
            raise ValueError("reused source trial")

    files = set()
    start = 0
    previous = ""
    for session, chunk in groupby(inventory, key=lambda p: p.session):
        rows = tuple(chunk)
        file = rows[0].file_sha256
        if session <= previous or file in files:
            raise ValueError("session order or file reuse")
        previous = session
        files.add(file)
        group = tracks.group_hash(_TRACK, session)
        last = rows[-1].block
        for i, p in enumerate(rows):
            if p.file_sha256 != file or p.index != i or (i and p.block < rows[i - 1].block):
                raise ValueError("inconsistent file, position or block order")
            alias = tracks.id_hash(_TRACK, f"{session}|train|{i}")
            role = "cal" if p.block == last else "train"
            entry = dict(u="trial", h=alias, g=group, s=role, fp=p.fingerprint)
            if p.unit != alias or entries[start + i] != entry:
                raise ValueError("SDK position, fingerprint or final block mismatch")
        start += len(rows)
        yield group, rows


def _read(p, read):
    try:
        result = read(p.file_sha256, p.index)
    except Exception:
        raise ValueError("raw feature read failed") from None
    if type(result) is not tuple or len(result) != 3:
        raise ValueError("invalid feature record")
    file, index, x = result
    if (type(file) is not str or file != p.file_sha256 or type(index) is not int or index != p.index
            or type(x) is not np.ndarray or x.dtype != np.dtype("<f4") or x.shape != (p.bins, 512)
            or not x.flags[p.order]):
        raise ValueError("wrong raw position, length or layout")
    x = x.copy(order=p.order)
    if hashlib.sha256(x.ravel(order="K")).hexdigest() != p.raw_sha256:
        raise ValueError("raw feature digest mismatch")
    return p.unit, tracks.group_hash(_TRACK, p.session), p.bins, x


def iter_features(role, inventory, *, expected_sha256, read):
    """Yield normalize.iter_features rows. read(file_sha256, index) must
    return (observed_file_sha256, observed_index, matrix), stable until the
    next call. Discard the entire stream if a subsequent row fails validation.
    """
    if type(role) is not str or role not in ("fit", "selection", "cal"):
        raise ValueError("invalid source role")
    windows, allowed = [], {}
    w = selection.W
    for group, rows in _bind(inventory, expected_sha256):
        n = next(p.index for p in rows if p.block == rows[-1].block)
        lo, hi = {"fit": (0, n - 3 * w), "selection": (n - 2 * w, n - w), "cal": (n, len(rows))}[role]
        for i in range(lo, hi):
            end = max(i, w)
            history = tuple(p.unit for p in rows[end - w:end])
            windows.append(selection.Trial(rows[i].unit, group, role, history))
        allowed.update((p.unit, p) for p in rows[max(0, lo - w):hi])

    # normalize calls selection.verify_windows on the entire role before read.
    yield from normalize.iter_features(role, windows, read=lambda h: _read(allowed.pop(h), read))
    if allowed:
        raise ValueError("incomplete normalization support")
