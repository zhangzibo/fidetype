import json

import pytest

from fidetype.collector import Collector, ConfigError, parse
from fidetype.collector import processors
from fidetype.collector.receivers import status


def config(tmp_path, **options):
    return parse({
        "receivers": {"input": {"type": "file", "paths": ["in.jsonl"]}},
        "processors": {"display": {"type": "rate_limit", **options}},
        "exporters": {"log": {"type": "jsonl", "path": "out.jsonl", "types": ["trust_decision"]}},
        "pipelines": {"preview": {"receivers": ["input"], "processors": ["display"], "exporters": ["log"]}},
    }, base_dir=tmp_path)


@pytest.mark.parametrize("options", [{}, {"interval_ms": 0}, {"interval_ms": -1}, {"interval_ms": True},
                                     {"interval_ms": 0.5}, {"interval_ms": "100"}])
def test_invalid_interval(tmp_path, options):
    with pytest.raises(ConfigError, match="interval_ms"):
        config(tmp_path, **options)


def test_pipeline_clock_and_final_output(tmp_path, monkeypatch):
    ticks = iter([0, 99_999_999, 100_000_000])
    monkeypatch.setattr(processors, "monotonic_ns", lambda: next(ticks))
    preview = {"type": "trust_decision", "action": "OFFER", "is_final": False}
    events = [
        {**preview, "seq": 1, "shown": ["first"]},
        {**preview, "seq": 2, "shown": ["second"]},
        {"type": "trust_decision", "action": "COMMIT", "is_final": True, "seq": 3, "shown": ["final"]},
        {"type": "segment_end"},
        {**preview, "seq": 4, "shown": ["third"]},
        {"type": "end"},
    ]
    (tmp_path / "in.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
    collector = Collector(config(tmp_path, interval_ms=100))
    collector.run()
    rows = [json.loads(line) for line in (tmp_path / "out.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows == [events[i] for i in (0, 2, 4)]
    stats = collector.metrics()["pipelines"]["preview"]["processors"]["display"]
    assert stats["type"] == "rate_limit" and stats["dropped_provisional"] == 1


def test_burst_shares_one_budget_and_all_other_items_pass(monkeypatch):
    monkeypatch.setattr(processors, "monotonic_ns", lambda: 42)
    proc = processors.RateLimitProcessor("display", lambda _: None, interval_ms=100)
    preview = {"type": "trust_decision", "action": "COMMIT", "is_final": False, "profile": "text"}
    burst = [(str(i), preview) for i in range(2000)]
    assert proc.process(burst) == burst[:1]
    bypass = [status("s", "gap"), status("s", "lost")]
    bypass.extend(("s", e) for e in (
        {"type": "header"}, {"type": "frame"}, {"type": "hypothesis", "is_final": False},
        {"type": "segment_end"}, {"type": "end"}, {"type": "feedback"},
        {"type": "intent_feedback"}, {"type": "pointer"},
        {**preview, "profile": "intent"}, {**preview, "profile": "control"},
        {**preview, "is_final": True, "complete": False, "n_words_committed": 1},
        {"type": "trust_decision", "action": "OFFER", "is_final": True},
        {"type": "trust_decision", "action": "ABSTAIN", "is_final": True},
        {"type": "trust_decision"},
    ))
    assert proc.process(bypass) == bypass
    assert proc.process(burst[:1]) == []
    assert proc.finish() == []
    assert proc.stats()["dropped_provisional"] == len(burst)
