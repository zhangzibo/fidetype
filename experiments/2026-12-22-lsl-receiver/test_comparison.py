"""Synthetic end-to-end recovery with a generated model and in-memory transport."""

from contextlib import contextmanager
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import comparison as c
import loopback
from test_replay import generated_run, model, wire  # noqa: F401
from fidetype.adapters import lsl
from parity import Fault


@pytest.fixture
def out(generated_run):
    return generated_run.out.parent / c.OUTPUT


def saved(out):
    return json.loads((out / "checkpoint.json").read_bytes())


def pause_after_eight(out, monkeypatch):
    record = c.record

    def pause(*args):
        record(*args)
        if args[0]["attempted"] == 8:
            (out / "pause").touch()

    with monkeypatch.context() as patch:
        patch.setattr(c, "record", pause)
        assert c.main(["--run"]) == 3
    assert saved(out)["phase"] == "ready" and saved(out)["attempted"] == 8
    assert not (out / "summary.json").exists()
    (out / "pause").unlink()


def test_strict_counts_private_output_and_single_execution(out, wire, generated_run):
    assert c.main([]) == 2 and not out.exists()
    assert c.main(["--run"]) == 0
    assert not generated_run.out.exists()
    state = saved(out)
    assert state["phase"] == "complete" and state["attempted"] == 9
    report = json.loads((out / "summary.json").read_bytes())
    assert report["pass"] and report["counts"] == {k: 9 for k in c.original.FIELDS}
    totals = report["transport"]
    assert totals["frames"] == totals["sent_frames"] == 45
    assert totals["markers"] == totals["sent_markers"] == 9
    assert totals["heartbeats"] == totals["sent_heartbeats"] == 0
    assert totals["marker_tail_checks"] == totals["frame_tail_checks"] == 9
    assert totals["polls"] == totals["budget"] == 9 * 32
    assert c.main(["--run"]) == c.main(["--resume"]) == 2
    assert saved(out) == state and len(wire.closed) == 18


def test_fault_attribution_survives_pause(out, wire, monkeypatch):
    wire.issue = "missing_end"
    pause_after_eight(out, monkeypatch)
    state = saved(out)
    assert state["faults"] == {"incomplete_transport": 8}
    why = state["attribution"]
    assert why["receive"] == why["incomplete"] == why["marker_short"] == 8
    assert why["failed_polls"] == 256 and why["failed_frames"] == 40 and why["failed_markers"] == 0
    assert state["transport"]["marker_after"] == 0
    assert c.main(["--run"]) == 2 and saved(out) == state
    wire.issue = ""
    assert c.main(["--resume"]) == 1
    assert len(wire.closed) == 18
    report = json.loads((out / "summary.json").read_bytes())
    assert not report["pass"] and report["counts"]["completed"] == 1
    assert report["faults"] == state["faults"] and report["attribution"] == state["attribution"]


@pytest.mark.parametrize("marker", [False, True])
def test_malformed_nonblocking_reads_never_pass(out, wire, monkeypatch, marker):
    original = lsl.PylslInlet.pull_chunk
    bad = []

    def malformed(inlet, timeout, max_samples):
        if not marker and inlet.info().is_string and not getattr(inlet, "held", False):
            # Hold the first marker so the next poll waits on the events inlet.
            inlet.held = True
            return [], []
        rows, times = original(inlet, timeout, max_samples)
        if (timeout == 0 and max_samples == 1024 and inlet.info().is_string == marker
                and not getattr(inlet, "injected", False)):
            inlet.injected = True
            bad.append(True)
            rows.append([""] if marker else [0.0])
        return rows, times

    monkeypatch.setattr(lsl.PylslInlet, "pull_chunk", malformed)
    assert c.main(["--run"]) == 1
    assert len(bad) == 9 and saved(out)["faults"] == {"transport_count": 9}
    assert not json.loads((out / "summary.json").read_bytes())["pass"]


