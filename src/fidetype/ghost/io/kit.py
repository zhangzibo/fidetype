"""Measure a synthetic, marker-triggered BrainFlow → LSL → Firewall call."""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass
import time
from typing import cast
from uuid import uuid4

import numpy as np

from fidetype.ghost.contract import ConstantDetector, Detector, Epoch, StateEvent
from fidetype.ghost.io import live, pipeline
from fidetype.ghost.io.firewall import Firewall, MAX_DELAY, WINDOW
from fidetype.ghost.io.privacy import Consent
from fidetype.ghost.io.quality import sample_bounds


@dataclass(frozen=True)
class _Receipt:
    event: StateEvent
    samples: int
    ready: float
    received: float
    evaluated: float
    delivered: float


def _layout(desc):
    # Use the same low-amplitude generator rows as the live bridge. Never
    # substitute electrode positions when a board description is incomplete.
    rows = list(desc["eeg_channels"][:4])
    labels = tuple(s.strip() for s in desc.get("eeg_names", "").split(",")[:4])
    if len(set(rows)) != 4 or len(set(labels)) != 4 or not all(labels):
        raise ValueError("missing synthetic board channel metadata")
    return rows, labels


def _trial(tier, board, desc, eeg, states, clock, consent):
    consent.require("synthetic")
    rows, labels = _layout(desc)
    fs = float(desc["sampling_rate"])
    # The stub's fixed one-element sources tuple satisfies our read-only use.
    detector = cast(Detector, ConstantDetector())
    if detector.window != (0., WINDOW):
        raise ValueError("incompatible preview window")
    _, count = sample_bounds(detector.window, fs)
    previews: list[tuple[str, str]] = []
    invoked: list[str] = []
    receipts: list[_Receipt] = []

    def preview(name, text):
        previews.append((name, text))
        return True

    def read_event(call_id, start):
        # Collect one generated block before sending it. This keeps the board
        # wait and EEG transport measurements disjoint. Never backdate a call.
        deadline = time.monotonic() + WINDOW + MAX_DELAY
        board.start_stream(2 * count)
        capture.callback(board.stop_stream)
        while board.get_board_data_count() < count and time.monotonic() < deadline:
            time.sleep(.002)
        time.sleep(max(0., start + WINDOW - clock()))
        ready = clock()
        data, stamps, counters = live._receive(
            board, desc, rows, eeg, count, deadline, synthetic_origin=start)
        received = clock()
        flags, measured = live._timing("synthetic", stamps, counters, fs, None)
        if stamps and stamps[-1] > received + .05:
            flags["clock_drift_ppm"] = 1e6
        samples = np.asarray(data, dtype=float).reshape(-1, len(labels)).T
        epoch = Epoch(samples, fs, labels, start, start + WINDOW, "ai_action", flags)
        event = pipeline.evaluate(
            detector, epoch, consent, clock,
            {"input": "synthetic", "marker": "ai_action", "call_id": call_id, "mode": "kit"},
            timestamps=measured, eeg_stream=True)
        evaluated = clock()
        delivered = live._deliver(event, *states)
        receipts.append(_Receipt(delivered, len(data), ready, received, evaluated, clock()))
        return delivered

    # A real firewall, but its only callable is a local list append.
    firewall = Firewall({"example": (tier, invoked.append)}, preview, read_event, clock=clock)
    with ExitStack() as capture:
        result = firewall.call("example", "generated")
        done = clock()
    # Firewall converts provider exceptions to holds. A failed transport must
    # still fail this diagnostic instead of looking like an expected hold.
    if len(receipts) != 1 or previews != [("example", "generated")]:
        raise RuntimeError("preview or synthetic event delivery failed")
    receipt, = receipts
    event = receipt.event
    expected = "block" if tier == "irreversible" else "confirm"
    if invoked or result.decision != expected or not event.abstain or event.sources != ("synthetic",):
        raise RuntimeError("unexpected synthetic dispatch")
    marks = (event.t0, receipt.ready, receipt.received, receipt.evaluated, receipt.delivered, done)
    names = ("board_window", "eeg_lsl", "quality_detector", "state_lsl", "firewall")
    stages = {key: 1000 * (b - a) for key, a, b in zip(names, marks[:-1], marks[1:], strict=True)}
    return {
        "tier": tier, "decision": result.decision, "invocations": len(invoked),
        "source": event.sources[0], "model": event.model, "abstain": event.abstain,
        "quality": event.provenance["quality"], "reason": event.provenance.get("reason"),
        "samples": receipt.samples, "stages_ms": stages,
        "after_window_ms": 1000 * (done - event.t1), "marker_to_decision_ms": 1000 * (done - event.t0),
    }


def dry_run():
    """Run in a fresh process. Only BrainFlow's software generator is selectable."""
    consent = Consent({"synthetic"})
    lsl = live.local_lsl()
    from brainflow.board_shim import BoardIds, BoardShim, BrainFlowInputParams  # type: ignore[import-not-found]

    clock = lsl.local_clock
    started = clock()
    BoardShim.disable_board_logger()
    board_id = BoardIds.SYNTHETIC_BOARD.value
    desc = BoardShim.get_board_descr(board_id)
    _, labels = _layout(desc)
    board = BoardShim(board_id, BrainFlowInputParams())
    session = uuid4().hex
    with ExitStack() as stack:
        eeg = live._pair(lsl, stack, session, "EEG", labels, desc["sampling_rate"])
        states = live._pair(lsl, stack, session, "StateEvent")
        board.prepare_session()
        stack.callback(board.release_session)
        prepared = clock()
        trials = [_trial(tier, board, desc, eeg, states, clock, consent)
                  for tier in ("safe", "undoable", "irreversible")]
    return {
        "board": "synthetic", "channels": len(labels), "rate_hz": desc["sampling_rate"],
        "window_ms": WINDOW * 1000, "max_after_window_ms": MAX_DELAY * 1000,
        "setup_ms": (prepared - started) * 1000, "session_ms": (clock() - started) * 1000,
        "trials": trials,
    }
