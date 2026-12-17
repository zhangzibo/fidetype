"""Generated audits only. No experiment imports or recordings."""

from math import comb
import random

import pytest

from notice_bound import Audit, Finding


def noticed(i):
    return Finding(i, True, True, 4999, 5000)


def test_missing_or_unverified_is_not_success():
    audit = Audit(10, 10, 5000, 17)
    out = audit.score([
        noticed(0), Finding(1, False), Finding(2, None, True, 10, 5000),
        Finding(3, True, False, 10, 5000), Finding(4, True, True, None, 5000),
        Finding(5, True, True, 10, None), Finding(6, True, True, 5000, 5000),
        Finding(7, True, True, 5001, 5000), Finding(8, True, True, 10, 100),
        # Index 9 has no response or adjudication at all.
    ])
    assert (out.sampled, out.wrong, out.unresolved, out.verified_notices) == (10, 7, 2, 1)
    assert out.p_notice_lower == pytest.approx(1 - .95 ** (1 / 9))
    assert audit.score([]).p_notice_lower == 0
    assert audit.score(Finding(i, False) for i in audit.draw()).p_notice_lower == 0
    assert audit.score(map(noticed, audit.draw())).p_notice_lower == pytest.approx(.05 ** .1)


def test_fixed_selection_cannot_be_replaced_by_respondents():
    audit = Audit(100, 20, 5000, 13)
    selected = audit.draw()
    assert len(set(selected)) == 20 and selected == audit.draw()
    other = next(i for i in range(100) if i not in selected)
    with pytest.raises(ValueError, match="unsampled"):
        audit.score([noticed(other)])
    with pytest.raises(ValueError, match="duplicate"):
        audit.score([noticed(selected[0])] * 2)
    # Only spontaneous reporters reply. Dropping nonrespondents would give 5/5.
    out = audit.score(map(noticed, selected[:5]))
    assert out.unresolved == 15
    assert out.p_notice_lower < .25


@pytest.mark.parametrize("args", [(1, 0, 10, 0), (1, 2, 10, 0), (1, 1, 0, 0), (1, True, 10, 0)])
def test_invalid_design(args):
    with pytest.raises(ValueError):
        Audit(*args)


@pytest.mark.parametrize("row", [
    Finding(False, True), Finding(0, 0), Finding(0, True, "yes", 2, 3),
    Finding(0, True, True, -1, 3), Finding(0, True, True, False, 3),
])
def test_malformed_evidence(row):
    with pytest.raises(ValueError):
        Audit(1, 1, 2, 0).score([row])


def test_exact_undercoverage_on_probability_grid():
    # Sum the binomial probability of every failing outcome independently.
    n = 20
    audit = Audit(n, n, 5000, 0)
    bounds = [audit.score(noticed(i) if i < k else Finding(i, True)
                          for i in range(n)).p_notice_lower for k in range(n + 1)]
    assert bounds == sorted(bounds)
    for j in range(101):
        p = j / 100
        miss = sum(comb(n, k) * p**k * (1 - p)**(n - k)
                   for k, lower in enumerate(bounds) if lower > p)
        assert miss <= .05 + 1e-12


@pytest.mark.parametrize("p_notice", [0., .5, .9, 1.])
def test_simulated_notice(p_notice):
    audit = Audit(2000, 1000, 5000, 73)
    rng = random.Random(81)
    wrong = [rng.random() < .25 for _ in range(audit.population)]
    seen = [error and rng.random() < p_notice for error in wrong]
    rows = [noticed(i) if seen[i] else Finding(i, wrong[i]) for i in audit.draw()]
    out = audit.score(rows)
    assert 0 <= out.p_notice_lower <= p_notice
    assert out.p_notice_lower >= p_notice - .12
    # Suppress every third report and hide some true labels. Neither can help.
    masked = [Finding(r.index, None) if r.index % 5 == 0 else r
              for r in rows if r.index % 3]
    assert audit.score(masked).p_notice_lower <= out.p_notice_lower
