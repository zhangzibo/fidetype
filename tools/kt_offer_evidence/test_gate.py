"""Generated KT frame tests. No recordings, fitted guard, or file inputs."""

from dataclasses import replace
from itertools import combinations
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest
from numpy.typing import NDArray

from fidetype.live.runner import nbest_of_frames
from fidetype.trust.dropin import TrustGuard, TrustResult

from .gate import CONFIG, Evidence, evidence, paired_decision, veto

Matrix = NDArray[np.float64]


def _normalize(logits: Matrix) -> Matrix:
    return logits - np.logaddexp.reduce(logits, axis=1)[:, None]


def _burst(seed: int = 20) -> Matrix:
    # Shared slow activity, key-specific biases, sensor noise and isolated key boosts.
    rng = np.random.default_rng(seed)
    phase = np.linspace(0, 3 * np.pi, 36)
    activity = np.stack((np.sin(phase), np.cos(phase), np.sin(2 * phase)), axis=1)
    logits = activity @ rng.normal(0, 0.52, (3, 32))
    logits += rng.normal(0, 0.4, (1, 32)) + rng.normal(0, 0.26, logits.shape)
    logits[np.arange(len(phase)), rng.integers(0, 26, len(phase))] += rng.uniform(2.2, 3.5, len(phase))
    return _normalize(logits)


OFFER = TrustResult(action="offer", raw_action="OFFER", text=None, choices=("ab", "ac"),
                    p_top1=0.45, guard_risk=0.2, reason="choices", seq=3,
                    config_id=CONFIG, event={"choices": ["ab", "ac"]})


def _guard() -> Mock:
    guard = Mock(spec=TrustGuard)
    guard.config_id = CONFIG
    guard.sheet = SimpleNamespace(config_id=CONFIG)
    guard.offer_gates = ()
    guard._decide_quiet.return_value = OFFER
    return guard


@pytest.mark.parametrize("seed", range(20, 24))
def test_local_activity_vs_reordered_or_resampled_rows(seed: int) -> None:
    x = _burst(seed)
    rng = np.random.default_rng(seed)
    structured = evidence(x)
    assert structured is not None and structured.passes
    assert veto(OFFER, x) is OFFER
    for indices in (rng.permutation(len(x)), rng.integers(0, len(x), len(x))):
        null = x[indices]
        score = evidence(null)
        assert score is not None and not score.passes
        assert veto(OFFER, null).action == "withhold"
    assert evidence(x) == structured


def test_same_winner_and_confidence_different_competitor_order() -> None:
    pattern = np.cos(2 * np.pi * np.arange(31) / 31)
    x = _normalize(np.stack([np.r_[2.0, np.roll(pattern, i)] for i in range(31)]))
    y = np.random.default_rng(7).permutation(x)
    np.testing.assert_array_equal(x.argmax(axis=1), y.argmax(axis=1))
    np.testing.assert_allclose(x.max(axis=1), y.max(axis=1), atol=1e-12)
    np.testing.assert_array_equal(np.sort(x, axis=0), np.sort(y, axis=0))
    assert veto(OFFER, x) is OFFER
    assert veto(OFFER, y).action == "withhold"


def test_no_support_from_winners_alone_or_flat_or_thin_alternatives() -> None:
    x = _burst()
    winners = np.eye(32)[np.arange(len(x)) % 32]
    static = np.broadcast_to(np.linspace(-1.0, 1.0, 32), x.shape)
    sparse = x.copy()
    sparse[3, 5:] = -50
    for frames in (x[:5], _normalize(np.zeros_like(x)), _normalize(x * 0.001),
                   _normalize(static), _normalize(static + 4 * winners), _normalize(sparse)):
        assert evidence(frames) is None
        assert veto(OFFER, frames).action == "withhold"


def test_rank_and_effect_are_both_required() -> None:
    assert Evidence(0.15, 0.05).passes
    assert not Evidence(0.149, 0.01).passes
    assert not Evidence(0.8, 0.06).passes


def test_runs_of_copied_frames_do_not_supply_neighbor_support() -> None:
    blocks = np.repeat(_burst()[[0, 15]], 5, axis=0)
    score = evidence(blocks)
    # The blocks are ordered relative to permutations, yet have no positive support.
    assert score is not None and score.concordance == 0.0 and score.rank <= 0.05
    assert veto(OFFER, blocks).action == "withhold"


