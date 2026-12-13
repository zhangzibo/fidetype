"""The collector service (FEP-0006 sections 2 and 7): build the pipelines from a configuration and run them.

One loop, one thread for the pipelines (the WebSocket server and the
health endpoint have their own threads). Each step: every receiver of a
pipeline gives its new items, the items go through the processors in
order, then to every exporter of the pipeline. The loop reads new input
only after the last items reached the exporters, so a slow processor or
exporter slows the reading (back-pressure); nothing is dropped to keep up.
"""

from __future__ import annotations

import copy
import json
import os
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Mapping, Sequence

from fidetype.collector import exporters as E
from fidetype.collector import processors as P
from fidetype.collector import receivers as R
from fidetype.collector.config import (DEFAULT_HEALTH_LISTEN, CollectorConfig, ComponentConfig, ConfigError,
                                       check_device_destinations, is_loopback)
from fidetype.collector.latency import BUDGET_MS, LatencyRecorder, trigger_stamps

if TYPE_CHECKING:
    from fidetype.collector.calibration import CorrectionRoute
    from fidetype.trust.privacy import ConsentRecord


#: Default gap mode of an ``lsl`` receiver. Stricter than the LSL-G1 reference default (``mark``):
#: in the collector a frame gap inside an utterance is a loss (FEP-0006 5.2), not a note.
LSL_COLLECTOR_ON_GAP = "abort"


def _stderr(msg: str) -> None:
    sys.stderr.write(f"[fidetype.collector] {msg}\n")
    sys.stderr.flush()


def _env_secret(where: str, name: str | None) -> str | None:
    if not name:
        return None
    v = os.environ.get(name)
    if not v:
        raise ConfigError(f"{where}: environment variable {name!r} is empty or not set")
    return v


def _host_port(v: str) -> tuple[str, int]:
    host, _, port = v.rpartition(":")
    return host.strip("[]"), int(port)


@dataclass
class Pipeline:
    name: str
    receivers: list[R.Receiver]
    processors: list[P.Processor]
    exporters: list[E.Exporter]
    #: P3-04: per-stage latency (``[service] latency = true``), or None (no timing cost).
    latency: LatencyRecorder | None = None
    # Index of the optional local ranker. The pipeline owns publication, including idle releases.
    offer_stage: int | None = None
    offer_timing: tuple[float, float | None, float | None, list[tuple[str, float]]] | None = None

    def _run(self, items: list[R.Item], start: int = 0) -> None:
        if self.latency is not None and start == 0 and items:
            self._run_timed(items)
            return
        for proc in self.processors[start:]:
            if not items:
                return
            items = proc.process(items)
        if items:
            for ex in self.exporters:
                ex.deliver(items)

    def _run_timed(self, items: list[R.Item], start: int = 0) -> None:
        """:meth:`_run` with the stage times of :mod:`fidetype.collector.latency` (decision steps only)."""
        rec = self.latency
        assert rec is not None
        clock = time.perf_counter
        t0 = clock()
        t_recv, t_sent = trigger_stamps(items)
        stages: list[tuple[str, float]] = []
        if start and self.offer_timing is not None:
            t0, t_recv, t_sent, stages = self.offer_timing
            self.offer_timing = None
        out = items
        timed_counters = []
        for i, proc in enumerate(self.processors[start:], start):
            if not out:
                break
            a = clock()
            out = proc.process(out)
            stages.append((f"processor.{proc.name}", clock() - a))
            if i == self.offer_stage and proc.request is not None:
                self.offer_timing = (t0, t_recv, t_sent, list(stages))
        if out:
            for ex in self.exporters:
                a = clock()
                before = ex.counts["exported"] if ex.type == "otlp" else None
                ex.deliver(out)
                stages.append((f"exporter.{ex.name}", clock() - a))
                if before is not None and ex.counts["exported"] > before:
                    timed_counters.append(ex)
        t_end = clock()
        if not any(ev.get("type") == "trust_decision" for _, ev in out):
            return
        rec.steps += 1
        for k, v in stages:
            rec.add(k, v)
        rec.add("pipeline", t_end - t0)
        added = t_end - (t_recv if t_recv is not None else t0)
        for ex in timed_counters:
            ex.record_latency(added)
        if t_recv is not None:
            rec.add("receive", max(0.0, t0 - t_recv))
        rec.add("added", added)
        if t_sent is not None:
            rec.add("e2e", t_end - t_sent)

    def step(self, timeout: float) -> int:
        if self.offer_stage is not None:
            ranker = self.processors[self.offer_stage]
            rec = self.receivers[0]
            if ranker.request is not None:
                timeout = min(timeout, max(0, ranker.request.deadline - ranker.ranking.clock()))
            items = rec.poll(timeout)
            ranker.observe_batch(items)
            for sid, event in items:
                self._release_offer(force=True)
                self._run([(sid, event)])
            self._release_offer(force=False)
            return len(items)
        n = 0
        for rec in self.receivers:
            if rec.done:
                continue
            items = self._prefix(rec, rec.poll(timeout / max(1, len(self.receivers))))
            n += len(items)
            self._run(items)
        return n

    def _release_offer(self, force: bool) -> None:
        ranker = self.processors[self.offer_stage]
        ready = ranker.release(force)
        if ready:
            ranker.counts["items_out"] += len(ready)
            if self.latency is not None:
                self._run_timed(ready, self.offer_stage + 1)
            else:
                self._run(ready, self.offer_stage + 1)

    def _prefix(self, rec: R.Receiver, items: list[R.Item]) -> list[R.Item]:
        """FEP-0006 1.4: with several receivers, the stream id is ``<receiver>/<stream id>``.

        So the stream ids of two receivers never meet in one trust session. The decisions of the
        stream carry it as ``session``. With one receiver the stream id stays as it is.
        """
        if len(self.receivers) < 2:
            return items
        return [(f"{rec.name}/{sid}", {**ev, "stream": f"{rec.name}/{sid}"} if ev.get("type") == R.STATUS else ev)
                for sid, ev in items]

    def finish(self) -> None:
        if self.offer_stage is not None:
            self.processors[self.offer_stage].revoke()
            self._release_offer(force=True)
        for rec in self.receivers:
            self._run(self._prefix(rec, rec.finish()))
        self.finish_processors()

    def finish_processors(self) -> None:
        for i, proc in enumerate(self.processors):
            self._run(proc.finish(), i + 1)

    @property
    def done(self) -> bool:
        return all(r.done for r in self.receivers)


