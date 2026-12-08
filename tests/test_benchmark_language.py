"""Generated multilingual tracks through the ordinary unit submission and score commands."""

import json
from dataclasses import replace

import pytest

from fidetype import cli, lang
from fidetype.benchmark import scorecard as sc, tracks
from fidetype.benchmark.__main__ import main as module_cli
from fidetype.benchmark.registry import get_track, normalize
from fidetype.benchmark.scoring import score_trials
from fidetype.benchmark.submission import TrialOutput


def generated_entry(tmp_path, monkeypatch, tag, refs, emitted, *, complete=True):
    # Bind a generated fixture to a registered text track, exercising both CLI dispatchers.
    slug = "b2t25-t15"
    track = replace(tracks.get_track(slug), language=tag)
    monkeypatch.setitem(tracks.TRACKS, slug, track)
    monkeypatch.setitem(sc.SCORE_SPECS, slug, replace(sc.SCORE_SPECS[slug], normalizer=f"lang:{tag}"))
    units = [tracks.LocalUnit(track.scored_set, str(i), "day", ref, track.scored_split)
             for i, ref in enumerate(refs)]
    split = tracks.make_split(slug, units)
    monkeypatch.setattr(tracks, "load_split", lambda _: split)
    keys = [tracks.id_hash(slug, u.id) for u in units]
    path = tmp_path / "truth.jsonl"
    sc.write_truth(path, slug, [dict(unit=k, id=u.id, payload=u.payload, group=u.group, text=u.payload,
                                     neural_s=5) for k, u in zip(keys, units, strict=True)])
    rows = [sc.unit_row(k, ["x"], commit_events=[value], complete=complete)
            for k, value in zip(keys, emitted, strict=True)]
    manifest = sc.manifest_dict(slug, {"name": "generated", "weights_licence": "MIT"}, regime="cross-session")
    folder = sc.write_submission(tmp_path / "submission", manifest, rows)
    return ["score", slug, str(folder), "--truth", str(path), "--out", str(tmp_path/"card.json"),
            "--B", "4", "--communicated-information"]


def score_both(tmp_path, args):
    assert module_cli(args) == 1  # generated submission omits controls
    expected = (tmp_path / "card.json").read_bytes()
    assert cli.main(["benchmark", *args]) == 1
    assert (tmp_path / "card.json").read_bytes() == expected
    return json.loads(expected)


def test_spanish_normalizer_rate_source_and_emitted_information(tmp_path, monkeypatch):
    profile = replace(lang.get("es"), tag="es-MX", correction_chars_per_min=60, gaze_chars_per_min=10,
                      rates_source="generated fixture rates")
    monkeypatch.setitem(lang._REGISTRY, profile.tag.lower(), profile)
    args = generated_entry(tmp_path, monkeypatch, profile.tag, ["NIÑA pan", "Cómo va"], ["niña", "como"], complete=False)
    card = score_both(tmp_path, args)
    assert card["language"] == "es-MX" and card["rates_source"] == profile.rates_source
    assert card["normalizer"] == "lang:es-MX" and card["user_model"]["gaze_chars_per_min"] == 10
    assert card["metrics"]["wer"]["value"] == 1  # both top candidates are x
    assert card["metrics"]["wrong_commit_rate"]["value"] == .5
    assert card["safe_wpm_v02"]["correction_rule"]["s_per_char"] == 2
    assert card["safe_wpm_v02"]["committed_correct_words"] == 1
    assert card["safe_wpm_v02"]["total_words"] == 4
    assert card["metrics"]["gaze_ewpm"]["value"] == pytest.approx(40 / 15)
    info = card["communicated_information"]
    assert info["bits_per_reference_word"] == .5 and info["committed_wer"] == .5
    assert card["rerun"]["command"].endswith(" --communicated-information")


