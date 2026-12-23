"""Exact one-thread P11-14 CTC forward scores. See BUILD.md before use."""
import ctypes as ct
from functools import lru_cache
import hashlib
from operator import index
from pathlib import Path
import subprocess
import tempfile

import numpy as np


SOURCE = Path(__file__).resolve().with_suffix(".c")
DLL = SOURCE.parent / "__pycache__" / ("range_ctc-" + hashlib.sha256(SOURCE.read_bytes()).hexdigest() + ".dll")


def build(clang):
    """Explicit local build. No compiler invocation from the scoring path."""
    clang = Path(clang).resolve(strict=True)
    DLL.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DLL.parent) as tmp:
        obj = Path(tmp) / "forward.obj"
        binary = Path(tmp) / "forward.dll"
        subprocess.run([str(clang), "--target=x86_64-pc-windows-msvc", "-O3", "-ffreestanding",
                        "-fno-fast-math", "-ffp-contract=off", "-c", str(SOURCE), "-o", str(obj)],
                       check=True)
        subprocess.run([str(clang.with_name("lld-link.exe")), "/dll", "/noentry", "/nodefaultlib",
                        "/noimplib", "/timestamp:0", "/out:" + str(binary), str(obj)], check=True)
        binary.replace(DLL)


@lru_cache(maxsize=1)
def _kernel():
    if not DLL.is_file():
        raise RuntimeError("Build the CPU kernel first (see BUILD.md)")
    dll = ct.CDLL(str(DLL))
    fn = dll.forward
    fn.argtypes = (ct.c_void_p, ct.c_int64, ct.c_int, ct.c_int, ct.c_void_p,
                   ct.c_int, ct.c_void_p, ct.c_void_p, ct.c_void_p)
    fn.restype = None
    crt = ct.CDLL("ucrtbase.dll")
    scaled = dll.scaled
    scaled.argtypes = fn.argtypes[:6] + (ct.c_void_p, ct.c_int, ct.c_void_p, ct.c_int,
                                         ct.c_void_p, ct.c_void_p, ct.c_void_p)
    scaled.restype = None
    return scaled, fn, crt.exp, crt.log1p


def _topology(seqs, blank):
    """Share the first candidate's suffix and all identical residual prefixes."""
    anchor = seqs[0]
    left, right = [(0, blank, 0)], [(0, blank, 0)]
    edges, cuts = {}, []
    for seq in seqs:
        shared = 0
        for a, b in zip(reversed(anchor), reversed(seq)):
            if a != b:
                break
            shared += 1
        while len(right) <= shared:
            parent = len(right) - 1
            label = anchor[-len(right)]
            right.append((parent, label, parent if label != right[parent][1] else 0))
        node = 0
        for label in seq[:len(seq) - shared]:
            child = edges.setdefault((node, label), len(left))
            if child == len(left):
                left.append((node, label, node if label != left[node][1] else 0))
            node = child
        skip = node if left[node][1] != right[shared][1] else 0
        cuts.append((node, skip, shared))
    return tuple(np.asarray(a, dtype=np.int32) for a in (left, right, cuts))


def _scaled(x, seqs, blank, kernel):
    """Return checked scores, with NaN marking any candidates to recompute."""
    frames, width = x.shape
    if (frames > 8192 or width > 1024 or frames * len(seqs) > 2**22
            or any(blank in seq for seq in seqs)):
        return None
    maxima = x.max(axis=1)
    if not (maxima.max() <= 1 and maxima.min() >= -32):
        return None
    # Every alignment consumes every row. Normalize to bound the total
    # mass from any state and restore the row constants after taking logs.
    with np.errstate(under="ignore"):
        weights = np.exp(x)
        sums = weights.sum(axis=1)
        weights /= sums[:, None]
    correction = np.log(sums)
    left, right, cuts = _topology(seqs, blank)
    states = np.zeros((len(left) + len(right), 2))
    entries = np.empty((frames, len(seqs)))
    out = np.zeros(len(seqs))
    kernel(weights.ctypes.data, frames, width, blank, left.ctypes.data, len(left),
           right.ctypes.data, len(right), cuts.ctypes.data, len(seqs), states.ctypes.data,
           entries.ctypes.data, out.ctypes.data)
    mantissa, power = np.frexp(out)
    with np.errstate(divide="ignore"):
        logp = np.log(mantissa) + (power - 960) * np.log(2.)
    # Tiny products can round to zero in a state. Even with a normal
    # terminal, require headroom for the total possible lost mass.
    # If a finite emission itself might underflow, it has no initial scale.
    depth = -logp
    safe = (depth <= 1240) & (out <= 2.**961)
    if np.any(safe & (depth > 600)):
        tiny = ((x < -680) & (x != -np.inf)).any(axis=0)
        if tiny.any():
            for i in np.flatnonzero(safe & (depth > 600)):
                if tiny[blank] or any(tiny[k] for k in seqs[i]):
                    safe[i] = False
    # Bound the accumulated rounding of the frozen log recurrence as well.
    peak = np.maximum(depth, 0.) + np.abs(correction).sum() + 100
    safe &= 8 * np.finfo(float).eps * frames * peak <= 1e-8
    return np.where(safe, logp + correction.sum(), np.nan)


def _log(x, seqs, blank, kernel):
    """Original log-add order, with a shared prefix trie and no suffix split."""
    frames, width = x.shape
    nodes, edges, ends = [(0, blank)], {}, []
    for seq in seqs:
        node = 0
        for label in seq:
            edge = node, label
            node = edges.setdefault(edge, len(nodes))
            if node == len(nodes):
                nodes.append(edge)
        ends.append(node)
    tree = np.asarray(nodes, dtype=np.int32)
    scores = np.full((len(nodes), 2), -np.inf)
    _, fn, exp, log1p = kernel
    fn(x.ctypes.data, frames, width, blank, tree.ctypes.data, len(nodes),
       scores.ctypes.data, exp, log1p)
    gap, emit = scores[ends].T
    return np.logaddexp(gap, emit)


def ctc_logliks(x: np.ndarray, seqs: list[tuple[int, ...]], blank: int = 0) -> np.ndarray:
    """Return one binary64 CTC log likelihood per candidate, in input order."""
    x = np.require(x, dtype=np.float64, requirements=["C", "A", "E"])
    if not x.shape[0] or not len(seqs):
        return np.full(len(seqs), -np.inf)
    _, width = x.shape
    blank = index(blank)
    if width >= 2**31 or not 0 <= blank < width:
        raise ValueError("invalid vocabulary or blank")
    seqs = [tuple(map(index, seq)) for seq in seqs]
    if len(seqs) >= 2**31 or 2 + sum(map(len, seqs)) >= 2**30:
        raise OverflowError("too many CTC states")
    if any(label < 0 or label >= width for seq in seqs for label in seq):
        raise ValueError("label outside vocabulary")
    kernel = _kernel()
    result = _scaled(x, seqs, blank, kernel[0])
    if result is None:
        return _log(x, seqs, blank, kernel)
    retry = np.flatnonzero(np.isnan(result))
    if len(retry):
        result[retry] = _log(x, [seqs[i] for i in retry], blank, kernel)
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True, metavar="CLANG")
    build(parser.parse_args().build)
