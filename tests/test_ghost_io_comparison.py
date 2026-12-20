"""Generated examples for the internal benchmark. No recordings or detectors."""
from copy import deepcopy
import json

import pytest

from fidetype.ghost.io.comparison import compare


def test_exact_person_budgets_mandatory_holds_and_label_blind_ties():
    people = [
        {"wrong": [False] * n, "eeg": [None] + [.5] * (n - 2) + [None], "confidence": [.5] * n}
        for n in (9, 16)
    ]
    # Move one wrong label through every position. Recover the selected sets
    # from aggregate counts, without asking the API for individual outputs.
    selected = {}
    for i, person in enumerate(people):
        for j in range(len(person["wrong"])):
            person["wrong"][j] = True
            report = compare(people, draws=8)
            person["wrong"][j] = False
            for row in report["budgets"]:
                for name, stats in row["conditions"].items():
                    holds = selected.setdefault((i, name, row["budget_pct"]), set())
                    if stats["wrong_held"]:
                        holds.add(j)

    assert [row["budget_pct"] for row in report["budgets"]] == [5, 10, 20, 30, 40]
    assert report["mandatory_holds"] == 4 and report["eligible"] == 21
    for i, size in enumerate((9, 16)):
        for name in ("real", "shuffled", "random", "ai", "mixed"):
            previous = {0, size - 1}
            for row in report["budgets"]:
                pct = row["budget_pct"]
                holds = selected[i, name, pct]
                assert previous <= holds
                assert len(holds) == 2 + (size - 2) * pct // 100
                previous = holds
                optional = 7 * pct // 100 + 14 * pct // 100
                assert row["eligible_holds"] == optional
                assert row["eligible_hold_fraction"] == optional / 21
                assert row["total_holds"] == 4 + optional
                assert row["hold_fraction"] == (4 + optional) / 25
                assert row["automatic"] == 21 - optional


def test_ai_is_error_probability_and_mixed_uses_equal_weights():
    # At 20%, EEG holds the first eligible preview, AI the second and
    # the mean the third. Both missing EEG positions must always be held.
    person = {
        "wrong": [True, False, False, True, False, False, False],
        "eeg": [None, .99, .1, .8, .15, .02, None],
        "confidence": [1., .95, .01, .2, .7, .5, 0.],
    }
    report = compare([person])
    assert report["ai_confidence"] == "available"
    assert report["mandatory_wrong"] == 1
    assert report["wrong_without_gate"] == 2
    assert report["wrong_rate_without_gate"] == 2 / 7
    row = report["budgets"][2]
    for name in ("real", "ai"):
        stats = row["conditions"][name]
        assert stats["wrong_automatic"] == 1
        assert stats["wrong_rate"] == 1 / 7
        assert stats["wrong_among_automatic"] == 1 / 4
        assert stats["correct_held"] == 2
    assert row["conditions"]["mixed"]["wrong_automatic"] == 0
    assert row["gains_pp"]["mixed-ai"] == {"gain": 100 / 7, "ci95": [100 / 7, 100 / 7]}
    for position, method in ((1, "real"), (2, "ai"), (3, "mixed")):
        person["wrong"] = [i == position for i in range(7)]
        stats = compare([person], draws=10)["budgets"][2]["conditions"]
        assert [m for m in ("real", "ai", "mixed") if stats[m]["wrong_held"]] == [method]


