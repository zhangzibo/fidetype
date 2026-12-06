import pytest

from study import physical_words, study, word_errors


def test_word_marks_from_physical_keys():
    bs = "Key.backspace"
    assert physical_words("A bc", [bs, "A", "Key.space", "x", bs, "b", "d", bs, "c", "Key.enter"]) == [
        (False, False), (True, True)]
    assert physical_words("a", ["a", "x", bs]) == [(True, False)]
    assert physical_words("a b", ["a", " ", "b", bs, bs]) == "ambiguous_word_boundary"
    assert physical_words("a", ["x", bs, " ", "a"]) == "ambiguous_word_boundary"
    assert physical_words("a", ["x"]) == "physical_copy_differs"
    assert physical_words("a", ["a", "Key.left"]) == "unsupported_key_or_cursor_edit"
    assert physical_words("3", ["3"]) == "unsupported_reference"


@pytest.mark.parametrize(("ref", "hyp", "errors"), [
    ("a b", "a c", [False, True]), ("a b", "b", [True, False]),
    ("a b", "a extra b", [False, False]), ("x x", "x", [None, None]),
    ("a b", "", [True, True]), ("a", "a a", [False]),
])
def test_minimum_edit_alignment(ref, hyp, errors):
    assert word_errors(ref.split(), hyp.split()) == errors


def test_denominators_and_matched_expectation():
    paired = [("a b", ["z", "Key.backspace", "a", " ", "b"], "x b"),
              ("a a", list("a a"), "a"), ("b", ["c"], "c")]
    result = study(paired, 1)
    assert result["eligible_prompts"] == 2
    assert result["ambiguous_reference_words"] == 2
    assert result["excluded_prompts"] == {"physical_copy_differs": 1}
    for c in result["counts"].values():
        assert c == {"tp": 1, "fp": 0, "tn": 1, "fn": 0, "expected_tp": 0.5, "precision": 1, "recall": 1}
    for c in study([("b", ["b"], "b")], 1)["counts"].values():
        assert c["precision"] is None and c["recall"] is None
