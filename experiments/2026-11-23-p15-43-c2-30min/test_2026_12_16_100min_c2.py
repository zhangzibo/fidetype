"""Public summaries and exact generated examples. No training or runner imports."""

from fractions import Fraction
from itertools import product
import json
from math import comb
from pathlib import Path


HERE = Path(__file__).resolve().parent


def summary(folder=HERE.name):
    return json.loads((HERE.parent / folder / "results/summary.json").read_text(encoding="utf-8"))


def test_budget_identity_and_missing_controls():
    for folder in ("2026-11-19-p15-08-e1-cross-body", "2026-11-20-p15-33-low-data-recipe"):
        data = summary(folder)
        assert data["C2"]["run"] == "E-b30-s0-labelshuf"
        assert not data["C2"]["pass"]
        assert sorted(r["run"] for r in data["runs"] if r["run"].startswith("E-b100-")) == [
            "E-b100-s0", "E-b100-s1"]
    matched = summary("2026-11-22-p15-36-budget-matched")
    assert matched["selection"]["chosen"]["100"] == "E1a"
    assert {x["candidate"] for x in matched["selection"]["per_budget"]["100"]} == {"A", "E1a"}
    extra = summary("2026-11-22-p15-41-more-seeds")
    for runs in (matched["frr20_runs"], extra["runs"]):
        assert {r["budget"] for r in runs} == {"3", "10", "30"}
    assert summary()["budget_100_min"].startswith("not tested")


def test_completed_pairs_and_all_possible_extensions():
    rows = summary()["C2"]
    assert set(rows) == {"3", "10", "30"}
    for budget, passed, failed in [("3", {0}, {1}), ("10", set(), {2, 3, 4}),
                                   ("30", {0, 1}, {2, 3, 4})]:
        completed = {int(s): v for s, v in rows[budget].items() if v["status"] == "done"}
        assert set(completed) == passed | failed
        for seed, v in completed.items():
            need = max(0.75, v["normal_test_cer"] + 0.1)
            assert (v["deranged_test_cer"] >= need) == (seed in passed)
    margins = [abs(v["margin"]) for v in rows["30"].values()]
    assert sum(m < 0.034 for m in margins) == 4 and max(margins) < 0.068
    # Missing smaller-budget draws cannot undo an observed failure.
    for bits in product((False, True), repeat=10):
        missing = iter(bits[:5])
        extended = {int(b): [v["pass"] if v["status"] == "done" else next(missing)
                             for v in row.values()] for b, row in rows.items()}
        extended[100] = bits[5:]
        smallest = min((b for b, flags in extended.items() if all(flags)), default=None)
        assert smallest == (100 if all(bits[5:]) else None)


def test_cost_and_seed_precision():
    data = summary()
    s30 = data["stages"]["S30"]["gpu_hours_at_end"]
    runs = [r for r in data["runs"] if r["budget"] == "30"]
    assert len(runs) == 3
    assert all((r["aligner_steps"], r["steps"]) == (2000, 4000) for r in runs)
    assert round(data["gpu_hours"] - s30, 3) == 0.332
    assert [round(s30 / len(runs) * n, 2) for n in (10, 20)] == [6.28, 12.56]
    full = summary("2026-11-23-p15-45-c2-full-data")
    assert full["gpu_hours"] == 2.516 and len(full["runs"]) == 8
    assert sum(r["label_shuffle"] for r in full["runs"]) == 5
    assert round(0.05 ** (1 / 5), 3) == 0.549
    assert round(0.8**5, 3) == 0.328


def test_repeats_are_distinct_from_paired_sentence_intervals():
    controls = summary("2026-11-23-f3-full-data-controls")["C2"]["E"]
    ranges = []
    for seed in range(5):
        row = controls[str(seed)]
        draws = row["deranged"]
        assert len(draws) == 3 and min(draws) >= max(0.75, row["normal"] + 0.10)
        ranges.append(max(draws) - min(draws))
    assert (round(min(ranges), 4), round(max(ranges), 4)) == (0.0064, 0.0705)

    # Exact paired resampling. K counts draws from the high-edit half of 80 sentences.
    def percentile(low, high, numerator):
        cumulative = 0
        for k in range(81):
            cumulative += comb(80, k)
            if 1000 * cumulative >= numerator * 2**80:
                return Fraction(k * high + (80 - k) * low - 80 * 7, 800)

    assert [percentile(8, 8, q) for q in (25, 975)] == [Fraction(1, 10)] * 2
    assert [percentile(6, 10, q) for q in (25, 975)] == [Fraction(55, 1000), Fraction(145, 1000)]
