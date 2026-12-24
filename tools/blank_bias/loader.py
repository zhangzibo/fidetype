"""P15-69. Construct the frozen F3 H2Store without opening its mixed cache.

load_validation(root, pins, f3=f3s, controls=controls) takes an isolated,
immutable validation export and the plan's two frozen modules. The worker
must supply independently verified SHA-256 hex digests keyed by basename
for meta.json and the three original validation NPZs. Never derive pins
from the candidate directory. There is no fallback to stage_prep or load.
"""
from contextlib import ExitStack
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import stat
from zipfile import ZIP_STORED, ZipFile

import numpy as np


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _plain(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    _require(kind and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
             "expected an isolated directory and regular files without aliases")


def _rows(meta, dates, f3, controls):
    counts = [controls.COUNTS[d] for d in dates]
    _require(type(meta) is list and len(meta) == sum(counts),
             "wrong validation roster")
    by_date, lengths, targets, offsets = {}, {}, {}, {}
    for date, count in zip(dates, counts):
        by_date[date] = []
        offsets[date] = [0]
        for k in range(count):
            i = len(lengths)
            r = meta[i]
            _require(type(r) is dict and set(r) == {"date", "trial", "row", "block", "n_bins", "text"}
                     and r["date"] == date and r["trial"] == r["row"] == k
                     and all(type(r[key]) is int for key in ("trial", "row", "block", "n_bins"))
                     and r["n_bins"] > 0 and type(r["text"]) is str and r["text"]
                     and not f3.check_symbols([r["text"]]), "invalid or displaced validation trial")
            y = f3.e1.encode(r["text"])
            n = 2 * r["n_bins"]
            _require(0 < len(y) and len(y) + np.count_nonzero(y[1:] == y[:-1]) <= n,
                     "infeasible validation target")
            by_date[date].append(i)
            lengths[i], targets[i] = n, y
            offsets[date].append(offsets[date][-1] + r["n_bins"])
    pools, ev = controls.prepare_trials("bias", by_date, lengths, targets)
    return offsets, pools, ev


def _array(archive, name, shape, dtype):
    # The frozen producer uses np.savez with plain numeric arrays. Check
    # the header before allowing an allocation based on its dimensions.
    with archive.open(name) as member:
        fmt = np.lib.format
        _require(fmt.read_magic(member) == (1, 0), "unexpected array format")
        dims, fortran, actual = fmt.read_array_header_1_0(member)
        size = int(np.prod(shape)) * np.dtype(dtype).itemsize
        _require(dims == shape and actual == dtype and archive.getinfo(name).file_size == member.tell() + size,
                 "wrong H2 array layout")
        return np.frombuffer(member.read(), dtype=dtype).reshape(shape, order="F" if fortran else "C")


def load_validation(root: Path, pins: dict[str, str], *, f3, controls):
    """Return a validation-only store for env.h2. No trainer or CLI is invoked."""
    dates, _ = controls.inputs("bias")
    _require(dates == controls.DATES["val"] and not set(dates).intersection(controls.DATES["test"])
             and [controls.COUNTS[d] for d in dates] == [48, 36, 48], "unexpected session roles")
    names = {"meta.json", *(d + ".npz" for d in dates)}
    pins = dict(pins)
    _require(set(pins) == names and all(isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v)
                                         for v in pins.values()),
             "expected independent validation pins")
    _require(root.is_absolute() and not root.drive.startswith("\\") and ".." not in root.parts,
             "expected an absolute local export root")
    for directory in [*reversed(root.parents), root]:
        _plain(directory, directory=True)
    _require({p.name for p in root.iterdir()} == names, "unexpected validation files")
    for name in names:
        _plain(root / name)

    def verified(name):
        raw = (root / name).read_bytes()
        _require(sha256(raw).hexdigest() == pins[name], "validation digest mismatch")
        return raw

    meta = json.loads(verified("meta.json").decode("utf8"), object_pairs_hook=controls.unique)
    offsets, pools, ev = _rows(meta, dates, f3, controls)
    with ExitStack() as stack:
        archives = {}
        for d in dates:
            z = stack.enter_context(ZipFile(BytesIO(verified(d + ".npz"))))
            _require(sorted(z.namelist()) == ["off.npy", "x.npy"] and
                     all(i.compress_type == ZIP_STORED for i in z.infolist()), "unexpected archive members")
            archives[d] = z
        indices = {}
        for d, z in archives.items():
            off = _array(z, "off.npy", (len(offsets[d]),), np.int64)
            _require(off.tolist() == offsets[d], "trial offsets disagree with metadata")
            indices[d] = off
        arrays = {d: (_array(z, "x.npy", (offsets[d][-1], 192), np.uint8), indices[d])
                  for d, z in archives.items()}

    store = f3.H2Store(meta, arrays, hold=2, crop=None)
    for b in (3, 12, 24):
        pool, held = store.split(dates, b, 10)
        _require(pool == pools[b][0] and held == ev and len(held) == 30 and set(pool).isdisjoint(held),
                 "F3 and validation schedule disagree")
    return store
