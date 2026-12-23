"""Test local agreement between competing KT key posteriors, before rendering text."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray

from fidetype.adapters.kt_semg import KEY_VOCAB
from fidetype.live.runner import nbest_of_frames
from fidetype.trust.dropin import TrustGuard, TrustResult

CONFIG = "tcfg-d8a73194fe539e72"
_DRAWS = 99
_LEFT, _RIGHT = np.triu_indices(len(KEY_VOCAB), k=1)
_Matrix = NDArray[np.float64]


@dataclass(frozen=True)
class Evidence:
    """Burst summary. The permutation rank measures order, not offer correctness."""

    concordance: float
    rank: float

    @property
    def passes(self) -> bool:
        return self.concordance >= 0.15 and self.rank <= 0.05


def _snapshot(frames: object) -> _Matrix | None:
    """Require the same complete, normalized KT frame matrix for every input."""
    if (type(frames) is not np.ndarray or frames.ndim != 2 or frames.shape[0] == 0
            or frames.shape[1] != len(KEY_VOCAB) or frames.dtype.kind != "f"
            or frames.dtype.itemsize not in (4, 8)):
        return None
    x = np.array(frames, dtype=np.float64, order="C", copy=True)
    # The SDK key stream stores its log probabilities in float32.
    if not np.isfinite(x).all() or np.any(x > 0) or np.any(x < -np.finfo(np.float32).max):
        return None
    with np.errstate(under="ignore"):
        if not np.all(np.abs(np.logaddexp.reduce(x, axis=1)) <= 1e-5):
            return None
    return x


def _profiles(x: _Matrix) -> _Matrix | None:
    # Compare pairs of alternatives, excluding every tied winner. An additive
    # normalization shift or a change in the winning score cancels in log odds.
    use = (x < x.max(axis=1, keepdims=True)) & (x >= math.log(1e-4))
    if np.any(use.sum(axis=1) < 5):
        return None
    seen = use[:, _LEFT] & use[:, _RIGHT]
    odds = np.clip(x[:, _LEFT] - x[:, _RIGHT], -6.0, 6.0)
    odds[~seen] = 0.0
    # Remove stable key preferences within this burst. A missing comparison
    # contributes neither to its own baseline nor to the similarity.
    center = odds.sum(axis=0) / np.maximum(seen.sum(axis=0), 1)
    odds -= center
    odds[~seen] = 0.0
    norm = np.linalg.norm(odds, axis=1)
    supported = norm >= 0.10 * np.sqrt(seen.sum(axis=1))
    if 3 * int(supported.sum()) < 2 * len(x):
        return None
    return np.divide(odds, norm[:, None], out=np.zeros_like(odds), where=supported[:, None])


def _concordance(profiles: _Matrix) -> float:
    adjacent = np.einsum("ij,ij->i", profiles[:-1], profiles[1:])
    # A run of copies provides no independent neighboring evidence.
    adjacent[np.all(profiles[:-1] == profiles[1:], axis=1)] = 0.0
    # An interior key needs support from both neighbors. One duplicated pair
    # or one strong transition cannot dominate this statistic.
    return float(np.median(np.minimum(adjacent[:-1], adjacent[1:])))


def _evaluate(x: _Matrix) -> Evidence | None:
    if len(x) < 6:
        return None
    profiles = _profiles(x)
    if profiles is None:
        return None
    observed = _concordance(profiles)
    rng = np.random.default_rng(34)
    exceed = sum(_concordance(profiles[rng.permutation(len(x))]) >= observed for _ in range(_DRAWS))
    return Evidence(observed, (1 + exceed) / (1 + _DRAWS))


def evidence(frames: object) -> Evidence | None:
    """Score a burst of key log posteriors, returning None for insufficient evidence."""
    x = _snapshot(frames)
    return None if x is None else _evaluate(x)


def _filter(result: TrustResult, x: _Matrix | None) -> TrustResult:
    if result.action != "offer":
        return result
    score = None if x is None else _evaluate(x)
    if result.config_id == CONFIG and score is not None and score.passes:
        return result
    return replace(result, action="withhold", raw_action="ABSTAIN", text=None, choices=(),
                   reason="Insufficient KT signal evidence for an offer", event={},
                   n_words_committed=None, complete=None)


def veto(result: TrustResult, frames: object) -> TrustResult:
    """Filter an existing final decision. The caller must bind it to the same frames."""
    if result.action != "offer":
        return result
    return _filter(result, _snapshot(frames))


def paired_decision(guard: TrustGuard, frames: object) -> tuple[TrustResult, TrustResult]:
    """One quiet reference decision and its gated view. No branch depends on input origin."""
    if (guard.config_id != CONFIG or guard.sheet is None or guard.sheet.config_id != CONFIG
            or guard.offer_gates != ()):
        raise ValueError("Expected the original ungated KT guard")
    x = _snapshot(frames)
    if x is None:
        # There is no trustworthy baseline here. Do not count this as null suppression.
        raise ValueError("Expected finite normalized KT key log posteriors")
    nbest = nbest_of_frames(x, np.arange(len(x)) * 0.25)
    original = guard._decide_quiet(nbest)
    if original.config_id != CONFIG or original.action not in ("commit", "offer", "withhold"):
        raise ValueError("Unexpected KT decision")
    return original, _filter(original, x)
