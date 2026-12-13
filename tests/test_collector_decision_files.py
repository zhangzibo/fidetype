"""Local generated Collector decision analytics. Real format tests require PyArrow."""
import builtins
import json
import sys
from types import ModuleType

import pytest

from fidetype.collector.__main__ import main
from fidetype.collector import ConfigError, load
from fidetype.collector.service import Collector


def config(tmp_path, fmt, **opts):
    path = tmp_path / "collector.json"
    path.write_text(json.dumps({
        "service": {"log": "quiet"},
        "receivers": {"source": {"type": "file", "paths": ["input.jsonl"]}},
        "exporters": {"analytics": {"type": fmt, "path": "out." + fmt, "batch_rows": 2, **opts}},
        "pipelines": {"replay": {"receivers": ["source"], "exporters": ["analytics"]}},
    }), encoding="utf-8")
    return path


def write_decisions(tmp_path):
    def decision(action, final, prob, licence):
        return {"type": "trust_decision", "action": action, "is_final": final, "p_top1": prob,
                "shown": ["generated private string"], "session": "generated session",
                "input": {"research_only": licence}, "extra": "generated private extension"}

    rows = [decision("COMMIT", False, 0.9, False), decision("ABSTAIN", True, 0.1, True),
            {"type": "frame", "log_probs": [-1., -2.]}, decision("OFFER", True, 0.5, False),
            decision("generated private string", "invalid", -1., False), {"type": "end"}]
    (tmp_path / "input.jsonl").write_text("".join(json.dumps(e) + "\n" for e in rows), encoding="utf-8")


EXPECTED = [{"action": "COMMIT", "is_final": False, "p_top1": 0.9},
            {"action": "OFFER", "is_final": True, "p_top1": 0.5},
            {"action": None, "is_final": None, "p_top1": None}]


@pytest.mark.parametrize("fmt", ["arrow", "parquet"])
def test_format_round_trip(tmp_path, fmt):
    pa = pytest.importorskip("pyarrow")
    path = config(tmp_path, fmt, refuse_research_only=True)
    write_decisions(tmp_path)
    assert main(["--config", str(path)]) == 0
    out = tmp_path / ("out." + fmt)
    if fmt == "parquet":
        from pyarrow.parquet import ParquetFile
        with ParquetFile(out) as reader:
            assert reader.num_row_groups == 2
            table = reader.read()
    else:
        with pa.memory_map(str(out), "r") as source:
            reader = pa.ipc.open_file(source)
            assert reader.num_record_batches == 2
            table = reader.read_all()
    assert table.schema.names == ["action", "is_final", "p_top1"]
    assert table.to_pylist() == EXPECTED
    before = out.read_bytes()
    assert main(["--config", str(path)]) != 0
    assert out.read_bytes() == before


def instrument_writer(monkeypatch, *, fail=False):
    # Capture batches at the optional-library boundary and inject write failures.
    pa = ModuleType("pyarrow")
    pa.string = pa.bool_ = pa.float64 = lambda: None
    pa.schema = lambda fields: fields
    class Table:
        @staticmethod
        def from_pylist(rows, *, schema):
            return [dict(row) for row in rows]
    pa.Table = Table
    batches = []
    class Writer:
        def __init__(self, sink, schema):
            self.sink = sink

        def __enter__(self):
            return self

        def write_table(self, rows):
            if fail:
                raise OSError("generated sink failure")
            batches.append(rows)
            self.sink.write(b"generated sink")

        def __exit__(self, *args):
            pass

    ipc = ModuleType("pyarrow.ipc")
    pq = ModuleType("pyarrow.parquet")
    ipc.new_file = pq.ParquetWriter = Writer
    for name, module in (("pyarrow", pa), ("pyarrow.ipc", ipc), ("pyarrow.parquet", pq)):
        monkeypatch.setitem(sys.modules, name, module)
    return batches


@pytest.mark.parametrize("fmt", ["arrow", "parquet"])
def test_public_entry_filters_and_flushes(tmp_path, monkeypatch, fmt):
    batches = instrument_writer(monkeypatch)
    cfg = config(tmp_path, fmt, refuse_research_only=True)
    write_decisions(tmp_path)
    assert main(["--config", str(cfg)]) == 0
    assert batches == [EXPECTED[:2], EXPECTED[2:]]


