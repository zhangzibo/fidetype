"""Private consistency check for closed generated Batch replay launches only.

In fresh(pins, launch) wrap record as (pins.name, launch, row) and retain
observe(row) separately, both in callback order across retries. Pass immutable
tuples of these records and snapshots, the Batch read_clock() and
read_checkpoints() pairs, and an independently retained ordered manifest of
(name, launch, attempt_id) triples. Never reconstruct the manifest from the
logs under check. The caller authenticates completeness (including crashes),
checkpoint retention, selected LR, device and common study identity.

An interrupted fit may have an untimed tail. Missing writes, including either
terminal copy, require external review. Only a retained checkpoint advances
the session on retry. No time credit, fit verification, public report or
permission to resume. S7 tuning is outside this replay check.
"""
from itertools import groupby
import math
import re
from statistics import median

if __package__:
    from . import budget, schedule, stage2 as s, timing
else:
    import budget
    import schedule
    import stage2 as s
    import timing


_STOP = ("error", "paused")
_SKIP = ("empty", "inherited_broken")


def _require(ok):
    s.require(ok, "incomplete or inconsistent private fit diagnostics")


def _snapshot(row, info, status, device):
    """Check the native timing.Attempt schema, including abandoned tails."""
    _require(type(row) is dict and row.keys() == info.keys() | {
        "device", "status", "completed_steps", "timed_steps", "windows", "mean_loss", "s_per_step_median"})
    _require(all(type(row[k]) is type(v) and row[k] == v for k, v in info.items())
             and all(type(x) is int for x in row["seed"]) and type(row["status"]) is str and row["status"] == status)
    steps, width = info["requested_steps"], timing.FIT_WINDOW
    done, timed, windows = row["completed_steps"], row["timed_steps"], row["windows"]
    _require(type(done) is type(timed) is int and 0 <= timed <= done <= steps and type(windows) is list)
    if status in _SKIP or status == "starting":
        _require(row["device"] is None and done == 0)
    else:
        _require(row["device"] == device or (status in _STOP and not done and row["device"] is None))
    loss = row["mean_loss"]
    _require((type(loss) is float and math.isfinite(loss) and loss >= 0) if done else loss is None)
    rates, end = [], 0
    for w in windows:
        _require(type(w) is dict and w.keys() == {"end_step", "steps", "s_per_step"})
        count = min(width, steps - end)
        end += count
        rate = w["s_per_step"]
        _require(count > 0 and type(w["end_step"]) is type(w["steps"]) is int
                 and w["end_step"] == end and w["steps"] == count
                 and type(rate) is float and math.isfinite(rate) and rate >= 0)
        rates.append(rate)
    mid = row["s_per_step_median"]
    _require(end == timed and (type(mid) is float and math.isfinite(mid) and mid == median(rates[1:] or rates)
                               if rates else mid is None))
    # A failed synchronization can lose the just-completed boundary.
    _require(done == timed or done < min(steps, timed + width)
             or (status in _STOP and done == min(steps, timed + width)))
    if status == "done":
        _require(done == timed == steps)


def _attempt(row, seen, uid, name, day, night, lr, device):
    status = row["status"]
    _require(status in (*_STOP, *_SKIP, "done", "broken") and 8 <= day <= 23)
    info = dict(attempt_id=uid, mode="nightly" if night else "day", day_index=day,
                seed=(int(name[-1]), day, 0, 2 if night else 1), lr=lr,
                requested_steps=150 if night else 100, window_steps=timing.FIT_WINDOW,
                gru_backend="native", feed="sync")
    _snapshot(row, info, status, device)
    _require(len(seen) == (1 if status in _SKIP else len(row["windows"]) + 2))
    _snapshot(seen[-1], info, status, device)
    _require(seen[-1] == row)
    if status not in _SKIP:
        _snapshot(seen[0], info, "starting", device)
        for i, snap in enumerate(seen[1:-1], 1):
            _snapshot(snap, info, "running", device)
            _require(snap["windows"] == row["windows"][:i]
                     and snap["completed_steps"] == snap["timed_steps"]
                     and (snap["completed_steps"] != row["completed_steps"] or snap["mean_loss"] == row["mean_loss"]))
        # Only completed steps enter np.mean, including an untimed tail.
        # Allow float64 summation and mean roundoff in both prefixes.
        previous = 0.
        for snap in seen[1:]:
            n = snap["completed_steps"]
            total = snap["mean_loss"] * n if n else 0.
            _require(math.isfinite(total) and (total >= previous or math.isclose(
                total, previous, rel_tol=2 * (n + 2) * math.ulp(1.), abs_tol=n * math.ulp(0.))))
            previous = max(previous, total)
    return status


