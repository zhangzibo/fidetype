"""Invented clock ticks, memory high-water marks and crash histories only."""
from pathlib import Path
import sys
import traceback

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import toronto_budget as b

STUDY = "a" * 64
HOUR = 3600 * 10**9
GIB = 1024**3


class Meter:
    def __init__(self, history=(), start=500):
        self.history, self.start = history, start
        self.pin = b.opening_pin(STUDY, history, len(history) + 1, start)
        self.tick = b.Reading(0, start, 1)

    def read(self):
        self.tick = self.tick._replace(sequence=self.tick.sequence + 1)
        return self.tick

    def open(self, **overrides):
        config = dict(study_sha256=STUDY, history=self.history, activation=len(self.history) + 1,
                      start_ns=self.start, latest=lambda: self.pin, read=self.read, interval_ns=100)
        return b.Budget(**(config | overrides))

    def advance(self, ns, peak):
        self.tick = b.Reading(self.tick.sequence, self.tick.now_ns + ns, peak)

    def crash(self, observed, final):
        row = b.Close(len(self.history) + 1, self.start, self.pin, observed, final)
        return Meter((*self.history, row), start=10)


def test_recovery_charges_tail_once_and_keeps_highest_peak():
    first = Meter()
    first.advance(HOUR, GIB)
    a = first.open()
    assert a.guard() == b.Usage(HOUR, GIB)  # setup before first check
    second = first.crash(a.usage, b.Usage(2*HOUR, GIB + 50))
    second.advance(8, 500)
    recovery = second.open()
    assert recovery.usage == b.Usage(2*HOUR + 8, GIB + 50)
    third = second.crash(recovery.guard(), b.Usage(3*HOUR, GIB + 50))
    third.advance(HOUR - 1, 501)
    resumed = third.open()
    assert resumed.guard() == b.Usage(4*HOUR - 1, GIB + 50)
    assert resumed.checkpoint_due(0, 1)
    third.advance(1, 510)
    with pytest.raises(RuntimeError, match="exhausted"):
        resumed.after_save(0, 1)
    assert resumed.usage.active_ns == 4*HOUR
    with pytest.raises(ValueError):
        resumed.guard()


@pytest.mark.parametrize("extra", [0, 1])
@pytest.mark.parametrize("time", [False, True])
def test_cap_at_open_during_work_and_on_crash(time, extra):
    before = b.Usage(4*HOUR - 1, 2*GIB - 1)
    stop = b.Usage(4*HOUR + extra, 1) if time else b.Usage(10, 2*GIB + extra)
    m = Meter()
    m.advance(*stop)
    with pytest.raises(RuntimeError):
        m.open()
    m = Meter()
    live = m.open()
    m.advance(*before)
    assert live.guard() == before
    m.advance(1 + extra if time else 0, max(stop.peak_bytes, before.peak_bytes))
    with pytest.raises(RuntimeError):
        live.checkpoint_due(1, 0)
    with pytest.raises(ValueError):
        live.guard()
    closed = Meter().crash(b.Usage(1, 1), stop)
    with pytest.raises(RuntimeError):
        closed.open()


@pytest.mark.parametrize("bad", [
    None, (2, 501, 1), b.Reading(1, 501, 1), b.Reading(3, 501, 1),
    b.Reading(2, 499, 1), b.Reading(2, 501, 0), b.Reading(2, 501, True),
    b.Reading(2, 501., 1), b.Reading(2., 501, 1), b.Reading(2, 501, float("nan")),
])
def test_invalid_monitor_latches(bad):
    ticks = iter([b.Reading(1, 500, 1), bad, b.Reading(2, 502, 2)])
    budget = Meter().open(read=lambda: next(ticks))
    with pytest.raises(ValueError):
        budget.guard()
    with pytest.raises(ValueError):
        budget.guard()


def test_process_peak_regression_even_under_higher_prior_peak():
    m = Meter().crash(b.Usage(15, 80), b.Usage(20, 100))
    m.advance(20, 12)
    budget = m.open()
    m.advance(0, 11)
    with pytest.raises(ValueError):
        budget.guard()


@pytest.mark.parametrize("change", [
    dict(activation=2), dict(activation=True), dict(start_ns=501), dict(study_sha256="b"*64),
    dict(latest=lambda: None), dict(latest=lambda: "f"*64), dict(interval_ns=0),
    dict(interval_ns=True), dict(interval_ns=1.0), dict(history=[]),
])
def test_opening_requires_current_independent_authority(change):
    with pytest.raises(ValueError):
        Meter().open(**change)


@pytest.mark.parametrize("field", ["latest", "read"])
def test_uncertainty_is_private_and_terminal(field):
    m = Meter()
    callback = m.read if field == "read" else lambda: m.pin
    broken = False
    marker = "synthetic-private-marker"

    def check():
        if broken:
            raise OSError(marker) from RuntimeError(marker)
        return callback()

    budget = m.open(**{field: check})
    broken = True
    with pytest.raises(ValueError) as error:
        budget.guard()
    assert error.value.__cause__ is error.value.__context__ is None
    assert marker not in "".join(traceback.format_exception(error.value))
    broken = False
    with pytest.raises(ValueError):
        budget.guard()


