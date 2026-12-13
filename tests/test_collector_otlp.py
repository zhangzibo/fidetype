"""Synthetic CLI-to-loopback checks for the collector OTLP metrics exporter."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from fidetype.collector import ConfigError, load
from fidetype.collector.__main__ import main
from fidetype.collector.service import Collector


@pytest.fixture
def listener():
    requests = []
    arrived = threading.Event()
    release = threading.Event()
    release.set()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append((self.path, self.headers, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            arrived.set()
            if self.server.trickle:
                self.send_response(200)
                self.end_headers()
                try:
                    while not release.wait(0.05):
                        self.wfile.write(b" ")
                        self.wfile.flush()
                except OSError:
                    pass
                return
            release.wait(3)
            self.send_response(self.server.code)
            if self.server.code == 307:
                self.send_header("Location", "/unexpected")
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            try:
                self.wfile.write(self.server.reply)
            except OSError:
                pass

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.code = 200
    server.reply = b"{}"
    server.trickle = False
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, requests, arrived, release
    finally:
        release.set()
        server.shutdown()
        server.server_close()
        thread.join()


def setup_run(tmp_path, endpoint, **options):
    config = {"service": {"log": "quiet", "metrics_file": "local.json", "latency": True,
                          "latency_budget_ms": 60_000},
              "receivers": {"private-source": {"type": "file", "paths": ["input.jsonl"], "batch": 1}},
              "exporters": {"private-sink": {"type": "otlp", "endpoint": endpoint, **options}},
              "pipelines": {"private-pipeline": {"receivers": ["private-source"], "exporters": ["private-sink"]}}}
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(config))
    rows = [{"type": "trust_decision", "is_final": final, "input": {"research_only": ro},
             "session": "private-session", "shown": ["private-text"], "meta": {"id": "private-id"}}
            for final, ro in ((True, False), (False, False), (True, True))]
    rows[0]["ws_t_recv"] = time.perf_counter() - 120
    (tmp_path / "input.jsonl").write_text("".join(json.dumps(row) + "\n" for row in [*rows, {"type": "end"}]))
    return path


def endpoint(server):
    return f"http://localhost:{server.server_port}/v1/metrics"


def totals(body):
    scope, = body["resourceMetrics"][0]["scopeMetrics"]
    assert set(body["resourceMetrics"][0]) == {"scopeMetrics"}
    assert scope["scope"] == {"name": "fidetype.collector"}
    counts = {}
    for metric in scope["metrics"]:
        data = metric["sum"]
        assert data["aggregationTemporality"] == 2 and data["isMonotonic"] is True
        point, = data["dataPoints"]
        assert set(point) == {"startTimeUnixNano", "timeUnixNano", "asInt"}
        assert 0 < int(point["startTimeUnixNano"]) <= int(point["timeUnixNano"])
        counts[metric["name"].removeprefix("fidetype.collector.")] = int(point["asInt"])
    return counts


def test_cli_posts_only_aggregate_counts(tmp_path, listener, monkeypatch):
    server, requests, _, _ = listener
    cfg = setup_run(tmp_path, endpoint(server), refuse_research_only=True)
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_HEADERS", "Authorization=private-token")
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    assert main(["--config", str(cfg), "--check"]) == 0 and requests == []
    assert main(["--config", str(cfg)]) == 0
    (path, headers, body), = requests
    assert path == "/v1/metrics" and headers["Content-Type"] == "application/json"
    assert "Authorization" not in headers and "private" not in json.dumps(body)
    counts = totals(body)
    assert set(counts) == {"decisions", "final_decisions", "timed_steps", "over_budget_steps"}
    assert (counts["decisions"], counts["final_decisions"]) == (2, 1)
    assert counts["timed_steps"] == 2
    assert counts["over_budget_steps"] == 1


def test_stalled_receiver_does_not_block_pipeline(tmp_path, listener):
    server, requests, arrived, release = listener
    release.clear()
    server.code = 503
    cfg = setup_run(tmp_path, endpoint(server), interval_s=0.1)
    collector = Collector(load(cfg)).start()
    try:
        collector.step(0)
        assert arrived.wait(2)
        assert totals(requests[0][2])["decisions"] == 1
        while not collector.done:
            collector.step(0)
        assert len(requests) == 1
    finally:
        release.set()
        collector.stop()
    stats = json.loads((tmp_path / "local.json").read_text())["pipelines"]["private-pipeline"]["exporters"]["private-sink"]
    assert stats["exported"] == 3 and stats["reports_failed"] >= 1
    assert totals(requests[-1][2])["decisions"] == 3


@pytest.mark.parametrize("url", ["https://127.0.0.1:4318/v1/metrics", "http://192.0.2.1:4318/v1/metrics",
                                  "http://user@localhost:4318/v1/metrics", "http://localhost:4318/v1/metrics?key=x",
                                  "http://localhost:65536/v1/metrics"])
def test_endpoint_restrictions(tmp_path, url):
    with pytest.raises(ConfigError, match="loopback"):
        load(setup_run(tmp_path, url))


def test_shutdown_bounds_trickling_response(tmp_path, listener, monkeypatch):
    server, _, arrived, release = listener
    server.trickle = True
    release.clear()
    cfg = setup_run(tmp_path, endpoint(server), interval_s=0.1)
    collector = Collector(load(cfg)).start()
    exporter = collector.pipelines[0].exporters[0]
    send = exporter._send
    allow_completion = threading.Event()

    def delayed_completion(totals):
        try:
            return send(totals)
        finally:
            allow_completion.wait(4)

    monkeypatch.setattr(exporter, "_send", delayed_completion)
    try:
        collector.step(0)
        worker = collector.pipelines[0].exporters[0].worker
        assert arrived.wait(2)
        start = time.monotonic()
        collector.stop()
        assert time.monotonic() - start < 2
        saved = json.loads((tmp_path / "local.json").read_text())["pipelines"]["private-pipeline"]["exporters"]["private-sink"]
        assert (saved["reports_failed"], saved["reports_ok"]) == (1, 0)
        allow_completion.set()
        worker.join(0.5)
        assert not worker.is_alive()
        exporter.stop()
        assert exporter.stats() == saved
    finally:
        allow_completion.set()
        release.set()
        collector.stop()


def test_partial_success_waits_for_changed_totals(tmp_path, listener):
    server, requests, arrived, _ = listener
    server.reply = b'{"partialSuccess":{"rejectedDataPoints":"1"}}'
    cfg = setup_run(tmp_path, endpoint(server), interval_s=0.1)
    collector = Collector(load(cfg)).start()
    exporter = collector.pipelines[0].exporters[0]
    try:
        collector.step(0)
        assert arrived.wait(2)
        time.sleep(0.35)  # Several reporting intervals with unchanged totals.
        assert len(requests) == 1 and exporter.stats()["reports_failed"] == 1
        arrived.clear()
        collector.step(0)
        assert arrived.wait(2)
        arrived.clear()
        while not collector.done:
            collector.step(0)
        assert arrived.wait(2)
    finally:
        collector.stop()
    assert [totals(body)["decisions"] for _, _, body in requests] == [1, 2, 3]
    assert exporter.stats()["reports_failed"] == 3


def test_conflicting_normalized_destinations_rejected_before_start(tmp_path, listener):
    server, requests, _, _ = listener
    path = setup_run(tmp_path, endpoint(server))
    cfg = json.loads(path.read_text())
    cfg["exporters"]["filtered"] = {"type": "otlp", "endpoint": endpoint(server).replace("localhost", "127.0.0.1"),
                                   "refuse_research_only": True}
    cfg["pipelines"]["private-pipeline"]["exporters"].append("filtered")
    path.write_text(json.dumps(cfg))
    with pytest.raises(ConfigError, match="shares the OTLP destination"):
        load(path)
    assert main(["--config", str(path)]) == 2
    assert not requests and not (tmp_path / "local.json").exists()


def test_unconfigured_exporter_sends_nothing(tmp_path, listener, monkeypatch):
    server, requests, _, _ = listener
    cfg = setup_run(tmp_path, endpoint(server))
    data = json.loads(cfg.read_text())
    data["exporters"] = {"file": {"type": "jsonl", "path": "out.jsonl", "types": ["trust_decision"]}}
    data["pipelines"]["private-pipeline"]["exporters"] = ["file"]
    cfg.write_text(json.dumps(data))
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", endpoint(server))
    assert main(["--config", str(cfg)]) == 0
    assert requests == []


def test_toml_redirect_is_not_followed(tmp_path, listener):
    server, requests, _, _ = listener
    server.code = 307
    setup_run(tmp_path, endpoint(server))
    cfg = tmp_path / "collector.toml"
    cfg.write_text(f"""[service]
log = "quiet"
metrics_file = "local.json"
[receivers.source]
type = "file"
paths = ["input.jsonl"]
[exporters.counter]
type = "otlp"
endpoint = "{endpoint(server)}"
[pipelines.replay]
receivers = ["source"]
exporters = ["counter"]
""")
    assert main(["--config", str(cfg)]) == 0
    assert [path for path, _, _ in requests] == ["/v1/metrics"]
    stats = json.loads((tmp_path / "local.json").read_text())["pipelines"]["replay"]["exporters"]["counter"]
    assert stats["reports_failed"] == 1 and stats["reports_ok"] == 0
    assert totals(requests[0][2])["timed_steps"] == 0
