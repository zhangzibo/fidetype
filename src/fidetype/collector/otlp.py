"""Opt-in loopback OTLP/HTTP JSON export of cumulative, unlabelled counters."""

import http.client
import json
import socket
import threading
import time
from enum import Enum, auto

from fidetype.collector.config import otlp_address
from fidetype.collector.exporters import Exporter


class _Result(Enum):
    ACCEPTED = auto()
    PARTIAL = auto()
    FAILED = auto()


class OtlpExporter(Exporter):
    type = "otlp"
    metric_names = ("decisions", "final_decisions", "timed_steps", "over_budget_steps")

    def __init__(self, name, log, endpoint, interval_s, latency_budget_ms):
        super().__init__(name, log)
        self.address = otlp_address(endpoint)
        self.interval_s = interval_s
        self.budget_s = latency_budget_ms / 1000
        self.counts.update(final_decisions=0, timed_steps=0, over_budget_steps=0, reports_ok=0, reports_failed=0)
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.abandoned = threading.Event()
        self.worker = None
        self.active_socket = None
        self.in_flight = False

    def start(self):
        self.started_ns = time.time_ns()

    def export(self, items):
        decisions = finals = 0
        for _, event in items:
            if event.get("type") == "trust_decision":
                decisions += 1
                finals += event.get("is_final") is True
        with self.lock:
            self.counts["exported"] += decisions
            self.counts["final_decisions"] += finals
        if decisions and self.worker is None:
            # Startup can still fail in a receiver; allocate the worker on first delivery.
            self.worker = threading.Thread(target=self._report, daemon=True, name="collector-otlp")
            self.worker.start()

    def record_latency(self, seconds):
        with self.lock:
            self.counts["timed_steps"] += 1
            self.counts["over_budget_steps"] += seconds >= self.budget_s

    def _send(self, totals):
        timestamp = str(time.time_ns())
        metrics = []
        for name, total in zip(self.metric_names, totals):
            point = {"startTimeUnixNano": str(self.started_ns), "timeUnixNano": timestamp, "asInt": str(total)}
            metrics.append({"name": "fidetype.collector." + name, "unit": "1",
                            "sum": {"aggregationTemporality": 2, "isMonotonic": True, "dataPoints": [point]}})
        body = {"resourceMetrics": [{"scopeMetrics": [{"scope": {"name": "fidetype.collector"}, "metrics": metrics}]}]}
        conn = http.client.HTTPConnection(*self.address, timeout=0.5)
        try:
            conn.connect()
            with self.lock:
                if self.abandoned.is_set():
                    return _Result.FAILED
                self.active_socket = conn.sock
            conn.request("POST", "/v1/metrics", json.dumps(body), {"Content-Type": "application/json"})
            with conn.getresponse() as response:
                if response.status != 200:
                    return _Result.FAILED
                reply = response.read(4097)
            if len(reply) > 4096:
                return _Result.FAILED
            result = json.loads(reply)
            partial = result.get("partialSuccess", {}) if isinstance(result, dict) else None
            if not isinstance(partial, dict):
                return _Result.FAILED
            if partial.get("rejectedDataPoints", "0") in (0, "0"):
                return _Result.ACCEPTED
            return _Result.PARTIAL
        finally:
            with self.lock:
                self.active_socket = None
            conn.close()

    def _report(self):
        acknowledged = (0, 0, 0, 0)
        while not self.abandoned.is_set():
            final = self.stopping.wait(self.interval_s)
            with self.lock:
                if self.abandoned.is_set():
                    return
                totals = tuple(self.counts[k] for k in ("exported", "final_decisions", "timed_steps", "over_budget_steps"))
                self.in_flight = totals != acknowledged
            if totals != acknowledged:
                try:
                    result = self._send(totals)
                except (OSError, http.client.HTTPException, ValueError, RecursionError):
                    result = _Result.FAILED
                with self.lock:
                    if self.abandoned.is_set():
                        return  # stop() already accounted for this request.
                    self.in_flight = False
                    self.counts["reports_ok" if result == _Result.ACCEPTED else "reports_failed"] += 1
                if result != _Result.FAILED:
                    acknowledged = totals
            if final:
                return

    def stop(self):
        self.stopping.set()
        if self.worker is not None:
            self.worker.join(timeout=1.0)
            with self.lock:
                self.abandoned.set()
                if self.in_flight:
                    self.counts["reports_failed"] += 1
                    self.in_flight = False
                if self.active_socket is not None:
                    # A peer trickling response bytes can outlast an inactivity timeout.
                    try:
                        self.active_socket.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass  # The worker already closed its response.
