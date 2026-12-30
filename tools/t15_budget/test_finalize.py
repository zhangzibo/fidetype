"""Generated short-run evidence only. No trainer, private files or live clock."""
from datetime import datetime, timedelta
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.t15_budget import finalize as m


START = 123456789
NS = 10**9
DEADLINE = START + 108000 * NS


@pytest.fixture(scope="module")
def pair():
    return m.schedule._generated(*m.schedule._recipe())


def pins(pair):
    return tuple(sha256(x).hexdigest() for x in pair)


def poll(data, offset=0, now=DEADLINE - 1, **extra):
    return dict(now_ns=now, offset=offset, data=data, receipt_ok=True, watchdog_stop=False) | extra


def finish(pair, **changes):
    args = dict(start_ns=START, pins=pins(pair), polls=(poll(pair[0], exit_code=0),))
    return m.finalize(*pair, **(args | changes))


def test_drained_replay_and_last_not_minimum(pair, monkeypatch):
    for name in ("inputs", "analyse"):
        monkeypatch.setattr(m.c, name, lambda *a: pytest.fail("run access"))
    log, metrics = pair
    cut = log.index(b" best ") + 2
    polls = (poll(b"", now=START), poll(log[:cut], now=START + 3000 * NS),
             poll(log[cut:], cut), poll(b"", len(log), exit_code=0))
    result = finish(pair, polls=polls)
    assert result["scope"] == "generated only"
    assert result["baseline"] == dict(elapsed_s=152921, paused_s=6226, active_s=146695)
    assert result["short"] == dict(elapsed_s=57520, paused_s=0, active_s=57520)
    b = m.c.b
    original = b.pinned(b.BASE / "results/val_select_curve.jsonl", m.c.CURVE)
    assert result["comparison"] == b.compare(original, metrics, dict(
        recipe=b.recipe(57500), metrics_sha256=pins(pair)[1], original_wall_s=146695, short_wall_s=57520))
    points = result["comparison"]["short"]
    assert [r["step"] for r in points] == [14375, 28750, 43125, 57500]
    assert [r["per"] for r in points] == [.125, .125, .125, .25]
    assert result["decision"] == dict(per_pass=False, time_pass=True, exploratory_steps=115000)
    assert result["final_applied_lr"] == 0.00010000000378738038
    assert result["final_logged_lr"] == .0001 and not result["applied_minimum_met"]
    public = json.dumps(result, allow_nan=False)
    assert all(s not in public for s in (*pins(pair), m.c.NEW, "train_loss", "val_loss"))


@pytest.mark.parametrize("seconds,worse", [(88017, False), (88018, False), (88017, True)])
def test_unrounded_thresholds(pair, seconds, worse):
    log, metrics = pair
    b = m.c.b
    raw = b.pinned(b.BASE / "results/val_select_curve.jsonl", m.c.CURVE)
    limit = m.c.parse(raw.splitlines()[-1])["score"] + .003
    final = math.nextafter(limit, math.inf) if worse else limit
    lines, records = log.splitlines(), []
    for i, line in enumerate(lines):
        if b" best " in line:
            row = m.c.parse(line[20:].partition(b" best ")[0])
            per = final if row["step"] == b.SHORT else .1
            row.update(score=per, val_per={"0": per})
            records.append(json.dumps(row).encode())
            lines[i] = line[:20] + records[-1] + b" best 0.1000@2875"
    end = datetime(2000, 1, 1) + timedelta(seconds=seconds)
    lines[-1] = f"{end} done".encode()
    altered = tuple(b"\r\n".join(rows) + b"\r\n" for rows in (lines, records))
    decision = finish(altered)["decision"]
    assert decision == dict(per_pass=not worse, time_pass=seconds <= 88017,
                            exploratory_steps=115000 if worse or seconds > 88017 else 57500)


@pytest.mark.parametrize("change", [
    dict(receipt_ok=False), dict(watchdog_stop=True), dict(fault=True), dict(exit_code=3),
    dict(exit_code=None), dict(offset=1), dict(now_ns=DEADLINE), dict(now_ns=START - 1),
    dict(now_ns=START + 57519 * NS), dict(exit_code=False),
])
def test_requires_clean_timely_exit(pair, change):
    with pytest.raises(ValueError):
        finish(pair, polls=(poll(pair[0], exit_code=0) | change,))


def test_deadline_includes_drain_and_faults_latch(pair):
    log, _ = pair
    drained = poll(b"", len(log), exit_code=0)
    for polls in ((), (poll(log), drained | dict(now_ns=DEADLINE)),
                  (poll(log), drained, drained), (poll(b"", fault=True), poll(log, exit_code=0)),
                  (poll(log), drained | dict(now_ns=DEADLINE - 2))):
        with pytest.raises(ValueError):
            finish(pair, polls=polls)