def _launches(events, receipts):
    """Yield each Job start with its first day, retained days and completed day ticks."""
    saved, day = 0, 8
    for launch, group in groupby(events, key=lambda e: e.launch):
        lane = list(group)
        starts = [e for e in lane if e.action == "start" and e.part not in budget.PREP]
        if not starts:
            continue
        _require(len(starts) == 1)
        start = starts[0]
        finish = next((e for e in lane if e.action == "finish" and e.part == start.part), None)
        end = finish or lane[-1]
        ticks = [e.seq for e in lane if e.action == "tick" and start.seq < e.seq < end.seq]
        first = day
        while saved < len(receipts) and receipts[saved].launch == launch:
            cp = receipts[saved]
            _require(type(cp) is schedule.Checkpoint and cp.name == start.part and cp.day == day
                     and cp.tick == ticks[day - first])
            day += 1
            saved += 1
        # A failed publication can leave one tick without a retained day.
        kept = day - first
        _require((len(ticks) == kept or (not finish and len(ticks) == kept + 1 and day < 24))
                 and (day == 24 if finish else end.action == "interrupt"))
        yield launch, start.part, first, kept, len(ticks)
        if finish:
            day = 8
    _require(saved == len(receipts))


def check(records, observations, *, attempts, clock, checkpoints, entry, config, lr, device="cpu"):
    """Raise ValueError on disagreement. Return nothing, even for a complete grid."""
    try:
        events, count = clock
        receipts, n = checkpoints
        state = budget.reconcile(entry, config, events, expected_events=count)
        _require(state.open_launch is None and type(lr) is float and lr in s.LR
                 and type(device) is str and re.fullmatch(r"cpu|cuda:[0-9]+", device)
                 and type(n) is int and type(receipts) is tuple and len(receipts) == n
                 and all(type(x) is tuple for x in (attempts, records, observations))
                 and len(records) == len(attempts))
        groups = groupby(observations, key=lambda r: r["attempt_id"])
        ids = set()
        pos = 0
        inherited = retained_pool = False
        for launch, name, first, kept, ticks in _launches(events, receipts):
            if first == 8:
                inherited = retained_pool = False
            if name.startswith("F-"):
                continue
            i = 0
            while pos < len(records) and records[pos][1] == launch:
                arm, number, row = records[pos]
                uid = row["attempt_id"]
                _require(type(number) is int and arm == name and type(uid) is str
                         and re.fullmatch("[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}", uid) and uid not in ids
                         and attempts[pos] == (name, launch, uid) and type(attempts[pos][1]) is int)
                ids.add(uid)
                observed_id, snapshots = next(groups)
                _require(observed_id == uid)
                night = i % 2
                status = _attempt(row, tuple(snapshots), uid, name, first + i//2, night, lr, device)
                _require((status == "inherited_broken") == (not night and inherited))
                if not night:
                    # SH permutes A before filtering. A usable swapped pair
                    # need not yield any usable original pair for the pool.
                    day_added = not name.startswith("SH-") and status in ("done", "broken")
                else:
                    # Even after nightly SH permutation the longest eligible
                    # input fits any target from the prefiltered pool.
                    _require(status != "empty" or not (retained_pool or day_added))
                    if i < 2 * kept:
                        retained_pool = status != "empty"
                        inherited = status == "broken"
                pos += 1
                i += 1
                if status in _STOP:
                    _require(i > 2 * ticks)
                    break
            # At most one extra day can have started without a retained checkpoint.
            _require(2 * ticks <= i <= 2 * (kept + 1))
        _require(pos == len(records) and next(groups, None) is None)
    except (AttributeError, IndexError, KeyError, StopIteration, TypeError):
        raise ValueError("incomplete or inconsistent private fit diagnostics") from None
