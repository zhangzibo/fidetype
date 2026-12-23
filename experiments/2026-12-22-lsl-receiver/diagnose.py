"""Generated cold pairs only. Run --native in a fresh process. No study input path."""

from collections import Counter
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "2026-12-15-lsl-frame-parity"
sys.path[:0] = [str(PREVIOUS), str(HERE.parents[1] / "src")]

from caller import paired
import loopback
from parity import CheckedLayer, Fault, batch_key, final_key, reason, receive, require
from fidetype.streams.spec import NeuralTextStream
from fidetype.trust.frozen import FrozenTrustConfig
from fidetype.trust.types import Candidate, NBest


CPU = dict(HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1",
           MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
LENGTHS = (2, 64, 200, 512, 1025)
CONFIG = FrozenTrustConfig()
SID = "generated"


def generated(n, seed):
    # The column carrying the peak rotates so lost or reordered rows are visible.
    vocab = ["_"] + list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMN")
    values = np.full((n, len(vocab)), .25 / (len(vocab) - 1))
    values[np.arange(n), (np.arange(n) + seed) % len(vocab)] = .75
    s = NeuralTextStream(np.log(values), .28 + np.arange(n) * .08, vocab, frame_period=.08,
                         meta={"session.id": SID, "fidetype.trial_index": seed})
    events = [dict(type="header", spec_version=s.version, vocab=s.vocab, vocab_type=s.vocab_type,
                   blank_id=s.blank_id, meta=s.meta, frame_period=s.frame_period)]
    events.extend(dict(type="frame", t=float(t), log_probs=row.tolist())
                  for t, row in zip(s.frame_times, s.log_probs))
    events.append({"type": "end"})
    return s, events


def toy(stream):
    return NBest([Candidate("x", float(stream.log_probs[:, 1].sum()))])


def ms(start):
    return round((time.monotonic() - start) * 1000, 3)


def ready(out, inlets, row):
    # Separate setup traffic. Never feed a probe into the NTS reader.
    start = time.monotonic()
    time.sleep(.050)
    ts = out._pl.local_clock()
    probes = ([1.0] * len(out.vocab), ["generated-ready"])
    for sender, probe in zip((out.frames_out, out.events_out), probes, strict=True):
        sender.push_sample(probe, ts, True)
    deadline = time.monotonic() + .250
    for inlet, probe, role in zip(inlets, probes, ("frame", "marker"), strict=True):
        remaining = deadline - time.monotonic()
        require(remaining > 0, "timeout")
        samples, times = inlet.pull_chunk(timeout=remaining, max_samples=2)
        row[role + "_probe"] = len(samples)
        require(samples == [probe] and times == [ts] and time.monotonic() <= deadline, "binding")
    row["ready_ms"] = ms(start)


def instrument(network, guard, row, candidate):
    inlets = []

    class Inlet(network.PylslInlet):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.role = "marker" if self.info().is_string else "frame"
            inlets.append(self)

        def pull_chunk(self, timeout, max_samples):
            samples, times = super().pull_chunk(timeout, max_samples)
            if max_samples == 1:  # original nonblocking tail, possibly short-circuited
                row[self.role + "_tail"] = len(samples)
                row[self.role + "_tail_times"] = len(times)
            return samples, times

    class Outlet(network.NTSOutlet):
        def wait_for_consumers(self, timeout):
            if not super().wait_for_consumers(timeout):
                return False
            if candidate:
                row["stage"] = "probe"
                ready(self, inlets, row)
                guard.check()
                loopback.consumers(self.ports)
            row["stage"] = "send"
            self.started = time.monotonic()
            return True

        def push(self, event):
            super().push(event)
            if event["type"] == "end":
                row.update(sent_frames=self.frames, sent_markers=self.events,
                           sent_heartbeats=self.heartbeats, send_ms=ms(self.started))

    return SimpleNamespace(PylslInlet=Inlet, NTSOutlet=Outlet, resolve=network.resolve), inlets


def observe(rx, inlets, row):
    src = rx.source
    poll, exhausted = src.poll, rx.exhausted
    start = time.monotonic()
    row.update(polls=0, budget=rx.polls, timeout_ms=rx.timeout * 1000, stage="receive",
               frame_tail=None, marker_tail=None, frames=0, markers=0, heartbeats=0)

    def measured(timeout):
        row["polls"] += 1
        try:
            return poll(timeout)
        finally:
            elapsed = ms(start)
            for field in ("frames", "markers", "heartbeats"):
                value = getattr(src.stats, field)
                if value > row[field]:
                    row.setdefault(field + "_first_ms", elapsed)
                    row[field + "_last_ms"] = elapsed
                row[field] = value
            row.update(samples=src.stats.samples, poll_ms=elapsed)

    def complete():
        ok = exhausted()
        row["exhausted"] = ok
        if not ok:
            # The verdict is final. Inspect both queues once without waiting.
            # These samples never count toward completion or enter the layer.
            for inlet in inlets:
                samples, times = inlet.pull_chunk(timeout=0.0, max_samples=src.mapping.max_chunk)
                row[inlet.role + "_after"] = len(samples)
                row[inlet.role + "_after_times"] = len(times)
        return ok

    src.poll, rx.exhausted = measured, complete


def attempt(network, guard, n, seed, candidate):
    stream, events = generated(n, seed)
    batch = batch_key(CONFIG, toy, stream)
    direct = CheckedLayer(CONFIG, toy, stream, transported=False)
    local = final_key(direct, [d for e in events for d in direct.push(e, SID)], SID)
    remote = CheckedLayer(CONFIG, toy, stream, transported=True)
    row = dict(arm="ready" if candidate else "cold", expected=n, stage="setup", passed=False)
    wrapped, inlets = instrument(network, guard, row, candidate)
    start = time.monotonic()
    try:
        rx = paired(events, wrapped)
        row["setup_send_ms"] = ms(start)
        observe(rx, inlets, row)
        received = receive(remote, SID, rx)
        row["stage"] = "compare"
        require(received == batch == local, "reference")
        row.update(passed=True, stage="done")
    except Fault as exc:
        row["fault"] = reason(exc, row["stage"])
    except Exception:
        row["fault"] = row["stage"]
    row["elapsed_ms"] = ms(start)
    return row


def emit(record):
    print(json.dumps(record, allow_nan=False, sort_keys=True), flush=True)


def native():
    require(all(os.getenv(k) == v for k, v in CPU.items()), "binding")
    start = time.monotonic()
    guard = loopback.Isolation()
    counts = Counter()
    with loopback.local_lsl(guard) as network:
        for i in range(80):
            if time.monotonic() - start >= 140:
                break
            if i % 8 == 0:
                guard.refresh()
            pair = i // 2
            candidate = bool((pair + i) % 2)
            row = attempt(network, guard, LENGTHS[pair % len(LENGTHS)], pair, candidate)
            emit(row)
            guard.check()
            counts[row["arm"]] += 1
            counts["faults"] += int(not row["passed"])
            if row["stage"] in ("setup", "probe", "send") or row.get("fault") == "cleanup":
                break
    complete = counts["cold"] == counts["ready"] == 40
    emit(dict(scope="synthetic", complete=complete, counts=dict(counts), elapsed_ms=ms(start)))
    return 0 if complete and not counts["faults"] else 1


if __name__ == "__main__":
    if sys.argv[1:] != ["--native"]:
        sys.exit("Pass --native for the bounded generated loopback diagnostic.")
    try:
        sys.exit(native())
    except Exception:
        emit(dict(scope="synthetic", complete=False, stopped=True))
        sys.exit(2)
