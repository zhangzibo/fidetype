"""Generated P15-76 terminal check. No run-directory access or launch path.

finalize(log, metrics, pins=(log_sha256, metrics_sha256), start_ns=anchor,
         polls=tuple_of_dicts) replays the actual Supervisor.poll arguments,
including the byte chunks, silent polls and drained exit. The caller must
independently retain the complete transcript, freeze both digests before
analysis and bind everything to one attempt. A poll transcript cannot prove
custody, device, inputs, clock stability, UTC offset or timely intervention.

Reject incomplete evidence with ValueError and no recommendation. The
historical comparison uses the pinned Git curve and plan.md wall figures,
without re-verifying a private historical log. The decision is illustrative
only. Clarify the logged versus applied LR endpoint before registration.
"""
from datetime import datetime
from decimal import Decimal
from hashlib import sha256

from . import compare as c, schedule, supervisor


def _drained(log, polls, start_ns, recipe):
    watch = supervisor.Supervisor(start_ns, recipe=recipe)
    c.require(type(polls) is tuple)
    delivered = []
    line = 0
    for poll in polls:
        c.require(type(poll) is dict)
        offset = watch.offset
        c.require(watch.poll(**poll) != "stop")
        c.require(log[offset:watch.offset] == poll.get("data", b""))
        # Even a split line must have been logged before its first byte arrived.
        while line < watch.offset:
            delivered.append(Decimal(poll["now_ns"] - start_ns) / 10**9)
            line = log.index(b"\n", line) + 1
    c.require(watch.status == "complete" and watch.offset == len(log))
    return delivered


def _capacity(windows, counters, stride):
    """Check every pair of validation counters, including nonadjacent ones."""
    starts = [(0, 0)]  # start of run: no capacity used, no training yet
    for step, stamp, duration, lower, upper in counters:
        index, partial = divmod(step, stride)
        left, before = windows[index]
        start = stop = before
        if partial:
            # Split a window at this validation. Bound either side by both
            # the whole window's training capacity and the respective stamps
            # (one second of truncation). Evaluation precedes its log line.
            right, after = windows[index + 1]
            stop = min(after, before + stamp + 1 - left - duration)
            start = max(before, after - (right + 1 - stamp))
        for prior, high in starts:
            c.require(lower - high <= stop - prior)
        starts.append((start, upper))


def _timing(lines, delivered, stride):
    """Wall-time floors and training capacity from train.py:434-467."""
    origin = datetime.fromisoformat(lines[0][:19].decode("ascii"))
    # If the start stamp lost f seconds, each event occurs no earlier than
    # max(f + elapsed, stamped) relative to that stamp. One f fits all lines.
    low, high = 0, 1
    previous = progress = (0, 0)
    eval_total = 0
    validations = [(previous, 0, 0)]  # event bound, upper train seconds, eval floor
    windows = [(0, 0)]  # progress stamp, cumulative training capacity
    enclosed = 0
    counters = []
    for line, received in zip(lines[1:], delivered[1:], strict=True):
        stamp = int((datetime.fromisoformat(line[:19].decode("ascii")) - origin).total_seconds())
        raw, best, _ = line[20:].partition(b" best ")
        bounds = [(previous, 0)]
        if best:
            row = c.parse(raw)
            duration = max(0, Decimal(str(row["eval_sec"])) - Decimal(".05"))
            eval_total += duration
            enclosed += duration
            train = Decimal(str(row["train_hours"])) * 3600
            train_low, train_high = max(0, train - Decimal("1.8")), train + Decimal("1.8")
            counters.append((row["step"], stamp, duration, train_low, train_high))
            # Training excludes evaluations. Compare with every earlier
            # counter so only the two endpoints get rounding allowances.
            bounds = [(previous, duration)]
            for event, upper, prior in validations:
                delta = max(0, train_low - upper)
                bounds.append((event, delta + eval_total - prior))
        elif raw != b"done":
            # t_win resets after progress, not validation. Its duration
            # overlaps intervening evaluations, so take the max, never sum.
            rate = Decimal(str(c.parse(raw)["s_per_step"]))
            bounds.append((progress, max(0, rate - Decimal(".0005")) * stride))
            # Logging precedes the reset. A coincident validation therefore
            # consumes the NEXT window, and the terminal one only costs wall time.
            room = (rate + Decimal(".0005")) * stride - enclosed
            c.require(room >= 0)
            windows.append((stamp, windows[-1][1] + room))
            enclosed = 0
        elapsed = max(event[0] + dt for event, dt in bounds)
        stamped = max(stamp, max(event[1] + dt for event, dt in bounds))
        low = max(low, stamped - received)
        high = min(high, stamp + 1 - elapsed)
        c.require(elapsed <= received and stamped < stamp + 1 and low < high)
        previous = elapsed, stamped
        if best:
            validations.append((previous, train_high, eval_total))
        elif raw != b"done":
            progress = previous

    _capacity(windows, counters, stride)


def _curve(log, metrics, delivered, stride):
    # The pinned writer emits the same json.dumps(rec) and line ending
    # to both files. Parsed JSON equality alone permits different bytes.
    newline = b"\r\n" if log.endswith(b"\r\n") else b"\n"
    lines = log.split(newline)
    c.require(not lines[-1] and all(b"\r" not in x and b"\n" not in x for x in lines))
    records = [line[20:].partition(b" best ")[0] for line in lines
               if line[20:21] == b"{" and b" best " in line]
    c.require(len(records) == 20 and metrics == newline.join(records) + newline)
    _timing(lines[:-1], delivered, stride)
    return c.parse(lines[-4][20:])["lr"], c.parse(records[-1])["lr"]


def finalize(log, metrics, *, pins, start_ns, polls):
    """Return aggregate comparisons on success. Never substitute the best PER."""
    try:
        c.require(type(pins) is tuple and len(pins) == 2)
        for raw, pin in zip((log, metrics), pins):
            c.require(type(raw) is bytes and 0 < len(raw) <= 2_000_000
                      and type(pin) is str and sha256(raw).hexdigest() == pin)
        recipe = c.b.recipe(c.b.SHORT)
        delivered = _drained(log, polls, start_ns, recipe)
        progress_lr, validation_lr = _curve(log, metrics, delivered, recipe["train"]["log_every"])
        short = c.duration(log, metrics, c.b.SHORT)
        facts = schedule.check()
        c.require(progress_lr == validation_lr == facts["final_logged_lr"])
        original = c.b.pinned(c.b.BASE / "results/val_select_curve.jsonl", c.CURVE)
        baseline = dict(elapsed_s=152921, paused_s=6226, active_s=152921 - 6226)
        comparison = c.b.compare(original, metrics, dict(
            recipe=recipe, metrics_sha256=pins[1], original_wall_s=baseline["active_s"],
            short_wall_s=short["active_s"]))
        return dict(scope="generated only", baseline=baseline, short=short,
                    comparison=comparison, decision=c.decision(comparison),
                    final_applied_lr=facts["final_applied_lr"], final_logged_lr=facts["final_logged_lr"],
                    applied_minimum_met=facts["applied_minimum_met"])
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError, RecursionError, OSError):
        raise ValueError("incomplete or inconsistent terminal evidence") from None
