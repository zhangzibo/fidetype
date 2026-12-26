"""Willett-hw v0.2 routing and train-only XBody buffers. No dataset reader."""
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from types import MappingProxyType

import numpy as np

_SPLIT = (Path(__file__).resolve().parents[2] / "src/fidetype/benchmark/splits/tracks-v0.2/willett-hw.json")
# py-v0.2.0, blob 723f807d07459a1f53a567b0db28366dce889744. Includes row order.
_SHA256 = "b6fee01e1bcf263c12e4f8707075e3288f5e4a4bf544b229278559ef7ba18e57"


@dataclass(frozen=True, repr=False)
class VerifiedTrial:
    """Independently verified LocalUnit.entry fields and session index, without payload or ref."""
    u: str
    h: str
    g: str
    fp: str
    s: str
    session_index: int
    # Independent cut lengths and digest of E1 uint8 bytes for training only.
    n_write: int | None = None
    frames: int | None = None
    sha256: str | None = None


@dataclass(frozen=True, repr=False)
class Prepared:
    roles: Mapping[str, tuple[str, ...]]  # role -> trial hashes in SDK order
    session: Mapping[str, int]  # trial hash -> XBody row
    groups: tuple[str, ...]  # session hashes in XBody row order
    train_frames: tuple[int, ...]
    mean: np.ndarray
    std: np.ndarray


def _entries():
    data = _SPLIT.read_bytes().replace(b"\r\n", b"\n")
    if sha256(data).hexdigest() != _SHA256:
        raise ValueError("changed Willett v0.2 split")
    return json.loads(data)["entries"]


def prepare(verified: Iterable[VerifiedTrial],
            load_train: Callable[[str], tuple[str, np.ndarray]]) -> Prepared:
    """Validate every role first. Request one complete unpadded training cut per hash."""
    entries = _entries()
    groups = tuple(dict.fromkeys(e["g"] for e in entries))
    roster = {}
    for row in verified:
        if type(row) is not VerifiedTrial or any(type(v) is not str for v in (row.u, row.h, row.g, row.fp, row.s)):
            raise ValueError("invalid trial identity")
        if row.h in roster:
            raise ValueError("duplicate trial")
        roster[row.h] = row
    if set(roster) != {e["h"] for e in entries}:
        raise ValueError("incomplete or extra trials")

    roles = {key: [] for key in ("train", "val", "cal", "test")}
    session = {}
    for e in entries:
        row = roster[e["h"]]
        if (row.u != e["u"] or row.s != e["s"] or row.g != e["g"] or row.fp != e["fp"]
                or type(row.session_index) is not int or row.session_index != groups.index(e["g"])):
            raise ValueError("trial metadata conflicts with split")
        if row.s == "train":
            if not (type(row.n_write) is int and type(row.frames) is int
                    and 0 < row.n_write <= row.frames <= row.n_write + 100
                    and type(row.sha256) is str and re.fullmatch("[0-9a-f]{64}", row.sha256)):
                raise ValueError("invalid training cut metadata")
        roles[row.s].append(row.h)
        session[row.h] = row.session_index

    counts = np.zeros(len(groups), dtype=np.int64)
    sums = np.zeros((len(groups), 192), dtype=np.float64)
    squares = np.zeros_like(sums)
    for key in roles["train"]:
        observed, x = load_train(key)
        row = roster[key]
        if type(observed) is not str or observed != key:
            raise ValueError("wrong training trial")
        # uint8 excludes nonfinite values and rejects floating-point or z-scored inputs.
        if type(x) is not np.ndarray or x.dtype != np.uint8 or x.shape != (row.frames, 192):
            raise ValueError("expected complete uint8 count matrix")
        # Accumulate exactly the immutable bytes checked against the independent pin.
        data = x.tobytes(order="C")
        if sha256(data).hexdigest() != row.sha256:
            raise ValueError("changed training features")
        x = np.frombuffer(data, dtype=np.uint8).reshape(row.frames, 192)
        i = session[key]
        counts[i] += len(x)
        sums[i] += x.sum(axis=0, dtype=np.float64)
        squares[i] += np.einsum("ij,ij->j", x, x, dtype=np.float64)

    # Pool raw frame moments before the population SD and its floor.
    n = counts[:, None]
    denom = np.where(n, n, counts.sum())
    mean = np.where(n, sums, sums.sum(axis=0)) / denom
    second = np.where(n, squares, squares.sum(axis=0)) / denom
    std = np.sqrt(np.maximum(second - mean * mean, 0.1 ** 2))
    return Prepared(MappingProxyType({k: tuple(v) for k, v in roles.items()}),
                    MappingProxyType(session), groups, tuple(map(int, counts)),
                    mean.astype(np.float32), std.astype(np.float32))
