"""Finite, one-pair-per-trial NTS frame parity. No discovery, data loader or output sink."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite

import numpy as np

from fidetype.adapters import lsl
from fidetype.eval.harness import HarnessConfig, Item, TrustPipeline
from fidetype.streams.spec import NeuralTextStream
from fidetype.trust.streaming import StreamingConfig, StreamingTrustLayer, frame_row


SOURCE_FAULTS = ("ignored_markers", "bad_markers", "clamped", "dropped_out_of_order",
                 "gaps", "lost", "reconnects", "late_releases")
RUNNER_FAULTS = ("rejected_events", "aborted_utterances", "idle_flushes")
REASONS = frozenset({
    *SOURCE_FAULTS, *RUNNER_FAULTS, "identity", "after_end", "header", "early_end",
    "unexpected_event", "extra_frame", "frame_time", "frame_value", "premature_decision",
    "missing_end", "decision_count", "final", "poll_budget", "timeout", "binding",
    "incomplete_transport", "transport_count", "manifest", "duplicate_batch",
    "duplicate_file", "coverage", "reference", "decoder_provenance", "consumers", "send_count", "cleanup",
})


class Fault(Exception):
    """Only fixed reason codes reach the aggregate report."""


def reason(exc, fallback):
    # External iterators and callbacks can raise Fault with arbitrary arguments.
    args = exc.args
    if len(args) == 1 and type(args[0]) is str and args[0] in REASONS:
        return args[0]
    return fallback


def require(ok, code):
    if not ok:
        raise Fault(code)


def identity(meta):
    sid, index = meta.get("session.id"), meta.get("fidetype.trial_index")
    require(isinstance(sid, str) and sid and type(index) is int and index >= 0, "identity")
    return sid, index


@dataclass
class Reception:
    """Use bounded callbacks. The independent completion check must return True for EOF."""

    source: lsl.LSLEventSource
    polls: int
    exhausted: Callable[[], bool]
    timeout: float = 0.0


class CheckedLayer(StreamingTrustLayer):
    """Check the actual event sequence delivered to the production layer, including drain."""

    def __init__(self, config, decode, expected: NeuralTextStream, *, transported):
        super().__init__(config, decode_fn=decode,
                         streaming=StreamingConfig(route="frames", max_attempts=1))
        self.expected = expected
        self.transported = transported
        self.position = 0
        self.offset = 0.0
        self.ended = False

    def push(self, event, session_id="default"):
        s = self.expected
        typ = event.get("type")
        require(not self.ended, "after_end")
        if self.position == 0:
            require(typ == "header", "header")
            require(identity(event["meta"]) == identity(s.meta), "identity")
            require(event["vocab"] == s.vocab and event["blank_id"] == s.blank_id
                    and event["vocab_type"] == s.vocab_type and event["spec_version"] == s.version
                    and event.get("frame_period") == s.frame_period and event.get("latency") == s.latency
                    and event.get("source", "unknown") == s.source and event["meta"] == s.meta, "header")
        elif typ == "end":
            require(self.position == len(s.frame_times) + 1, "early_end")
            self.ended = True
        else:
            require(typ == "frame", "unexpected_event")
            i = self.position - 1
            require(i < len(s.frame_times), "extra_frame")
            if i == 0 and self.transported:
                self.offset = event["t"] - s.frame_times[0]
            require(abs(event["t"] - self.offset - s.frame_times[i]) <= 1e-8, "frame_time")
            require(np.array_equal(frame_row(event, len(s.vocab)), s.log_probs[i]), "frame_value")
        self.position += 1
        decisions = super().push(event, session_id)
        require(not decisions or self.ended, "premature_decision")
        return decisions


def final_key(layer, decisions, sid):
    require(layer.ended, "missing_end")
    require(len(decisions) == 1, "decision_count")
    d = decisions[0]
    require(d.final and d.final_attempt and d.route == "frames" and d.session_id == sid
            and d.utterance == 0 and d.guard is not None, "final")
    return d.decision, d.inputs, d.guard.risk


def receive(layer, sid, reception):
    src = reception.source
    try:
        require(type(reception.polls) is int and reception.polls > 0, "poll_budget")
        timeout = reception.timeout
        require(type(timeout) in (int, float) and timeout >= 0 and isfinite(timeout), "timeout")
        require(len(src.readers) == 2, "binding")
        frames, events = (r.info for r in src.readers)
        require(frames.channel_format == "double64" and events.is_string and events.channel_count == 1
                and frames.source_id and events.source_id and frames.source_id != events.source_id
                and frames.fidetype.get("events_source_id") == events.source_id
                and events.fidetype.get("frames_source_id") == frames.source_id
                and frames.nts_header and frames.nts_header == events.nts_header, "binding")
        runner = lsl.LSLTrustRunner(layer, src, session_id=sid, keep=True, include_text=False)
        for _ in range(reception.polls):
            runner.step(timeout)
            require(not src.stats.lost, "lost")
        require(reception.exhausted() is True, "incomplete_transport")
        runner.finish()  # release held markers, never synthesize an end with flush()
        stats = src.stats
        for name in SOURCE_FAULTS:
            require(getattr(stats, name) == 0, name)
        for name in RUNNER_FAULTS:
            require(getattr(runner.summary, name) == 0, name)
        require(runner.summary.ended, "missing_end")
        # samples includes both numeric rows and events-stream samples.
        require(stats.frames == len(layer.expected.frame_times) and stats.markers == 1
                and stats.samples == stats.frames + stats.markers + stats.heartbeats, "transport_count")
        return final_key(layer, runner.kept, sid)
    except lsl.LSLStreamLost:
        raise Fault("lost") from None
    finally:
        src.close()


class NoCache:
    """Always miss and discard writes, even within one decode."""

    __slots__ = ()

    def get(self, key):
        return None

    def __setitem__(self, key, value):
        pass


def batch_key(config, decode, stream):
    # Independent batch decode and analysis, with the same frozen components as streaming.
    c = config.build()
    pipe = TrustPipeline(decode, HarnessConfig(offer_words=config.policy.get("offer_words", False),
                                               word_max_alternatives=config.word_max_alternatives),
                         decode_cache=NoCache())
    pipe.frame_scaler, pipe.calibrator, pipe.conformal = c.frame_scaler, c.calibrator, c.conformal
    pipe.guard, pipe.policy = c.guard, c.policy
    analysis = pipe.analyze(pipe.decode(Item(stream, text=""), 0))
    return pipe.policy.decide(analysis.inputs, final_attempt=True), analysis.inputs, analysis.guard.risk


def compare(manifest, batch_streams, event_files, config, decoder_factory, transport, *, check_batch=None):
    """Join independent batch streams and NTS event sequences by (session, trial index).

    manifest is the complete ordered list of expected keys. transport(events) returns a
    finite Reception. decoder_factory() must return a fresh uncached decoder on every call.
    """
    faults = Counter()
    totals = Counter()
    try:
        keys = list(manifest)
        require(keys and len(set(keys)) == len(keys), "manifest")
        for sid, index in keys:
            identity({"session.id": sid, "fidetype.trial_index": index})
        streams = {}
        for stream in batch_streams:
            key = identity(stream.meta)
            require(key not in streams, "duplicate_batch")
            streams[key] = stream
        files = {}
        for events in event_files:
            events = list(events)
            require(events and events[0].get("type") == "header", "header")
            key = identity(events[0]["meta"])
            require(key not in files, "duplicate_file")
            files[key] = events
        require(set(keys) == streams.keys() == files.keys(), "coverage")
    except Fault as exc:
        return {"pass": False, "faults": {reason(exc, "invalid_input"): 1}}
    except Exception:
        return {"pass": False, "faults": {"invalid_input": 1}}

    for key in keys:
        sid = key[0]
        stream, events = streams[key], files[key]
        stage = "batch"
        try:
            batch = batch_key(config, decoder_factory(), stream)
            if check_batch is not None:
                require(check_batch(key, batch) is True, "reference")
                totals["reference"] += 1
            stage = "in_process"
            local = CheckedLayer(config, decoder_factory(), stream, transported=False)
            decisions = [d for e in events for d in local.push(e, sid)]
            direct = final_key(local, decisions, sid)
            stage = "transport"
            remote = CheckedLayer(config, decoder_factory(), stream, transported=True)
            received = receive(remote, sid, transport(events))
            for label, left, right in (("lsl_local", received, direct), ("lsl_batch", received, batch),
                                       ("local_batch", direct, batch)):
                if left == right:
                    totals[label] += 1
                else:
                    faults[label] += 1
            totals["completed"] += 1
        except Fault as exc:
            faults[reason(exc, stage)] += 1
        except Exception:
            faults[stage] += 1  # never expose exception text or trial details
    return {"pass": not faults and totals["completed"] == len(keys), "trials": len(keys),
            "counts": dict(totals), "faults": dict(faults)}