def test_reference_pair_calculation_and_permutation_rank() -> None:
    x = _burst()
    x[::2, -3:] = -14
    x = _normalize(x)
    x[2, 0] = x[2].max()  # also exercise tied winners
    x = _normalize(x)
    for burst in (x, np.random.default_rng(71).permutation(x)):
        residuals = np.zeros((len(burst), 496))
        for k, (i, j) in enumerate(combinations(range(32), 2)):
            odds = {}
            for t, row in enumerate(burst):
                if max(row[i], row[j]) < row.max() and np.exp(min(row[i], row[j])) >= 1e-4:
                    odds[t] = max(-6.0, min(6.0, row[i] - row[j]))
            if odds:
                for t, value in odds.items():
                    residuals[t, k] = value - sum(odds.values()) / len(odds)
        unit = residuals / np.linalg.norm(residuals, axis=1, keepdims=True)
        similarities = unit @ unit.T

        def statistic(order: NDArray[np.int64]) -> float:
            return float(np.median([min(similarities[i, j], similarities[j, k])
                                    for i, j, k in zip(order, order[1:], order[2:])]))

        observed = statistic(np.arange(len(burst)))
        rng = np.random.default_rng(34)
        ties_or_higher = sum(statistic(rng.permutation(len(burst))) >= observed for _ in range(99))
        score = evidence(burst)
        assert score is not None
        assert score.concordance == pytest.approx(observed)
        assert score.rank == (1 + ties_or_higher) / 100


def test_malformed_frames_cannot_count_as_successful_suppression() -> None:
    x = _burst()
    for bad in (None, [], x.tolist(), x[:0], x[0], x[:, :-1], x[:, None, :], x.astype(int),
                x.astype(object), np.ma.array(x), x.astype(np.float16), np.zeros_like(x),
                x - 0.01, np.exp(x), np.full_like(x, -1e200)):
        _check_bad(bad)
    for value in (np.nan, np.inf, -np.inf, -1e200, 1.0):
        damaged = x.copy()
        damaged[-1, 0] = value
        _check_bad(damaged)


def _check_bad(bad: object) -> None:
    assert evidence(bad) is None
    held = veto(OFFER, bad)
    assert (held.action, held.raw_action) == ("withhold", "ABSTAIN")
    assert held.text is None and not held.choices and not held.event
    assert held.seq == OFFER.seq and OFFER.event and OFFER.choices
    guard = _guard()
    with pytest.raises(ValueError, match="normalized"):
        paired_decision(guard, bad)
    guard._decide_quiet.assert_not_called()


def test_nonoffers_are_identical_even_if_evidence_is_missing() -> None:
    commit = replace(OFFER, action="commit", raw_action="COMMIT", text="ab",
                     choices=("ab",), complete=True, n_words_committed=1)
    withheld = replace(OFFER, action="withhold", raw_action="ABSTAIN", choices=())
    x = _burst()
    for original in (commit, withheld):
        for frames in (None, x, x[:2], np.zeros_like(x), np.random.default_rng(0).permutation(x)):
            assert veto(original, frames) is original
        guard = _guard()
        guard._decide_quiet.return_value = original
        baseline, filtered = paired_decision(guard, x[:2])
        assert baseline is filtered is original


def test_one_sdk_projection_for_all_valid_bursts() -> None:
    # Stub only the fitted decision. Use the SDK renderer and real decision type.
    x = _burst().astype(np.float32)
    shuffled = x[np.random.default_rng(1).integers(0, len(x), len(x))]
    for frames, keep in ((x, True), (shuffled, False), (np.full_like(x, -np.log(32)), False),
                         (x[:3], False), (x[::-1], True)):
        frames.setflags(write=False)
        guard = _guard()
        before, after = paired_decision(guard, frames)
        guard._decide_quiet.assert_called_once_with(nbest_of_frames(frames, np.arange(len(frames)) * 0.25))
        assert before is OFFER
        assert (after is before) == keep
        assert after == veto(before, frames)
        assert after.action == ("offer" if keep else "withhold")


def test_guard_mismatch_or_stacked_gate_refused() -> None:
    x = _burst()
    wrong = replace(OFFER, config_id="other")
    assert veto(wrong, x).action == "withhold"
    for attr, value in (("config_id", "other"), ("sheet", None),
                        ("sheet", SimpleNamespace(config_id="other")), ("offer_gates", (object(),))):
        guard = _guard()
        setattr(guard, attr, value)
        with pytest.raises(ValueError, match="ungated"):
            paired_decision(guard, x)
        guard._decide_quiet.assert_not_called()
    guard = _guard()
    guard._decide_quiet.return_value = wrong
    with pytest.raises(ValueError, match="decision"):
        paired_decision(guard, x)