class CorrectionChannel:
    """Private host handle for one generation of a profile session."""

    def __init__(self, collector: Collector, processor: P.GuardProcessor, route: CorrectionRoute,
                 session: str):
        self._collector = collector
        self._processor = processor
        self._route = route
        self._session = session
        self._receipts: deque[tuple[int, int, str]] = deque(maxlen=4096)
        self._submit_thread: int | None = None

    @property
    def session(self) -> str:
        return self._session

    def _retire(self) -> None:
        if self._route is not None:
            self._route.close()
            self._route = None
            self._processor.correction_channel = None
            self._processor.personal = None
            self._receipts.clear()

    def _active_for(self, session: str) -> bool:
        if self._route is None or self.session != session:
            return False
        if not self._route._active():
            self._retire()
            return False
        return True

    def _observe(self, event: Mapping) -> None:
        token = self._route.observe(event)
        if token is not None:
            self._receipts.append((event["seq"], event["utterance"], token))

    def take_receipts(self) -> list[tuple[int, int, str]]:
        """Drain (seq, utterance, decision_token) tuples for this private UI session."""
        with self._collector._lock:
            if not self._active_for(self.session):
                return []
            receipts = list(self._receipts)
            self._receipts.clear()
            return receipts

    def submit(self, record: Mapping, *, user_hash: str, session: str) -> str:
        """Submit one settled typing-feedback record under the host's authenticated identity."""
        with self._collector._lock:
            if self._collector.state != "running" or not isinstance(record, Mapping) or not self._active_for(session):
                return "ignored"
            self._submit_thread = threading.get_ident()
            try:
                return self._route.apply(record, user_hash=user_hash, session=session)
            finally:
                self._submit_thread = None

    def _delivering_feedback(self, session: str) -> bool:
        return self.session == session and self._submit_thread == threading.get_ident()

    def close(self) -> None:
        with self._collector._lock:
            self._retire()


