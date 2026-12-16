"""Two-host follow-up to P4-21 Part A. Only the CLI loads pylsl or reads trial files."""

from __future__ import annotations

import argparse
from collections import Counter, deque
import json
import math
from pathlib import Path
import re
import socket
import statistics
import sys
import time

BUDGET_MS = 50.0
TRIALS = 816
TAG = "fidetype.replay_trial"
FAULTS = ("lost", "bad_markers", "late_releases", "clamped", "dropped_out_of_order",
          "gaps", "ignored_markers", "reconnects", "heartbeats")


def duration(events):
    if [e["type"] for e in events] != ["header", "hypothesis", "end"]:
        raise ValueError
    h = events[1]
    start, end = h["t_start"], h["t_end"]
    if (h["is_final"] is not True or not h["nbest"] or any(TAG in e for e in events)
            or not all(type(x) in (float, int) and math.isfinite(x) for x in (start, end))
            or not 0 < end - start <= 600):
        raise ValueError
    return end - start


def send_day(out, trials, files, clock, sleep, timeout):
    """Replay each trial at 1x. Never shorten the next trial to catch up."""
    if not out.wait_for_consumers(timeout):
        raise TimeoutError
    for index, trial in enumerate(trials):
        events = files[trial]
        span = duration(events)
        start = clock()
        out.start_clock(events[1]["t_start"], start)
        if index:
            out.push(events[0] | {TAG: trial}, clock())
        due = start + span
        delay = due - clock()
        if delay > 0:
            sleep(delay)
        stamp = clock()
        if not 0 <= stamp - due <= timeout:
            raise TimeoutError
        out.push(events[1] | {TAG: trial}, stamp)
        out.push(events[2] | {TAG: trial}, clock())
    # Keep the stream open while the receiver drains the last markers.
    sleep(2.0)


def reference(layer, groups, files):
    expected = {}
    for sid, trials in groups.items():
        for trial in trials:
            decisions = []
            for event in files[trial]:
                decisions.extend(layer.push(event, sid))
            decisions.extend(layer.end_of_utterance(sid))
            final, = [d for d in decisions if d.final]
            expected[trial] = final
    return expected


def latency_ms(decision, event):
    # LSLEventSource already added time_correction() to the sender timestamp.
    # Do not add it again or substitute the file's t_end for the actual send.
    record = decision.provenance["lsl"]
    delay = record.get("e2e_latency_s")
    if (record.get("clock") != "receiver" or record.get("updates", 0) < 1
            or record.get("failures") != 0 or record.get("t_trigger") != event.get("lsl_t")
            or not all(type(x) in (float, int) and math.isfinite(x) for x in
                       (record.get("time_correction_s"), record.get("t_trigger"), delay))
            or delay < 0):
        return None
    return delay * 1000


def paced_stamp(event, correction, previous, span):
    # Remove the per-pull offset when comparing two sender intervals.
    # The corrected fields within one marker share the same offset.
    start, end = event.get("t_start"), event.get("t_end")
    if not all(type(v) in (int, float) and math.isfinite(v) for v in (start, end)):
        return None
    sent = event["lsl_t"] - correction
    if (abs(end - start - span) > 1e-6 or event["lsl_t"] < end - 1e-6
            or previous is not None and sent - previous < span - 1e-6):
        return None
    return sent


class SingleEvent:
    """Associate every decision with one specific released event, even in a burst."""

    def __init__(self, source):
        self.source = source
        self.pending = deque()
        self.current = None
        self.clock = source.clock
        self.mapping = source.mapping
        self.provenance = source.provenance

    def poll(self, timeout):
        if not self.pending:
            self.pending.extend(self.source.poll(timeout))
        self.current = self.pending.popleft() if self.pending else None
        return [] if self.current is None else [self.current]


def receive_day(source, runner_type, layer, sid, trials, files, expected, batch, equal,
                counts, faults, delays, timeout, monotonic=time.monotonic):
    tap = SingleEvent(source)
    runner = runner_type(layer, tap, session_id=sid, include_text=False)
    sequence = [(t, kind) for t in trials for kind in ("header", "hypothesis", "end")]
    deadline = monotonic() + sum(duration(files[t]) for t in trials) + timeout
    pos = 0
    previous = None
    quiet_until = None
    seen = set()
    while True:
        now = monotonic()
        if quiet_until is not None and now >= quiet_until and not tap.pending:
            break
        if now >= deadline:
            faults["timeout"] += 1
            break
        decisions = runner.step(min(0.02, deadline - now))
        event = tap.current
        if source.stats.lost:
            break
        if event is None:
            continue
        if pos >= len(sequence):
            faults["extra_events"] += 1
            faults["extra_finals"] += sum(d.final for d in decisions)
            continue
        trial, kind = sequence[pos]
        valid = (event.get("type") == kind and
                 (type(event.get(TAG)) is int and event[TAG] == trial if pos else TAG not in event))
        if kind == "header":
            valid = valid and event.get("meta", {}).get("session.id") == sid
        pos += 1
        if pos == len(sequence):
            quiet_until = monotonic() + 0.25
        if not valid:
            faults["order"] += 1
        finals = [d for d in decisions if d.final]
        counts["finals"] += len(finals)
        if not valid or kind != "hypothesis":
            faults["extra_finals"] += len(finals)
            continue
        counts["nbest_equal"] += event.get("nbest") == files[trial][1]["nbest"]
        if len(finals) != 1:
            faults["extra_finals"] += max(0, len(finals) - 1)
            continue
        seen.add(trial)
        d = finals[0]
        ref = expected[trial]
        counts["in_process_equal"] += d.decision == ref.decision and d.inputs == ref.inputs
        counts["batch_equal"] += equal(d, batch[trial])
        ms = latency_ms(d, event)
        if ms is None:
            faults["invalid_latency"] += 1
        else:
            previous = paced_stamp(event, d.provenance["lsl"]["time_correction_s"],
                                   previous, duration(files[trial]))
            if previous is None:
                faults["pacing"] += 1
            delays.append(ms)
    faults["missing_events"] += len(sequence) - pos
    faults["missing_trials"] += len(trials) - len(seen)
    faults["rejected"] += runner.summary.rejected_events
    faults["aborted"] += runner.summary.aborted_utterances
    for name in FAULTS:
        faults[name] += getattr(source.stats, name)
    sync = source.provenance()
    faults["clock_failures"] += sync["failures"]
    counts["clock_updates"] += sync["updates"]


