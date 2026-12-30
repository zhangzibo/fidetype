"""Generated fixtures in isolated temporary directories only."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import traceback

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import test_causal_toronto_fit as toy, test_toronto_fit_resume as fixtures
from tools.causal_emg import toronto_store as s


class Authority:
    def __init__(self):
        self.head = None
        self.chain = []

    def advance(self, old, new):
        assert old == self.head and new not in self.chain
        self.head = new
        self.chain.append(new)
        return new


@pytest.fixture
def case(monkeypatch):
    # Keep the real fitting and checkpoint code, shrink only the generated roster.
    keys = s.toronto_fit.roster()[:3]
    monkeypatch.setattr(s.toronto_fit, "roster", lambda: keys)
    inputs = fixtures.inputs(dict.fromkeys(keys, toy.recording()), dict.fromkeys(keys, toy.EVENTS))
    auth = Authority()
    with TemporaryDirectory() as d:
        base = Path(d)
        assert not base.resolve().is_relative_to(Path(__file__).resolve().parents[2])
        root = base / "private"
        root.mkdir()
        yield inputs, root, auth


def run(case, **overrides):
    inputs, root, auth = case
    options = dict(root=root, identity_sha256="1"*64, role="signal", steps=2, seed=0,
                   head=auth.head, latest=lambda: auth.head, advance=auth.advance,
                   checkpoint_due=lambda done, cursor: cursor in (0, 3))
    return s.fit(*inputs, **(options | overrides))


def pause(*_):
    raise s.model.FitInterrupted


def files(root):
    return {p.name: p.read_bytes() for p in root.iterdir()}


def put(path, data):
    with path.open("xb") as f:
        f.write(data)


@pytest.mark.parametrize("role", ["signal", "clock"])
def test_reopen_after_every_save(case, role):
    inputs, root, auth = case
    plain, totals = s.toronto_fit.fit(*inputs, role=role, steps=2, seed=0)
    visits = []

    def interrupt(done, cursor):
        visits.append((done, cursor))
        pause()

    before = {}
    for i in range(4):
        with pytest.raises(s.model.FitInterrupted):
            run(case, role=role, after_save=interrupt)
        assert len(auth.chain) == i + 1
        now = files(root)
        assert len(now) == 2 * (i + 1) and before.items() <= now.items()
        before = now
    assert visits == [(0, 3), (1, 0), (1, 3), (2, 0)]
    restored, counts = run(case, role=role, after_save=toy.forbidden, checkpoint_due=toy.forbidden)
    assert fixtures.params(plain) == fixtures.params(restored)
    assert counts == totals and files(root) == before


def first(case):
    with pytest.raises(s.model.FitInterrupted):
        run(case, after_save=pause)
    assert len(case[2].chain) == 1


@pytest.mark.parametrize("fault", ["stale", "missing", "wrong", "latest", "role", "run", "seed",
                                    "budget", "other_pins", "empty", "directory"])
def test_scope_and_custody_before_access(case, fault):
    first(case)
    inputs, root, auth = case
    before = files(root)
    pins = inputs[0]
    if fault == "other_pins":
        old, *rest = pins.entries
        pins = toy.pinned((old._replace(events_sha256="2"*64), *rest))
    if fault == "empty":
        root = root.parent / "empty"
        root.mkdir()
    if fault == "directory":
        (root / "extra").mkdir()
    options = dict(stale=dict(head=None, latest=lambda: None), missing=dict(head=None),
                   wrong=dict(head="0"*64), latest=dict(latest=lambda: "f"*64),
                   role=dict(role="clock"), run=dict(identity_sha256="2"*64),
                   seed=dict(seed=1), budget=dict(steps=3)).get(fault, {})
    with pytest.raises(ValueError):
        run(((pins, toy.forbidden, toy.forbidden), root, auth), **options)
    assert len(auth.chain) == 1
    assert all((case[1] / name).read_bytes() == data for name, data in before.items())


@pytest.mark.parametrize("fault", ["torn", "changed", "missing", "swapped", "ack", "trailing",
                                    "orphan", "conflict", "rollback", "foreign"])
def test_verify_entire_chain(case, fault):
    run(case)
    inputs, root, auth = case
    original = files(root)
    evidence = original.copy()
    name = "000001.bin"
    if fault == "torn":
        evidence[name] = evidence[name][:-1]
    elif fault == "changed":
        evidence[name] = evidence[name][:-1] + bytes([evidence[name][-1] ^ 1])
    elif fault == "missing":
        del evidence[name], evidence["000001.ack"]
    elif fault == "swapped":
        evidence[name], evidence["000002.bin"] = evidence["000002.bin"], evidence[name]
    elif fault == "ack":
        evidence["000002.ack"] = evidence["000001.ack"]
    elif fault == "trailing":
        evidence["000004.bin"] += b"!"
    elif fault == "orphan":
        del evidence["000004.ack"]
    elif fault == "conflict":
        evidence["000005.bin"] = evidence[name]
    elif fault == "rollback":
        del evidence["000004.ack"], evidence["000004.bin"]
    else:
        evidence["unexpected"] = b""
    other = root.parent / "conflict"
    other.mkdir()
    for name, data in evidence.items():
        put(other / name, data)
    with pytest.raises(ValueError):
        run(((inputs[0], toy.forbidden, toy.forbidden), other, auth))
    assert files(other) == evidence and files(root) == original


@pytest.mark.parametrize("fault", ["fsync", "short", "no_ack", "before", "after", "false_ack", "stale"])
def test_incomplete_publication_never_auto_retried(case, monkeypatch, fault):
    first(case)
    _, root, auth = case
    before = files(root)
    write = s._write

    def fail(*_):
        raise OSError("private-marker")

    def interrupt(path, data):
        if fault == "no_ack" and path.suffix == ".ack":
            fail()
        write(path, data[:25] if fault == "short" else data)

    def advance(old, new):
        if fault == "before":
            fail()
        if fault == "false_ack":
            return new
        ack = auth.advance(old, new)
        if fault == "after":
            fail()
        return old if fault == "stale" else ack

    with monkeypatch.context() as m:
        m.setattr(s, "_write", interrupt)
        if fault == "fsync":
            m.setattr(s.os, "fsync", fail)
        with pytest.raises(ValueError) as caught:
            run(case, advance=advance)
    assert caught.value.__cause__ is caught.value.__context__ is None
    assert "private-marker" not in "".join(traceback.format_exception(caught.value))
    rejected = files(root)
    assert before.items() <= rejected.items() and len(rejected) == 3
    with pytest.raises(ValueError):
        run(case)
    assert files(root) == rejected


@pytest.mark.parametrize("fault", ["digest", "payload", "position", "replay", "changed_tag"])
def test_refuse_conflicting_callback_before_write(case, monkeypatch, fault):
    first(case)
    _, root, auth = case
    before = files(root)

    def substitute(*args, checkpoint, **kwargs):
        raw = before["000001.bin"]
        if fault == "changed_tag":
            header = s.fit_state._HEADER
            tag = bytes([raw[0] ^ 1]) + raw[1:32]
            raw = header.pack(tag, 1, 0, 0) + raw[header.size:]
        if fault == "payload":
            raw = raw[:-1]
        _, done, pos, _ = s.fit_state._HEADER.unpack_from(raw)
        checkpoint(done, pos + (fault == "position"), raw,
                   "0"*64 if fault == "digest" else s.sha256(raw).hexdigest())
        pytest.fail("unexpected checkpoint acceptance")

    monkeypatch.setattr(s.toronto_fit, "fit", substitute)
    with pytest.raises(ValueError):
        run(case)
    assert files(root) == before and len(auth.chain) == 1


def test_exclusive_create(case):
    _, root, _ = case
    path = root / "private.bin"
    put(path, b"previous")
    with pytest.raises((ValueError, FileExistsError)):
        s._write(path, b"changed")
    assert path.read_bytes() == b"previous"


def test_always_commit_terminal_snapshot(case):
    saved = []
    final, _ = run(case, checkpoint_due=lambda *_: False, after_save=lambda *p: saved.append(p))
    assert saved == [(2, 0)]
    recovered, _ = run(case, checkpoint_due=toy.forbidden, after_save=toy.forbidden)
    assert fixtures.params(final) == fixtures.params(recovered)


def test_head_changes_before_release(case):
    _, root, auth = case

    def change(*_):
        auth.head = None

    with pytest.raises(ValueError):
        run(case, checkpoint_due=lambda *_: False, after_save=change)
    assert len(files(root)) == 2
    with pytest.raises(ValueError):
        run(case)


@pytest.mark.parametrize("hook", ["latest", "advance"])
def test_custody_failure_cannot_signal_clean_pause(case, hook):
    with pytest.raises(ValueError) as caught:
        run(case, **{hook: pause})
    assert caught.value.__cause__ is caught.value.__context__ is None


def test_refuse_aliased_file(case):
    first(case)
    _, root, _ = case
    (root.parent / "alias").hardlink_to(root / "000001.bin")
    with pytest.raises(ValueError):
        run(case)
