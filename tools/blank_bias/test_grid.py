"""Simulated reservation time, generated validation store, inert F3 tensor doubles."""
from dataclasses import replace
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.blank_bias import grid, resume  # noqa: E402
from tools.blank_bias.test_capture import (  # noqa: E402,F401
    Model, case, controls, definitions, export, noop, tmp_path,
)

IDENTITY = resume.Identity("1" * 64, "2" * 64, "3" * 64)


@pytest.fixture
def sim(case, monkeypatch):
    c = case
    # Let the pinned loop pause and restore even though there are no tensors.
    c.env.trunk = IDENTITY
    monkeypatch.setattr(Model, "state_dict", lambda self: {})
    monkeypatch.setattr(Model, "load_state_dict", noop, raising=False)
    opt = c.f3.R8.make_optim()
    opt.param_groups = [dict(params=[])]
    opt.state_dict = lambda: dict(state={}, param_groups=opt.param_groups)
    opt.load_state_dict = noop
    c.f3.torch.load = lambda f, **kw: json.load(f)

    def save(obj, dest):
        if isinstance(dest, Path):
            dest.write_bytes(b"generated")
        else:
            dest.write(json.dumps(obj).encode())

    c.f3.torch.save = save
    source = controls.BASE.parent / "2026-11-19-p15-08-e1-cross-body" / "run.py"
    r8 = definitions(source, {"atomic_save", "Paused"}, torch=c.f3.torch, Path=Path)
    c.f3.R8.Paused = r8.Paused
    c.f3.R8.atomic_save = r8.atomic_save
    c.f3.e1.save_json = lambda obj, path: path.write_text(json.dumps(obj), encoding="utf8")
    c.log, c.head = [], None

    def retain(record, head):
        c.log.append(record)
        c.head = head

    c.open = lambda cap=50000, identity=IDENTITY, sink=retain: grid.Grid(
        c.env, controls=controls, f3=c.f3, identity=identity, cap_ns=cap,
        read=lambda: tuple(c.log), retain=sink, head=c.head)
    return c


def test_full_schedule_with_interruption(sim):
    c = sim
    cap = 48000 + 61 * 3
    g = c.open(cap)
    c.env.stop_requested = lambda: c.calls == 137
    with pytest.raises(c.f3.R8.Paused):
        g.advance("first", lambda: c.calls + 3)
    pause = c.log[-1]
    assert pause.state == "paused" and pause.payload.step == 137 and pause.total_ns == 140
    g = c.open(cap)
    with pytest.raises(ValueError, match="incomplete"):
        g.summary()
    for bad in (None, replace(pause.payload, step=136)):
        with pytest.raises(ValueError, match="wrong pause"):
            g.advance("other", lambda: 1, resume_from=bad)
    assert c.calls == 137 and len(c.log) == 2
    c.env.stop_requested = lambda: False
    slots = list(controls.schedule("bias"))
    for i, slot in enumerate(slots):
        before, greedy = c.calls, c.greedy

        def elapsed(before=before, greedy=greedy):
            return c.calls - before + 2 + int(c.greedy > greedy)

        g.advance(str(i), elapsed, resume_from=None if i else pause.payload)
        end = c.log[-1]
        assert end.run == slot["dir"] and end.state == "done" and end.payload.result["attempt"] == 0
        assert end.total_ns == c.calls + 3 * (i + 2)
        if not i:
            with pytest.raises(ValueError, match="wrong pause"):
                g.advance("again", lambda: 1, resume_from=pause.payload)
    assert len(c.log) == 122 and c.calls == 48000 and c.greedy == 1800 and end.total_ns == cap
    result = c.open(cap).summary()
    assert result["split"] == "val" and len(result["groups"]) == 6
    for group in result["groups"]:
        assert group["n_pairs"] == 5 and group["on"] == group["off"]
        assert group["on"]["trained"] == 0 and group["on"]["mean_val_cer"] == .4
    with pytest.raises(ValueError, match="complete"):
        g.advance("extra", lambda: 1)
    end.payload.result["trained"] = True
    with pytest.raises(ValueError, match="history"):
        g.summary()


@pytest.mark.parametrize("cap", [None, False, 1.0, 0, -1])
def test_no_implicit_cap(sim, cap):
    with pytest.raises(ValueError, match="cap"):
        sim.open(cap)


def test_pause_spends_remaining_time(sim):
    c = sim
    g = c.open(20)
    c.env.stop_requested = lambda: c.calls == 7
    with pytest.raises(c.f3.R8.Paused):
        g.advance("a", lambda: 1 + c.calls)
    first = c.log[-1].payload
    c.env.stop_requested = lambda: False
    with pytest.raises(c.f3.R8.Paused):
        g.advance("b", lambda: 1 + c.calls - 7, resume_from=first)
    assert c.calls == 18 and c.log[-1].total_ns == 20 and not c.greedy
    with pytest.raises(ValueError, match="exhausted"):
        c.open(20).advance("c", lambda: 1, resume_from=c.log[-1].payload)
    with pytest.raises(ValueError, match="history"):
        c.open(21).advance("c", lambda: 1, resume_from=c.log[-1].payload)


def test_setup_exhaustion(sim):
    c = sim
    with pytest.raises(ValueError, match="exhausted"):
        c.open(4).advance("a", lambda: 5)
    assert c.calls == 0 and c.log[-1].total_ns == 5


