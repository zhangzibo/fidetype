"""Generated language fixtures for the safe-WPM command and simulated user."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from fidetype import cli, lang
from fidetype.benchmark import safe_wpm as w
from fidetype.benchmark.__main__ import main as legacy_benchmark
from fidetype.eval.ewpm import SentenceRecord, effective_wpm, summarize
from fidetype.interact.simulated_user import SimulatedUser, UserConfig, slot_targets
from fidetype.trust.policy import Action, Decision


@pytest.mark.parametrize("version", ["0.1", "0.2"])
def test_english_command_bytes(version, capsys):
    fixture = Path(__file__).parent / "fixtures/lang/safe_wpm_en.jsonl"
    args = ["safe-wpm", "--trials", str(fixture), "--method", "crc", "--alpha", ".1",
            "--metric-version", version, "--B", "12"]
    assert legacy_benchmark(args) == 0
    expected = capsys.readouterr()
    for extra in ([], ["--language=en-US"]):
        assert cli.main(["benchmark", *args, *extra]) == 0
        assert capsys.readouterr() == expected


def test_spanish_prefix_command(tmp_path, capsys):
    path = tmp_path / "es.jsonl"
    truth = "niña\u00a0come pan"
    path.write_text(json.dumps(dict(truth=truth, committed_text="niña come", complete=False,
                                    committed=True, neural_s=60)), encoding="utf-8")
    assert cli.main(["benchmark", "safe-wpm", "--language", "es-419", "--trials", str(path),
                     "--guarantee", json.dumps({"method": "crc", "risk": "wrong-prefix-commit",
                                                "alpha": .1}), "--B", "2"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["language"] == "es" and "provisional" in report["rates_source"]
    assert report["value"] == pytest.approx(120 / 61.1)
    assert report["total_words"] == 3
    assert w.prefix_outcome("nina come", truth, False, language="es") == {
        "correct": False, "committed_words": 2, "complete": False, "credit_words": 0, "penalty_chars": 9}


@pytest.mark.parametrize("version", ["0.1", "0.2"])
def test_no_word_boundaries_even_for_precounted_input(version, tmp_path, capsys):
    path = tmp_path / "counts.jsonl"
    path.write_text('{"committed":true,"correct":true,"n_words":1,"n_chars":4,"neural_s":60}')
    assert cli.main(["benchmark", "safe-wpm", "--trials", str(path), "--language=zh-Hans",
                     "--metric-version", version]) == 0
    r = json.loads(capsys.readouterr().out)
    assert (r["definition"], r["status"], r["language"], r["value"]) == ("safe-wpm/" + version, "not-defined", "zh", None)
    assert r["reason"] == lang.get("zh").words_not_defined_reason
    with pytest.raises(lang.WordsNotDefinedError):
        w.prefix_outcome("喝水", "我想喝水", False, language="zh")


def test_registered_model_rates_and_simulated_response():
    profile = replace(lang.get("es"), tag="es-MX", correction_chars_per_min=60,
                      gaze_chars_per_min=10, rates_source="generated test settings")
    report = w.safe_wpm([True], [False], [2], [5], [60], guarantee=None, language=profile, B=2)
    assert report["no_bci_wpm"] == 4
    assert report["correction_rule"]["s_per_char"] == 2
    user = SimulatedUser(language=profile)
    assert user.typing_time("niña") == 4 and user.fallback_typing_time("niña") == 24
    assert UserConfig.aac_gaze(language=profile).correction_s_per_char == 2
    truth = "niña come"
    o = user.respond(Decision(Action.COMMIT, (truth,)), truth)
    assert o.words_system == 2 and o.time_s == pytest.approx(1.1)
    assert slot_targets("niña pan", "niña come pan", language=profile) == ["niña come", "pan"]
    row = SentenceRecord(truth, truth, True, 60, ["COMMIT"], truth, system_text="nina come")
    summary = summarize([row], language=profile)
    assert summary["ewpm"] == summary["ewpm_partial"] == 2
    assert summary["system_word_accuracy"] == .5 and summary["rates_source"] == profile.rates_source
    assert summarize([row]) == summarize([row], language="en-US")


def test_word_free_summary_preserves_other_measures():
    truth = "我想喝水"
    row = SentenceRecord(truth, truth, True, 10, ["COMMIT"], truth)
    result = summarize([row], language="zh")
    assert result["ewpm_status"] == "not-defined"
    assert result["reason"] == lang.get("zh").words_not_defined_reason
    for key in ("ewpm", "ewpm_partial", "system_word_accuracy", "share_words_typed", "share_words_system", "share_words_selected"):
        assert result[key] is None
    assert result["committed_cer"] == 0 and result["mean_time_s"] == 10
    assert effective_wpm([], language="zh") is None
    with pytest.raises(lang.WordsNotDefinedError):
        SimulatedUser(UserConfig(), language="zh")
