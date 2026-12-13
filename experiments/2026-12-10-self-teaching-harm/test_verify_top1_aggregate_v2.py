import json
from pathlib import Path
import subprocess
import sys

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_top1_aggregate_v2 as verify


def committed(file):
    path = "experiments/2026-12-04-commit-guard-v2/" + file
    return subprocess.check_output(["git", "show", f"1e944799:{path}"], cwd=HERE)


def test_published_counts_and_subset():
    run = json.loads(committed("results/results.json"))["runs"]["F-U1-s2"]
    floor = run["shadows"]["floor_only"]
    assert (run["items"], floor["commits"], floor["wrong"]) == (4495, 231, 34)
    assert json.loads(committed("config.json"))["guard_rule"]["floor"] == .90
    note = committed("results/notes-2026-12-06-fixed-cutoff-comparison.md")
    assert b"| T15 fixed decoder, phase C | 4,495 | 13 | 0 | 0/13 |" in note
    rows = {int(r["session"][1:]): r for r in run["per_session"]}
    assert all(rows[s]["items"] == n and rows[s]["commits"] == 0 for s, n in verify.PHASE_C.items())
    assert verify.PUBLIC_BANDS == dict(high_right=13, high_wrong=0, middle_right=184, middle_wrong=34)


@pytest.fixture
def data():
    rows, refs = {}, {}
    for s, n in verify.PHASE_C.items():
        rows[s], refs[s] = [], []
        for i in range(n):
            key = f"generated-{s}-{i}"
            rows[s].append(dict(id=key, idx=i+69, si=s, phase="C", shown="base", score=.89,
                                gate_ok=True, words_n=2, top1="blue square", word_mismatch=False))
            refs[s].append((key, "blue circle"))
    return rows, refs


def test_coverage_separate_from_agreement(data):
    rows, refs = data
    result = verify.compare(rows, refs)
    assert result["consistent_with_published_bounds"] and result["training_at_099"] == 0
    for i in (0, 47, 48, 49, 50):
        rows[17][i]["score"] = .99
    refs[17][50] = (refs[17][50][0], "blue")
    rows[17][50].update(top1="blue", words_n=1)
    rows[20][0].update(score=1, gate_ok=False)
    rows[19][0]["score"] = "-inf"
    result = verify.compare(rows, refs)
    assert (result["phase_c_rows"], result["training_candidates"], result["training_at_099"],
            result["training_single_word_at_099"]) == (844, 400, 2, 1)
    assert result["consistent_with_published_bounds"] and result["subset_counts"]["high_right"] == 5
    rows[17][48].update(top1="blue", words_n=1)
    assert not verify.compare(rows, refs)["consistent_with_published_bounds"]


@pytest.mark.parametrize("score,n,text", [(.99, 14, "blue circle"), (.90, 185, "blue circle"),
                                          (.989, 35, "red circle")])
def test_disjoint_population_limits(data, score, n, text):
    rows, refs = data
    items = [r for session in rows.values() for r in session]
    for row in items[:n-1]:
        row.update(score=score, top1=text)
    assert verify.compare(rows, refs)["consistent_with_published_bounds"]
    items[n-1].update(score=score, top1=text)
    assert not verify.compare(rows, refs)["consistent_with_published_bounds"]


@pytest.mark.parametrize("error", ["order", "missing", "score", "shown", "words_n"])
def test_invalid_inputs(data, error):
    rows, refs = data
    row = rows[26][-1]
    row["score"] = 1
    if error == "order":
        refs[26].reverse()
    elif error == "missing":
        rows[26].pop()
    else:
        row[error] = None
    with pytest.raises(ValueError, match="^Invalid comparison inputs$"):
        verify.compare(rows, refs)
