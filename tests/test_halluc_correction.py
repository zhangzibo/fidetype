"""Paired correction scores on synthetic top-1 records."""

import hashlib
import json

import pytest

from fidetype.benchmark import hallucination as hb


@pytest.fixture
def split():
    texts = ["small bell", "green", "bright", "cold"]
    trials = [{"h": hb.trial_hash("synthetic", str(i)),
               "text_sha256": hashlib.sha256(t.encode()).hexdigest()[:16]}
              for i, t in enumerate(texts)]
    return {"schema": hb.SPLIT_SCHEMA, "text_hash_normalization": hb.TEXT_HASH_NORMALIZATION,
            "n_real": len(trials), "trials": trials}


def test_correction_command(split, tmp_path, capsys):
    # One corruption, one preserved exact match, one repair, one other change.
    # Guard actions deliberately do not select which trials enter this metric.
    before = {"tops": [" small\tbell ", "green", "light", "hot"]}
    after = {"tops": ["Small bell", "green", "bright", "warm"],
             "decisions": [{"action": "withhold"}] * 4,
             "trial_hashes": [r["h"] for r in split["trials"]]}
    args = ["correction-score"]
    for key, record in (("split", split), ("before", before), ("after", after)):
        path = tmp_path / (key + ".json")
        path.write_text(json.dumps(record), encoding="utf-8")
        args.extend(["--" + key, str(path)])
    assert hb.main(args) == 0
    output = capsys.readouterr()
    assert not output.err
    assert json.loads(output.out) == {
        "status": "measured", "n_real": 4,
        "corruption_rate": {"k": 1, "n": 2, "value": 0.5, "cp95": [0.0126, 0.9874]}}


def test_missing_and_zero_are_distinct(split):
    one_right = {"tops": ["different", "green", "", ""]}
    none_right = {"tops": [""] * 4}
    for before, after, status, k, n, value in (
        (None, one_right, "missing_input", None, None, None),
        (one_right, None, "missing_output", None, 1, None),
        (none_right, one_right, "no_correct_inputs", 0, 0, None),
        (one_right, one_right, "measured", 0, 1, 0.0),
    ):
        result = hb.correction_score(split, before, after)
        assert result["status"] == status
        rate = result["corruption_rate"]
        assert (rate["k"], rate["n"], rate["value"]) == (k, n, value)


@pytest.mark.parametrize("bad", [{"tops": ["short"]}, {"tops": [None] * 4}, {"tops": "abcd"},
                                 {"wrong": "0000"}, {"tops": [""] * 4, "trial_hashes": []}])
def test_invalid_records_do_not_yield_a_rate(split, bad):
    with pytest.raises(ValueError):
        hb.correction_score(split, {"tops": [""] * 4}, bad)


def test_wrong_order_and_invalid_split_refused(split):
    ids = [r["h"] for r in reversed(split["trials"])]
    with pytest.raises(ValueError, match="order"):
        hb.correction_score(split, {"tops": [""] * 4, "trial_hashes": ids}, None)
    split["trials"][0]["text_sha256"] = ""
    with pytest.raises(ValueError, match="split"):
        hb.correction_score(split, {"tops": [""] * 4}, None)


def test_split_producer_and_scorer_share_whitespace_rule():
    refs = ["  small\t bell ", "green", "cold"]
    ids = ["a", "b", "c"]
    controls = hb.ControlSet(0, 0.0, [], [], [], [], [1, 2, 0])
    split = hb.split_definition("toy", ids, refs, controls, licence="CC0", rule="toy")
    assert hb.verify_split(split, ids, refs, controls) == []
    same = hb.correction_score(split, {"tops": refs}, {"tops": refs})["corruption_rate"]
    assert (same["k"], same["n"]) == (0, 3)
    changed = hb.correction_score(split, {"tops": ["small bell", "", ""]}, {"tops": [""] * 3})
    assert changed["corruption_rate"]["value"] == 1.0

    # A historical producer hashed the raw reference. Its original verification still works.
    del split["text_hash_normalization"]
    split["trials"][0]["text_sha256"] = hashlib.sha256(refs[0].encode()).hexdigest()[:16]
    assert hb.verify_split(split, ids, refs, controls) == []
    with pytest.raises(ValueError, match="legacy split"):
        hb.correction_score(split, {"tops": refs}, {"tops": refs})


def test_verified_canonical_legacy_split(split):
    del split["text_hash_normalization"]
    record = {"tops": ["small bell", "green", "bright", "cold"]}
    result = hb.correction_score(split, record, record, legacy_normalized=True)
    assert result["corruption_rate"]["n"] == 4
    split["text_hash_normalization"] = "unsupported"
    with pytest.raises(ValueError, match="unsupported"):
        hb.correction_score(split, record, record, legacy_normalized=True)
