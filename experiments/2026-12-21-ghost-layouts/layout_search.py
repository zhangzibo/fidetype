"""Exact integer concordance in bounded, restartable lexicographic chunks."""
from hashlib import sha256
from itertools import combinations
import json
from math import comb
import os
from pathlib import Path
import shutil
import tempfile

import numpy as np


CHUNK = 1 << 24


class Invalid(ValueError):
    """A failed data or numerical gate."""


def require(ok):
    if not ok:
        raise Invalid("study gate failed")


def integrity(ok):
    if not ok:
        raise ValueError("integrity check failed")


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(obj):
    return sha256(encode(obj)).hexdigest()


def publish(path, head, body=b""):
    """Publish on the same volume without replacing an existing result."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, suffix=".partial") as f:
        f.write(encode(head) + b"\n")
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    if os.name == "nt":
        os.rename(f.name, path)  # Windows refuses an existing target, including on exFAT.
    else:
        try:
            os.link(f.name, path)
        finally:
            os.unlink(f.name)


def unrank(m, k, index):
    """Zero-based lexicographic combination, including offsets above 2**32."""
    index = int(index)
    integrity(0 <= index < comb(m, k))
    result = []
    for i in range(m):
        size = comb(m - i - 1, k - 1)
        if index >= size:
            index -= size
        else:
            result.append(i)
            k -= 1
            if not k:
                return tuple(result)
    raise AssertionError


def offset(m, panel):
    k = len(panel)
    integrity(tuple(sorted(set(panel))) == tuple(panel) and 0 <= panel[0] <= panel[-1] < m)
    return comb(m, k) - 1 - sum(comb(m - i - 1, k - j) for j, i in enumerate(panel))


def differences(scores):
    # [person, class, draw, channel]. Bound the largest signed 8-site difference.
    require(scores.ndim == 4 and scores.shape[1] == 2 and scores.dtype.kind == "i")
    limit = max(abs(int(scores.min())), abs(int(scores.max()))) * 16
    require(limit <= np.iinfo(np.int64).max)
    x = scores.astype(np.int32 if limit <= np.iinfo(np.int32).max else np.int64)
    d = x[:, 1, :, None, :] - x[:, 0, None, :, :]
    return np.ascontiguousarray(d.reshape(-1, x.shape[-1]).T)


def direct(scores, panel):
    x = scores[..., list(panel)].sum(axis=-1, dtype=np.int64)
    a, b = x[:, 1, :, None], x[:, 0, None, :]
    return int((a > b).sum() + (a >= b).sum())


def blocks(d, k, skip, dtype, batch=2048):
    """Add matching halves. The suffix for each prefix is contiguous."""
    m, pairs = d.shape
    half = k // 2
    ids = np.asarray(list(combinations(range(m), half)), dtype=np.intp)
    sums = d[ids[:, 0]]
    for j in range(1, half):
        sums += d[ids[:, j]]
    buf = np.empty((batch, pairs), dtype=d.dtype)
    ends = [comb(m - i - 1, half) for i in range(m)]
    for i, last in enumerate(ids[:, -1].tolist()):
        n = ends[last]
        if skip >= n:
            skip -= n
            continue
        for start in range(len(ids) - n + skip, len(ids), batch):
            right = sums[start:start + batch]
            a = buf[:len(right)]
            np.add(right, sums[i], out=a)
            yield (a > 0).sum(1, dtype=dtype) + (a >= 0).sum(1, dtype=dtype)
        skip = 0
    integrity(skip == 0)


def chunks(stream, length):
    out = None
    used = 0
    for block in stream:
        while len(block):
            if out is None:
                out = np.empty(length, dtype=block.dtype)
            take = min(len(block), length - used)
            out[used:used + take] = block[:take]
            used += take
            block = block[take:]
            if used == length:
                yield out
                out, used = None, 0
    if used:
        yield out[:used]


def describe(values, bound, binding, m, k, start):
    integrity(len(values) and int(values.max()) <= bound)
    hist = np.bincount(values, minlength=bound + 1)
    return dict(binding=binding, start=start, length=len(values),
                begin=list(unrank(m, k, start)), end=list(unrank(m, k, start + len(values) - 1)),
                histogram=hist.tolist(), earliest_max=start + int(values.argmax()),
                sha256=sha256(values).hexdigest())


def search(folder, scores, k, binding, progress, *, length=CHUNK, sealed=False):
    """Verify the prefix on disk before computing any missing suffix."""
    d = differences(scores)
    m = len(d)
    total = comb(m, k)
    bound = 2 * d.shape[1]
    integrity(k in (2, 4, 8) and m >= k and 0 < length <= CHUNK and bound <= 65535)
    dtype = np.dtype("u1" if bound <= 255 else "<u2")
    key = digest([binding, m, k, length, bound, sha256(scores.tobytes()).hexdigest()])
    integrity(folder.resolve() == folder.parent.resolve() / folder.name)
    folder.mkdir(exist_ok=True)
    paths = sorted(p for p in folder.iterdir() if p.suffix != ".partial")
    count = (total + length - 1) // length
    integrity(len(paths) <= count and (not sealed or len(paths) == count))
    histogram = np.zeros(bound + 1, dtype=np.uint64)
    seen, best, winner = 0, -1, None
    chain = sha256()

    def consume(path):
        nonlocal seen, best, winner
        integrity(path.resolve() == folder.resolve() / path.name and path.name == f"{seen:012d}.bin")
        n = min(length, total - seen)
        with path.open("rb") as f:
            raw = f.readline(1 << 20)
            integrity(raw.endswith(b"\n") and path.stat().st_size == len(raw) + n * dtype.itemsize)
            values = np.frombuffer(f.read(), dtype=dtype)
        info = describe(values, bound, key, m, k, seen)
        integrity(raw == encode(info) + b"\n" and len(values) == n)
        chain.update(raw)
        histogram[:] += np.array(info["histogram"], dtype=np.uint64)
        if int(values.max()) > best:
            best, winner = int(values.max()), info["earliest_max"]
        seen += n

    for path in paths:
        consume(path)
    if seen < total:
        need = (total - seen) * dtype.itemsize + (count - len(paths)) * 65536
        if shutil.disk_usage(folder).free < need:
            raise OSError("insufficient private space")
        for values in chunks(blocks(d, k, seen, dtype), min(total, length)):
            path = folder / f"{seen:012d}.bin"
            info = describe(values, bound, key, m, k, seen)
            publish(path, info, values)
            consume(path)
            progress(seen, total)
    integrity(seen == total == int(histogram.sum()) and winner is not None)
    panel = unrank(m, k, winner)
    integrity(offset(m, panel) == winner and direct(scores, panel) == best)
    return dict(count=total, denominator=bound, winner=list(panel), units=best,
                ties=int(histogram[best]), histogram=histogram.tolist(),
                index_digest=chain.hexdigest(), binding=key)


def lookup(folder, summary, panel, m, length=CHUNK):
    """Read one tuple after search() has verified the index."""
    i = offset(m, panel)
    base = i // length * length
    size = 1 if summary["denominator"] <= 255 else 2
    with (Path(folder) / f"{base:012d}.bin").open("rb") as f:
        info = json.loads(f.readline())
        integrity(info["binding"] == summary["binding"] and info["start"] == base)
        f.seek((i - base) * size, 1)
        raw = f.read(size)
    integrity(len(raw) == size)
    u = int.from_bytes(raw, "little")
    hist = summary["histogram"]
    integrity(u < len(hist) and hist[u] > 0)
    return dict(auc=u / summary["denominator"], units=u, ties=hist[u], rank=1 + sum(hist[u + 1:]))
