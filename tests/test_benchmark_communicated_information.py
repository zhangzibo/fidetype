"""Generated word channels, including a submission through the benchmark CLI."""

import json
import math

import pytest

from fidetype.benchmark import scorecard, tracks
from fidetype.benchmark.__main__ import main
from fidetype.benchmark.scoring import communicated_information, score_trials
from fidetype.benchmark.submission import TrialOutput


def estimate(refs, hypotheses, actions):
    truth = {str(i): ref for i, ref in enumerate(refs)}
    outputs = {k: TrialOutput(k, [hyp], action, 1)
               for k, hyp, action in zip(truth, hypotheses, actions, strict=True)}
    return communicated_information(score_trials("b2t25-t15-copytask", outputs, truth, {}, list(truth)))


def test_empirical_channel_and_reference_mass():
    # Three "red" and one "blue" reach the decoder, with an invertible substitution.
    refs = ["red"] * 3 + ["blue", "quiet", "quiet", "quiet", "quiet"]
    info = estimate(refs, ["blue"] * 3 + ["red"] + ["quiet"] * 4,
                    ["commit"] * 4 + ["offer", "abstain"] * 2)
    entropy = -0.75 * math.log2(0.75) - 0.25 * math.log2(0.25)
    assert info["bits_per_reference_word"] == pytest.approx(entropy / 2)
    assert info["committed_wer"] == 1
    info = estimate(["red", "red", "blue", "blue"], ["yes", "no", "yes", "no"], ["commit"] * 4)
    assert info["bits_per_reference_word"] == pytest.approx(0)


def test_insertions_deletions_and_empty_word_denominators():
    info = estimate(["red blue green", "go"], ["red green", "go now"], ["commit"] * 2)
    assert info["aligned_committed_words"] == 3 and info["reference_words"] == 4
    assert info["committed_wer"] == 0.5
    assert info["bits_per_reference_word"] == pytest.approx(0.75 * math.log2(3))
    silent = estimate(["red", "blue"], ["red", "blue"], ["offer", "abstain"])
    assert silent["bits_per_reference_word"] == 0 and silent["committed_wer"] is None
    assert communicated_information([])["bits_per_reference_word"] is None


def test_cli_uses_emitted_prefix_and_preserves_default_card(tmp_path, monkeypatch):
    track = "b2t25-t15"
    spec = tracks.get_track(track)
    refs = ["red blue", "blue", "red", "blue"]
    units = [tracks.LocalUnit(spec.scored_set, str(i), "day", ref, spec.scored_split)
             for i, ref in enumerate(refs)]
    split = tracks.make_split(track, units)
    monkeypatch.setattr(tracks, "load_split", lambda _: split)
    keys = [tracks.id_hash(track, u.id) for u in units]
    truth_file = tmp_path / "truth.jsonl"
    scorecard.write_truth(truth_file, track, [
        dict(unit=k, id=u.id, payload=u.payload, group=u.group, text=u.payload)
        for k, u in zip(keys, units, strict=True)])
    rows = [
        scorecard.unit_row(keys[0], ["blue"], commit_events=["red"], complete=False),
        scorecard.unit_row(keys[1], ["red"], commit_events=["blue"]),
        scorecard.unit_row(keys[2], ["red"], action="offer"),
        scorecard.unit_row(keys[3], ["blue"], action="abstain"),
    ]
    manifest = scorecard.manifest_dict(track, {"name": "fixture", "weights_licence": "MIT"}, regime="cross-session")
    sub = scorecard.write_submission(tmp_path / "sub", manifest, rows)
    out = tmp_path / "card.json"
    args = ["score", track, str(sub), "--truth", str(truth_file), "--out", str(out), "--B", "5"]
    assert main(args) == 1  # missing controls
    original = json.loads(out.read_bytes())
    assert "communicated_information" not in original
    assert main([*args, "--communicated-information"]) == 1
    opted = json.loads(out.read_bytes())
    info = opted.pop("communicated_information")
    assert info["bits_per_reference_word"] == pytest.approx(2 / 5)
    assert info["committed_wer"] == 0 and info["claimed_reference_words"] == 2
    assert opted["metrics"]["wrong_commit_rate"]["value"] == 0
    assert opted["decisions"]["withhold_rate"] == 0.25
    command = opted["rerun"]["command"]
    assert command.endswith(" --communicated-information")
    opted["rerun"]["command"] = command.removesuffix(" --communicated-information")
    assert opted == original
