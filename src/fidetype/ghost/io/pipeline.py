"""Marker-locked epochs, state events and a non-actuating intent guard."""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass, replace
import math
from time import perf_counter
from typing import Callable, Sequence

import numpy as np

from fidetype.ghost.contract import Detector, Epoch, StateEvent, emit
from fidetype.ghost.io.events import dumps, loads
from fidetype.ghost.io.privacy import Consent
from fidetype.ghost.io.webcam import MARKERS
from fidetype.trust.intent import IntentPolicy, IntentSpec, IntentTrustConfig, IntentVocabulary


def guard(event: StateEvent) -> str:
    """Binary presence vs absence. Never turn a passive state into a command."""
    if event.abstain:
        return "ABSTAIN"
    vocab = IntentVocabulary((IntentSpec("absent", role="null"), IntentSpec(event.state)))
    # Default infinite commit thresholds. Only a single, high-mass offer is useful.
    policy = IntentPolicy(IntentTrustConfig(vocab, max_offer=1))
    decision = policy.decide(np.array([1 - event.p, event.p]), calibrated=True)
    return "OFFER" if decision.action == "OFFER" else "ABSTAIN"


@dataclass(frozen=True)
class Result:
    event: StateEvent
    decision: str
    delay_ms: float
    marker_to_guard_ms: float


def epoch_for(detector: Detector, data: np.ndarray, fs: float, channels: Sequence[str],
              origin: float, marker_index: int, marker: str) -> Epoch:
    """Select samples with timestamps in [marker + start, marker + end)."""
    names = tuple(channels)
    if (not math.isfinite(fs) or fs <= 0 or not math.isfinite(origin) or data.ndim != 2
            or len(names) != data.shape[0] or not names or len(set(names)) != len(names)
            or type(marker_index) is not int or not 0 <= marker_index < data.shape[1]):
        raise ValueError("invalid signal layout or marker")
    start, stop = detector.window
    if not math.isfinite(start) or not math.isfinite(stop) or start >= stop:
        raise ValueError("invalid detector window")
    first, last = (marker_index + math.ceil(x * fs - 1e-9) for x in (start, stop))
    if not 0 <= first < last <= data.shape[1]:
        raise ValueError("incomplete epoch")
    wanted = tuple(detector.channels) or names
    if len(set(wanted)) != len(wanted):
        raise ValueError("duplicate channel")
    block = data[[names.index(name) for name in wanted], first:last]
    if not np.isfinite(block).all():
        raise ValueError("nonfinite sample")
    t = origin + marker_index / fs
    return Epoch(block, fs, wanted, t + start, t + stop, marker)


def evaluate(detector: Detector, epoch: Epoch, consent: Consent, clock: Callable[[], float],
             provenance: dict[str, str] | None = None) -> StateEvent:
    """Timestamp after predict. The caller owns signal capture and its permissions."""
    consent.require(*detector.sources)
    event = emit(detector, epoch, epoch.t1, provenance)
    consent.require(*event.sources)
    return replace(event, t_emit=clock())


def replay_marker(detector: Detector, data: np.ndarray, fs: float, channels: Sequence[str],
                  origin: float, index: int, marker: str, consent: Consent,
                  provenance: dict[str, str]) -> Result:
    """Accelerated replay on a virtual sample clock without publishing EEG on LSL.

    Start the processing timer at availability of the window. Include selection,
    prediction, wire conversion and the guard. Preserve the recorded lookahead.
    """
    consent.require(*detector.sources)
    started = perf_counter()
    trigger = origin + index / fs
    epoch = epoch_for(detector, data, fs, channels, origin, index, marker)
    available = max(trigger, epoch.t1)
    event = evaluate(detector, epoch, consent, lambda: available + (perf_counter() - started),
                     dict(provenance, marker=marker))
    delivered = loads(dumps(event))
    decision = guard(delivered)
    elapsed = perf_counter() - started
    return Result(delivered, decision, elapsed * 1000, (available - trigger + elapsed) * 1000)


