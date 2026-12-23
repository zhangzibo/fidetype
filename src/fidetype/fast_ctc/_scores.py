"""CTC recurrences. Each distinct prefix has a blank and a label state."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from numpy.typing import NDArray

Batch = list[tuple[int, ...]]
Scores = NDArray[np.float64]
_Table = NDArray[np.int32]


def _topology(seqs: Batch, blank: int) -> tuple[_Table, _Table, _Table]:
    """Share the first candidate's suffix and all identical residual prefixes."""
    anchor = seqs[0]
    left, right = [(0, blank, 0)], [(0, blank, 0)]
    edges: dict[tuple[int, int], int] = {}
    cuts = []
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
    return np.asarray(left, np.int32), np.asarray(right, np.int32), np.asarray(cuts, np.int32)


def scaled_scores(
    x: Scores, seqs: Batch, blank: int, kernel: Callable[..., None],
) -> Scores | None:
    """Return checked scores, with NaN marking any candidates to recompute."""
    frames, width = x.shape
    if (
        frames > 8192 or width > 1024 or frames * len(seqs) > 2**22
        or any(blank in seq for seq in seqs)
    ):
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
    kernel(
        weights.ctypes.data, frames, width, blank, left.ctypes.data, len(left),
        right.ctypes.data, len(right), cuts.ctypes.data, len(seqs),
        states.ctypes.data, entries.ctypes.data, out.ctypes.data,
    )
    mantissa, power = np.frexp(out)
    with np.errstate(divide="ignore"):
        logp = np.log(mantissa) + (power - 960) * np.log(2.)
    # Normalized outgoing mass is at most one. A state below normal
    # range loses at most 2^(-1022-960) unscaled mass. Depth 1240 leaves
    # over 130 log units for accumulated loss across frames and states.
    # Emission conversion precedes scaling. Inputs below -680 have
    # normalized weight <= exp(-648), so use a tighter limit if relevant.
    depth = -logp
    safe = (depth <= 1240) & (out <= 2.0**961)
    if np.any(safe & (depth > 600)):
        tiny = ((x < -680) & (x != -np.inf)).any(axis=0)
        if tiny.any():
            for i in np.flatnonzero(safe & (depth > 600)):
                if tiny[blank] or any(tiny[k] for k in seqs[i]):
                    safe[i] = False
    # Allow eight epsilons per frame for both arithmetic orders. Include
    # the row corrections and 100 log units for smaller partial scores.
    peak = np.maximum(depth, 0.0) + np.abs(correction).sum() + 100
    safe &= 8 * np.finfo(float).eps * frames * peak <= 1e-8
    return np.where(safe, logp + correction.sum(), np.nan)


def log_scores(
    x: Scores, seqs: Batch, blank: int, forward: Callable[..., None] | None = None,
) -> Scores:
    """Log-domain forward pass. Descend a shared trie without a suffix split."""
    frames, width = x.shape
    nodes = [(0, blank)]
    edges: dict[tuple[int, int], int] = {}
    ends = []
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
    if forward is None:
        parents, labels = tree[1:].T
        # Root has no label ending. Use that permanent -inf for repeats.
        skip = np.where(tree[parents, 1] == labels, 0, parents)
        gap, emit = scores.T
        gap[0] = 0.0
        for row in x:
            enter = np.logaddexp(np.logaddexp(emit[1:], gap[parents]), emit[skip])
            gap[:] = np.logaddexp(gap, emit) + row[blank]
            emit[1:] = enter + row[labels]
    else:
        forward(
            x.ctypes.data, frames, width, blank, tree.ctypes.data, len(nodes), scores.ctypes.data,
        )
    gap, emit = scores[ends].T
    return np.logaddexp(gap, emit)