def report(n, counts, faults, delays):
    if n <= 0:
        raise ValueError
    checks = {
        "A1": counts["finals"] == n and not any(faults[k] for k in
               ("extra_finals", "missing_trials", "order", "missing_events", "extra_events")),
        "A2": counts["in_process_equal"] == n,
        "A3": counts["batch_equal"] == n,
        "A4": not any(faults.values()),
        "A5": counts["nbest_equal"] == n and not faults["order"] and not faults["extra_events"],
    }
    result = {"trials": n, "counts": dict(counts), "faults": dict(faults), "checks": checks,
              "budget_ms": BUDGET_MS, "samples": len(delays), "median_ms": None, "p95_ms": None,
              "p95_below_budget": None, "valid": False}
    if all(checks.values()) and len(delays) == n and all(math.isfinite(ms) and ms >= 0 for ms in delays):
        p95 = statistics.quantiles(delays, n=100, method="inclusive")[94] if n > 1 else delays[0]
        result.update(median_ms=statistics.median(delays), p95_ms=p95,
                      p95_below_budget=p95 < BUDGET_MS, valid=True)
    return result


def check_peer(source, stream_id, local_host):
    info = source.primary.info

    def short(name):
        return name.strip().casefold().split(".")[0]

    if (not short(info.hostname) or not short(local_host) or short(info.hostname) == short(local_host)
            or info.source_id != stream_id or source.primary.event_clock != "lsl"
            or not info.is_string or source.mapping.clock != "receiver"):
        raise ValueError


def execute(base, args):
    data = json.loads((args.root / "batch-ours.json").read_text(encoding="utf-8"))
    trials = data["trials"]
    if (len(trials) != TRIALS or len(set(trials)) != TRIALS
            or any(type(t) is not int or t < 0 for t in trials)):
        raise ValueError
    batch = dict(zip(trials, data["decisions"], strict=True))
    files = {t: list(base.iter_events(args.root / "streams" / "hyp-ours" / f"trial-{t:04d}.jsonl"))
             for t in trials}
    for events in files.values():
        duration(events)
    groups = base.days(trials, files)
    if args.role == "receive":
        cfg = base.FrozenTrustConfig.load(base.CONFIG)
        expected = reference(base.make_layer(cfg), groups, files)
        layer = base.make_layer(cfg)
    counts, faults, delays = Counter(), Counter(), []
    adapter = base.L
    for k, (sid, day) in enumerate(groups.items()):
        name = f"paced-{args.run_id}-{k}"
        if args.role == "send":
            out = adapter.NTSOutlet(files[day[0]][0], name=name, source_id=name, frames=False)
            try:
                send_day(out, day, files, base.pylsl.local_clock, time.sleep, args.timeout)
            finally:
                out.close()
        else:
            stream_id = name + ".events"
            mapping = adapter.LSLMapping(clock="receiver", clock_refresh_s=0.0,
                                         time_correction_timeout_s=1.0, open_timeout_s=2.0)
            source = adapter.open_source(source_id=stream_id, events="none",
                                         mapping=mapping, timeout=args.timeout)
            try:
                check_peer(source, stream_id, socket.gethostname())
                receive_day(source, adapter.LSLTrustRunner, layer, sid, day, files, expected, batch,
                            base.batch_equal, counts, faults, delays, args.timeout)
            finally:
                source.close()
            if faults["timeout"] or faults["lost"]:
                break
    if args.role == "send":
        return {"sent_trials": len(trials), "sessions": len(groups)}
    return report(len(trials), counts, faults, delays)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("send", "receive"))
    parser.add_argument("--root", type=Path, required=True, help="local M4-06 derived directory")
    parser.add_argument("--run-id", required=True, help="fresh shared random hexadecimal identifier")
    parser.add_argument("--timeout", type=float, default=30.0, help="setup and per-day grace seconds")
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{16,64}", args.run_id) or not 5 <= args.timeout <= 300:
        parser.error("expected 16-64 lowercase hex characters and a timeout of 5-300 seconds")
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import run as base

        result = execute(base, args)
        print(json.dumps(result, allow_nan=False, sort_keys=True))
        return 0 if args.role == "send" or result["valid"] and result["p95_below_budget"] else 1
    except Exception:
        print('{"valid":false,"error":"setup, input or transport failure"}', file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
