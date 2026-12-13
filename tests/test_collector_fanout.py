"""Receiver fan-out through the CLI and the collector shutdown path."""

import json
import os
import subprocess
import sys

import pytest

from fidetype.collector import receivers as R
from fidetype.collector.config import ConfigError, parse
from fidetype.collector.service import Collector


def settings():
    return {"service": {"log": "quiet", "metrics_file": "metrics.json"},
            "receivers": {"src": {"type": "file", "paths": ["in.jsonl"], "batch": 1, "fan_out": True}},
            "processors": {"hide": {"type": "redact"}, "final": {"type": "thin", "keep_provisional": "none"}},
            "exporters": {k: {"type": "jsonl", "path": k + ".jsonl"} for k in ("filtered", "original")},
            "pipelines": {"filtered": {"receivers": ["src"], "processors": ["hide", "final"],
                                       "exporters": ["filtered"]},
                          "original": {"receivers": ["src"], "exporters": ["original"]}}}


def test_file_reaches_both_branches_in_order(tmp_path):
    cfg = settings()
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(cfg))
    rows = [{"type": "trust_decision", "action": "OFFER", "seq": i,
             "is_final": i % 2 == 1, "shown": ["generated"]} for i in range(6)]
    (tmp_path / "in.jsonl").write_text("".join(json.dumps(ev) + "\n" for ev in [*rows, {"type": "end"}]))
    argv = [sys.executable, "-I", "-B", "-m", "fidetype.cli", "collector", "--config", str(path)]
    subprocess.run([*argv, "--check"], cwd=tmp_path, check=True, capture_output=True, timeout=20)
    subprocess.run(argv, cwd=tmp_path, check=True, capture_output=True, timeout=20)
    original = list(map(json.loads, (tmp_path / "original.jsonl").read_text().splitlines()))
    filtered = list(map(json.loads, (tmp_path / "filtered.jsonl").read_text().splitlines()))
    assert original == rows
    assert [ev["seq"] for ev in filtered] == [1, 3, 5]
    assert all("shown" not in ev and ev["redaction"] == {"mode": "drop"} for ev in filtered)
    metrics = json.loads((tmp_path / "metrics.json").read_text())["pipelines"]
    for branch in metrics.values():
        assert branch["receivers"]["src"]["lines"] == 7
        assert branch["receivers"]["src"]["ended_streams"] == 1


@pytest.mark.parametrize("duplicate", ["receiver", "processor", "input_exporter"])
def test_sharing_requires_explicit_receiver_and_private_processors(duplicate):
    cfg = settings()
    if duplicate == "receiver":
        del cfg["receivers"]["src"]["fan_out"]
    elif duplicate == "processor":
        cfg["pipelines"]["original"]["processors"] = ["hide"]
    else:
        cfg["exporters"]["filtered"] = {"type": "stdout", "types": ["header"]}
        cfg["pipelines"]["original"]["exporters"] = ["filtered"]
    with pytest.raises(ConfigError, match="separate input-event exporters|already used by pipeline"):
        parse(cfg)


def test_single_poll_branch_isolation_backpressure_and_drain(tmp_path, monkeypatch):
    cfg = settings()
    (tmp_path / "in.jsonl").touch()
    # Only the second branch combines receivers, so only that branch prefixes stream IDs.
    cfg["receivers"]["other"] = {"type": "file", "paths": ["in.jsonl"]}
    cfg["pipelines"]["original"]["receivers"].append("other")
    col = Collector(parse(cfg, base_dir=tmp_path))
    filtered, original = col.pipelines
    rec, other = original.receivers
    assert filtered.receivers[0] is rec
    calls = []

    def batch(stage):
        return [("s", {"type": R.STATUS, "stream": "s", "nested": [stage]})]

    def acquire(stage):
        calls.append(stage)
        return batch(stage)

    def branch(name, items):
        for sid, ev in items:
            assert (sid, ev["stream"]) == (("s", "s") if name == "filtered" else ("src/s", "src/s"))
            assert len(ev["nested"]) == 1
            calls.append((name, ev["nested"][0]))
            ev["nested"].append("mutated")

    monkeypatch.setattr(rec, "poll", lambda timeout: acquire("poll"))
    monkeypatch.setattr(rec, "finish", lambda: acquire("drain"))
    monkeypatch.setattr(other, "finish", lambda: [])
    monkeypatch.setattr(filtered, "_run", lambda items, start=0: branch("filtered", items))
    monkeypatch.setattr(original, "_run", lambda items, start=0: branch("original", items))
    col.start()
    other.done = True
    try:
        assert col.step(0) == col.step(0) == 1
    finally:
        col.stop()
    assert calls == ["poll", ("filtered", "poll"), ("original", "poll")] * 2 + [
        "drain", ("filtered", "drain"), ("original", "drain")]