@pytest.mark.parametrize("error", [Fault("isolation"), PermissionError(), OSError(), Fault("binding")])
def test_transient_pair_isolation_failure_blocks_resume(out, wire, monkeypatch, error):
    guard = c.original.Isolation()
    calls = []
    peer_failure = error.args == ("binding",)
    if peer_failure:
        wire.issue = "close_all"

    def fail_once():
        calls.append(1)
        if len(calls) == 1:
            (out / "pause").touch()
            raise error

    @contextmanager
    def network(active):
        class Outlet(lsl.NTSOutlet):
            def wait_for_consumers(self, timeout):
                if peer_failure:
                    fail_once()
                active.check()
                return super().wait_for_consumers(timeout)

        yield type("Network", (), dict(NTSOutlet=Outlet, PylslInlet=lsl.PylslInlet,
                                        resolve=staticmethod(lsl.resolve)))

    guard.check = fail_once
    monkeypatch.setattr(c.original, "Isolation", lambda: guard)
    monkeypatch.setattr(c.original, "local_lsl", network)
    assert c.main(["--run"]) == 2
    state = saved(out)
    assert state["phase"] == "blocked" and state["faults"]["isolation"] == 1
    assert "transport" not in state["faults"]
    if peer_failure:
        assert state["faults"]["cleanup"] == 1
    assert state["attempted"] == 1 and state["attribution"]["setup"] == 1
    (out / "pause").unlink()
    assert c.main(["--resume"]) == 2 and saved(out) == state
    assert len(wire.attempted) == 2 and not (out / "summary.json").exists()


@pytest.mark.parametrize("failure", ["xml", "port", "os", "tcp", "unrecognized", "masked"])
def test_setup_gate_exceptions_are_terminal(out, wire, monkeypatch, failure):
    def info_xml():
        if failure in ("xml", "masked"):
            return "<info>"
        if failure == "port":
            return ("<info><v4address/><v6address/><v4data_port>invalid</v4data_port>"
                    "<v4service_port>17633</v4service_port></info>")
        raise OSError("synthetic system error")

    def broken_table(*args):
        raise OSError("synthetic TCP table error")

    def gate():
        (out / "pause").touch()
        if failure == "tcp":
            loopback.consumers([17632, 17633])
        elif failure == "unrecognized":
            raise RuntimeError("unknown setup exception")
        else:
            loopback.verify(SimpleNamespace(session_id=lambda: "local", as_xml=info_xml), "local")

    @contextmanager
    def network(guard):
        class Outlet(lsl.NTSOutlet):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                if failure == "xml":
                    gate()

            def wait_for_consumers(self, timeout):
                ready = super().wait_for_consumers(timeout)
                if failure in ("tcp", "masked", "unrecognized"):
                    gate()
                return ready

        def resolve(**kwargs):
            info = lsl.resolve(**kwargs)
            if failure in ("port", "os"):
                gate()
            return info

        yield SimpleNamespace(NTSOutlet=Outlet, PylslInlet=lsl.PylslInlet, resolve=resolve)

    if failure == "masked":
        wire.issue = "close_all"
    with monkeypatch.context() as patch:
        if failure == "tcp":
            mock = SimpleNamespace(iphlpapi=SimpleNamespace(GetExtendedTcpTable=broken_table))
            patch.setattr(loopback.ctypes, "windll", mock, raising=False)
        patch.setattr(c.original, "local_lsl", network)
        assert c.main(["--run"]) == 2
    state = saved(out)
    assert state["phase"] == "blocked" and state["attempted"] == 1
    assert state["faults"] == ({"isolation": 1, "cleanup": 1} if failure == "masked"
                               else {"isolation": 1})
    assert state["attribution"]["setup"] == 1
    assert not state["transport"].get("sent_frames")
    (out / "pause").unlink()
    opened = len(wire.inlets)
    assert c.main(["--resume"]) == 2 and saved(out) == state
    assert len(wire.inlets) == opened and not (out / "summary.json").exists()


def test_send_count_keeps_failed_totals_before_receive(out, wire, monkeypatch):
    push = lsl.NTSOutlet.push

    def unexpected_heartbeat(outlet, event):
        push(outlet, event)
        if event["type"] == "end":
            outlet.heartbeats += 1

    monkeypatch.setattr(lsl.NTSOutlet, "push", unexpected_heartbeat)
    assert c.main(["--run"]) == 1
    state = saved(out)
    assert state["faults"] == {"send_count": 9}
    why = state["attribution"]
    assert why["send"] == 9 and why["failed_sent_frames"] == 45
    assert why["failed_sent_markers"] == why["failed_sent_heartbeats"] == 9
    assert all(why["failed_" + key] == value for key, value in state["transport"].items())
    assert "failed_frames" not in why


