"""Synthetic decisions only. No experiment imports or data files."""

import pytest

from f3_outcomes import Outcome, Scope, check_table, outcome


CORE = Scope(("A", "B"), ("gainA", "gainB"), ("A", "B"))
ALL = Scope(("A", "B", "X"), ("gainA", "gainB", "gainX"), ("A", "B", "X"))


def test_full_product():
    assert check_table(CORE, CORE) == 64
    assert check_table(CORE, ALL) == 512
    # Extra hypotheses and budget-specific controls need independent bits.
    extra = Scope(ALL.arms, (*ALL.hypotheses, "head"), (*ALL.controls, "X_low"))
    assert check_table(CORE, extra) == 2048


@pytest.mark.parametrize("arm", ALL.arms)
def test_each_negative_is_named(arm):
    prefix = "D-core-only + " if arm == "X" else ""
    assert outcome(CORE, ALL, set(), {arm}, set(ALL.controls)) == Outcome(
        prefix + f"neg({arm})", arm == "X", False
    )


def test_simultaneous_causes():
    assert outcome(CORE, ALL, set(), set(), {"A", "B", "X"}) == Outcome("D", True, True)
    assert outcome(CORE, ALL, set(), {"X"}, {"A", "B"}) == Outcome(
        "D-core-only + neg(X) + C2-fail(X)", True, False
    )
    assert outcome(CORE, ALL, {"gainB"}, {"A", "X"}, {"B"}) == Outcome(
        "H(gainB) + neg(A) + neg(X) + C2-fail(A) + C2-fail(X)", False, False
    )


def test_checker_detects_missing_extended_negative_even_with_another_blocker():
    def incomplete(core, tested, h, neg, passed):
        if "X" not in passed:
            neg = neg - {"X"}
        return outcome(core, tested, h, neg, passed)

    with pytest.raises(AssertionError, match=r"neg\(X\)"):
        check_table(CORE, ALL, incomplete)


@pytest.mark.parametrize("field", ["label", "d_core", "d_all"])
def test_checker_rejects_missing_label_or_wrong_scope(field):
    def broken(*args):
        result = outcome(*args)
        if result.d_core and not result.d_all:
            return result._replace(**{field: "" if field == "label" else not getattr(result, field)})
        return result

    with pytest.raises(AssertionError):
        check_table(CORE, ALL, broken)


def test_reject_silent_omissions():
    with pytest.raises(ValueError):
        Scope(("A", "A"), (), ())
    with pytest.raises(ValueError):
        check_table(ALL, CORE)
    with pytest.raises(ValueError):
        outcome(CORE, ALL, set(), {"unknown"}, set())


@pytest.mark.parametrize("field", ["arms", "hypotheses", "controls"])
@pytest.mark.parametrize("invalid", ["EMG", {"EMG"}, ["EMG"], (1,)])
def test_scope_requires_ordered_string_tuples(field, invalid):
    fields = dict(arms=("EMG",), hypotheses=(), controls=())
    fields[field] = invalid
    with pytest.raises(TypeError, match="ordered tuple"):
        Scope(**fields)


@pytest.mark.parametrize("field", ["d_core", "d_all", "both", "plain_tuple"])
def test_reject_equal_but_malformed_outcome(field):
    def broken(*args):
        result = outcome(*args)
        if field == "plain_tuple":
            return tuple(result)
        if field == "both":
            return Outcome(result.label, int(result.d_core), int(result.d_all))
        return result._replace(**{field: int(getattr(result, field))})

    with pytest.raises(TypeError, match="expected Outcome"):
        check_table(CORE, ALL, broken)