@pytest.mark.parametrize("destination", ["file", "template", "hardlink", "stdout", "hub"])
def test_distinct_branch_exporters_must_have_distinct_destinations(tmp_path, destination):
    cfg = settings()
    if destination == "hub":
        cfg["receivers"]["src"] = {"type": "websocket", "fan_out": True}
        opts = {"type": "websocket", "receiver": "src"}
    elif destination == "stdout":
        opts = {"type": "stdout"}
    else:
        opts = {"type": "jsonl", "path": "test.jsonl"}
    cfg["exporters"] = {name: dict(opts) for name in ("original", "filtered")}
    if destination == "template":
        cfg["exporters"]["filtered"]["path"] = "{session}.jsonl"
    elif destination == "hardlink":
        (tmp_path / "test.jsonl").touch()
        (tmp_path / "alias.jsonl").hardlink_to(tmp_path / "test.jsonl")
        cfg["exporters"]["filtered"]["path"] = "alias.jsonl"
    with pytest.raises(ConfigError, match="separate destinations"):
        parse(cfg, base_dir=tmp_path)
    # Both branches can explicitly use the same named decision exporter.
    cfg["pipelines"]["filtered"]["exporters"] = ["original"]
    del cfg["exporters"]["filtered"]
    parse(cfg, base_dir=tmp_path)


def test_template_directory_alias_before_output_exists(tmp_path):
    cfg = settings()
    (tmp_path / "out").mkdir()
    (tmp_path / "real").mkdir()
    link = tmp_path / "out" / "fixture"
    try:
        link.symlink_to(tmp_path / "real", target_is_directory=True)
    except OSError as exc:
        if os.name != "nt" or exc.winerror != 1314:
            raise
        subprocess.run(["cmd", "/c", "mklink", "/J", "out\\fixture", "real"], cwd=tmp_path,
                       capture_output=True, check=True)
    cfg["exporters"]["filtered"]["path"] = "out/{session}/events.jsonl"
    cfg["exporters"]["original"]["path"] = "real/events.jsonl"
    with pytest.raises(ConfigError, match="separate destinations"):
        parse(cfg, base_dir=tmp_path)
    assert not (tmp_path / "real/events.jsonl").exists()


@pytest.mark.parametrize("driver", ["run", "step"])
def test_failed_delivery_discards_sibling_parquet(tmp_path, driver):
    pytest.importorskip("pyarrow.parquet")
    cfg = settings()
    cfg["exporters"]["filtered"] = {"type": "parquet", "path": "out.parquet", "batch_rows": 1}
    # A JSON exponent can overflow to infinity on read. Strict JSON output rejects the second decision.
    payload = '{"type":"trust_decision","action":"ABSTAIN","is_final":true,"p_top1":%s}\n'
    (tmp_path / "in.jsonl").write_text("".join(payload % x for x in ("0", "1e400", "1")))
    col = Collector(parse(cfg, base_dir=tmp_path))
    with pytest.raises(ValueError, match="JSON"):
        if driver == "run":
            col.run()
        else:
            col.start()
            try:
                while not col.done:
                    col.step(0)
            finally:
                col.stop()
    assert col.state == "stopped"
    assert len((tmp_path / "original.jsonl").read_text().splitlines()) == 1
    assert {p.name for p in tmp_path.iterdir()} == {"original.jsonl", "in.jsonl", "metrics.json"}