def test_no_word_unit_keeps_character_and_action_measures(tmp_path, monkeypatch):
    args = generated_entry(tmp_path, monkeypatch, "zh-Hans", ["喝水", "关灯"], ["喝水", "开灯"])
    card = score_both(tmp_path, args)
    assert card["language"] == "zh" and card["metrics"]["cer"]["value"] == 1
    assert card["metrics"]["wrong_commit_rate"]["value"] == .5 and card["decisions"]["commit"] == 2
    for key in ("wer", "ewpm", "gaze_ewpm", "ewpm_minus_gaze", "silent_error_rate"):
        assert card["metrics"][key] == {"status": "not-defined", "value": None, "ci": None,
                                        "reason": lang.get("zh").words_not_defined_reason}
    for key in ("safe_wpm", "safe_wpm_v02"):
        assert card[key]["status"] == "not-defined" and card[key]["value"] is None
    info = card["communicated_information"]
    assert info["status"] == "not-defined" and info["bits_per_reference_word"] is None and info["committed_wer"] is None
    assert sc.scoring_track("b2t25-t15").profile.tag == "zh"


def test_no_word_chunks_for_script_without_boundaries(tmp_path, monkeypatch, capsys):
    args = generated_entry(tmp_path, monkeypatch, "zh", ["关灯"], ["关"], complete=False)
    assert module_cli(args) == 2
    assert "word boundaries" in capsys.readouterr().err
    assert not (tmp_path / "card.json").exists()


def test_normalization_and_undefined_trial_word_counts():
    assert normalize(" NIÑA  AÑO ", "lang:es-419") == "niña año"
    assert sc.scoring_track("spanishbcbl-meg").normalizer == "char28"
    track = replace(get_track("b2t25-t15-copytask"), language="zh", normalizer="lang:zh")
    row, = score_trials(track, {"a": TrialOutput("a", ["开门"], "commit", 1)}, {"a": "关门"}, {}, ["a"])
    assert (row.edits_c, row.n_c, row.wrong_commit) == (1, 2, True)
    assert row.edits_w is row.n_w is row.words is row.time_s is None
    with pytest.raises(ValueError, match="must agree"):
        score_trials(replace(track, normalizer="lang:es"), {}, {}, {}, [])


def test_v01_stream_folder_reports_undefined_rates(tmp_path, monkeypatch, capsys):
    import numpy as np

    from fidetype.adapters import toronto_semg as adapter
    from fidetype.benchmark import harness, registry
    from fidetype.benchmark.prepare import TruthTrial, write_truth
    from fidetype.benchmark.splits import make_split
    from fidetype.benchmark.submission import Manifest, write_manifest, write_trial

    slug = "toronto-semg-composed"
    monkeypatch.setitem(registry.TRACKS, slug, replace(get_track(slug), language="zh", normalizer="lang:zh"))
    trials = [TruthTrial("unit", "test", "关灯", {"participant": "generated"})]
    split = make_split(slug, trials, ("test",), rule="generated")
    monkeypatch.setattr(harness, "load_split", lambda _: split)
    path = tmp_path / "truth"
    write_truth(trials, path)
    folder = tmp_path / "sub"
    meta = adapter.stream_meta("P1", "T1", decoder_name="generated", personalized=True, composed=True)
    keys = adapter.keypress_stream(np.zeros((2, len(adapter.KEY_VOCAB))), adapter.compose_times(2, .79), meta)
    write_trial(folder / "streams/unit.jsonl", adapter.to_ctc_char_stream(keys), ["开灯"])
    write_manifest(folder, Manifest(track=slug, decoder={"name": "fixture", "weights_licence": "MIT"}))
    card = tmp_path / "v01.json"
    assert cli.main(["benchmark", "score", str(folder), "--truth", str(path), "--out", str(card),
                     "--no-gate", "--B", "3", "--communicated-information"]) == 0
    assert "eWPM not-defined" in capsys.readouterr().err
    result = json.loads(card.read_bytes())
    assert result["metrics"]["cer"]["value"] == .5
    assert result["metrics"]["ewpm"]["value"] is None and result["safe_wpm"]["status"] == "not-defined"
    assert result["communicated_information"]["committed_wer"] is None
