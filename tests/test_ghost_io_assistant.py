"""Generated replay events only."""
from dataclasses import FrozenInstanceError, replace

import pytest

from fidetype.ghost.contract import StateEvent
from fidetype.ghost.io.assistant import BATCH, SCHEDULE, plan


def signal(i, p=.9, state="error"):
    return StateEvent(state, p, False, "demo", ("synthetic",), float(i), i+.7, i+.8,
                      "fixture", "1", {"quality": "good", "marker": "review_item", "item": str(i)})


def indices(rows):
    return tuple(x.index for x in plan(rows, adaptive=True))


def test_four_at_equal_budget_and_stable_ties():
    rows = [[signal(i, i / 20)] for i in range(BATCH)]
    assert indices(rows) == (16, 17, 18, 19)
    assert indices([[signal(i)] for i in range(BATCH)]) == (0, 1, 2, 3)
    assert indices([[]] * BATCH) == SCHEDULE
    rows = [[] for _ in range(BATCH)]
    rows[7] = [signal(7)]
    rows[18] = [signal(18)]
    result = plan(rows, adaptive=True)
    assert [(s.index, s.reason) for s in result] == [
        (2, "scheduled"), (7, "error"), (12, "scheduled"), (18, "error")]
    with pytest.raises(FrozenInstanceError):
        result[0].index = 1


def test_fixed_does_not_consult_any_evidence():
    class Unreadable:
        def __iter__(self):
            raise AssertionError("fixed arm read evidence")

    fixed = plan([Unreadable()] * 20, adaptive=False)
    assert tuple(q.index for q in fixed) == SCHEDULE
    assert all(q.reason == "scheduled" and not q.pause and q.reminder is None for q in fixed)


@pytest.mark.parametrize("changes", [
    dict(abstain=True), dict(abstain=0), dict(p=True), dict(t0=-1.), dict(t_emit=1.),
    dict(t1=0.), dict(t_emit=.1), dict(provenance={}), dict(sources=["synthetic"]),
    dict(provenance={**signal(0).provenance, "extra": "ignored"}),
    dict(provenance=[("quality", "bad"), *signal(0).provenance.items()]),
    *[dict(provenance={**signal(0).provenance, key: value})
      for key, value in (("quality", "bad"), ("marker", "other"), ("item", "4"))],
])
def test_invalid_or_abstained_output_cannot_change_review(changes):
    rows = [[] for _ in range(BATCH)]
    rows[0] = [replace(signal(0), **changes)]
    assert indices(rows) == SCHEDULE


def test_optional_prompts_are_separate_and_only_look_back():
    rows = [[] for _ in range(BATCH)]
    rows[0] = [signal(0, .75, "mattered")]
    rows[2] = [signal(2, .35, "attention")]
    rows[7] = [signal(7, .85, "mattered")]
    rows[8] = [signal(8, .8, "mattered")]
    rows[12] = [replace(signal(12, 0., "attention"), abstain=True)]
    rows[15] = [replace(signal(15, 1., "mattered"), abstain=True)]
    rows[19] = [signal(19, 1., "mattered")]
    answer = plan(rows, adaptive=True)
    assert tuple(s.index for s in answer) == SCHEDULE
    assert [s.pause for s in answer] == [True, False, False, False]
    assert [s.reminder for s in answer] == [0, None, 8, None]


def test_duplicate_invalidates_even_if_one_abstains():
    rows = [[] for _ in range(BATCH)]
    rows[0] = [signal(0), replace(signal(0), abstain=True), signal(0)]
    assert indices(rows) == SCHEDULE
    with pytest.raises(ValueError):
        plan(rows[:-1], adaptive=True)
    with pytest.raises(ValueError):
        plan(rows, adaptive="false")