def test_all_decisions_refused(tmp_path, monkeypatch):
    batches = instrument_writer(monkeypatch)
    cfg = config(tmp_path, "parquet", refuse_research_only=True)
    rows = [{"type": "trust_decision", "input": {"research_only": True}},
            {"type": "trust_decision"}, {"type": "end"}]
    (tmp_path / "input.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    assert main(["--config", str(cfg)]) == 0
    assert not batches and not (tmp_path / "out.parquet").exists()


def test_sink_failure_preserves_destination(tmp_path, monkeypatch):
    instrument_writer(monkeypatch, fail=True)
    cfg = config(tmp_path, "parquet")
    write_decisions(tmp_path)
    before = set(tmp_path.iterdir())
    assert main(["--config", str(cfg)]) != 0
    assert set(tmp_path.iterdir()) == before


def test_publish_race(tmp_path, monkeypatch):
    instrument_writer(monkeypatch)
    cfg = config(tmp_path, "arrow")
    write_decisions(tmp_path)
    collector = Collector(load(cfg)).start()
    while not collector.done:
        collector.step(0)
    out = tmp_path / "out.arrow"
    out.write_bytes(b"earlier completed file")
    before = {cfg, tmp_path / "input.jsonl", out}
    with pytest.raises(FileExistsError):
        collector.stop()
    assert out.read_bytes() == b"earlier completed file"
    assert set(tmp_path.iterdir()) == before


def test_shutdown_collision_finishes_other_file_and_service(tmp_path):
    pytest.importorskip("pyarrow")
    from pyarrow.parquet import ParquetFile

    cfg = config(tmp_path, "arrow", refuse_research_only=True)
    options = json.loads(cfg.read_text(encoding="utf-8"))
    options["exporters"]["other"] = {**options["exporters"]["analytics"],
                                     "type": "parquet", "path": "other.parquet"}
    options["pipelines"]["replay"]["exporters"].append("other")
    options["service"]["metrics_file"] = "metrics.json"
    cfg.write_text(json.dumps(options), encoding="utf-8")
    write_decisions(tmp_path)
    collector = Collector(load(cfg)).start()
    while not collector.done:
        collector.step(0)

    first = tmp_path / "out.arrow"
    first.write_bytes(b"competing file")
    with pytest.raises(FileExistsError):
        collector.stop()
    assert collector.state == "stopped"
    collector.stop()
    assert first.read_bytes() == b"competing file"
    assert (tmp_path / "metrics.json").is_file()
    with ParquetFile(tmp_path / "other.parquet") as reader:
        assert reader.num_row_groups == 2
        assert reader.read().to_pylist() == EXPECTED
    assert {p.name for p in tmp_path.iterdir()} == {
        "input.jsonl", "collector.json", "metrics.json", "out.arrow", "other.parquet"}


def test_optional_dependency(tmp_path, monkeypatch, capsys):
    orig = builtins.__import__
    def blocked(name, *args, **kwargs):
        if name.startswith("pyarrow"):
            raise ImportError("generated missing module")
        return orig(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", blocked)
    cfg = config(tmp_path, "arrow")
    assert main(["--config", str(cfg), "--check"]) == 0
    assert main(["--config", str(cfg)]) == 2
    assert "install pyarrow" in capsys.readouterr().err


@pytest.mark.parametrize("fmt", ["arrow", "parquet"])
def test_metrics_cannot_replace_decision_file(tmp_path, fmt):
    path = config(tmp_path, fmt)
    cfg = json.loads(path.read_text())
    cfg["service"]["metrics_file"] = "./out." + fmt
    path.write_text(json.dumps(cfg))
    with pytest.raises(ConfigError, match="metrics_file"):
        load(path)


def test_pipeline_shutdown_error_discards_staged_file(tmp_path, monkeypatch):
    pytest.importorskip("pyarrow")
    cfg = config(tmp_path, "arrow")
    write_decisions(tmp_path)
    original = set(tmp_path.iterdir())
    collector = Collector(load(cfg)).start()
    while not collector.done:
        collector.step(0)
    assert set(tmp_path.iterdir()) != original

    def fail():
        raise OSError("pipeline finalization failed")

    monkeypatch.setattr(collector.pipelines[0], "finish", fail)
    with pytest.raises(OSError, match="pipeline finalization"):
        collector.stop()
    assert collector.state == "stopped"
    assert set(tmp_path.iterdir()) == original


@pytest.mark.parametrize("opts", [{"batch_rows": 0}, {"batch_rows": True}, {"batch_rows": 65537},
                                  {"path": "{session}.arrow"}, {"path": "  "}, {"path": "//server/export"},
                                  {"path": "https://example.invalid/export"}, {"path": "D:out.arrow"},
                                  {"include_text": True}])
def test_invalid_settings(tmp_path, opts):
    with pytest.raises(ConfigError):
        load(config(tmp_path, "arrow", **opts))