def test_no_restart_inside_active_attempt(out, wire, monkeypatch):
    def crash(*args, **kwargs):
        raise KeyboardInterrupt
    with monkeypatch.context() as patch:
        patch.setattr(c, "transport", crash)
        with pytest.raises(KeyboardInterrupt):
            c.main(["--run"])
    assert saved(out)["phase"] == "active"
    assert c.main(["--resume"]) == 2 and not wire.inlets


@pytest.mark.parametrize("failure", ["isolation", "interrupted", "changed_source", "cleanup"])
def test_terminal_failures_cannot_publish_pass(out, wire, monkeypatch, failure):
    @contextmanager
    def network(guard):
        yield lsl
        if failure == "isolation":
            raise PermissionError
        if failure == "interrupted":
            raise KeyboardInterrupt

    read = Path.read_bytes

    def drift(path):
        data = read(path)
        if path == c.HERE / "coalesce.py" and len(wire.closed) == 18:
            assert saved(out)["phase"] == "checking"
            return data + b"# changed"
        return data

    def isolation_failure():
        raise PermissionError

    with monkeypatch.context() as patch:
        patch.setattr(c.original, "local_lsl", network)
        if failure == "changed_source":
            patch.setattr(Path, "read_bytes", drift)
        if failure == "cleanup":
            wire.issue = "close_all"
            guard = c.original.Isolation()
            guard.check = isolation_failure
            patch.setattr(c.original, "Isolation", lambda: guard)
        if failure == "interrupted":
            with pytest.raises(KeyboardInterrupt):
                c.main(["--run"])
        else:
            assert c.main(["--run"]) == 2
    state = saved(out)
    if failure == "interrupted":
        assert state["phase"] == "checking"
    elif failure == "cleanup":
        assert state["faults"] == {"cleanup": 1, "isolation": 1}
        assert state["attribution"]["receive"] == 1
        assert state["attribution"]["failed_frames"] == 5
    else:
        assert state["faults"] == {"source_binding" if failure == "changed_source" else "isolation": 1}
    opened = len(wire.inlets)
    assert c.main(["--resume"]) == 2 and len(wire.inlets) == opened
    assert saved(out) == state and not (out / "summary.json").exists()


@pytest.mark.parametrize("source", ["plan.md", "comparison.py", "diagnose.py", "coalesce.py",
                                    "test_comparison.py", "test_coalesce.py", "test_diagnose.py",
                                    "trust/streaming.py", "eval/harness.py", "lm/beam.py", "adapters/lsl.py"])
def test_bind_sources_before_next_attempt(out, wire, monkeypatch, source):
    pause_after_eight(out, monkeypatch)
    read = Path.read_bytes

    def changed(path):
        return read(path) + (b"# changed" if path.as_posix().endswith("/" + source) else b"")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_bytes", changed)
        assert c.main(["--resume"]) == 2
    assert saved(out)["faults"] == {"source_binding": 1}
    assert c.main(["--resume"]) == 2 and len(wire.closed) == 16


def test_corrupt_checkpoint(out, wire, monkeypatch):
    pause_after_eight(out, monkeypatch)
    data = saved(out)
    data["attempted"] = 0
    (out / "checkpoint.json").write_text(json.dumps(data), encoding="utf-8")
    assert c.main(["--resume"]) == 2 and len(wire.closed) == 16


def test_publication_recovery_does_not_reopen_inlets(out, wire, monkeypatch):
    write = c.write_text_atomic

    def fail(path, *args, **kwargs):
        if path.name == "summary.json":
            raise OSError
        return write(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(c, "write_text_atomic", fail)
        assert c.main(["--run"]) == 2
    assert saved(out)["phase"] == "complete" and len(wire.closed) == 18
    assert c.main(["--resume"]) == 0 and len(wire.closed) == 18
