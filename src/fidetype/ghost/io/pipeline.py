"""Marker-locked epochs, state events and a non-actuating intent guard."""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass, replace
import math
from time import perf_counter
from typing import Callable, Mapping, Sequence

import numpy as np

from fidetype.ghost.contract import Detector, Epoch, StateEvent, emit
from fidetype.ghost.io.events import dumps, loads
from fidetype.ghost.io.privacy import Consent
from fidetype.ghost.io.quality import check_quality, sample_bounds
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
              origin: float, marker_index: int, marker: str, *,
              quality_gate: bool = False, extra: Mapping[str, float] | None = None) -> Epoch:
    """Select [marker + start, marker + end). Keep faults for gated inference only."""
    names = tuple(channels)
    if (not math.isfinite(fs) or fs <= 0 or not math.isfinite(origin) or data.ndim != 2
            or len(names) != data.shape[0] or (not names and not quality_gate) or len(set(names)) != len(names)
            or type(marker_index) is not int or not 0 <= marker_index < data.shape[1]):
        raise ValueError("invalid signal layout or marker")
    start, stop = detector.window
    first, last = sample_bounds(detector.window, fs, marker_index)
    flags = dict(extra or {})
    if not 0 <= first < last <= data.shape[1]:
        if not quality_gate:
            raise ValueError("incomplete epoch")
        flags["packet_loss"] = 1.
        first = last = 0
    wanted = tuple(detector.channels) or names
    if len(set(wanted)) != len(wanted):
        raise ValueError("duplicate channel")
    if quality_gate and not set(wanted).issubset(names):
        flags["disconnected"] = 1.
        wanted = tuple(c for c in wanted if c in names)
    block = data[[names.index(name) for name in wanted], first:last]
    if not quality_gate and "eeg" not in detector.sources and not np.isfinite(block).all():
        raise ValueError("nonfinite sample")
    t = origin + marker_index / fs
    return Epoch(block, fs, wanted, t + start, t + stop, marker, flags)


def evaluate(detector: Detector, epoch: Epoch, consent: Consent, clock: Callable[[], float],
             provenance: dict[str, str] | None = None, *,
             timestamps: Sequence[float] | np.ndarray | None = None, eeg_stream: bool = False) -> StateEvent:
    """Check EEG before prediction. Timestamps, when present, span this epoch only."""
    consent.require(*detector.sources)
    info = dict(provenance or {})
    if eeg_stream or "eeg" in detector.sources:
        reason = check_quality(epoch, timestamps=timestamps, required_channels=detector.channels,
                               window=detector.window)
        info["quality"] = "bad" if reason else "good"
        info.pop("reason", None)
        if reason:
            info["reason"] = reason
            return StateEvent(state=detector.state, p=0.5, abstain=True,
                              calibration_id=detector.calibration_id, sources=tuple(detector.sources),
                              t0=epoch.t0, t1=epoch.t1, t_emit=clock(), model=detector.model,
                              model_version=detector.model_version, provenance=info)
    event = emit(detector, epoch, epoch.t1, info)
    consent.require(*event.sources)
    return replace(event, t_emit=clock())


def replay_marker(detector: Detector, data: np.ndarray, fs: float, channels: Sequence[str],
                  origin: float, index: int, marker: str, consent: Consent,
                  provenance: dict[str, str], *, timestamps: Sequence[float] | None = None,
                  extra: Mapping[str, float] | None = None) -> Result:
    """Accelerated replay on a virtual sample clock without publishing EEG on LSL.

    Start the processing timer at availability of the window. Include selection,
    prediction, wire conversion and the guard. Preserve the recorded lookahead.
    Optional timestamps cover the full recording on the same clock as origin.
    Extra acquisition metadata applies to this window.
    """
    consent.require(*detector.sources)
    started = perf_counter()
    epoch = epoch_for(detector, data, fs, channels, origin, index, marker,
                      quality_gate="eeg" in detector.sources, extra=extra)
    trigger = origin + index / fs
    if timestamps is not None:
        first, last = sample_bounds(detector.window, fs, index)
        timestamps = timestamps[first:last] if len(timestamps) == data.shape[1] else ()
    available = max(trigger, epoch.t1)
    event = evaluate(detector, epoch, consent, lambda: available + (perf_counter() - started),
                     dict(provenance, marker=marker), timestamps=timestamps)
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
        epoch_for(detector, data, fs, channels, 0., index, kind, quality_gate=True)
        _, last = sample_bounds(detector.window, fs, index)
        end = max(index + 1, last)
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
    samples = np.full(data.shape, np.nan)
    timestamps = np.full(data.shape[1], np.nan)
    clock = lsl.local_clock
    origin = clock()
    cursor = 0
    pending: dict[int, list[str]] = {}
    schedule.sort()
    for end, index, kind in schedule:
        pending.setdefault(index, []).append(kind)
    incoming: dict[int, list[str]] = {}
    for end, index, kind in schedule:
        available_end = min(end, data.shape[1])
        while cursor < available_end:
            stop = min(cursor + max(1, int(fs * .02)), available_end)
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
                if row is None:
                    break  # Leave missing timestamps for the quality gate.
                samples[:, k] = row
                timestamps[k] = when
            cursor = stop
        marker = incoming[index].pop(0)
        epoch = epoch_for(detector, samples[:, :end], fs, channels, origin,
                          index, marker, quality_gate=True)
        first, last = sample_bounds(detector.window, fs, index)
        # A truncated stream still owes the guard a complete window deadline.
        if available_end < end:
            time.sleep(max(0., epoch.t1 - clock()))
        event = evaluate(detector, epoch, consent, clock, {"marker": marker, "input": source},
                         timestamps=timestamps[first:last], eeg_stream=True)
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
