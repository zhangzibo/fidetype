"""Output-length control on generated signals and strings."""

import math

import numpy as np
import pytest

from fidetype.benchmark import no_brain as audit


@pytest.mark.parametrize(("metric", "expected"), [
    ("char_accuracy", 7 / 9),
    ("word_accuracy", 1 / 3),
    ("bleu1", 0.5 * math.exp(-0.5)),
    ("retrieval", 1.0),
])
def test_report_scores_normalized_output_lengths(metric, expected):
    # Equal signal durations. After whitespace normalization the real outputs have
    # lengths 3 and 6. Their deterministic random replacements are ypf and alezul.
    signals = [np.full((8, 2), i) for i in range(2)]
    outputs = iter([" y\t  ⚙ ", "alezul", "", ""])
    report = audit.run_audit(lambda x: next(outputs), signals, ["y ⚙", "alezul"],
                             metric=metric, seed=4, conditions=("real", "zeroed"), n_boot=10)
    null = report["output_length_null"]
    assert null["score"] == pytest.approx(expected, abs=0.00005)
    floor = report["floor"][metric]
    assert null["floor"] == floor and null["real_score"] == 1
    assert null["share"] == pytest.approx((expected - floor) / (1 - floor), abs=0.00015)
    assert report["lm_share"]["over"] == ["zeroed"]
    assert "Output-length random text" in audit.format_table(report)
    del report["output_length_null"]
    assert "Output-length random text" not in audit.format_table(report)


def test_draw_depends_only_on_length_seed_and_position():
    assert audit._random_output(0, 4, 0) == ""
    assert audit._random_output(6, 4, 0) == "ypfukx"
    assert audit._random_output(6, 4, 1) == "alezul"
    assert audit._random_output(6, 5, 0) != "ypfukx"


def test_match_to_hypothesis_even_when_reference_is_longer():
    signals = [np.ones((8, 2))] * 2
    outputs = iter([" w\t  ⚙ ", "", "", ""])
    report = audit.run_audit(lambda x: next(outputs), signals, ["ypfukx", "z"],
                             conditions=("real", "zeroed"), seed=4, n_boot=10)
    # The replacements "ypf" and "" cost 3 and 1 edits against 7 reference characters.
    assert report["output_length_null"]["score"] == pytest.approx(3 / 7, abs=0.00005)


def test_empty_real_outputs_and_undefined_denominator():
    signals = [np.ones((4, 1))] * 2
    report = audit.run_audit(lambda x: "", signals, ["red", "box"], metric="retrieval",
                             conditions=("real", "zeroed"), n_boot=10)
    null = report["output_length_null"]
    assert null["score"] == null["real_score"] == null["floor"] == 0.5
    assert null["share"] is None
