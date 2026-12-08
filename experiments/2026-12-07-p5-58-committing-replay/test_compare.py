import importlib.util
from pathlib import Path

import pytest

from fidetype.trust.label_sources import compare_label_sources


spec = importlib.util.spec_from_file_location("replay_comparison", Path(__file__).with_name("compare.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_sufficient_counts_match_paired_item_method():
    actual = module.compare_counts(dict(items=8, commits=5, wrong=3, corrections=1, silent=2))
    expected = compare_label_sources([1, 1, 1, 0, 0, 0, 0, 0], [1, 0, 0, 0, 0, 0, 0, 0],
                                     committed=[True] * 5 + [False] * 3, delta=.1)
    for key, arm in (("prompted-truth", "a"), ("user-feedback", "b")):
        assert actual[key]["wrong"] == expected[arm]["k"]
        assert actual[key]["upper"] == expected[arm]["upper"]
        assert actual[key]["rate"] == expected[arm]["rate"]
    assert actual["feedback_minus_truth"] == pytest.approx(expected["difference"])
    assert actual["commit_table"] == dict(both_wrong=1, truth_only=2, feedback_only=0, neither_wrong=2)


def test_missing_joint_category_and_inconsistent_total_refused():
    counts = dict(items=8, commits=5, wrong=3, corrections=1)
    with pytest.raises(KeyError):
        module.compare_counts(counts)
    with pytest.raises(ValueError):
        module.compare_counts(dict(counts, silent=1))
