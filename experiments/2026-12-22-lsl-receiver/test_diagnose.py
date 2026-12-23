"""Generated fault injection, in-memory pylsl, no discovery or sockets."""

from types import SimpleNamespace

import pytest

import diagnose as d
from fidetype.adapters import lsl
from test_caller import wire  # noqa: F401


@pytest.fixture
def run(wire, monkeypatch):
    checks = []

    class Outlet(lsl.NTSOutlet):
        ports = [1, 2]

    network = SimpleNamespace(NTSOutlet=Outlet, PylslInlet=lsl.PylslInlet, resolve=lsl.resolve)
    guard = SimpleNamespace(check=lambda: checks.append("guard"))
    monkeypatch.setattr(d.loopback, "consumers", lambda ports: checks.append(ports))
    monkeypatch.setattr(d, "time", wire)

    def once(candidate=False, n=64):
        row = d.attempt(network, guard, n, 1, candidate)
        assert len(wire.inlets) == len(wire.attempted) == 2
        assert checks == (["guard", [1, 2]] if candidate and row["stage"] != "probe" else [])
        return row
    return once


@pytest.mark.parametrize("candidate", [False, True])
@pytest.mark.parametrize("n", [2, 200, 1023, 1024, 1025])
def test_fixed_budget_and_counts(run, candidate, n):
    row = run(candidate, n)
    assert row["passed"] and row["exhausted"]
    assert row["polls"] == row["budget"] == 32 + n // 1024
    assert row["timeout_ms"] == 10
    assert row["sent_frames"] == row["frames"] == n
    assert row["sent_markers"] == row["markers"] == 1
    assert row["sent_heartbeats"] == row["heartbeats"] == 0
    assert row["frame_tail"] == row["marker_tail"] == 0
    assert row["samples"] == n + 1
    assert 0 <= row["frames_first_ms"] <= row["frames_last_ms"] <= row["poll_ms"]
    assert 0 <= row["markers_first_ms"] <= row["poll_ms"]
    if candidate:
        assert row["marker_probe"] == row["frame_probe"] == 1
        assert row["ready_ms"] >= 50


def intercept(wire, transform):
    create = wire.StreamOutlet

    def outlet(info, **kwargs):
        result = create(info, **kwargs)
        push = result.push_sample
        result.push_sample = lambda *args: transform(push, info.uid().endswith(".events"), *args)
        return result
    wire.StreamOutlet = outlet


@pytest.mark.parametrize("candidate", [False, True])
def test_modeled_startup_loss(run, wire, candidate):
    # Model an outlet reporting consumers before the marker path is usable.
    usable = wire.local_clock() + .025

    def startup(push, marker, *args):
        if not marker or wire.local_clock() >= usable:
            push(*args)
    intercept(wire, startup)
    row = run(candidate)
    assert row["passed"] is candidate
    if not candidate:
        assert row["fault"] == "incomplete_transport"
        assert row["frames"] == 64 and row["markers"] == row["heartbeats"] == 0
        assert row["polls"] == 32 and row["marker_tail"] is None
        assert row["frame_after"] == row["marker_after"] == 0


def test_lost_probe_stops_without_payload_or_retry(run, wire):
    wire.issue = "missing_end"
    row = run(True)
    assert not row["passed"] and row["stage"] == "probe"
    assert row["frame_probe"] == 1 and row["marker_probe"] == 0
    assert "sent_frames" not in row and "polls" not in row


@pytest.mark.parametrize("candidate", [False, True])
def test_no_data_does_not_pass_even_after_successful_probe(run, wire, candidate):
    def drop_payload(push, marker, sample, ts, flush):
        if sample[0] in (1.0, "generated-ready"):
            push(sample, ts, flush)
    intercept(wire, drop_payload)
    row = run(candidate)
    assert row["polls"] == 32 and row["fault"] == "incomplete_transport"
    assert row["sent_frames"] == 64 and row["sent_markers"] == 1
    assert row["samples"] == row["frames"] == row["markers"] == row["heartbeats"] == 0
    assert row["marker_after"] == row["frame_after"] == 0


def test_heartbeat_is_not_a_marker(run, wire):
    def add_heartbeat(push, marker, sample, ts, flush):
        if marker:
            push([""], ts, flush)
        push(sample, ts, flush)
    intercept(wire, add_heartbeat)
    row = run()
    assert row["fault"] == "incomplete_transport"
    assert row["heartbeats"] == row["markers"] == 1 and row["samples"] == 66


def test_unread_tail_stays_failed(run, wire):
    wire.issue = "tail"
    row = run()
    assert row["fault"] == "incomplete_transport"
    assert row["frame_tail"] == 1 and row["marker_tail"] is None
    assert row["marker_after"] == row["frame_after"] == 0


def test_marker_after_budget_does_not_repair_verdict(run, monkeypatch):
    pull = lsl.PylslInlet.pull_chunk
    calls = 0

    def late(inlet, timeout, max_samples):
        nonlocal calls
        if inlet.info().is_string:
            calls += 1
            if calls <= 32:
                return [], []
        return pull(inlet, timeout, max_samples)

    monkeypatch.setattr(lsl.PylslInlet, "pull_chunk", late)
    row = run()
    assert row["fault"] == "incomplete_transport" and not row["exhausted"]
    assert row["markers"] == 0 and row["marker_after"] == 1 and row["polls"] == 32


@pytest.mark.parametrize("candidate", [False, True])
def test_partial_chunks_exhaust_polls_without_loss(run, monkeypatch, candidate):
    pull = lsl.PylslInlet.pull_chunk
    calls = 0

    def fragmented(inlet, timeout, max_samples):
        nonlocal calls
        if not inlet.info().is_string and max_samples == 1024:
            calls += 1
            if calls <= 32:
                max_samples = 1
        return pull(inlet, timeout, max_samples)

    monkeypatch.setattr(lsl.PylslInlet, "pull_chunk", fragmented)
    row = run(candidate)
    assert row["fault"] == "incomplete_transport" and row["polls"] == 32
    assert row["sent_frames"] == 64 and row["frames"] == row["frame_after"] == 32
    assert row["markers"] == 1 and row["marker_after"] == 0


def test_cleanup_failure_is_retained(run, wire):
    wire.issue = "close_all"
    row = run()
    assert row["exhausted"] and row["fault"] == "cleanup" and not row["passed"]
