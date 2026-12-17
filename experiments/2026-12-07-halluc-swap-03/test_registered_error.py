"""CPU-only checks of the published registration, generated flags and lossless tables."""
from collections import Counter
from fractions import Fraction as Q
from itertools import product
import json
from math import comb
from pathlib import Path
import runpy
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
study = SimpleNamespace(**runpy.run_path(str(HERE / "registered_error.py")))


@pytest.fixture(scope="module")
def frozen():
    return study.verify()


def test_digest_failure_stops_before_calculation(monkeypatch):
    monkeypatch.setitem(study.inputs.__globals__, "DIGEST", "0"*64)
    with pytest.raises(ValueError, match="registration mismatch"):
        study.inputs()


def test_bad_totals_and_rule(frozen):
    path = next(iter(frozen[2]))
    card = json.loads(study.git("show", f"{study.CARDS}:{path}"))
    paired = card["tracks"]["swapped"]["paired"]
    for key, value in [("n11", True), ("m", -1), ("Y", paired["Y"]+1), ("m_min", 24)]:
        saved = paired[key]
        paired[key] = value
        with pytest.raises(ValueError):
            study.descriptor(card)
        paired[key] = saved


@pytest.mark.parametrize("factor", [20, 40])
def test_strict_inclusive_tails(factor):
    assert study.tails([1, factor-2, 1], factor, factor) == (-1, 3)
    assert study.tails([1, factor-1, 1], factor+1, factor) == (0, 2)
    assert study.weights(3, Q(0)) == ([1, 0, 0, 0], 1)
    assert study.weights(3, Q(1)) == ([0, 0, 0, 1], 1)


def test_empty_and_overlap(frozen):
    paired, scorer = frozen[:2]
    assert study.marginal(0, paired) == (-1, 0)
    for t in range(12):
        c, f = study.marginal(t, paired)
        for y in range(t+1):
            for overlap in range(y+1):
                real = "1"*overlap + "0"*(y-overlap) + "1"*(t-y)
                swap = "1"*y + "0"*(t-y)
                row = paired.paired_swap_test(real, swap)
                assert (row["m"], row["Y"], row["n11"]) == (t, y, overlap)
                assert (row["verdict"] == paired.PASS) == (y <= c)
        assert f == Q(sum(sum(d == 0 for d in seq) <= c
                          for seq in product(range(3), repeat=t)), 3**t)
    assert study.generated_card(2, 0, 0, paired, scorer)["verdict"] == paired.INSUFFICIENT
    assert study.generated_card(2, 2, 2, paired, scorer)["verdict"] == paired.FAIL
    assert study.generated_card(100, 0, 0, paired, scorer)["verdict"] == paired.PASS


@pytest.fixture(scope="module")
def report(frozen):
    result = json.loads((HERE / "registered-error-results.json").read_bytes())
    assert result["registration_sha256"] == study.DIGEST
    assert result["publication"] == study.PUB
    assert result["source"] == study.SOURCE and result["card_revision"] == study.CARDS
    assert result["inventory"] == json.loads(json.dumps(frozen[2]))
    assert result["checks_ok"]
    return result


