"""Simulated clocks and invented aggregate log bytes only."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.t15_budget import compare, schedule, supervisor as s


START = 123456789
LIMIT = START + 108000 * 10**9


@pytest.fixture(scope="module")
def log():
    return schedule._generated(*schedule._recipe())[0]


@pytest.fixture
def watch():
    return s.Supervisor(START, recipe=compare.b.recipe(57500))


def poll(watch, data=b"", now=START, **events):
    flags = dict(receipt_ok=True, watchdog_stop=False, offset=watch.offset)
    return watch.poll(now, data=data, **(flags | events))


def test_fragmented_windows_log_and_clean_exit(log, watch):
    wire = log.replace(b"\n", b"\r\n")
    header, rest = wire.split(b"\n", 1)
    assert poll(watch, header) == "waiting"
    assert poll(watch, b"\n") == "running"
    rest = rest[:-1]
    for offset in range(0, len(rest), 127):
        assert poll(watch, rest[offset:offset + 127]) == "running"
    assert poll(watch, b"\n") == "draining"
    assert watch.offset == len(wire)
    assert poll(watch, now=LIMIT - 1, exit_code=0) == "complete"
    assert watch.reason is None


def test_whole_log_in_last_read(log, watch):
    assert poll(watch, log, now=LIMIT - 1, exit_code=0) == "complete"


@pytest.mark.parametrize("prefix", ["silent", "partial", "started", "draining"])
def test_deadline_without_new_bytes(log, watch, prefix):
    header = log.splitlines(keepends=True)[0]
    data = dict(silent=b"", partial=header[:-1], started=header, draining=log)[prefix]
    assert poll(watch, data, now=LIMIT - 1) != "stop"
    assert poll(watch, now=LIMIT) == "stop"
    assert watch.reason == "timeout"
    assert poll(watch, log, now=LIMIT + 1, exit_code=0) == "stop"


def test_done_does_not_override_deadline(log, watch):
    assert poll(watch, log, now=LIMIT, exit_code=0) == "stop"
    assert watch.reason == "timeout"


@pytest.mark.parametrize("now", [True, -1, START - 1, 1.0, float("nan")])
def test_bad_clock(watch, now):
    assert poll(watch, now=now) == "stop"
    assert watch.reason == "clock"


def test_clock_reversal_during_silence(watch):
    assert poll(watch, now=START + 5) == "waiting"
    assert poll(watch, now=START + 4) == "stop"


@pytest.mark.parametrize("start", [False, -1, None, 0.5])
def test_invalid_anchor(start):
    with pytest.raises(ValueError):
        s.Supervisor(start, recipe=compare.b.recipe(57500))


def test_wrong_recipe():
    with pytest.raises(ValueError):
        s.Supervisor(START, recipe=compare.b.recipe(115000))


@pytest.mark.parametrize("event", [dict(receipt_ok=False), dict(receipt_ok=1), dict(watchdog_stop=True),
                                   dict(fault=True), dict(fault=None), dict(exit_code=3), dict(exit_code=False)])
def test_external_stop_latches_even_with_done(watch, log, event):
    assert poll(watch, log, **event) == "stop"
    reason = watch.reason
    assert poll(watch, log, exit_code=0) == "stop" and watch.reason == reason


@pytest.mark.parametrize("step", [0, 99, 57499])
def test_actual_warning_split_across_reads(watch, log, step):
    header = log.splitlines(keepends=True)[0]
    prefix = b"2000-01-01 00:00:01 non-finite loss at "
    assert poll(watch, header + prefix) == "running"
    assert poll(watch, f"step {step}\n".encode() + log[len(header):]) == "stop"
    assert watch.reason == "nonfinite loss"
    assert poll(watch) == "stop"


def test_warning_without_newline(watch, log):
    assert poll(watch, log.splitlines(keepends=True)[0]
                + b"2000-01-01 00:00:01 non-finite loss at step 10") == "stop"
    assert watch.reason == "nonfinite loss"


@pytest.mark.parametrize("field", [b"train_loss", b"s_per_step", b"lr", b"score", b"eval_sec",
                                  b"train_hours", b"fraction", b"val_loss", b"val_per"])
def test_nonfinite_before_completion(watch, log, field):
    marker = b'"' + field + b'": '
    if field.startswith(b"val_"):
        marker += b'{"0": '
    start = log.index(marker) + len(marker)
    end = min(log.index(b",", start), log.index(b"}", start))
    token = [b"NaN", b"Infinity", b"-Infinity", b"1e999"][len(field) % 4]
    assert poll(watch, log[:start] + token[:1]) == "running"
    assert poll(watch, token[1:] + log[end:log.index(b"\n", end) + 1]) == "stop"


@pytest.mark.parametrize("change", ["missing_start", "restart", "wrong_name", "time", "missing_progress",
                                    "premature_done", "end_twice", "pause", "trailing", "utf8", "duplicate",
                                    "extra", "empty", "suffix", "missing_validation", "order"])
def test_invalid_log(watch, log, change):
    lines = log.splitlines(keepends=True)
    if change == "order":
        lines[-3], lines[-2] = lines[-2], lines[-3]
    elif change == "missing_validation":
        del lines[-2]
    else:
        old, new = {
            "missing_start": (lines[0], b""),
            "restart": (lines[0], lines[0] * 2),
            "wrong_name": (b"-p1576-short", b"-other"),
            "time": (b"00:01:40", b"00:00:0x"),
            "missing_progress": (lines[1], b""),
            "premature_done": (lines[1], lines[-1]),
            "end_twice": (lines[-1], lines[-1] * 2),
            "pause": (lines[1], b"2000-01-01 00:00:01 pause at step 1: latest.pt written\n"),
            "trailing": (lines[-1], lines[-1] + b"x"),
            "utf8": (b"start", b"\xff"),
            "duplicate": (b'"step": 100,', b'"step": 100, "step": 100,'),
            "extra": (b'"step": 100,', b'"step": 100, "extra": 1,'),
            "empty": (lines[1], b"\n"),
            "suffix": (b"best 0.1250", b"best 0.2500"),
        }[change]
        assert old in log
        lines = [log.replace(old, new, 1)]
    assert poll(watch, b"".join(lines)) == "stop"


@pytest.mark.parametrize("cut", [0, 15, -1, -3, -45])
def test_truncated_eof_not_completion(log, watch, cut):
    assert poll(watch, log[:cut], exit_code=0) == "stop"
    assert watch.reason == "incomplete log"


@pytest.mark.parametrize("offset", [0, 11, -1, True, 10.0])
def test_exact_byte_cursor(log, watch, offset):
    assert poll(watch, log[:10]) == "waiting"
    assert poll(watch, log[10:], offset=offset) == "stop"
    assert poll(watch, log[10:], exit_code=0) == "stop"


def test_invalid_note_and_stale_header(log, watch):
    header = log.splitlines(keepends=True)[0]
    bad = header.replace(b'"total_steps": 57500', b'"total_steps": 57500, "bad_note": Infinity')
    assert bad != header and poll(watch, bad) == "stop"
    assert poll(watch, header) == "stop"


@pytest.mark.parametrize("data", [None, "text", bytearray(), b"x" * 2_000_001],
                         ids=["missing", "text", "mutable", "oversize"])
def test_invalid_bytes(watch, data):
    assert poll(watch, data) == "stop"
    assert watch.reason == "invalid stream"


def test_fault_during_silence(log, watch):
    assert poll(watch, log.splitlines(keepends=True)[0]) == "running"
    assert poll(watch, fault=True) == "stop"
    assert poll(watch, log, exit_code=0) == "stop"


@pytest.mark.parametrize("token", [b"NaN", b"Infinity", b"-Infinity", b"1e999"])
@pytest.mark.parametrize("ending", [b"", b"\r"])
def test_validation_loss_before_newline(watch, log, token, ending):
    prefix, rest = log.split(b'"val_loss": {"0": ', 1)
    assert b'"step": 2875,' in prefix and rest.startswith(b"1.0}")
    line = rest[3:rest.index(b"\n")] + ending
    assert poll(watch, prefix + b'"val_loss": {"0": ' + token[:1]) == "running"
    assert poll(watch, token[1:] + line) == "stop"
    assert poll(watch, now=LIMIT - 1) == "stop"
    assert poll(watch, b"\n", now=LIMIT - 1) == "stop"


@pytest.mark.parametrize("field", [b'"train_loss": ', b'"val_loss": {"0": '])
def test_stop_at_first_complete_nonfinite_token(watch, log, field):
    start = log.index(field) + len(field)
    assert poll(watch, log[:start] + b"-Infinit") == "running"
    assert poll(watch, b"y") == "stop"


def test_quoted_tokens_in_fragmented_log(watch, log):
    header, rest = log.split(b"\n", 1)
    note = br', "extra_note": "NaN, \"Infinity\", -Infinity, 1e999"}'
    assert poll(watch, header[:-1] + note + b"\r") == "waiting"
    assert poll(watch, b"\n" + rest, exit_code=0) == "complete"


def test_string_is_not_numeric_evidence(watch, log):
    header = log.splitlines(keepends=True)[0]
    partial = br'2000-01-01 00:00:01 {"message": "\"loss\": NaN, Infinity, -Infinity"'
    assert poll(watch, header + partial) == "running"
    assert poll(watch, b"}\n") == "stop"  # unknown record once complete
