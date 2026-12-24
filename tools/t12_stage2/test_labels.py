"""Generated replay events. No decoder, signal, or data files."""
from dataclasses import replace
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import labels as m

CMU = {"unit": ["AA"], "two": ["AE"]}
ROW = m.s.Session("fixture", (50, 10, 12), (), "",
                  (tuple(range(1, 50)), tuple(range(10)), tuple(range(12))))


def obs(d):
    return [m.Observation(k, 48, "unit", "two", (4,)) for k in m.s.items(d, ROW)]


@pytest.mark.parametrize("arm,phones", [
    ("F", None), ("FB", (2,)), ("FBX", (2,)), ("OR", (4,)), ("ST", (3,)),
])
def test_day_and_cumulative_nights(arm, phones):
    run = m.ReplayLabels(arm, 0, CMU)
    for d in range(8, 24):
        rows = obs(d)
        a = run.begin(ROW, iter(rows[:24]))
        assert a.trained_on == ({r.key for r in rows[:24]} if phones else set())
        assert not a.validation
        n = run.finish(iter(rows[24:]))
        assert len(n.examples) == ((d - 7) * len(rows) if phones else 0)
        assert all(x.phones == phones and x.source == x.key for x in n.examples)
    with pytest.raises(ValueError):
        run.begin(ROW, obs(24)[:24])


def test_card_assignment_is_permanent_and_unique():
    run = m.ReplayLabels("CR", 1, CMU)
    held = set()
    for d in (8, 9):
        rows = obs(d)
        for phase, start, end in (("day", 0, 24), ("night", 24, len(rows))):
            held.update(rows[j].key for j in range(start, end)
                        if np.random.default_rng([1, d, j, 33]).random() < .33)
            f = run.begin(ROW, rows[:24]) if phase == "day" else run.finish(rows[24:])
            assert {x.key for x in f.validation} == held
            assert len(f.validation) == len(held) and held.isdisjoint(f.trained_on)
            assert f.trained_on
    assert len(f.examples) + len(held) == 2 * len(rows)


def test_permutation_precedes_day_filter_and_follows_pool_filter():
    run = m.ReplayLabels("SH", 1, CMU)
    rows = obs(8)
    # A 3-phone label cannot fit 35 bins on its original signal.
    rows[0] = replace(rows[0], bins=35, feedback="unit two")
    a = run.begin(ROW, rows[:24])
    perm = np.random.default_rng([1, 8, 0, 31]).permutation(24)
    assert perm[0] != 0
    assert [x.source for x in a.examples] == [rows[i].key for i in perm]
    assert next(x for x in a.examples if x.source == rows[0].key).phones == (2, 1, 3)
    pool = rows[1:]
    n = run.finish(rows[24:])
    assert rows[0].key not in n.trained_on
    later = obs(9)
    run.begin(ROW, later[:24])
    n = run.finish(later[24:])
    pool += later
    perm = np.random.default_rng([1, 9, 0, 32]).permutation(len(pool))
    assert [x.source for x in n.examples] == [pool[i].key for i in perm]


def test_shuffled_label_sources_survive_post_permutation_filter():
    rows = obs(8)
    perm = np.random.default_rng([1, 8, 0, 31]).permutation(24)
    rows[0] = replace(rows[0], bins=35)
    j = perm[0]
    rows[j] = replace(rows[j], feedback="unit two")
    a = m.ReplayLabels("SH", 1, CMU).begin(ROW, rows[:24])
    assert len(a.examples) == 23
    assert rows[0].key not in {x.key for x in a.examples}
    assert rows[0].key in a.trained_on  # still a source


def test_invalid_labels_are_not_replaced_by_truth():
    rows = obs(8)
    for i, value in enumerate([None, "", "unknown", "unit unknown"]):
        rows[i] = replace(rows[i], feedback=value)
    a = m.ReplayLabels("FB", 0, CMU).begin(ROW, rows[:24])
    assert a.trained_on == {r.key for r in rows[4:24]}


def test_refuse_phase_confusion_without_consuming_state():
    run = m.ReplayLabels("OR", 0, CMU)
    rows = obs(8)
    with pytest.raises(ValueError):
        run.finish(rows[24:])
    for bad in (obs(7)[:24], rows[:25], rows[1:25], [replace(rows[0], oracle=None)] + rows[1:24]):
        with pytest.raises(ValueError):
            run.begin(ROW, bad)
    run.begin(ROW, rows[:24])
    with pytest.raises(ValueError):
        run.begin(ROW, rows[:24])
    with pytest.raises(ValueError):
        run.finish(rows[25:])
    assert len(run.finish(rows[24:]).examples) == len(rows)