@pytest.mark.parametrize("rate,earliest_ns", [(b"1.0", 99_950_000_000), (b"0.99", 99 * NS + 1)])
def test_delivery_bound_includes_first_byte_of_partial_line(pair, rate, earliest_ns):
    # The 99 s stamp bound alone is attainable only with a faster first window.
    pair = pair[0].replace(b'"s_per_step": 1.0', b'"s_per_step": ' + rate, 1), pair[1]
    log, _ = pair
    cut = log.index(b"\n") + 2
    first = poll(log[:cut], now=START + earliest_ns - 1)
    rest = poll(log[cut:], cut, exit_code=0)
    with pytest.raises(ValueError):
        finish(pair, polls=(first, rest))
    assert finish(pair, polls=(first | dict(now_ns=first["now_ns"] + 1), rest))


@pytest.mark.parametrize("through,too_early,minimum", [
    (b'"step": 500,', 499_400_000_000, 499_750_000_000),  # 500 * (1.000 - .0005)
    (b'"step": 2875,', 2875_500_000_000, 2875_550_000_000),  # .799 h - 1.8 s + .95 s
])
def test_batched_poll_must_cover_cumulative_work(pair, through, too_early, minimum):
    log, _ = pair
    cut = log.index(b"\n", log.index(through)) + 1
    rest = poll(log[cut:], cut, exit_code=0)
    for elapsed in (too_early, minimum - 1):
        with pytest.raises(ValueError):
            finish(pair, polls=(poll(log[:cut], now=START + elapsed), rest))
    assert finish(pair, polls=(poll(log[:cut], now=START + minimum), rest))


def test_validation_is_inside_progress_window(pair):
    # Add 20 seconds to the first evaluation and its enclosing 2800-2900
    # progress window. All later stamps shift by 20 seconds just once.
    log, metrics = pair
    lines = log.splitlines(keepends=True)
    first = next(i for i, line in enumerate(lines) if b" best " in line)
    for i in range(first, len(lines)):
        stamp = datetime.fromisoformat(lines[i][:19].decode()) + timedelta(seconds=20)
        lines[i] = str(stamp).encode() + lines[i][19:]
    lines[first + 1] = lines[first + 1].replace(b'"s_per_step": 1.01', b'"s_per_step": 1.21')
    assert b'"s_per_step": 1.21' in lines[first + 1]
    changed = tuple(x.replace(b'"eval_sec": 1.0', b'"eval_sec": 21.0', 1)
                    for x in (b"".join(lines), metrics))
    assert finish(changed)["short"]["active_s"] == 57540


@pytest.mark.parametrize("index", [0, 3, 18, 19])
def test_long_evaluation_needs_room_only_in_next_progress_record(pair, index):
    log, metrics = pair
    lines = log.splitlines(keepends=True)
    raw = metrics.splitlines()[index]
    pos = next(i for i, line in enumerate(lines) if raw in line)
    # Move this and all subsequent stamps together. Wall time alone fits.
    for i in range(pos, len(lines)):
        stamp = datetime.fromisoformat(lines[i][:19].decode()) + timedelta(seconds=120)
        lines[i] = str(stamp).encode() + lines[i][19:]
    longer = raw.replace(b'"eval_sec": 1.0', b'"eval_sec": 121.0')
    lines[pos] = lines[pos].replace(raw, longer)
    metrics = metrics.replace(raw, longer)
    if index != 19:
        # 120.95 s cannot fit in 101.05 s. At step 11500 the previous
        # progress line has the very same step but predates this evaluation.
        with pytest.raises(ValueError):
            finish((b"".join(lines), metrics))
        assert b'"s_per_step": 1.01' in lines[pos + 1]
        lines[pos + 1] = lines[pos + 1].replace(b'"s_per_step": 1.01', b'"s_per_step": 2.21')
    assert finish((b"".join(lines), metrics))["short"]["active_s"] == 57640


def test_all_enclosed_evaluations_reduce_training_capacity(pair):
    log, metrics = pair
    # 57497.75 s fits training alone (57497.4), but the first 19
    # evaluations also consume at least 19 * .95 = 18.05 seconds.
    log = log.replace(b'"s_per_step": 1.0}', b'"s_per_step": 0.999}', 500)
    assert log.count(b'"s_per_step": 0.999}') == 500
    with pytest.raises(ValueError):
        finish((log, metrics))