class Collector:
    """Build and run the pipelines of a :class:`CollectorConfig`.

    ::

        col = Collector(config.load("collector.toml"))
        col.run()                    # until every finite receiver is done, the duration, or Ctrl+C
        print(col.metrics())
    """

    def __init__(self, config: CollectorConfig, log: Callable[[str], None] | None = None, *,
                 rank_local_offers: bool = False) -> None:
        self.config = config
        self.rank_local_offers = rank_local_offers is True
        quiet = config.service.get("log") == "quiet"
        self.log = (lambda m: None) if quiet else (log or _stderr)
        self.stop_event = threading.Event()
        self._processing_failed = False
        self.started_at: float | None = None
        self.state = "new"
        self._receivers: dict[str, R.Receiver] = {}
        self._exporters: dict[str, E.Exporter] = {}
        self.pipelines: list[Pipeline] = []
        #: P5-16: automatic signed anchors of the trust ledgers (written on stop and every N entries / T s).
        self._anchors: list[Any] = []
        self._health: ThreadingHTTPServer | None = None
        self._lock = threading.Lock()
        self._build()
        routes: dict[R.Receiver, list[Pipeline]] = {}
        for pipeline in self.pipelines:
            for receiver in pipeline.receivers:
                routes.setdefault(receiver, []).append(pipeline)
        self._fanout_routes = routes if any(len(branches) > 1 for branches in routes.values()) else {}

    # --- build ------------------------------------------------------------------------

    def _receiver(self, c: ComponentConfig) -> R.Receiver:
        o = c.options
        if c.type == "device":
            from fidetype.collector.device_receiver import DeviceReceiver

            return DeviceReceiver(c.name, o["adapter"], self.log, options=o["options"],
                                  base_dir=self.config.base_dir, stream_id=o.get("stream_id"))
        if c.type == "grpc":
            from fidetype.collector.grpc_receiver import GrpcReceiver

            # Readiness is a runtime check. Do it before constructing ledger writers or opening outputs.
            try:
                import grpc  # noqa: F401
                from google.protobuf.empty_pb2 import Empty  # noqa: F401
                from neuraltextstream.v1 import options_pb2  # noqa: F401
                from replay_pb2_grpc import ReplayStub  # noqa: F401
            except (ImportError, RuntimeError) as exc:
                raise ConfigError(f"receivers.{c.name}: grpc receiver requires compatible grpcio and Python "
                                  "bindings from sdk/grpc/generate.py") from exc
            return GrpcReceiver(c.name, o["endpoint"], self.log, stream_id=o.get("stream_id"))
        if c.type == "file":
            return R.FileReceiver(c.name, [self.config.path(p) for p in o["paths"]], self.log,
                                  follow=o.get("follow", False), eof=o.get("eof", "close"), batch=o.get("batch", 256),
                                  idle_timeout_s=float(o.get("idle_timeout_s", 10.0)),
                                  poll_interval_s=float(o.get("poll_interval_s", 0.05)), stream_id=o.get("stream_id"))
        if c.type == "lsl":
            return self._lsl_receiver(c)
        from fidetype.adapters import ws as W

        host, port = _host_port(o.get("listen", f"127.0.0.1:{W.DEFAULT_PORT}"))
        ingest = W.IngestSettings(reorder_window=o.get("reorder_window", 16),
                                  reorder_timeout_s=float(o.get("reorder_timeout_s", 0.25)),
                                  resume_timeout_s=float(o.get("resume_timeout_s", 10.0)))
        ssl = None
        if "certfile" in o:
            ssl = W._ssl_context(str(self.config.path(o["certfile"])),
                                 str(self.config.path(o["keyfile"])) if "keyfile" in o else None, server=True)
        return R.WebSocketReceiver(c.name, self.log, host=host, port=port,
                                   token=_env_secret(f"receivers.{c.name}.token_env", o.get("token_env")),
                                   origins=o.get("origins"), ssl=ssl, ingest=ingest, queue_max=o.get("queue_max", 8192))

    def _lsl_receiver(self, c: ComponentConfig) -> R.Receiver:
        from fidetype.adapters import lsl as L

        if not L.pylsl_available():
            raise ConfigError(f"receivers.{c.name}: type 'lsl' needs pylsl: pip install \"fidetype[lsl]\"")
        o = c.options
        try:
            mapping = L.LSLMapping(
                values=o.get("values", "auto"), vocab=o.get("vocab"), vocab_type=o.get("vocab_type"),
                blank=o.get("blank"), clock=o.get("clock", "receiver"), out_of_order=o.get("out_of_order", "clamp"),
                gap_factor=float(o.get("gap_factor", 2.5)), on_gap=o.get("on_gap", LSL_COLLECTOR_ON_GAP),
                boundary_markers=tuple(o.get("boundary_markers", ("segment_end",))),
                plain_markers=o.get("plain_markers", "ignore"), merge_window_s=float(o.get("merge_window_s", 0.05)),
                reconnect_mode=o.get("reconnect_mode", "thread"),
                reconnect_timeout_s=float(o.get("reconnect_timeout_s", 30.0)),
                open_timeout_s=float(o.get("open_timeout_s", L.DEFAULT_OPEN_TIMEOUT_S)))
        except ValueError as e:
            raise ConfigError(f"receivers.{c.name}: {e}") from None
        log = self.log
        name = c.name

        def open_source() -> object:
            return L.open_source(o.get("stream_name"), o.get("stream_type"), o.get("source_id"),
                                 events=o.get("events", "auto"), mapping=mapping,
                                 timeout=float(o.get("resolve_timeout_s", 10.0)),
                                 log=lambda m: log(f"receivers.{name}: {m}"))

        return R.LSLReceiver(c.name, self.log, open_source, stream_id=o.get("stream_id"),
                             stop_at_end=o.get("stop_at_end", True), producer_frame_times=c.producer_frame_times)

    def _processor(self, c: ComponentConfig) -> P.Processor:
        o = c.options
        if c.type == "validate":
            return P.ValidateProcessor(c.name, self.log, on_invalid=o.get("on_invalid", "cut"),
                                       level=o.get("level", "core"))
        if c.type == "trust":
            cfg_path = self.config.path(o["config"])
            if not cfg_path.is_file():
                raise ConfigError(f"processors.{c.name}.config: trust configuration not found: {cfg_path}")
            ledger = None
            if "ledger" in o:
                from fidetype.trust.provenance import ProvenanceLedger

                lo = o["ledger"]
                key = _env_secret(f"processors.{c.name}.ledger.key_env", lo.get("key_env"))
                ledger = ProvenanceLedger(self.config.path(lo["path"]), text_mode=lo.get("text_mode", "hash"),
                                          id_mode=lo.get("id_mode", "hash"),
                                          hash_key=key.encode("utf-8") if key else None, key_id=lo.get("key_id"))
                if "lineage" in lo:  # P5-03: sources + artifacts; every context of this ledger names them
                    from fidetype.trust.provenance import record_lineage_spec

                    try:
                        record_lineage_spec(ledger, self.config.path(lo["lineage"]))
                    except (ValueError, KeyError, OSError) as e:
                        raise ConfigError(f"processors.{c.name}.ledger.lineage: {e}") from None
                if "anchor" in lo:  # P5-16: signed anchors on stop and every N entries / T seconds
                    from fidetype.trust import anchor as A

                    ao = lo["anchor"]
                    where = f"processors.{c.name}.ledger.anchor"
                    if not A.signing_available():
                        raise ConfigError(f'{where}: signed anchors need the package cryptography: '
                                          'pip install "fidetype[sign]"')
                    try:
                        pk = A.load_private_key(key_env=ao.get("key_env"),
                                                key_file=self.config.path(ao["key_file"]) if "key_file" in ao else None)
                        auto = A.AutoAnchor(ledger, pk, self.config.path(ao["dir"]), every_n=ao.get("every_n"),
                                            every_s=ao.get("every_s"), on_stop=ao.get("on_stop", True),
                                            keep=ao.get("keep"))
                    except ValueError as e:
                        raise ConfigError(f"{where}: {e}") from None
                    self._anchors.append(auto)
                    self.log(f"{where}: signed anchors to {ao['dir']} (key id {auto.key_id})")
            try:
                return P.TrustProcessor(c.name, self.log, cfg_path, decoder=o.get("decoder", "none"),
                                        max_attempts=o.get("max_attempts", 2), route=o.get("route", "auto"),
                                        min_signal_quality=o.get("min_signal_quality"),
                                        declaration_check=o.get("declaration_check", "warn"), ledger=ledger)
            except (ValueError, KeyError, OSError) as e:
                raise ConfigError(f"processors.{c.name}: cannot build the trust layer: {e}") from None
        if c.type == "redact":
            key = _env_secret(f"processors.{c.name}.key_env", o.get("key_env"))
            return P.RedactProcessor(c.name, self.log, mode=o.get("mode", "drop"),
                                     key=key.encode("utf-8") if key else None, key_id=o.get("key_id"),
                                     hypothesis_text=o.get("hypothesis_text", True))
        if c.type == "privacy":
            from fidetype.collector.config import _privacy_policy

            key = _env_secret(f"processors.{c.name}.key_env", o.get("key_env"))
            try:
                return P.PrivacyProcessor(c.name, self.log, policy=_privacy_policy(f"processors.{c.name}", o,
                                                                                  self.config.base_dir),
                                          key=key.encode("utf-8") if key else None, key_id=o.get("key_id"),
                                          subject_index=(self.config.path(o["subject_index"])
                                                         if "subject_index" in o else None))
            except ValueError as e:
                raise ConfigError(str(e)) from None
        if c.type == "segment":
            return P.SegmenterProcessor(c.name, self.log, pause_s=o.get("pause_s"), blank_frames=o.get("blank_frames"),
                                        max_frames=o.get("max_frames"), unit=o.get("unit", "utterance"))
        if c.type == "guard":
            try:
                return P.GuardProcessor(
                    c.name, self.log, guard_path=self.config.path(o["guard"]) if "guard" in o else None,
                    profile_path=self.config.path(o["profile"]) if "profile" in o else None,
                    online=o.get("online"), online_options=o.get("online_options"),
                    corrections=o.get("corrections", False), recalibrate_every=o.get("recalibrate_every"),
                    passthrough=o.get("passthrough", False), save_profile=o.get("save_profile", False),
                    audit_keep=o.get("audit_keep", 1024), check_frame_times=o.get("check_frame_times", False))
            except (ValueError, KeyError, OSError) as e:
                raise ConfigError(f"processors.{c.name}: cannot load the guard: {e}") from None
        if c.type == "rate_limit":
            return P.RateLimitProcessor(c.name, self.log, interval_ms=o["interval_ms"])
        if c.type == "provenance":
            from fidetype.collector.provenance import ProvenanceProcessor

            return ProvenanceProcessor(c.name, self.log, self.config.path(o["path"]))
        return P.ThinProcessor(c.name, self.log, keep_provisional=o.get("keep_provisional", "changes"))

    def _exporter(self, c: ComponentConfig) -> E.Exporter:
        o = c.options
        if c.type == "otlp":
            from fidetype.collector.otlp import OtlpExporter

            return OtlpExporter(c.name, self.log, o["endpoint"], o.get("interval_s", 10),
                                self.config.service.get("latency_budget_ms", BUDGET_MS))
        if c.type in ("arrow", "parquet"):
            from fidetype.collector.columnar import DecisionFileExporter

            return DecisionFileExporter(c.name, self.log, self.config.path(o["path"]), c.type,
                                        o.get("batch_rows", 1024))
        if c.type == "jsonl":
            return E.JsonlExporter(c.name, self.log, self.config.path(o["path"]), o["types"], append=o.get("append", False))
        if c.type == "stdout":
            return E.StdoutExporter(c.name, self.log, o["types"])
        if c.type == "os_text":
            return E.OsTextExporter(c.name, self.log, backend=o.get("backend", "stub"),
                                    path=self.config.path(o["path"]) if "path" in o else None,
                                    separator=o.get("separator", " "))
        if c.type == "lsl":
            from fidetype.adapters import lsl as L

            if not L.pylsl_available():
                raise ConfigError(f"exporters.{c.name}: type 'lsl' needs pylsl: pip install \"fidetype[lsl]\"")
            return E.LSLExporter(c.name, self.log, stream_name=o.get("stream_name"), source_id=o.get("source_id"),
                                 config_id=o.get("config_id"), no_text=o.get("no_text", False))
        if "receiver" not in o:  # a standalone /decisions server
            from fidetype.adapters import ws as W

            host, port = _host_port(o.get("listen", f"127.0.0.1:{W.DEFAULT_PORT}"))
            ssl = None
            if "certfile" in o:
                ssl = W._ssl_context(str(self.config.path(o["certfile"])),
                                     str(self.config.path(o["keyfile"])) if "keyfile" in o else None, server=True)
            return E.StandaloneWebSocketExporter(
                c.name, self.log, host=host, port=port,
                token=_env_secret(f"exporters.{c.name}.token_env", o.get("token_env")),
                origins=o.get("origins"), ssl=ssl, linger_s=float(o.get("linger_s", 0.0)))
        rec = self._receivers[o["receiver"]]
        assert isinstance(rec, R.WebSocketReceiver)
        return E.WebSocketExporter(c.name, self.log, rec.hub)

    def _build(self) -> None:
        cfg = self.config
        check_device_destinations(cfg)
        for name, c in cfg.receivers.items():
            self._receivers[name] = self._receiver(c)
        for name, c in cfg.exporters.items():
            ex = self._exporters[name] = self._exporter(c)
            if c.options.get("refuse_research_only"):  # P5-18 (FEP-0010 LIC-3): the licence gate
                ex.refuse_research_only(c.options.get("unknown_licence", "refuse"))
                self.log(f"exporters.{name}: refuse_research_only (unknown licence: "
                         f"{c.options.get('unknown_licence', 'refuse')})")
        for p in cfg.pipelines.values():
            processors = []
            offer_stage = None
            for n in p.processors:
                c = cfg.processors[n]
                if c.type == "lm_rescore":
                    from fidetype.collector.lm_rescore import LocalOfferProcessor

                    proc = LocalOfferProcessor(n, self.log, processors[-1], cfg.path(c.options["model"]),
                                               cfg.path(c.options["controls"]), c.options["controls_sha256"],
                                               granted=self.rank_local_offers)
                    if proc.ranking is not None:
                        offer_stage = len(processors)
                else:
                    proc = self._processor(c)
                processors.append(proc)
            self.pipelines.append(Pipeline(p.name, [self._receivers[n] for n in p.receivers], processors,
                                           [self._exporters[n] for n in p.exporters],
                                           LatencyRecorder() if cfg.service.get("latency") else None, offer_stage))
        # An LSL decisions outlet names the trust configuration in its desc (LSL-X1): take it from the
        # trust processor(s) of the pipeline(s) it serves, when the file does not set config_id.
        for name, ex in self._exporters.items():
            if isinstance(ex, E.LSLExporter) and ex.config_id is None:
                ids = {x.config_id for pl in self.pipelines if ex in pl.exporters
                       for x in pl.processors if isinstance(x, (P.TrustProcessor, P.GuardProcessor))}
                if len(ids) == 1:
                    ex.config_id = ids.pop()

    # --- lifecycle --------------------------------------------------------------------

    def bind_corrections(self, pipeline: str, *, user_hash: str, session: str, consent: ConsentRecord,
                         null_inputs: Sequence[Any] | None = None) -> CorrectionChannel:
        """Bind a trusted host before this receiver session's header is processed."""
        from fidetype.collector.calibration import CorrectionRoute
        from fidetype.trust.personal import PersonalTrust
        from fidetype.trust.privacy import ConsentRecord

        with self._lock:
            processor = next((proc for p in self.pipelines if p.name == pipeline for proc in p.processors
                              if isinstance(proc, P.GuardProcessor) and proc.correction_profile is not None), None)
            if self.state != "running" or self._processing_failed or processor is None:
                raise ValueError("a running corrections-enabled pipeline is required")
            if not isinstance(session, str) or not session:
                raise ValueError("a receiver session is required")
            if processor.correction_channel is not None or session in processor.streams:
                raise ValueError("bind before the session starts and after the previous binding closes")
            profile = processor.correction_profile
            if (not isinstance(consent, ConsentRecord) or profile.user_hash != user_hash
                    or profile.consent_ref != consent.ref or not consent.allows("calibrate")
                    or not consent.allows("personalise")):
                raise ValueError("invalid correction binding or consent")
            processor.personal = PersonalTrust(profile, processor.guard, profile_path=processor.correction_path,
                                               recalibrate_every=processor.recalibrate_every, null_inputs=null_inputs)
            try:
                route = CorrectionRoute(processor, user_hash=user_hash, session=session, consent=consent)
                channel = CorrectionChannel(self, processor, route, session)
            except BaseException:
                processor.personal = None
                raise
            processor.correction_channel = channel
            return channel

    def _retire_corrections(self) -> None:
        for p in self.pipelines:
            for proc in p.processors:
                if isinstance(proc, P.GuardProcessor) and proc.correction_channel is not None:
                    proc.correction_channel._retire()

    def start(self) -> "Collector":
        cleanup = []
        try:
            # Embedders can construct the service and start it later.
            check_device_destinations(self.config)
            for ex in self._exporters.values():
                cleanup.append(ex.discard if ex.type in ("arrow", "parquet") else ex.stop)
                ex.start()
            for rec in self._receivers.values():
                cleanup.append(rec.stop)
                rec.start()
            h = self.config.service.get("health")
            if h is not None:
                host, port = _host_port(h.get("listen", DEFAULT_HEALTH_LISTEN))
                token = _env_secret("service.health.token_env", h.get("token_env"))
                if not is_loopback(host) and token is None:
                    self.log("service.health: WARNING: /metrics listens beyond localhost without a token "
                             "(allow_unauthenticated = true)")
                self._start_health(host, port, token)
                cleanup.append(self._close_health)
            self.started_at = time.monotonic()
            self.state = "running"
            for line in self.config.describe().splitlines():
                self.log(line)
        except BaseException:
            self.state = "stopped"
            for release in reversed(cleanup):
                try:
                    release()
                except Exception:
                    continue  # Finish rollback and preserve the error that prevented startup.
            raise
        return self

    def step(self, timeout: float = 0.05) -> int:
        with self._lock:
            try:
                if self._fanout_routes:
                    n = 0
                    for rec, branches in self._fanout_routes.items():
                        if not rec.done:
                            items = rec.poll(timeout / len(self._fanout_routes))
                            n += len(items)
                            self._deliver_batch(rec, branches, items)
                else:
                    n = sum(p.step(timeout) for p in self.pipelines if not p.done)
                for a in self._anchors:
                    a.tick()
            except BaseException:
                self._processing_failed = True
                self._retire_corrections()
                raise
            return n

    @staticmethod
    def _deliver_batch(rec: R.Receiver, branches: list[Pipeline], items: list[R.Item]) -> None:
        """Complete every branch before the next poll. The last branch owns the original batch."""
        if not items:
            return
        first_error = None
        for i, branch in enumerate(branches):
            try:
                batch = items if i == len(branches) - 1 else copy.deepcopy(items)
                branch._run(branch._prefix(rec, batch))
            except Exception as exc:
                if first_error is None:
                    first_error = exc
        if first_error is not None:
            raise first_error

    @property
    def done(self) -> bool:
        return all(p.done for p in self.pipelines)

    def ended_streams(self) -> int:
        return sum(r.counts.get("ended_streams", 0) for r in self._receivers.values())

    def stop(self) -> None:
        if self.state == "stopped":
            return
        self.state = "stopping"
        first_error = None

        def finish(action, *args):
            nonlocal first_error
            try:
                action(*args)
            except Exception as exc:
                if first_error is None:
                    first_error = exc

        with self._lock:
            self._retire_corrections()
            if self._fanout_routes:
                for rec, branches in self._fanout_routes.items():
                    try:
                        items = rec.finish()
                    except Exception as exc:
                        if first_error is None:
                            first_error = exc
                    else:
                        finish(self._deliver_batch, rec, branches, items)
                for p in self.pipelines:
                    finish(p.finish_processors)
            else:
                for p in self.pipelines:
                    finish(p.finish)
            for a in self._anchors:  # P5-16: the last signed anchor covers every entry of this run
                finish(a.close)
        for rec in self._receivers.values():
            finish(rec.stop)
        # A sink can first discover a disk or publication error while writing its footer.
        # Let independent sinks finish and report the first failure to the caller.
        upstream_failed = self._processing_failed or first_error is not None
        for ex in self._exporters.values():
            if upstream_failed and ex.type in ("arrow", "parquet"):
                finish(ex.discard)
            else:
                finish(ex.stop)
        try:
            self._close_health()
            mf = self.config.service.get("metrics_file")
            self.state = "stopped"
            budget = float(self.config.service.get("latency_budget_ms", BUDGET_MS))
            for name, lat in self.latency().items():
                if lat["within_budget"] is False:
                    self.log(f"pipeline {name}: WARNING: p95 added latency {lat['stages']['added']['p95']:.1f} ms is "
                             f"above the budget of {budget:g} ms")
            if mf:
                p = self.config.path(mf)
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps(self.metrics(), indent=2) + "\n", encoding="utf-8")
        finally:
            if first_error is not None:
                raise first_error

    def run(self, duration_s: float | None = None, max_streams: int | None = None) -> str:
        """Run until every receiver is done, ``duration_s``, ``max_streams`` ended streams, :meth:`request_stop` or Ctrl+C."""
        svc = self.config.service
        duration_s = duration_s if duration_s is not None else svc.get("duration_s")
        max_streams = max_streams if max_streams is not None else svc.get("max_streams")
        if self.state == "new":
            self.start()
        t0 = time.monotonic()
        reason = ""
        try:
            while True:
                if self.stop_event.is_set():
                    reason = "stopped"
                    break
                if self.done:
                    reason = "input done"
                    break
                if duration_s is not None and time.monotonic() - t0 >= duration_s:
                    reason = "duration"
                    break
                if max_streams is not None and self.ended_streams() >= max_streams:
                    reason = "max_streams"
                    break
                self.step(0.05)
            linger = max((ex.linger_s for ex in self._exporters.values()), default=0.0)
            if reason == "input done" and linger > 0:
                self.log(f"input done; serving /decisions for {linger:g} s more (linger_s)")
                self.stop_event.wait(linger)
        except KeyboardInterrupt:
            reason = "interrupted"
        finally:
            self.stop()
        self.log(f"stop ({reason}): " + json.dumps(self.summary()))
        return reason

    def request_stop(self) -> None:
        for pipeline in self.pipelines:
            if pipeline.offer_stage is not None:
                pipeline.processors[pipeline.offer_stage].revoke()
        self.stop_event.set()

    # --- metrics and health -------------------------------------------------------------

    def latency(self) -> dict[str, Any]:
        """Per pipeline: the latency summary (:mod:`fidetype.collector.latency`) when ``[service] latency = true``."""
        budget = float(self.config.service.get("latency_budget_ms", BUDGET_MS))
        return {p.name: p.latency.summary(budget) for p in self.pipelines if p.latency is not None}

    def metrics(self) -> dict[str, Any]:
        """Counters of every component. No host name, client address, token, key or decoded text."""
        out: dict[str, Any] = {
            "state": self.state,
            "uptime_s": 0.0 if self.started_at is None else round(time.monotonic() - self.started_at, 3),
            "pipelines": {p.name: {
                "receivers": {r.name: r.stats() for r in p.receivers},
                "processors": {x.name: x.stats() for x in p.processors},
                "exporters": {x.name: x.stats() for x in p.exporters},
            } for p in self.pipelines},
        }
        if self._anchors:
            out["anchors"] = [a.stats() for a in self._anchors]
        lat = self.latency()
        for name, s in lat.items():
            out["pipelines"][name]["latency_ms"] = s
        return out

    def summary(self) -> dict[str, Any]:
        out: dict[str, Any] = {"ended_streams": self.ended_streams()}
        for p in self.pipelines:
            for x in p.processors:
                if isinstance(x, P.TrustProcessor):
                    s = x.stats()
                    for k in ("final_decisions", "decisions", "aborted_utterances", "rejected_events"):
                        out[k] = out.get(k, 0) + s[k]
                elif isinstance(x, P.GuardProcessor):
                    s = x.stats()
                    out["final_decisions"] = out.get("final_decisions", 0) + s["decisions"]
                    out["decisions"] = out.get("decisions", 0) + s["decisions"]
                    out["aborted_utterances"] = out.get("aborted_utterances", 0) + s["aborted_segments"]
            for name, lat in self.latency().items():
                added = lat["stages"].get("added", {})
                out[f"latency_added_p95_ms.{name}"] = added.get("p95")
        return out

    def _start_health(self, host: str, port: int, token: str | None = None) -> None:
        """``GET /healthz`` and ``GET /metrics``. With ``token``: ``/metrics`` needs ``Authorization: Bearer <token>``.

        ``/healthz`` stays open (FEP-0006 section 7, decision on question 3), so a liveness probe works
        without a header. It shows only ``{"status": ...}``: no counter, no name, no address.
        """
        from fidetype.adapters import ws as W

        col = self
        check = W.token_checker(token) if token else None

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                if self.path == "/healthz":  # open (liveness probes): status only
                    self._send({"status": "ok" if col.state == "running" else col.state})
                    return
                if self.path != "/metrics":
                    self.send_error(404)
                    return
                if check is not None and not check(W.bearer_token(self.headers.get("Authorization"))):
                    data = b'{"error": "unauthorized"}\n'
                    self.send_response(401)
                    self.send_header("WWW-Authenticate", "Bearer")
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                self._send(col.metrics(), 200)

            def _send(self, body: dict[str, Any], code: int | None = None) -> None:
                data = (json.dumps(body) + "\n").encode("utf-8")
                self.send_response(code if code is not None else (200 if body.get("status") == "ok" else 503))
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args: Any) -> None:  # no client addresses in any log
                pass

        server = ThreadingHTTPServer((host, port), Handler)
        server.daemon_threads = True
        try:
            threading.Thread(target=server.serve_forever, name="fidetype-collector-health", daemon=True).start()
        except BaseException:
            server.server_close()
            raise
        self._health = server

    def _close_health(self) -> None:
        if self._health is not None:
            self._health.shutdown()
            self._health.server_close()
            self._health = None

    @property
    def health_port(self) -> int | None:
        return None if self._health is None else int(self._health.server_address[1])

    def receiver(self, name: str) -> R.Receiver:
        return self._receivers[name]


def run_file(path: str | Path, **kw: Any) -> Collector:
    """Load a configuration file, run the collector to the end, return it (for its metrics)."""
    from fidetype.collector.config import load

    col = Collector(load(path))
    col.run(**kw)
    return col
