"""Independent small-null enumeration and committed-card coverage."""

from fractions import Fraction
from itertools import product
from math import comb
from pathlib import Path

import pytest

from activity_error import ALPHA, committed_patterns, errors, table


def passes(y, n):
    return sum(Fraction(comb(n, i) * 2 ** (n-i), 3**n) for i in range(y+1)) < ALPHA


@pytest.mark.parametrize("m", [0, 4, 14, 15, 18])
def test_generated_blocks(m):
    # Enumerate binary sign vectors directly. Two of three equiprobable
    # labels give real-only and one gives swapped-only.
    pairs, extra = divmod(m, 2)
    size = pairs + extra
    pool_count = both_count = 0
    pooled_pass = [passes(y, m) for y in range(m+1)]
    forward_pass = [passes(y, size) for y in range(size+1)]
    reverse_pass = [passes(y, pairs) for y in range(pairs+1)]
    for signs in product((0, 1), repeat=size):
        forward, reverse = sum(signs), sum(signs[:pairs])
        weight = 2 ** signs.count(0)
        pool_count += weight * pooled_pass[forward+reverse]
        both_count += weight * (forward_pass[forward] and reverse_pass[reverse])
    _, iid, pooled, both = errors(m)
    assert pooled == Fraction(pool_count, 3**size)
    assert both == Fraction(both_count, 3**size)
    assert iid <= ALPHA and both <= ALPHA


def test_preregistered_example():
    _, _, pooled, both = errors(18)
    assert round(float(pooled), 6) == 0.143068
    assert round(float(both), 6) == 0.026012


def test_committed_table():
    patterns = committed_patterns()
    assert sum(patterns.values()) == 42
    assert len(patterns) == 19
    note = Path(__file__).with_name("activity-error-results.md").read_text(encoding="utf-8")
    assert "\n".join(table(patterns)) in note
