"""Private T12 v2 training-file labels for the draft train-only split.

The custodian separately authenticates source.Position inventory, physical
order and history access (source.py), dictionary bytes, role-specific reads
and the two independent pins. No label reader may bulk-load other roles.
Use compact ASCII JSON arrays (ensure_ascii=True) for SHA-256 evidence:
  row digest = SHA256([file_sha256, index, unit, original_text, known, phones])
  expected_sha256 = SHA256(["t12-labels-v1", role, source_sha256,
                            SHA256(cmu_bytes), [[unit, row digest], ...]])
Here original_text is the exact supplied SDK string, phones are v2 integer
IDs, and all hashes are lowercase hex. No evidence is issued by this module.
Exhaust the stream and discard the entire result on any error. No admission,
training or certification. Freeze decoder choices before SDK calibration.
"""
from hashlib import sha256
import json
import re
from typing import NamedTuple

import numpy as np
from fidetype.adapters import b2t25 as B
from fidetype.benchmark import tracks

from . import selection, source


class Row(NamedTuple):
    role: str
    unit: str
    group: str
    session_index: int
    index: int
    bins: int
    x: np.ndarray
    words: str
    known: bool
    phones: tuple[int, ...]

    def __repr__(self):
        return "<private T12 row>"

    @property
    def exclusion(self):
        """v2 train_decoder.load_parts rule, without an extra repeat filter."""
        if not self.known:
            return "unknown"
        if not self.phones:
            return "empty"
        if (self.bins - 32) // 4 + 1 < len(self.phones):
            return "short"
        return None

    def fit_item(self):
        if self.role != "fit" or self.exclusion is not None:
            raise ValueError("not an eligible fit row")
        return self.session_index, self.x, np.asarray(self.phones, dtype=np.int64)


def _digest(value):
    return sha256(json.dumps(value, separators=(",", ":")).encode("ascii")).hexdigest()


def _lexicon(data):
    # v2 t12.load_cmudict takes the first entry even if numbered.
    cmu = {}
    try:
        lines = data.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        lines = None
    if lines is None:
        raise ValueError("invalid dictionary encoding")
    for line in lines:
        parts = line.partition("#")[0].split()
        if len(parts) >= 2:
            word = re.sub(r"\(\d+\)$", "", parts[0].lower())
            if word not in cmu:
                cmu[word] = tuple(re.sub(r"\d", "", p) for p in parts[1:])
    if not cmu:
        raise ValueError("empty pronunciation dictionary")
    return cmu


def _read(reader, file, index):
    # Both record validators reject None outside the private exception handler.
    try:
        return reader(file, index)
    except Exception:
        return None


def _label(p, read_label, cmu, expected):
    result = _read(read_label, p.file_sha256, p.index)
    if type(result) is not tuple or len(result) != 4:
        raise ValueError("invalid label record")
    file, index, unit, text = result
    if (type(file) is not str or type(index) is not int or type(unit) is not str
            or type(text) is not str or (file, index, unit) != (p.file_sha256, p.index, p.unit)):
        raise ValueError("label position mismatch")
    words = B.normalize_words(text)
    if tracks.fingerprint("b2t24-t12", f"{p.session}|train|{index}", words) != p.fingerprint:
        raise ValueError("label fingerprint mismatch")
    known, ids = True, []
    for word in words.split():
        if word not in cmu:
            known = False
            continue  # v2 preserves partial phones but excludes this target
        if ids:
            ids.append(B.SIL_ID)
        for phone in cmu[word]:
            if phone not in B.PHONEMES:
                raise ValueError("invalid pronunciation")
            ids.append(B.VOCAB.index(phone))
    if _digest([file, index, unit, text, known, ids]) != expected:
        raise ValueError("label or pronunciation evidence mismatch")
    return words, known, tuple(ids)


def iter_labeled(role, inventory, *, source_sha256, evidence, expected_sha256,
                 cmu_bytes, read, read_label):
    """Yield every target in order, including exclusions. Use fit_item only
    for eligible fit rows. Keep ALL selection references for word comparisons.
    read follows source.iter_features. read_label(file_sha256, index) returns
    (observed_file_sha256, observed_index, observed_alias, original_text).
    evidence is the immutable ordered tuple of (unit, row digest) pairs.
    """
    if type(role) is not str or role not in ("fit", "selection"):
        raise ValueError("invalid label role")
    if (type(source_sha256) is not str or type(expected_sha256) is not str
            or type(cmu_bytes) is not bytes or not cmu_bytes or type(evidence) is not tuple
            or any(type(e) is not tuple or len(e) != 2 or type(e[0]) is not str
                   or type(e[1]) is not str or not re.fullmatch("[0-9a-f]{64}", e[1])
                   for e in evidence)
            or _digest(["t12-labels-v1", role, source_sha256, sha256(cmu_bytes).hexdigest(),
                        evidence]) != expected_sha256):
        raise ValueError("invalid label evidence or pin")
    plan = selection.plan()
    sessions = {g: i for i, g in enumerate(dict.fromkeys(t.group for t in plan))}
    positions = [i for i, t in enumerate(plan) if t.role == role]
    if [e[0] for e in evidence] != [plan[i].unit for i in positions]:
        raise ValueError("incomplete or misordered label evidence")
    cmu = _lexicon(cmu_bytes)
    features = source.iter_features(role, inventory, expected_sha256=source_sha256,
                                    read=lambda file, index: _read(read, file, index))
    for i, (unit, digest), (key, group, bins, x) in zip(positions, evidence, features, strict=True):
        p = inventory[i]
        if unit != key or unit != p.unit or group != plan[i].group or bins != p.bins:
            raise ValueError("label and feature alignment mismatch")
        yield Row(role, unit, group, sessions[group], p.index, bins, x, *_label(p, read_label, cmu, digest))