def test_all_relative_rows_and_ties(report, frozen):
    rows = report["relative"]
    assert len(rows) == 19
    assert Counter({tuple(r["cells"]): r["multiplicity"] for r in rows}) == frozen[3]
    tails = []
    for t, (cut, p, ok) in enumerate(report["tails"]):
        # Compute lower masses by recurrence, without the study's comb implementation.
        weight = 2**t
        mass = 0
        for k in range(cut+1):
            mass += weight
            weight = weight * (t-k) // (2*(k+1))
        assert 20*mass < 3**t <= 20*(mass+weight)
        assert ok and Q(p) == Q(mass, 3**t)
        tails.append(Q(p))
    for row in rows:
        n, x, y, z = row["cells"]
        m = x+y+z
        assert m == row["m"]
        for kind, size in [("envelope", n), ("matched", (n+1)//2)]:
            data = row[kind]
            assert data["blocks"] == size
            expected = [a for a in range(m+1) if a <= size and m-a <= size]
            assert [v[0] for v in data["rows"]] == expected
            by_side = {"both": {}, "A": {}, "B": {}}
            for a, b, lo, hi, u, left, right in data["rows"]:
                assert b == m-a and (lo, hi) == (max(0, m-size), min(a, b))
                fa, fb = tails[a], tails[b]
                assert tails[u] == min(fa, fb)
                assert (tails[left], tails[right]) == ((fa, fb) if fa and fb else (0, 0))
                for side, idx in zip(by_side, (u, left, right), strict=True):
                    by_side[side][a] = tails[idx]
            for side, values in by_side.items():
                top = data["maxima"][side]
                assert top["ok"] and Q(top["value"]) == max(values.values()) <= Q(1, 20)
                assert top["ties"] == [i for i in expected if values[i] == Q(top["value"])]


def test_all_absolute_rows_and_ties(report):
    sizes = {r[k]["blocks"] for r in report["relative"] for k in ("envelope", "matched")}
    assert set(map(int, report["absolute"])) == sizes
    for key, row in report["absolute"].items():
        n = int(key)
        misses = []
        assert len(row["marginals"]) == len(row["upper_sums"]) == 11
        for j, (last, first, upper, lower, ok_u, ok_l) in enumerate(row["marginals"]):
            # Unreduced denominator 100**n, independently sum each rejection region.
            weights = [comb(n, k)*j**k*(100-j)**(n-k) for k in range(n+1)]
            high = sum(weights[:last+1])
            low = sum(weights[first:])
            assert high*40 < 100**n <= (high+weights[last+1])*40
            assert low*40 < 100**n <= (low+weights[first-1])*40
            assert ok_u and ok_l
            assert Q(upper) == Q(high, 100**n) <= Q(1, 40)
            assert Q(lower) == Q(low, 100**n) <= Q(1, 40)
            misses.append(Q(upper))
        sums = [a+b for a, b in zip(misses, reversed(misses), strict=True)]
        assert all(ok and Q(value) == s <= Q(1, 20)
                   for (value, ok), s in zip(row["upper_sums"], sums, strict=True))
        assert Q(row["maximum"]["value"]) == max(sums)
        assert row["maximum"]["ties"] == [j for j, s in enumerate(sums) if s == max(sums)]


def test_absolute_transitions_with_integer_brackets(report, frozen):
    """Enclose each relevant CP root by exact tail tests at two decimal rationals."""
    scorer = frozen[1]
    scale = 10**10
    for key, row in report["absolute"].items():
        n = int(key)
        denominator = scale**n

        def cdf_numerator(k, u):
            # Binomial expansion in Horner form, common denominator scale**n.
            v = scale-u
            total = 0
            for i in range(k+1):
                total = total*v + comb(n, i)*u**i
            return total*v**(n-k)

        def bracket(k, upper):
            if k == 0 and not upper:
                return 0, 0
            cp = scorer.cp_upper if upper else scorer.cp_lower
            mid = round(scale * cp(k, n, 0.025))
            left, right = mid-1, mid+1
            count, target = (k, 1) if upper else (k-1, 39)
            assert 40*cdf_numerator(count, left) > target*denominator
            assert 40*cdf_numerator(count, right) < target*denominator
            return left, right

        changes = {a: (start, end) for a, start, end in row["transitions"]["changes"]}
        # Beyond the final lower-bound crossing even zero opposite events fail.
        last = changes[0][1]
        assert set(changes) == set(range(n+1))
        assert all(changes[i] == (0, 0) for i in range(last, n+1))
        upper = [bracket(i, True) for i in range(last+1)]
        lower = [bracket(i, False) for i in range(last+1)]
        for a in range(last+1):
            start, end = changes[a]
            if start:
                assert upper[a][1] + upper[start-1][1] < scale//10
            assert upper[a][0] + upper[start][0] > scale//10
            if end:
                assert lower[a][1] + lower[end-1][1] < scale//10
            assert lower[a][0] + lower[end][0] > scale//10

