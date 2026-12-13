"""Exact historical T15 replay. Set FIDETYPE_T15_REPLAY_ROOT to the local bci-data directory."""

import hashlib
import json
import os
import pickle
from pathlib import Path

import pytest

from fidetype.adapters import b2t25
from fidetype.benchmark import scorecard, tracks
from fidetype.benchmark.hub.card_replay import SOURCE, TRACK, _replay, rerun_card
from fidetype.cli import main


CARD = Path(__file__).resolve().parents[1] / "benchmark/results/v0.2" / (SOURCE + ".json")
ARCHIVE_SHA = "362e6b755aa023fd2ac422ee7e67127c599ab88a42bdb7489bfcbbc8b12a6a88"


@pytest.mark.parametrize(("requested", "message"), [("kt-semg", "names track"), (TRACK, "no units.jsonl")])
def test_submission_errors_precede_malformed_control(tmp_path, requested, message):
    decoder = json.loads(CARD.read_bytes())["decoder"]
    declaration = scorecard.manifest_dict(TRACK, decoder, regime="personalised")
    (tmp_path / "submission.json").write_text(json.dumps(declaration))
    controls = tmp_path / "controls"
    controls.mkdir()
    (controls / "zeros.jsonl").write_text("{")
    with pytest.raises(scorecard.SubmissionError, match=message):
        scorecard.check_submission(requested, tmp_path)


def test_modified_recipe_rejected_before_loading_data(tmp_path):
    card = json.loads(CARD.read_bytes())
    card["rerun"]["scorer"]["seed"] += 1
    target = tmp_path / "card.json"
    target.write_text(json.dumps(card))
    with pytest.raises(ValueError, match="recipe"):
        rerun_card(target, tmp_path, tmp_path)


def test_generated_replay_uses_published_output_for_all_conditions(tmp_path, monkeypatch):
    data = {"post_implant_day": [1, 1], "vocab_size": [125000, 125000], "cue_sentence": ["x", "y"],
            "cue_sentence_phonemes": [[], []], "decoded_logits": [[[0.0] * 41]] * 2,
            "decoded_sentence": ["a", "b"], "decoded_phonemes_raw": [[], []],
            "decoded_sentence_phonemes": [[], []], "speech_duration_s": [0.5, 0.6]}
    pkl = tmp_path / "generated.pkl"
    pkl.write_bytes(pickle.dumps(data))
    monkeypatch.setattr(b2t25, "DRYAD_SHA256", hashlib.sha256(pkl.read_bytes()).hexdigest())
    split = tracks.make_split(TRACK, tracks.local_units(TRACK, pkl))
    truth, conditions = _replay(pkl, split)
    key, = truth
    assert truth[key]["text"] == "y" and truth[key]["neural_s"] == 0.6
    assert set(conditions) == {"real", "shuffled", "zeros"}
    for outputs, _ in conditions.values():
        assert list(outputs) == [key]
        assert outputs[key].texts == ["b"] and outputs[key].action == "commit"


@pytest.fixture
def data():
    location = os.getenv("FIDETYPE_T15_REPLAY_ROOT")
    if not location:
        pytest.skip("set FIDETYPE_T15_REPLAY_ROOT to replay the registered local pickle")
    return Path(location) / "brain-to-text-25/t15_copyTask.pkl"


def test_archived_card_through_cli(tmp_path, data):
    out = tmp_path / "aggregate.json"
    assert main(["hub", "rerun", str(CARD), "--level", "replay", "--data", str(data),
                 "--out", str(out)]) == 0
    assert out.read_bytes() == CARD.read_bytes()
    assert hashlib.sha256(out.read_bytes()).hexdigest() == ARCHIVE_SHA


def test_dataset_only_replay_matches_git_blob(tmp_path, data):
    out = tmp_path / "aggregate.json"
    assert rerun_card(CARD, data, out=out) == 0
    assert hashlib.sha256(out.read_bytes()).hexdigest() == ARCHIVE_SHA


def test_changed_measurement_fails_after_replay(tmp_path, data):
    changed = json.loads(CARD.read_bytes())
    changed["metrics"]["wer"]["value"] = 0.0
    target = tmp_path / "changed.json"
    target.write_text(json.dumps(changed, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    out = tmp_path / "aggregate.json"
    with pytest.raises(ValueError, match="differs from the reference bytes"):
        rerun_card(target, data, out=out)
    assert not out.exists()
