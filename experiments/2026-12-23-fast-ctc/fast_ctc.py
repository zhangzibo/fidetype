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
DLL = SOURCE.parent / "__pycache__" / ("fast_ctc-" + hashlib.sha256(SOURCE.read_bytes()).hexdigest() + ".dll")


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
    scaled.argtypes = fn.argtypes[:7]
    scaled.restype = ct.c_int
    return scaled, fn, crt.exp, crt.log1p


def ctc_logliks(x: np.ndarray, seqs: list[tuple[int, ...]], blank: int = 0) -> np.ndarray:
    """Return one log likelihood per sequence, in input order, including duplicates."""
    x = np.require(x, dtype=np.float64, requirements=["C", "A", "E"])
    if not x.shape[0] or not len(seqs):
        return np.full(len(seqs), -np.inf)
    frames, width = x.shape
    blank = index(blank)
    if width >= 2**31 or not 0 <= blank < width:
        raise ValueError("invalid vocabulary or blank")

    # Every prefix has exactly one pair (ends in blank, ends in label).
    # A terminal may have children, and multiple hypotheses may end there.
    nodes = [(0, blank)]
    trie = {}
    ends = []
    for seq in seqs:
        node = 0
        for token in seq:
            label = index(token)
            if not 0 <= label < width:
                raise ValueError("label outside vocabulary")
            edge = node, label
            node = trie.setdefault(edge, len(nodes))
            if node == len(nodes):
                nodes.append(edge)
        ends.append(node)
    if len(nodes) >= 2**30:
        raise OverflowError("too many CTC states")
    tree = np.asarray(nodes, dtype=np.int32)
    scores = np.zeros((len(nodes), 2))
    scaled, fn, exp, log1p = _kernel()
    # Keep the blank path near one. Round its cumulative log mass to whole
    # powers of two, then apply each frame's increment to every emission.
    # Allow exact zeros (-inf) and small positive logits from normalization.
    low = x.min()
    if x.max() <= 1 and (low >= -64 or (low == -np.inf and np.all((x >= -64) | (x == -np.inf)))):
        gaps = x[:, blank]
        if low == -np.inf:
            gaps = np.where(gaps == -np.inf, 0., gaps)
        shift = np.rint(np.cumsum(-gaps) / np.log(2.))
        # A scaled state can stay near one while the reference repeatedly
        # rounds a large negative log score. Successful scaled transitions
        # fit within 1024 binary exponents of the frame's common shift.
        # Log-sum-exp propagates at most the largest input error. Budget
        # eight binary64 epsilons per frame for both arithmetic routes.
        peak_log = (1024 + np.max(np.abs(shift))) * np.log(2.)
        if 8 * np.finfo(np.float64).eps * frames * peak_log <= 1e-8:
            powers = np.diff(shift, prepend=0.).astype(np.int32)
            weights = np.exp(x)
            np.ldexp(weights, powers[:, None], out=weights)
            if (powers.min() >= -2 and powers.max() <= 93
                    and scaled(weights.ctypes.data, frames, width, blank, tree.ctypes.data,
                               len(nodes), scores.ctypes.data)):
                gap, emit = scores[ends].T
                with np.errstate(divide="ignore"):
                    return np.log(gap + emit) - shift[-1] * np.log(2.)
    # Restart from frame zero for range or roundoff risk, NaN and +inf.
    scores.fill(-np.inf)
    fn(x.ctypes.data, frames, width, blank, tree.ctypes.data, len(nodes),
       scores.ctypes.data, exp, log1p)
    gap, emit = scores[ends].T
    return np.logaddexp(gap, emit)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True, metavar="CLANG")
    build(parser.parse_args().build)
