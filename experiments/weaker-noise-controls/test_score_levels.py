import json
import subprocess
import sys
from pathlib import Path

import pytest
from fidetype.benchmark.hallucination import ConservativeFluency, Record, TableFluency, to_signal_outcomes

from score_levels import LEVELS, TRACKS, score_levels


def documents(real, mild, stronger, historical):
    # Preserve item alignment through the historical record-to-flags producer.
    actions = {"c": ("commit", "two   words"), "w": ("commit", "other"),
               "-": ("withhold", None), "o": ("offer", "other")}
    records = [Record(track, i, i, i, *actions[value], "two words")
               for track, values in zip(TRACKS, (real, mild, stronger, historical))
               for i, value in enumerate(values)]
    return [to_signal_outcomes(records, fl, dataset="generated", system="fixture", meta={"seed": 0})
            for fl in (TableFluency({"other": -100}, -1), ConservativeFluency())]


def test_cli_from_generated_records(tmp_path):
    docs = documents("cc-o", "w-wc", "cccc", "--wc")
    paths = [tmp_path / name for name in ("table.json", "conservative.json")]
    for path, doc in zip(paths, docs):
        path.write_text(json.dumps(doc), encoding="utf-8")
    output = subprocess.check_output([
        sys.executable, "-IB", str(Path(__file__).with_name("score_levels.py")), "--n", "4",
        "--llm-table", str(paths[0]), "--conservative", str(paths[1]),
    ], text=True)
    result = json.loads(output)
    row = result["levels"][LEVELS[0]]
    assert [row["paired"][k] for k in ("n00", "n10", "n01", "n11")] == [1, 1, 1, 1]
    assert row["correct_commits"] == 1 and row["wrong_commits"] == 2
    assert row["wrong_rate"] == {"k": 2, "n": 4, "value": 0.5, "cp95": [0.0676, 0.9324]}
    assert row["wrong_among_commits"]["value"] == 2 / 3
    assert row["commit_rate"]["value"] == 3 / 4
    assert row["fluent_unsupported"] == {"llm-table": 0, "conservative": 2}
    assert [(r["gained"], r["lost"], r["net_change_per_trial"]) for r in result["commit_transitions"]] == [
        (2, 1, 0.25), (1, 0, 0.25), (0, 2, -0.5)]


@pytest.mark.parametrize("real,mild,verdict", [
    ("------", "------", "insufficient evidence"),  # m = 0
    ("c" * 7, "-" * 7, "insufficient evidence"),
    ("c" * 8, "-" * 8, "pass"),  # first zero-event CP upper below 1/3
    ("c" * 24, "w" * 24, "insufficient evidence"),
    ("c" * 25, "w" * 25, "fail"),
    ("---", "www", "fail"),  # n01/m lower > 1/3 even below 25
])
def test_registered_decision(real, mild, verdict):
    n = len(real)
    docs = documents(real, mild, "-" * n, "-" * n)
    row = score_levels(*docs, n)["levels"][LEVELS[0]]
    assert row["paired"]["verdict"] == verdict
    if set(mild) == {"-"}:
        assert row["wrong_among_commits"] == {"k": 0, "n": 0, "value": None, "cp95": [None, None]}
        if "c" in real:
            assert row["paired"]["theta_upper"] == pytest.approx(1 - 0.05 ** (1 / n))
    if real == "---":
        assert row["paired"]["n01_share_lower"] == pytest.approx(0.05 ** (1 / n))


def test_misalignment_same_counts_and_wrong_split_length():
    docs = documents("co", "w-", "cc", "cc")
    with pytest.raises(ValueError, match="paired trials"):
        score_levels(*docs, 3)
    docs[1]["tracks"][LEVELS[0]].update(committed="01", unsupported="01", fluent="-1")
    with pytest.raises(ValueError, match="disagree on paired flags"):
        score_levels(*docs, 2)


@pytest.mark.parametrize("change", [
    {"committed": "xx"}, {"unsupported": "1"}, {"fluent": "--"}, {"committed": "00"},
])
def test_malformed_flags(change):
    docs = documents("co", "w-", "cc", "cc")
    docs[0]["tracks"][LEVELS[0]].update(change)
    with pytest.raises(ValueError):
        score_levels(*docs, 2)
