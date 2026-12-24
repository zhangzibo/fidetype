"""Ordered training input identity for the two AMD probes. No trainer import or CLI."""

from contextlib import contextmanager
from hashlib import sha256
import json
import math
from pathlib import Path, PureWindowsPath
import re
from struct import pack
from zipfile import ZipFile

import numpy as np

_EXPERIMENTS = Path(__file__).resolve().parents[2] / "experiments"
_RECIPE = "2026-11-15-m4-13-long-train"
_BENCH = "2026-11-28-training-speed-bench"
_BLOCK = 256 * 1024


def _require(ok):
    if not ok:
        raise ValueError("unexpected training input")


def _settings():
    bench = json.loads((_EXPERIMENTS / _BENCH / "config.json").read_text(encoding="utf-8"))
    recipe = json.loads((_EXPERIMENTS / _RECIPE / "config.json").read_text(encoding="utf-8"))
    root = Path(recipe["derived_dir"])  # t15.DERIVED, including the configured local junction
    _require(root.is_absolute() and not root.drive.startswith("\\")
             and root.parts[-2:] == ("derived", "m4-01-02-lookahead")
             and root.parent == Path(bench["out"]).parent and ".." not in root.parts)
    _require(bench["recipe"].split()[0] == f"experiments/{_RECIPE}" and bench["data"]["item_stride"] == 4)
    _require([recipe["model"][k] for k in ("n_in", "n_out", "patch", "stride")] == [512, 41, 14, 4])
    cut = recipe["train"]["random_cut_bins"]
    _require(type(cut) is int and cut >= 0)
    return root.resolve(strict=True), cut


def _file(root, name):
    path = root / name
    _require(path.is_file() and path.resolve(strict=True) == path)
    return path


@contextmanager
def _array(z, key, dtype, rank):
    # The prep writer uses np.savez with C-order NPY 1.0 members. Inspect
    # headers before allocation, including for trials cut by the length rule.
    info = z.getinfo(key + ".npy")
    with z.open(info) as stream:
        fmt = np.lib.format
        _require(fmt.read_magic(stream) == (1, 0))
        shape, fortran, actual = fmt.read_array_header_1_0(stream)
        _require(not fortran and actual == np.dtype(dtype) and len(shape) == rank
                 and all(type(d) is int and d > 0 for d in shape))
        _require(stream.tell() + math.prod(shape) * actual.itemsize == info.file_size)
        yield shape, stream


def _hash_array(digest, stream, elements, *, targets=False):
    # Both stored arrays use two bytes per element. Only the target dtype
    # changes in load_items. The NPY header already fixes the payload length.
    remaining = elements * 2
    while remaining:
        block = stream.read(min(remaining, _BLOCK))
        _require(block and len(block) % 2 == 0)
        remaining -= len(block)
        if targets:
            ids = np.frombuffer(block, "<i2")
            _require(ids.min() >= 1 and ids.max() <= 40)
            digest.update(ids.astype("<i8"))
        else:
            _require(np.isfinite(np.frombuffer(block, "<f2")).all())
            digest.update(block)
    return elements * (8 if targets else 2)


def _session(z, digest, index, name, cut):
    keys = [k for k in z.namelist() if k.startswith("train_")]
    with _array(z, "train_n", "<i8", 0) as (_, f):
        n = int.from_bytes(f.read(), "little", signed=True)
    # Also reject duplicate names and extensionless aliases of np.load keys.
    _require(n > 0 and len(keys) == 2 * n + 2)
    expected = {"train_n.npy", "train_known.npy"}
    expected.update(f"train_{kind}{i}.npy" for i in range(n) for kind in ("X", "ph"))
    _require(set(keys) == expected)
    with _array(z, "train_known", "|b1", 1) as (shape, f):
        _require(shape == (n,))
        known = f.read()
        _require(len(known) == n and max(known) <= 1)

    # Length-prefix the roster entry, then bind each original trial index,
    # frame count and target count before its two fixed-width payloads.
    digest.update(pack("<II", index, len(name)) + name.encode("ascii"))
    count = size = 0
    for i in range(0, n, 4):
        if not known[i]:
            continue
        with (_array(z, f"train_X{i}", "<f2", 2) as ((frames, width), x),
              _array(z, f"train_ph{i}", "<i2", 1) as ((length,), ph)):
            _require(width == 512)
            if (frames - cut - 14) // 4 + 1 < length:
                continue
            digest.update(b"item" + pack("<QQQ", i, frames, length))
            size += _hash_array(digest, x, frames * width)
            size += _hash_array(digest, ph, length, targets=True)
            count += 1
    return count, size


def snapshot() -> dict:
    """Hash bench.load_items(4, None) in order. Count bytes of eligible fp16 X and int64 targets."""
    try:
        root, cut = _settings()
        names = json.loads(_file(root, "sessions.json").read_text(encoding="utf-8"))
        _require(type(names) is list and len(names) == 45)
        # prep.py writes sorted training directories. Never silently re-sort.
        for name in names:
            _require(type(name) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name)
                     and not name.endswith(".") and not PureWindowsPath(name).is_reserved())
        order = [name.casefold() for name in names]
        _require(order == sorted(set(order)))
        digest = sha256(b"fidetype/amd/train/v1\0")
        items = size = 0
        for index, name in enumerate(names):
            with ZipFile(_file(root, name + ".npz")) as z:
                count, total = _session(z, digest, index, name, cut)
            items += count
            size += total
        _require(items > 0)
        return dict(sha256=digest.hexdigest(), sessions=len(names), items=items, bytes=size)
    except Exception:
        pass
    # Never expose a filename, session identifier or array through the exception chain.
    raise ValueError("training input snapshot failed")