def test_overrun_during_validation(sim):
    c = sim
    with pytest.raises(ValueError, match="exceeded"):
        c.open(510).advance("a", lambda: 1 + c.calls + c.greedy)
    assert c.log[-1].total_ns == 531
    with pytest.raises(ValueError, match="exhausted"):
        c.open(510).advance("b", lambda: 1)
    assert c.calls == 500


def test_interrupted_without_verified_pause(sim):
    c = sim

    def stop():
        if c.calls == 5:
            raise KeyboardInterrupt

    c.env.stop_requested = stop
    with pytest.raises(KeyboardInterrupt):
        c.open().advance("a", lambda: 2 + c.calls)
    assert c.log[-1].total_ns == 7 and c.log[-1].state == "failed"
    with pytest.raises(ValueError, match="unresolved"):
        c.open().advance("b", lambda: 1)
    assert c.calls == 5


def test_incomplete_or_mismatched_history(sim):
    c = sim
    g = c.open()
    g.advance("a", lambda: 123 + c.calls)
    start, end = c.log
    with pytest.raises(ValueError, match="reused"):
        g.advance("a", lambda: 1)
    changed = replace(IDENTITY, inputs="4" * 64)
    with pytest.raises(ValueError, match="history"):
        c.open(identity=changed).advance("b", lambda: 1)
    for bad in ([], [start], [end], [end, start], [start, replace(end, total_ns=1)],
                [start, replace(end, run="other")], [start, end, end]):
        c.log[:] = bad
        with pytest.raises(ValueError, match="history"):
            g.advance("b", lambda: 1)
    malformed = replace(end.payload, validation=tuple(map(list, end.payload.validation)))
    c.log[:] = [start, replace(end, payload=malformed)]
    with pytest.raises(ValueError, match="completed slot"):
        g.advance("b", lambda: 1)
    assert c.calls == 500


@pytest.mark.parametrize("bad", [True, 0, -1, 1.5])
def test_bad_clock(sim, bad):
    with pytest.raises(ValueError, match="clock"):
        sim.open().advance("a", lambda: bad if sim.calls else 3)
    assert sim.calls == 1
    with pytest.raises(ValueError, match="unresolved"):
        sim.open().advance("b", lambda: 1)


def test_unretained_open_never_starts(sim):
    with pytest.raises(ValueError, match="history"):
        sim.open(sink=noop).advance("a", lambda: 1)
    assert sim.calls == 0


def test_missing_close_blocks_restart(sim):
    c = sim

    def retain(record, head):
        if record.state != "start":
            raise OSError
        c.log.append(record)
        c.head = head

    with pytest.raises(OSError):
        c.open(sink=retain).advance("a", lambda: 1 + c.calls)
    assert c.calls == 500 and len(c.log) == 1
    with pytest.raises(ValueError, match="unresolved"):
        c.open().advance("b", lambda: 1)


def test_stop_on_final_step_is_not_resumable(sim):
    c = sim
    c.env.stop_requested = lambda: c.calls == 500
    with pytest.raises(c.f3.R8.Paused):
        c.open().advance("a", lambda: 1 + c.calls)
    assert c.log[-1].state == "failed" and c.log[-1].total_ns == 501 and not c.greedy
    with pytest.raises(ValueError, match="unresolved"):
        c.open().advance("b", lambda: 1)


def test_corrupt_result_stops_before_next_slot(sim, monkeypatch):
    c = sim
    capture = grid.capture.capture

    def corrupt(*args, **kwargs):
        item = capture(*args, **kwargs)
        item.result["attempt"] = 1
        return item

    monkeypatch.setattr(grid.capture, "capture", corrupt)
    with pytest.raises(ValueError, match="mismatched"):
        c.open().advance("a", lambda: c.calls + 2)
    assert c.log[-1].state == "failed" and c.log[-1].total_ns == 502
    with pytest.raises(ValueError, match="unresolved"):
        c.open().advance("b", lambda: 1)


def test_stalled_clock_never_credits_completion(sim):
    with pytest.raises(ValueError, match="charge"):
        sim.open().advance("a", lambda: 1)
    assert sim.calls == 500 and len(sim.log) == 1
    with pytest.raises(ValueError, match="unresolved"):
        sim.open().advance("b", lambda: 1)


@pytest.mark.parametrize("bad", [True, -1, None])
def test_first_clock_failure_blocks_restart(sim, bad):
    c = sim
    cap = 48000 + 60
    g = c.open(cap)
    # Reproduce a missing interval just before apparent exact-cap completion.
    if bad is None:
        for i in range(59):
            g.advance(str(i), lambda before=c.calls: 1 + c.calls - before)
    before, count, head = c.calls, len(c.log), c.head

    def broken():
        assert len(c.log) == count + 1 and c.head != head and c.log[-1].state == "start"
        if bad is None:
            raise OSError("clock unavailable")
        return bad

    with pytest.raises(OSError if bad is None else ValueError, match="clock"):
        g.advance("broken", broken)
    assert len(c.log) == count + 1 and c.head != head
    intent = c.log[-1]
    assert intent.interval == "broken" and intent.state == "start"
    assert intent.total_ns == before + count // 2 and intent.elapsed_ns is None
    for current in (g, c.open(cap)):
        with pytest.raises(ValueError, match="unresolved"):
            current.advance("retry", lambda: 1 + c.calls - before)
        with pytest.raises(ValueError, match="unresolved"):
            current.summary()
    assert c.calls == before and len(c.log) == count + 1
