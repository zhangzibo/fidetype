"""Private P15-67 generated checkpoints. No model, progress or clock decisions.

One trusted writer, an existing private directory and immutable snapshots.
Keep the latest whole-file pin independently, alongside the semantic pins.
Acknowledge a clock save only after verified publication and pin retention.
Reconcile any interruption around replacement externally. File contents are
fsynced before rename, and the parent directory on POSIX. Windows rename
durability across power loss depends on the filesystem.

Wire format: version, little-endian header size, compact JSON tree, then
contiguous little-endian float32 blocks in tree order. Lists and tuples
have distinct tags. Tensor shapes imply byte lengths, including scalars.
"""

import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
from tempfile import NamedTemporaryFile

import torch


_MAGIC = b"P1567\x01"
_MAX_HEADER = 16 << 20


def _json(tree):
    return json.dumps(tree, separators=(",", ":"), allow_nan=False).encode("ascii")


def _text(value):
    # JSON would coalesce an explicit surrogate pair into one code point.
    if type(value) is not str or any("\ud800" <= c <= "\udfff" for c in value):
        raise ValueError("invalid checkpoint string")
    return value


def _nbytes(shape):
    # Empty tensors still need representable strides for all dimensions.
    if (len(shape) > 64 or any(type(n) is not int or n < 0 for n in shape)
            or math.prod(max(n, 1) for n in shape) > sys.maxsize // 4):
        raise ValueError("invalid tensor extent")
    return 4 * math.prod(shape)


def _encode(record):
    blocks, spans, seen = [], [], set()

    def visit(x):
        kind = type(x)
        if kind is str:
            return _text(x)
        if x is None or kind in (bool, int, float):
            return x
        if kind in (dict, list, torch.Tensor):
            if id(x) in seen:
                raise ValueError("aliased checkpoint node")
            seen.add(id(x))
        if kind is dict:
            return {_text(k): visit(v) for k, v in x.items()}
        if kind in (list, tuple):
            return [kind.__name__, [visit(v) for v in x]]
        if (kind is not torch.Tensor or x.device.type != "cpu" or x.dtype != torch.float32
                or x.layout != torch.strided or x.is_nested or not x.is_contiguous() or x.is_neg()):
            raise ValueError("invalid checkpoint value")
        nbytes = _nbytes(x.shape)
        if not torch.isfinite(x).all():
            raise ValueError("invalid checkpoint value")
        storage = x.untyped_storage()
        if storage.nbytes():
            start = storage.data_ptr()
            spans.append((start, start + storage.nbytes()))
        if nbytes:
            blocks.append(memoryview(x.detach().numpy()).cast("B"))
        return ["f32", list(x.shape)]

    if type(record) is not dict or sys.byteorder != "little":
        raise ValueError("expected little-endian checkpoint dictionary")
    try:
        header = _json(visit(record))
    finally:
        del visit  # break the recursive closure retaining the tensor buffers
    spans.sort()
    if any(end > start for (_, end), (start, _) in zip(spans, spans[1:])):
        raise ValueError("shared tensor storage")
    if len(header) > _MAX_HEADER:
        raise ValueError("checkpoint metadata too large")
    return [_MAGIC, struct.pack("<I", len(header)), header, *blocks]


def _verify(file, pin):
    if type(pin) is not str or hashlib.file_digest(file, "sha256").hexdigest() != pin:
        raise ValueError("checkpoint pin mismatch")


def load(path, *, expected_sha256):
    """Verify the file before decoding. Return fresh, detached CPU tensors."""
    with Path(path).open("rb") as file:
        _verify(file, expected_sha256)
        end = file.seek(0, os.SEEK_END)
        file.seek(0)
        if sys.byteorder != "little" or end < len(_MAGIC) + 4 or file.read(len(_MAGIC)) != _MAGIC:
            raise ValueError("invalid checkpoint version")
        size, = struct.unpack("<I", file.read(4))
        if size > min(_MAX_HEADER, end - file.tell()):
            raise ValueError("invalid checkpoint header size")
        header = file.read(size)
        tree = json.loads(header.decode("ascii"))
        if type(tree) is not dict or _json(tree) != header:
            raise ValueError("noncanonical checkpoint header")

        def visit(x):
            if type(x) is dict:
                return {_text(k): visit(v) for k, v in x.items()}
            if type(x) is not list:
                return _text(x) if type(x) is str else x
            if len(x) != 2 or type(x[1]) is not list:
                raise ValueError("invalid checkpoint node")
            tag, values = x
            if tag in ("tuple", "list"):
                items = [visit(v) for v in values]
                return tuple(items) if tag == "tuple" else items
            if tag != "f32" or _nbytes(values) > end - file.tell():
                raise ValueError("invalid tensor extent")
            t = torch.empty(values, dtype=torch.float32, device="cpu")
            if t.numel() and file.readinto(memoryview(t.numpy()).cast("B")) != 4 * t.numel():
                raise ValueError("short tensor block")
            if not torch.isfinite(t).all():
                raise ValueError("nonfinite checkpoint tensor")
            return t

        with torch.inference_mode(False):
            result = visit(tree)
        if file.tell() != end:
            raise ValueError("trailing checkpoint bytes")
        return result


def save(path, record, *, replace_retry, previous_sha256=None):
    """Create once or replace the independently pinned predecessor."""
    path = Path(path)
    blocks = _encode(record)
    digest = hashlib.sha256()
    tmp = NamedTemporaryFile(dir=path.parent, delete=False)
    name = Path(tmp.name)
    try:
        with tmp:
            for part in blocks:
                digest.update(part)
                if tmp.write(part) != len(part):
                    raise OSError("short checkpoint write")
            tmp.flush()
            os.fsync(tmp.fileno())
            pin = digest.hexdigest()
            tmp.seek(0)
            _verify(tmp, pin)
        if path.is_symlink() or (previous_sha256 is None and path.exists()):
            raise ValueError("expected a new or pinned regular file")
        if previous_sha256 is not None:
            if not path.is_file():
                raise ValueError("missing previous checkpoint")
            with path.open("rb") as old:
                _verify(old, previous_sha256)
        replace_retry(name, path, log=None)
        if os.name == "posix":
            fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        with path.open("rb") as published:
            _verify(published, pin)
        return pin
    finally:
        name.unlink(missing_ok=True)