def replay(recording, detector: Detector, consent: Consent, lsl, *, source: str) -> list[Result]:
    """Clock a short recording through actual LSL outlets and independent inlets."""
    with ExitStack() as stack:
        return _stream(recording, detector, consent, lsl, source, stack)


def _stream(recording, detector, consent, lsl, source, stack):
    from uuid import uuid4
    import time

    if source not in ("eeg", "synthetic"):
        raise ValueError("expected EEG or synthetic input")
    consent.require(source)
    consent.require(*detector.sources)
    if not set(detector.sources).issubset({source, "synthetic"}):
        raise ValueError("recording lacks required signal")
    data, fs, channels, markers = recording
    if not markers:
        raise ValueError("no markers")
    schedule = []
    for index, kind in markers:
        if kind not in ("ai_action", "screen_change", "key_press", "cue"):
            raise ValueError("unexpected marker")
        if source != "synthetic" and kind in MARKERS:
            consent.require(MARKERS[kind])
        epoch_for(detector, data, fs, channels, 0., index, kind)
        end = max(index + 1, index + math.ceil(detector.window[1] * fs - 1e-9))
        schedule.append((end, index, kind))
    session = uuid4().hex

    def pair(name, count=1, rate=0, fmt="string"):
        info = lsl.StreamInfo("ghost-" + name, name, count, rate, fmt, session + name)
        if name == "EEG":
            metadata = info.desc().append_child("channels")
            for label in channels:
                ch = metadata.append_child("channel")
                ch.append_child_value("label", label)
                ch.append_child_value("unit", "uV")
        outlet = lsl.StreamOutlet(info)
        # Keep outlets alive until their receiving streams have closed.
        stack.callback(lambda ref=outlet: None)
        resolved = lsl.resolve_byprop("source_id", info.source_id(), timeout=3)
        if len(resolved) != 1:
            raise RuntimeError("expected one local stream")
        inlet = lsl.StreamInlet(resolved[0], recover=False)
        inlet.open_stream(timeout=3)
        stack.callback(inlet.close_stream)
        if not outlet.wait_for_consumers(3):
            raise TimeoutError(name)
        return outlet, inlet

    signals, received = pair("EEG", len(channels), fs, "double64")
    marks, marked = pair("Markers")
    states, events = pair("StateEvent")
    results = []
    samples = np.empty(data.shape, dtype=float)
    clock = lsl.local_clock
    origin = clock()
    cursor = 0
    pending = {}
    schedule.sort()
    for end, index, kind in schedule:
        pending.setdefault(index, []).append(kind)
    incoming = {}
    for end, index, kind in schedule:
        while cursor < end:
            stop = min(cursor + max(1, int(fs * .02)), end)
            time.sleep(max(0., origin + stop/fs - clock()))
            for k in range(cursor, stop):
                stamp = origin + k/fs
                for name in pending.get(k, []):
                    marks.push_sample([name], stamp)
                    row, when = marked.pull_sample(timeout=2)
                    if row != [name] or when != stamp:
                        raise RuntimeError("marker lost")
                    incoming.setdefault(k, []).append(row[0])
            signals.push_chunk(data[:, cursor:stop].T.tolist(), origin + (stop-1)/fs)
            for k in range(cursor, stop):
                row, when = received.pull_sample(timeout=2)
                if row is None or abs(when - (origin + k/fs)) > 0.1/fs:
                    raise RuntimeError("signal gap")
                samples[:, k] = row
            cursor = stop
        epoch = epoch_for(detector, samples[:, :end], fs, channels, origin,
                          index, incoming[index].pop(0))
        event = evaluate(detector, epoch, consent, clock, {"marker": epoch.marker, "input": source})
        states.push_sample([dumps(event)], event.t_emit)
        row, when = events.pull_sample(timeout=2)
        if row is None or when != event.t_emit:
            raise RuntimeError("missing event")
        delivered = loads(row[0])
        choice = guard(delivered)
        done = clock()
        trigger = origin + index/fs
        results.append(Result(delivered, choice, 1000 * (done - max(epoch.t1, trigger)),
                              1000 * (done - trigger)))
    return results