def test_head_change_during_sample_blocks_release():
    m = Meter()

    def read():
        if m.tick.sequence:
            m.pin = "b"*64
        return m.read()

    budget = m.open(read=read)
    with pytest.raises(ValueError):
        budget.guard()


@pytest.mark.parametrize("change", [
    dict(activation=3), dict(start_ns=999), dict(opening_sha256="f"*64),
    dict(observed=b.Usage(7, 10)), dict(observed=b.Usage(20, 4)),
    dict(through_exit=b.Usage(19, 12)), dict(through_exit=b.Usage(23, 8)),
    dict(through_exit=None), dict(through_exit=b.Usage(23, False)),
    dict(through_exit=(23, 12)),
])
def test_bad_evidence_even_under_matching_latest(change):
    second = Meter().crash(b.Usage(5, 5), b.Usage(10, 8))
    third = second.crash(b.Usage(20, 10), b.Usage(23, 12))
    first, last = third.history
    with pytest.raises(ValueError):
        Meter((first, last._replace(**change))).open()


def test_missing_duplicate_reordered_fork_or_stale_attestations():
    second = Meter().crash(b.Usage(5, 5), b.Usage(10, 8))
    third = second.crash(b.Usage(20, 10), b.Usage(23, 12))
    first, last = third.history
    other = first._replace(through_exit=b.Usage(9, 8))
    for rows in ((last,), (first, first), (last, first), (other, last)):
        with pytest.raises(ValueError):
            Meter(rows).open()
    for rows in ((), (first,), (first, last._replace(through_exit=b.Usage(21, 12)))):
        with pytest.raises(ValueError):
            third.open(history=rows, activation=len(rows)+1)


def test_save_interval_and_confirmed_boundary_only():
    m = Meter()
    budget = m.open()
    m.advance(99, 11)
    assert not budget.checkpoint_due(0, 1)
    m.advance(1, 12)
    assert budget.checkpoint_due(0, 2)
    m.advance(19, 14)
    budget.after_save(0, 2)
    assert budget.usage == b.Usage(119, 14)
    m.advance(99, 15)
    assert not budget.checkpoint_due(1, 0)
    budget.after_save(1, 0)  # store forces a final save
    with pytest.raises(ValueError):
        budget.after_save(1, 0)


@pytest.mark.parametrize("action", ["missing", "mismatch", "boolean", "early"])
def test_save_fault_stops_work(action):
    m = Meter()
    budget = m.open()
    m.advance(100, 3)
    assert budget.checkpoint_due(0, 1)
    with pytest.raises(ValueError):
        if action == "missing":
            budget.guard()
        elif action == "early":
            budget.checkpoint_due(0, 2)
        else:
            budget.after_save(0, True if action == "boolean" else 2)
    with pytest.raises(ValueError):
        budget.guard()


def test_one_budget_through_both_store_roles_and_final_checks(monkeypatch):
    # Run the actual store hooks with in-memory stand-ins for disk and training.
    from tools.causal_emg import toronto_store as store

    m = Meter()
    m.advance(50, 10)
    bgt = m.open()
    saved = []

    class Memory:
        def __init__(self, root, role, *args):
            self.role = role

        def resume(self, **kwargs):
            return {}

        def checkpoint(self, done, cursor, *args):
            saved.append((self.role, done, cursor))
            m.advance(10, 20)

    def generated(*args, checkpoint_due, checkpoint, **kwargs):
        for done, cursor in ((0, 1), (0, 2), (1, 0)):
            m.advance(35, 20)
            if checkpoint_due(done, cursor):
                checkpoint(done, cursor, b"", "")

    monkeypatch.setattr(store, "_Store", Memory)
    monkeypatch.setattr(store.toronto_fit, "fit", generated)
    for role in ("signal", "clock"):
        bgt.guard()
        store.fit(None, None, None, root=None, role=role, identity_sha256=STUDY,
                  head=None, latest=None, advance=None, steps=1,
                  checkpoint_due=bgt.checkpoint_due, after_save=bgt.after_save)
        bgt.guard()
    assert saved == [("signal", 0, 2), ("signal", 1, 0), ("clock", 1, 0)]
    assert bgt.usage == b.Usage(290, 20)
    m.advance(4*HOUR - 291, 30)
    assert bgt.guard() == b.Usage(4*HOUR - 1, 30)
    m.advance(1, 31)
    with pytest.raises(RuntimeError):
        bgt.guard()


def test_memory_cap_during_publication():
    m = Meter()
    budget = m.open()
    m.advance(100, 2*GIB - 1)
    assert budget.checkpoint_due(1, 0)
    m.advance(1, 2*GIB)
    with pytest.raises(RuntimeError):
        budget.after_save(1, 0)
    assert budget.usage == b.Usage(101, 2*GIB)
    with pytest.raises(ValueError):
        budget.guard()


@pytest.mark.parametrize("position", [(0, 0), (False, 1), (-1, 2), (0, 1.0)])
def test_invalid_boundaries_stop(position):
    budget = Meter().open()
    with pytest.raises(ValueError):
        budget.checkpoint_due(*position)
    with pytest.raises(ValueError):
        budget.guard()
