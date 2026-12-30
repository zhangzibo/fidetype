"""Generated reservations only. Real Grid with the frozen trainer's inert doubles."""
from dataclasses import replace
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.blank_bias import journal as j  # noqa: E402
from tools.blank_bias.test_grid import (  # noqa: E402,F401
    IDENTITY, case, controls, export, grid, resume, sim, tmp_path,
)

CAP = 50_000


@pytest.fixture
def store(tmp_path, sim):
    assert not tmp_path.resolve().is_relative_to(Path(__file__).resolve().parents[2])
    root = tmp_path / "private"
    root.mkdir()
    s = SimpleNamespace(root=root, file=root / "receipts.json", head=None, commits=[])

    def advance(old, new):
        assert old == s.head and s.file.is_file()
        s.commits.append((old, new))
        s.head = new
        return new

    def open_journal(**kw):
        args = dict(controls=controls, store=sim.env.h2, f3=sim.f3, identity=IDENTITY, cap_ns=CAP, head=s.head,
                    latest=lambda: s.head, advance=advance)
        return j.Journal(root, **(args | kw))

    s.open = open_journal
    s.grid = lambda c, log: grid.Grid(c.env, controls=controls, f3=c.f3, identity=IDENTITY,
                                     cap_ns=CAP, read=log.read, retain=log.retain, head=s.head)
    return s


def test_pause_restart_finish_next_slot(sim, store):
    c, s = sim, store
    c.env.stop_requested = lambda: c.calls == 137
    with s.open() as log, pytest.raises(c.f3.R8.Paused):
        s.grid(c, log).advance("first", lambda: c.calls + 3)
    with s.open() as log:
        start, paused = log.read()
        pins = paused.payload
        assert start.state == "start" and paused.total_ns == 140
        assert type(pins) is resume.Pins and pins.step == 137
        g = s.grid(c, log)
        with pytest.raises(ValueError, match="wrong pause"):
            g.advance("second", lambda: 0)
        c.env.stop_requested = lambda: False
        g.advance("second", lambda: c.calls - 137 + 3, resume_from=pins)
    with s.open() as log:
        first, pause, second, end = log.read()
        assert (first, pause) == (start, paused) and second.payload == pins
        assert end.state == "done" and end.total_ns == 506
        item = end.payload
        assert type(item) is j.evidence.Evidence
        assert all(type(rows) is tuple and type(rows[0]) is tuple for rows in (item.steps, item.validation))
        assert item.steps[0] == (1, None) and type(item.result["loss_curve"][0]) is list
        item.result.clear()
        assert log.read()[-1].payload.result["trained"] is False
        g = s.grid(c, log)
        with pytest.raises(ValueError, match="reused"):
            g.advance("first", lambda: 1)
        g.advance("third", lambda: c.calls - 500 + 2)
        assert log.read()[-1].run != end.run
    assert c.calls == 1000 and c.greedy == 60 and len(s.commits) == 6
    with pytest.raises(ValueError):
        log.read()


def test_all_skips_roundtrip(sim, store, monkeypatch):
    monkeypatch.setattr(sim.f3.F, "ctc_loss", lambda *a, **kw: None)
    with store.open() as log:
        store.grid(sim, log).advance("skip", iter(range(1, 2000)).__next__)
    raw = store.file.read_bytes()
    assert b"NaN" not in raw
    with store.open() as log:
        end = log.read()[-1]
        assert all(math.isnan(x) for _, x in end.payload.result["loss_curve"])
        assert end.payload.result["final_train_loss"] is None
        assert j._encode(log.read()) == raw


def test_exclusive_and_stale_supervisor(store):
    with store.open() as log:
        with pytest.raises(OSError), store.open():
            pytest.fail("second supervisor")
        store.head = "f" * 64
        with pytest.raises(ValueError, match="stale"):
            log.read()
        store.head = None
        with pytest.raises(ValueError):
            log.read()


@pytest.mark.parametrize("issue", ["unclosed", "failed"])
def test_unresolved_never_reopened(sim, store, issue):
    if issue == "failed":
        sim.env.stop_requested = lambda: (_ for _ in ()).throw(InterruptedError())
    with store.open() as log:
        with pytest.raises((ValueError, InterruptedError)):
            store.grid(sim, log).advance("first", lambda: None if issue == "unclosed" else 1)
        assert log.read()[-1].state == ("start" if issue == "unclosed" else "failed")
    with pytest.raises(ValueError, match="unresolved"), store.open():
        pytest.fail("resumed unresolved slot")
    assert sim.calls == 0


@pytest.mark.parametrize("issue", ["lost_ack", "bad_ack", "stale", "after_replace", "fsync"])
def test_uncertainty_blocks_work_and_reopen(sim, store, issue, monkeypatch):
    def advance(old, new):
        if issue != "stale":
            store.head = new
        if issue == "lost_ack":
            raise OSError
        return None if issue == "bad_ack" else new

    original = j._replace

    def interrupt(*args):
        if issue == "after_replace":
            original(*args)
        raise OSError

    if issue == "after_replace":
        monkeypatch.setattr(j, "_replace", interrupt)
    if issue == "fsync":
        monkeypatch.setattr(os, "fsync", interrupt)
    with store.open(advance=advance) as log:
        with pytest.raises((OSError, ValueError)):
            store.grid(sim, log).advance("first", lambda: sim.calls + 3)
        with pytest.raises(ValueError):
            log.read()
    assert sim.calls == 0
    with pytest.raises(ValueError, match="uncertain"), store.open():
        pytest.fail("resumed uncertain publication")