def test_paired_bootstrap_resamples_whole_people_and_repools_counts():
    # The second person's 60 eligible previews are all wrong, so all
    # comparisons tie there. The first person's scores separate perfectly.
    people = [
        {"wrong": [True] * 10 + [False] * 10, "eeg": [.9] * 10 + [.1] * 10},
        {"wrong": [True] * 80, "eeg": [None] * 20 + [.2] * 60},
    ]
    report = compare(people)
    assert report["licence"] == "internal benchmark"
    assert report["subjects"] == 2 and report["trials"] == 100
    assert report["ai_confidence"] == "N/A"
    row = report["budgets"][2]
    assert set(row["conditions"]) == {"real", "shuffled", "random"}
    real = row["conditions"]["real"]
    assert real["wrong_rate"] == (6 + 48) / 100
    # With two people, both pure resamples occur in roughly 25% of draws.
    assert real["wrong_rate_ci95"] == [6 / 20, 48 / 80]
    for control in ("shuffled", "random"):
        delta = row["conditions"][control]["wrong_automatic"] - 54
        assert 0 < delta <= 4
        gain = row["gains_pp"]["real-" + control]
        assert gain["gain"] == 100 * delta / 100
        assert gain["ci95"] == [0, 100 * delta / 20]


def test_seeded_aggregate_only_and_controls_independent_of_ai():
    people = [{"wrong": [True, False] * 40, "eeg": [.7, .3] * 40, "note": "generated-only"}]
    before = deepcopy(people)
    report = compare(people, seed=13, draws=50)
    assert report == compare(people, seed=13, draws=50)
    assert people == before
    encoded = json.dumps(report, allow_nan=False)
    assert json.loads(encoded) == report and "generated-only" not in encoded
    assert not {"wrong", "people", "eeg", "confidence"}.intersection(report)
    with_ai = compare([dict(people[0], confidence=[.5] * 80)], seed=13, draws=50)
    changed = compare(people, seed=14, draws=50)
    reversed_scores = compare([dict(people[0], eeg=[.3, .7] * 40)], seed=13, draws=50)

    def curve(result, name):
        return [row["conditions"][name] for row in result["budgets"]]

    for name in ("real", "shuffled", "random"):
        assert curve(report, name) == curve(with_ai, name)
        if name != "real":
            assert curve(report, name) != curve(changed, name)
    assert curve(report, "random") == curve(reversed_scores, "random")
    assert curve(report, "shuffled") != curve(reversed_scores, "shuffled")
    assert any(row["gains_pp"]["real-random"]["gain"] < 0 for row in reversed_scores["budgets"])


def test_all_mandatory_has_no_automatic_denominator():
    report = compare([{"wrong": [True, False], "eeg": [None, None]}])
    json.dumps(report, allow_nan=False)
    for row in report["budgets"]:
        assert row["hold_fraction"] == 1 and row["automatic"] == 0
        assert row["eligible_hold_fraction"] is None
        for stats in row["conditions"].values():
            assert stats["wrong_among_automatic"] is None
            assert stats["wrong_rate"] == 0 and stats["wrong_held"] == 1
        assert all(g == {"gain": 0, "ci95": [0, 0]} for g in row["gains_pp"].values())


@pytest.mark.parametrize("people", [
    [], [{}], [{"wrong": [], "eeg": []}], [{"wrong": [True], "eeg": []}],
    [{"wrong": [1], "eeg": [.1]}], [{"wrong": [True], "eeg": [False]}],
    [{"wrong": [True], "eeg": [float("nan")]}], [{"wrong": [True], "eeg": [1.01]}],
    [{"wrong": [True], "eeg": [-.01]}], [{"wrong": [True], "eeg": [.5], "confidence": []}],
    [{"wrong": [True], "eeg": [None], "confidence": [None]}],
    [{"wrong": [True], "eeg": [.5], "confidence": [float("inf")]}],
    [{"wrong": [True], "eeg": [.5], "confidence": [.3]}, {"wrong": [False], "eeg": [.5]}],
])
def test_reject_invalid_people(people):
    with pytest.raises(ValueError):
        compare(people)


@pytest.mark.parametrize("options", [{"seed": -1}, {"draws": False}, {"draws": 0}, {"draws": 1.5}])
def test_reject_invalid_resampling(options):
    with pytest.raises(ValueError):
        compare([{"wrong": [True], "eeg": [.1]}], **options)
