"""Only generated fixtures. No derived inputs or long replay."""

import json
from pathlib import Path
import runpy
import sys

import pytest


api = runpy.run_path(str(Path(__file__).with_name("reference.py")))


def test_mapping_and_ambiguity():
    cache = {f"s|val_eval|{i}|L0": [i] for i in range(701)}
    events = [dict(type="hypothesis", is_final=True, nbest=[round(i * 700 / 119)]) for i in range(120)]
    keys = api["selected"](cache, events)
    texts = api["labels"](keys, {"s": {"val_eval": [f" a   {i} " for i in range(701)]}})
    assert texts[0] == "a 0" and texts[-1] == "a 700"
    cache["s|val_eval|1|L0"] = [0]
    with pytest.raises(ValueError, match="ambiguous"):
        api["selected"](cache, events)


def test_wilson_and_zero_denominator():
    empty = {"actions": {"OFFER": 120}, "wrong_commits": 0}
    sample = {"actions": {"COMMIT": 6}, "wrong_commits": 2}
    metrics = api["compare"](empty, sample)
    assert metrics["commit_rate"]["half_width"] == pytest.approx(0.01550958, abs=1e-6)
    assert metrics["commit_rate"]["effect"]
    assert metrics["error_among_commits"]["effect"] is None
    assert not api["compare"](sample, sample)["error_among_commits"]["effect"]


def test_refuse_incomplete_and_missing_power(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="incomplete"):
        api["verify"](tmp_path, {"stop_reason": "duration"})
    from contextlib import nullcontext
    monkeypatch.setitem(api["replay"].__globals__, "keep_awake", lambda: nullcontext(False))
    with pytest.raises(ValueError, match="keep-awake"):
        api["replay"](tmp_path, None, [], [], 0)
    assert not list(tmp_path.iterdir())


def test_stop_marker_is_scoped_to_this_attempt(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(api["_thread"], "interrupt_main", lambda: calls.append("stop"))
    run = tmp_path / "attempt"
    run.mkdir()
    (tmp_path / "STOP").touch()

    class Ticks:
        def __init__(self):
            self.values = iter((False, True))

        def wait(self, seconds):
            return next(self.values)

    api["monitor"](run, Ticks())
    assert calls == []
    (run / "STOP").touch()
    api["monitor"](run, Ticks())
    assert calls == ["stop"]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows power API")
def test_generated_short_loopback(tmp_path):
    bench = api["bench"]
    profile = tmp_path / "generated.json"
    bench.write_profile("implant-speech", profile)
    events, texts = bench.stream_events("implant-speech", 1)
    events.insert(-1, dict(type="segment_end", unit="utterance", t=events[-2]["t"]))
    report = api["replay"](tmp_path, profile, events, texts, 5)
    assert report["stop_reason"] == "max_streams" and report["producer_errors"] == []
    assert report["decisions"] == 1 and report["segments"] == 1
    work = tmp_path / api["WORK"]
    assert json.loads((work / "report.json").read_bytes())["wrong_commits"] == report["wrong_commits"]
    assert (work / "input.nts.jsonl").read_bytes() == (work / "out/streams/bench.nts.jsonl").read_bytes()
