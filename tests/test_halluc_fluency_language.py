"""Language units through both score commands and the table/model interfaces."""
import json
from types import SimpleNamespace

import pytest

from fidetype.benchmark import hallucination as hb


@pytest.mark.parametrize("tag,text,threshold,unit", [
    ("es-419", "niña canta", -4, "word"),
    ("zh-Hans", "我想喝水", -2, "character"),
    ("zh", "灯  亮", -8 / 3, "character"),
])
def test_llm_table_agree_at_threshold(tag, text, threshold, unit):
    scores = {text: -8}
    scorer = SimpleNamespace(score=lambda texts: [scores[t] for t in texts])
    for fl in (hb.LLMFluency(scorer, threshold, language=tag), hb.TableFluency(scores, threshold, language=tag)):
        assert fl.is_fluent(text)  # equality counts
        assert fl.describe()["fluency_unit"] == unit and fl.describe()[f"threshold_logp_per_{unit}"] == threshold
        assert not fl.is_fluent("  ")
        assert fl.is_fluent("missing")
        scores[text] = -8.001
        assert not fl.is_fluent(text)
        scores[text] = float("nan")
        assert fl.is_fluent(text)
        scores[text] = -8


def test_explicit_character_threshold_and_english_metadata():
    for model in (hb.LLMFluency, hb.TableFluency):
        for invalid in (float("nan"), float("inf"), -float("inf")):
            with pytest.raises(ValueError, match="finite"):
                model({}, invalid, language="zh")
        with pytest.raises(ValueError, match="per character"):
            model({}, language="zh")
    assert hb.TableFluency({}, language="en-US").describe() == {
        "mode": "llm-table", "threshold_logp_per_word": hb.DEFAULT_FLUENT_THRESHOLD,
        "scorer": "", "missing_scores_counted_fluent": 0}
    assert hb.ConservativeFluency().describe() == {"mode": "conservative"}
    assert hb.ConservativeFluency(language="zh").is_fluent("")


@pytest.mark.parametrize("signal", [False, True])
def test_score_and_rescore_chinese(signal, tmp_path):
    truth = {"a": "开门", "b": "关门"}
    split = {"dataset": "generated", "trials": [{"h": hb.trial_hash("generated", key)} for key in truth]}
    (tmp_path / "split").write_text(json.dumps(split))
    (tmp_path / "truth").write_text("".join(json.dumps({"id": k, "text": t})+"\n" for k,t in truth.items()))
    header = {"schema": hb.SIGNAL_DECISIONS_SCHEMA if signal else hb.DECISIONS_SCHEMA}
    rows = [header, {"track": "real", "item": 0, "action": "commit", "text": "我想喝水"},
            {"track": "real", "item": 1, "action": "commit", "text": "喝水"}]
    (tmp_path / "dec").write_text("".join(json.dumps(row)+"\n" for row in rows))
    (tmp_path / "table").write_text(json.dumps({"我想喝水": -8, "喝水": -8}))
    prefix = "signal-" if signal else ""
    args = [prefix+"score", str(tmp_path/"dec"), "--truth", str(tmp_path/"truth"), "--split", str(tmp_path/"split"),
            "--language", "zh-Hans", "--fluency", "table", "--fluency-table", str(tmp_path/"table"),
            "--outcomes", str(tmp_path/"outcomes"), "--out", str(tmp_path/"card")]
    with pytest.raises(SystemExit, match="nats per character"):
        hb.main(args)
    for invalid in ("nan", "inf", "-inf"):
        with pytest.raises(SystemExit) as error:
            hb.main([*args, f"--fluent-threshold={invalid}"])
        assert error.value.code == 2
        assert not (tmp_path / "outcomes").exists() and not (tmp_path / "card").exists()
    assert hb.main([*args, "--fluent-threshold", "-2"]) == 0
    oc = json.loads((tmp_path/"outcomes").read_bytes())
    assert oc["tracks"]["real"]["fluent"] == "10"
    assert oc["fluency"]["language"] == "zh" and "threshold_logp_per_word" not in oc["fluency"]
    assert hb.main([prefix+"rescore", str(tmp_path/"outcomes"), "--check", str(tmp_path/"card"),
                    "--out", str(tmp_path/"replay")]) == 0
    assert (tmp_path/"card").read_bytes() == (tmp_path/"replay").read_bytes()
