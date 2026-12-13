"""Collector CLI integration with the generated SDK service on IPv4 loopback."""

import builtins
import json

import pytest

from fidetype.cli import main
from test_collector_grpc import sdk  # noqa: F401 -- generates protobuf and service bindings into a temporary directory


def config(port):
    return {"service": {"log": "quiet", "metrics_file": "metrics.json"},
            "receivers": {"wire": {"type": "grpc", "endpoint": f"127.0.0.1:{port}",
                                   "stream_id": "fixture", "fan_out": True}},
            "processors": {"redact": {"type": "redact"}},
            "exporters": {name: {"type": "jsonl", "types": ["hypothesis", "end"], "path": name + "-{session}.jsonl"}
                          for name in ("filtered", "original")},
            "pipelines": {"filtered": {"receivers": ["wire"], "processors": ["redact"], "exporters": ["filtered"]},
                          "original": {"receivers": ["wire"], "exporters": ["original"]}}}


def test_sdk_loopback_subscription_feeds_two_cli_branches(sdk, tmp_path):
    from neuraltextstream.v1 import common_pb2
    from neuraltextstream.v1.event_pb2 import Event

    subscriptions = []

    def generate():
        subscriptions.append(1)
        for index in range(3):
            event = Event()
            event.hypothesis.id = str(index)
            event.hypothesis.score_semantics = common_pb2.SCORE_SEMANTICS_NONE
            event.hypothesis.nbest.add(text="generated", score=0)
            yield event
        end = Event()
        end.end.SetInParent()
        yield end

    path = tmp_path / "collector.json"
    with sdk["serve"](generate) as port:
        path.write_text(json.dumps(config(port)))
        argv = ["collector", "--config", str(path)]
        assert main(argv + ["--check"]) == 0
        assert not subscriptions
        assert main(argv + ["--duration", "5"]) == 0
    assert subscriptions == [1]
    metrics = json.loads((tmp_path / "metrics.json").read_text())["pipelines"]
    for name in ("filtered", "original"):
        rows = list(map(json.loads, (tmp_path / f"{name}-fixture.jsonl").read_text().splitlines()))
        assert [row["type"] for row in rows] == ["hypothesis"] * 3 + ["end"]
        assert [row["id"] for row in rows[:-1]] == ["0", "1", "2"]
        assert [row["nbest"][0].get("text") for row in rows[:-1]] == [
            "generated" if name == "original" else None] * 3
        stats = metrics[name]["receivers"]["wire"]
        assert (stats["streams"], stats["ended_streams"], stats["cut_streams"]) == (1, 1, 0)


@pytest.mark.parametrize("missing", ["grpc", "replay_pb2_grpc"])
def test_grpc_check_and_other_receivers_need_no_bindings(monkeypatch, tmp_path, capsys, missing):
    path = tmp_path / "collector.json"
    cfg = config(1)
    for name, ex in cfg["exporters"].items():
        ex["path"] = name + ".jsonl"
        (tmp_path / ex["path"]).write_bytes(name.encode())
    path.write_text(json.dumps(cfg))
    load = builtins.__import__

    def without_bindings(name, *args, **kwargs):
        if name.split(".")[0] == missing:
            raise ImportError("optional binding absent")
        return load(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_bindings)
    argv = ["collector", "--config", str(path)]
    assert main(argv + ["--check"]) == 0
    assert main(argv) == 2
    assert "sdk/grpc/generate.py" in capsys.readouterr().err
    for name, ex in cfg["exporters"].items():
        output = tmp_path / ex["path"]
        assert output.read_bytes() == name.encode()
        output.rename(output.with_suffix(".saved"))
    cfg["receivers"]["wire"] = {"type": "file", "paths": ["in.jsonl"], "fan_out": True}
    (tmp_path / "in.jsonl").write_text('{"type":"end"}\n')
    path.write_text(json.dumps(cfg))
    assert main(argv) == 0


def test_partial_startup_closes_subscription_and_exporters(sdk, tmp_path, monkeypatch):
    from fidetype.collector.config import parse
    from fidetype.collector.service import Collector

    with sdk["serve"](lambda: iter(())) as port:
        cfg = config(port)
        for name, ex in cfg["exporters"].items():
            ex["path"] = name + ".jsonl"
        cfg["service"]["health"] = {"listen": "127.0.0.1:0"}
        col = Collector(parse(cfg, base_dir=tmp_path))
        # Fail after the subscription and both files opened.
        def fail(*args):
            assert col.receiver("wire").call is not None
            assert all(ex.fh is not None for ex in col._exporters.values())
            raise OSError("generated health startup failure")

        monkeypatch.setattr(col, "_start_health", fail)
        with pytest.raises(OSError, match="generated health startup failure"):
            col.run()
        assert col.state == "stopped" and col.receiver("wire").done
        assert all(ex.fh is None for ex in col._exporters.values())
        col.stop()


@pytest.mark.parametrize("value", ["localhost:50051", "127.0.0.1:65536", None])
def test_check_rejects_bad_endpoint(tmp_path, capsys, value):
    cfg = config(1)
    cfg["receivers"]["wire"]["endpoint"] = value
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(cfg))
    assert main(["collector", "--config", str(path), "--check"]) == 2
    assert "receivers.wire.endpoint" in capsys.readouterr().err
