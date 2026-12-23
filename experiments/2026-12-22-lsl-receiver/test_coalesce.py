"""Scripted partial chunks, timeout boundaries and parity on generated streams."""

from types import SimpleNamespace

import pytest

import coalesce as c
from fidetype.adapters import lsl
from parity import Fault
from test_caller import wire  # noqa: F401


def test_numeric_wait_once_and_stop_at_empty(monkeypatch):
    monkeypatch.setattr(c, "perf_counter", lambda: 0)
    stats = dict(drains=0, coalesced=0)
    reads = iter([([[1]], [1]), ([[2], [3]], [2, 3]), ([], []), ([[4]], [4])])
    calls = []

    def pull(timeout, max_samples):
        calls.append((timeout, max_samples))
        return next(reads)

    assert c.collect(pull, .01, 4, stats) == ([[1], [2], [3]], [1, 2, 3])
    assert calls == [(.01, 4), (0, 3), (0, 1)]
    assert stats == dict(drains=2, coalesced=2)
    assert next(reads)[1] == [4]


@pytest.mark.parametrize("tick,expected", [(.010, 1), (.011, 1), (.005, 2), (0, 4)])
def test_deadline_and_row_bound(monkeypatch, tick, expected):
    now = 0.

    def read(timeout, max_samples):
        nonlocal now
        now += tick
        return [[0]], [now]

    monkeypatch.setattr(c, "perf_counter", lambda: now)
    stats = dict(drains=0, coalesced=0)
    assert len(c.collect(read, .010, 4, stats)[0]) == expected
    assert stats["drains"] == expected - 1


@pytest.mark.parametrize("bad", [([[1]], []), ([[1], [2]], [1, 2])])
def test_inconsistent_or_oversized_native_reads(bad):
    reads = iter([([[0]], [0]), bad])
    with pytest.raises(Fault, match="transport_count"):
        c.collect(lambda **kw: next(reads), .01, 2, dict(drains=0, coalesced=0))


@pytest.mark.parametrize("marker,timeout,limit", [
    (True, .010, 2), (True, 0, 2), (False, 0, 2), (False, 0, 1), (True, 0, 1),
])
@pytest.mark.parametrize("mismatch", ["samples", "times", "oversized"])
def test_direct_read_counts(marker, timeout, limit, mismatch):
    class Inlet:
        def info(self):
            return SimpleNamespace(is_string=marker)

        def pull_chunk(self, timeout, max_samples):
            n = limit + int(mismatch == "oversized")
            return [[0]] * (n + int(mismatch == "samples")), [1.] * (n + int(mismatch == "times"))

    net = SimpleNamespace(PylslInlet=Inlet, NTSOutlet=None, resolve=None)
    with pytest.raises(Fault, match="transport_count"):
        c.bounded(net, {}).PylslInlet().pull_chunk(timeout, limit)


@pytest.mark.parametrize("n", [64, 1024, 1025])
def test_one_row_fragments_within_fixed_polls(wire, monkeypatch, n):
    original = lsl.PylslInlet.pull_chunk

    def split(self, timeout, max_samples):
        return original(self, timeout, max_samples if self.info().is_string else 1)

    monkeypatch.setattr(lsl.PylslInlet, "pull_chunk", split)
    monkeypatch.setattr(c, "perf_counter", lambda: 0)
    stats = {}
    row = c.d.attempt(c.bounded(lsl, stats), None, n, 1, False)
    assert row["passed"] and row["polls"] == 32 + n // 1024 and row["timeout_ms"] == 10
    assert row["frames"] == n and row["markers"] == 1 and row["heartbeats"] == 0
    assert stats["coalesced"] == n - ((n + 1023) // 1024)
    assert row["marker_tail"] == row["frame_tail"] == 0 and len(wire.closed) == 2


@pytest.mark.parametrize("issue", ["tail", "missing_end", "extra", "close_all"])
def test_faults_not_repaired(wire, issue):
    wire.issue = issue
    row = c.d.attempt(c.bounded(lsl, {}), None, 64, 1, False)
    assert not row["passed"] and len(wire.attempted) == 2
