"""Generated loopback replay through the collector CLI, validation and trust."""

import json

import pytest

from fidetype.cli import main
from test_collector import _config, _decisions, _reference
from test_collector_grpc import sdk  # noqa: F401 -- temporary SDK bindings and loopback server
from test_transport_binding_conformance import _wire_events


@pytest.mark.parametrize("termination", ["clean", "missing_end", "rpc_before_end", "rpc_after_end", "extra_end"])
def test_grpc_trust_finalizes_only_complete_segments(sdk, tmp_path, termination):
    # The first utterance has its own boundary. Only a confirmed end can finish the second.
    events = [
        dict(type="header", spec_version="1.0", vocab=["_", "a", "b"], vocab_type="char",
             blank_id=0, frame_period=0.125, source="generated", meta={"data.derived": True}),
        dict(type="frame", t=0.0, log_probs=[None, 0.0, None]),
        dict(type="segment_end", t=0.0, unit="trial"),
        dict(type="frame", t=0.125, log_probs=[None, None, 0.0]),
        dict(type="end"),
    ]
    subscriptions = []

    def source():
        subscriptions.append(1)
        yield from _wire_events(events[:-1])
        if termination == "missing_end":
            return
        if termination == "rpc_before_end":
            raise ValueError("generated interruption")
        yield from _wire_events(events[-1:])
        if termination == "rpc_after_end":
            raise ValueError("generated late failure")
        if termination == "extra_end":
            yield from _wire_events(events[-1:])

    with sdk["serve"](source) as port:
        cfg = _config(tmp_path, [], receiver={"type": "grpc", "endpoint": f"127.0.0.1:{port}"},
                      service={"metrics_file": "metrics.json"})
        path = tmp_path / "collector.json"
        path.write_text(json.dumps(cfg), encoding="utf-8")
        assert main(["collector", "--config", str(path), "--duration", "5"]) == 0
    assert subscriptions == [1]

    # Compare the exported decisions to the intact stream, including the identity
    # and content of the earlier final. A count alone could hide a wrong boundary.
    reference = [d.to_event() for d in _reference(events)]
    assert [(d["input"]["t_range"][0], d["action"], d["shown"]) for d in reference if d["is_final"]] == [
        (0.0, "COMMIT", ["a"]),
        (0.125, "COMMIT", ["b"]),
    ]
    clean = termination == "clean"
    expected = reference if clean else reference[:1]
    actual = _decisions(tmp_path)
    for row, ref in zip(actual, expected, strict=True):
        assert row["type"] == "trust_decision" and row["is_final"] is True
        for field in ("session", "seq", "utterance", "action", "shown", "input", "config_id"):
            assert row[field] == ref[field], field

    stats = json.loads((tmp_path / "metrics.json").read_text(encoding="utf-8"))["pipelines"]["main"]
    wire = stats["receivers"]["in"]
    assert (wire["streams"], wire["ended_streams"], wire["cut_streams"]) == (1, int(clean), int(not clean))
    assert wire["items"] == len(events) - int(not clean)
    assert stats["processors"]["check"]["invalid_events"] == 0
    trust = stats["processors"]["trust"]
    assert trust["rejected_events"] == 0
    assert trust["final_decisions"] == len(expected)
    assert trust["aborted_utterances"] == int(not clean)