@pytest.mark.parametrize("issue", ["rollback", "deleted", "alias", "changed", "duplicate", "malformed",
                                   "identity", "cap", "stale", "wrong_head"])
def test_altered_or_rewound(sim, store, issue):
    s = store
    with s.open() as log:
        s.grid(sim, log).advance("first", lambda: sim.calls + 1)
    args = {}
    raw = s.file.read_bytes()
    if issue == "rollback":
        s.file.write_bytes(j._encode(j._decode(raw)[:1]))
    elif issue == "deleted":
        s.file.unlink()
    elif issue == "alias":
        os.link(s.file, s.root.parent / "alias")
    elif issue == "changed":
        s.file.write_bytes(raw.replace(b"first", b"other"))
    elif issue == "duplicate":
        s.file.write_bytes(raw.replace(b'"state":', b'"state":"done","state":', 1))
    elif issue == "malformed":
        s.file.write_bytes(raw[:-1])
    elif issue == "identity":
        args["identity"] = replace(IDENTITY, inputs="7"*64)
    elif issue == "cap":
        args["cap_ns"] = CAP + 1
    elif issue == "stale":
        args["latest"] = lambda: None
    else:
        args["head"] = "7"*64
    with pytest.raises(ValueError), s.open(**args):
        pytest.fail("changed journal accepted")
    assert len(s.commits) == 2 and sim.calls == 500


def test_matching_digest_cannot_repeat_completed_slot(sim, store):
    s = store
    with s.open() as log:
        s.grid(sim, log).advance("first", lambda: sim.calls + 1)
        start, end = log.read()
        repeated = replace(start, interval="next", total_ns=end.total_ns)
        with pytest.raises(ValueError):
            log.retain(repeated, grid._extend(s.head, CAP, IDENTITY, repeated))
    assert len(s.commits) == 2


@pytest.mark.parametrize("issue", ["lost", "damaged", "cas_rejected"])
def test_uncertain_close_never_repeats_or_advances(sim, store, issue):
    s = store

    def anchor(old, new):
        assert old == s.head
        if old and issue == "cas_rejected":
            raise ValueError("stale predecessor")
        s.head = new
        if old and issue == "lost":
            raise OSError("lost acknowledgement")
        if old and issue == "damaged":
            s.file.write_bytes(b"changed")
        return new

    with s.open(advance=anchor) as log:
        g = s.grid(sim, log)
        with pytest.raises((OSError, ValueError)):
            g.advance("first", lambda: sim.calls + 1)
        with pytest.raises(ValueError, match="unavailable"):
            g.advance("second", lambda: sim.calls + 1)
    with pytest.raises(ValueError, match="uncertain"), s.open():
        pytest.fail("continued after uncertain close")
    assert sim.calls == 500 and sim.greedy == 30


def test_live_change_blocks_next_reservation(sim, store):
    with store.open() as log:
        g = store.grid(sim, log)
        g.advance("first", lambda: sim.calls + 1)
        store.file.write_bytes(store.file.read_bytes() + b" ")
        with pytest.raises(ValueError, match="changed"):
            g.advance("next", lambda: sim.calls + 1)
    assert sim.calls == 500 and len(store.commits) == 2


def test_no_unverified_successor(sim, store):
    with store.open() as log:
        start = grid.Receipt("first", sim.slot["dir"], "start", None, 0, None)
        with pytest.raises(ValueError, match="successor"):
            log.retain(start, "1" * 64)
    assert not store.file.exists() and not store.commits


@pytest.mark.parametrize("phase", ["retain", "reopen"])
@pytest.mark.parametrize("issue", ["seed", "blank_bias", "cer", "counts", "prior"])
def test_invalid_completion_with_matching_digest(sim, store, phase, issue):
    sim.open().advance("first", lambda: sim.calls + 1)
    start, done = sim.log
    item = done.payload
    if issue == "counts":
        (i, errors, n), *rest = item.validation
        item = replace(item, validation=((i, errors, n + 1), *rest))
    else:
        changes = dict(seed=dict(seed=21), blank_bias=dict(blank_bias=None),
                       cer=dict(val_cer_final=-1.), prior=dict(prior_loss=0., trained_max_loss=1.))
        item = replace(item, result=item.result | changes[issue])
    bad = replace(done, payload=item)
    first = grid._extend(None, CAP, IDENTITY, start)
    successor = grid._extend(first, CAP, IDENTITY, bad)
    with store.open() as log:
        log.retain(start, first)
        if phase == "retain":
            with pytest.raises(ValueError):
                log.retain(bad, successor)
            assert store.head == first and j._decode(store.file.read_bytes()) == (start,)
    if phase == "reopen":
        # Simulate an older writer that anchored a malformed completion.
        store.file.write_bytes(j._encode((start, bad)))
        store.head = successor
        with pytest.raises(ValueError), store.open():
            pytest.fail("admitted invalid completed slot")
    assert store.commits == [(None, first)] and sim.calls == 500
