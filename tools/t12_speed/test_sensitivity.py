"""Generated comparisons against the v0.2 scorer and a public aggregate replay."""
from collections import Counter
from itertools import permutations
from pathlib import Path
import sys

import pytest
from fidetype.benchmark.safe_wpm import safe_wpm

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sensitivity as s

WIDTHS = [1, 1, 2, 2, 3, 4]


def score(full_error, partial_error, minimum):
    # One incorrect complete sentence (retained even below the cutoff),
    # one incorrect prefix and four correct prefixes.
    return safe_wpm(
        [True] * 6, [i not in (full_error, partial_error) for i in range(6)],
        [5] * 6, [25] * 6, [8] * 6, guarantee=None, B=0, metric_version="0.2",
        committed_words=WIDTHS, complete=[i == full_error for i in range(6)],
        penalty_chars=[5 * k for k in WIDTHS], min_prefix_words=minimum)


@pytest.mark.parametrize("minimum", [2, 3])
def test_bounds_against_every_error_placement(minimum):
    observed = {}
    bounds = {}
    for i, j in permutations(range(6), 2):
        base = score(i, j, 1)
        words = base["committed_correct_words"]
        seconds = 60 * (base["minutes_neural"] + base["minutes_correction"])
        assert s.speed(words, seconds, 6, sum(WIDTHS), 0.5, 0.3) == pytest.approx(base["unguarded_wpm"])
        b = s.short_prefix_bounds(Counter(WIDTHS), base, minimum)
        filtered = score(i, j, minimum)
        assert b["lower"] - 1e-10 <= filtered["unguarded_wpm"] <= b["upper"] + 1e-10
        observed.setdefault(words, []).append(filtered["committed_correct_words"])
        bounds[words] = b["words"]
    for words, values in observed.items():
        assert bounds[words] == (min(values), max(values))


def test_unsupported_credit_or_inconsistent_totals():
    base = score(0, 3, 1)
    with pytest.raises(ValueError, match="zero right"):
        s.short_prefix_bounds(Counter(WIDTHS), dict(base, n_right_complete_commits=1), 2)
    with pytest.raises(ValueError, match="incompatible"):
        s.short_prefix_bounds(Counter(WIDTHS), dict(base, committed_correct_words=sum(WIDTHS)), 2)


def test_fixed_reports():
    result = s.compare()
    ref = result["reference"]
    assert len(result["grid"]) == 8
    assert [(c, w) for c, w, old, new in result["grid"] if old < ref < new] == [(3, 0)]
    assert result["sentence"] == dict(exact=35, free_needed=151, reading_needed=155,
                                      missing_words_needed=58, uncommitted_exact=16)
    two, three = result["filters"].values()
    assert two["words"] == (130, 143) and three["words"] == (65, 90)
    assert two["ngram"] < two["lower"] < two["upper"] < two["free_upper"] < ref
    assert result["optimistic_singletons_needed"] == 14
    assert result["fixed_with_reading_limit"] == pytest.approx(4.155725)