def test_interior_interval_cannot_borrow_spare_time_from_earlier_windows(pair):
    log, metrics = pair
    # Steps 11500..23000 span four validation intervals. The counters
    # require 11498.4 s after rounding. Capacity after four evaluations
    # is 11505.95 s. Take away 7.5 then 7.6 s, leaving all prefixes feasible.
    cut = log.index(b'"step": 14500, "train_loss"')

    def reduced(count):
        tail = log[cut:].replace(b'"s_per_step": 1.0}', b'"s_per_step": 0.999}', count)
        return log[:cut] + tail, metrics

    assert finish(reduced(75))
    with pytest.raises(ValueError):
        finish(reduced(76))


def test_partial_window_ends_at_validation_not_next_progress(pair):
    # Only 76.05 s of training can fit from the 2800 stamp through
    # validation at step 2875. The rest of the window comes too late.
    log, metrics = pair
    for count in (14, 15):
        changed = log.replace(b'"s_per_step": 1.0}', b'"s_per_step": 0.998}', count)
        if count == 14:  # 2801.4 - 2.8 + 76.05 >= 2874.6
            assert finish((changed, metrics))
        else:
            with pytest.raises(ValueError):
                finish((changed, metrics))


def test_final_log_must_be_observed_in_full_even_after_repinning(pair):
    log, metrics = pair
    other = log.replace(b'"train_loss": 1.0', b'"train_loss": 2.0', 1)
    assert other != log and len(other) == len(log)
    for final in (other, log + b"\n", log[:-1]):
        with pytest.raises(ValueError):
            finish((final, metrics), polls=(poll(log, exit_code=0),))


def test_pins_and_immutable_bytes(pair):
    a, b = pins(pair)
    for invalid in ((), (a,), (b, a), (a, a), (b, b), (a, b, a), [a, b]):
        with pytest.raises(ValueError):
            finish(pair, pins=invalid)
    for i in range(2):
        changed = list(pair)
        changed[i] = bytearray(pair[i])
        with pytest.raises(ValueError):
            finish(changed)


def test_historical_curve_pin_required(pair, monkeypatch):
    monkeypatch.setattr(m.c, "CURVE", "0" * 40)
    with pytest.raises(ValueError):
        finish(pair)


@pytest.mark.parametrize("change", [
    lambda s: s.replace(b": ", b":  ", 1), lambda s: s.rstrip(),
    lambda s: s.replace(b"\n", b"\r\n"), lambda s: s + s,
    lambda s: s.replace(b'"score": 0.25', b'"score": 0.250'),
])
def test_exact_metric_bytes_even_if_repinned(pair, change):
    log, metrics = pair
    with pytest.raises(ValueError):
        finish((log, change(metrics)))


@pytest.mark.parametrize("before,after", [
    (b"val_select=722", b"val_select=721"), (b"best 0.1250", b"best 0.2500"),
    (b'"train_loss": 1.0', b'"train_loss": NaN'), (b'"s_per_step": 1.0', b'"s_per_step": 2.0'),
    (b'"lr": 0.0001,', b'"lr": 0.00010000000000001,'),
    (b"00:01:40", b"00:00:01"), (b"done\n", b"done"), (b"done\n", b"done\nextra\n"),
    (b'"eval_sec": 1.0', b'"eval_sec": 500.0'),
])
def test_bad_schedule_or_timing_even_with_matching_pins(pair, before, after):
    assert before in pair[0]
    with pytest.raises(ValueError):
        finish(tuple(x.replace(before, after, 1) for x in pair))


def test_early_hours_cannot_borrow_future_time(pair):
    log, metrics = pair
    row = m.c.parse(metrics.splitlines()[0])
    before = json.dumps(row).encode()
    after = json.dumps(dict(row, train_hours=1.)).encode()
    with pytest.raises(ValueError):
        finish((log.replace(before, after), metrics.replace(before, after)))


def test_later_training_cannot_borrow_time_before_first_validation(pair):
    # First to second stamp is 2876 s. Even granting 1.8 s at both
    # endpoints, .789 -> 1.597 h plus .95 s evaluation needs 2906.15 s.
    before = b'"train_hours": 0.799'
    assert all(before in x for x in pair)
    for hours in (b"0.789", b"0.797"):
        with pytest.raises(ValueError):
            finish(tuple(x.replace(before, b'"train_hours": ' + hours, 1) for x in pair))
    # Both rounding allowances matter here, and the first eval is already over.
    assert finish(tuple(x.replace(before, b'"train_hours": 0.798', 1) for x in pair))
