"""Small generated HDF5 sessions only. No recorded data or saved replay rows."""
from dataclasses import replace
import json
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pytest

h5py = pytest.importorskip("h5py")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fidetype.benchmark import tracks
from tools.on_device_learning import key_sessions as k, training_sessions as training

d, sdk = k.d, k.sdk
PLAN = k.Roster("toy-profile", ("toy-base", "toy-one", "toy-two"), (4, 3))
DT = np.dtype([("emg_right", "<f4", 16), ("time", "<f8"), ("emg_left", "<f4", 16)])


@pytest.fixture
def private():
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        assert not root.is_relative_to(Path(__file__).resolve().parents[2])
        yield root


def make(root, day, count, issue=None):
    assert 2 <= count <= 181
    path = root / f"{day}.hdf5"
    start = 1_600_000_000.0 + (0 if issue == "overlap" else day * 100)
    rows = np.zeros(1 + count * 400, dtype=DT)
    rows["time"] = start + np.arange(len(rows)) / 2000
    rng = np.random.default_rng(day)

    def hit(sample, key):
        t = start + sample / 2000
        return dict(key=key, start=t, end=t + .01)

    # Left-clipped, unsupported, eligible, then a one-sample overlap.
    keys = [hit(299, "a"), hit(300, "Key.left")]
    for i in range(count):
        signal = rng.standard_normal((400, 32), dtype=np.float32)
        pattern = (i % 2) ^ int(day > 0)
        signal[:200, pattern::2] *= 8
        signal[200:, 1-pattern::2] *= 8
        section = rows[1 + i*400:1 + (i+1)*400]
        section["emg_left"], section["emg_right"] = signal[:, :16], signal[:, 16:]
        # The third session's correction prefix conflicts with the checks.
        label = (i % 2) ^ int(day == 2 and i < d.FIT)
        keys.append(hit(301 + i*400, ("Key.space", "Key.backspace")[label]))
        if i == 0:
            keys.append(hit(700, "z"))
    if issue == "gap":
        rows["time"][400:] += .001
    if issue == "duplicate_time":
        rows["time"][1] = rows["time"][0]
    if issue == "nonfinite":
        rows["time"][-1] = np.nan
    if issue == "unordered":
        keys[1], keys[2] = keys[2], keys[1]
    if issue == "tie":
        keys[2]["start"] = keys[1]["start"]
    if issue == "negative_duration":
        keys[2]["end"] -= 1
    if issue in ("bad_signal", "unused"):
        rows["emg_left"][1 if issue == "bad_signal" else -1] = np.inf
    with h5py.File(path, "x") as f:
        group = f.create_group(sdk.GROUP)
        group.create_dataset(sdk.TIMESERIES, data=rows)
        group.attrs.update(dict(
            user="wrong" if issue == "profile" else PLAN.profile, session_name=PLAN.names[day],
            condition="other" if issue == "condition" else "on_keyboard",
            daq_sample_rate="1000" if issue == "rate" else "2000.0",
            daq_channels="8" if issue == "channels" else "16",
            keystrokes=json.dumps(keys), prompts="[]"))
    return path


def test_offline_replay(private, monkeypatch, capsys):
    totals = [d.FIT, *(d.FIT + d.CHECK + n for n in PLAN.held)]
    paths = [make(private, i, n + (i == 1), "unused" if i == 1 else None)
             for i, n in enumerate(totals)]
    opened, reads, decided, blocked = [], [], [], []
    read, adapt = sdk.Session.read_emg, d.adapt

    def deny(*args, **kw):
        blocked.append(True)
        raise PermissionError

    def provide(i):
        assert i == len(opened) and (not opened or not opened[-1]._f.id.valid)
        opened.append(sdk.Session(paths[i]))
        return opened[-1]

    def observe(session, lo, hi):
        day = len(opened) - 1
        if lo >= 1 + (d.FIT + d.CHECK)*400:
            assert day in decided
        reads.append((day, lo, hi))
        return read(session, lo, hi)

    def gate(reader, day, *rest):
        result = adapt(reader, day, *rest)
        decided.append(day)
        return result

    for attr in ("socket", "create_connection", "getaddrinfo"):
        monkeypatch.setattr(socket, attr, deny)
    monkeypatch.setattr(sdk.Session, "read_emg", observe)
    monkeypatch.setattr(d, "adapt", gate)
    report = k.replay(PLAN, provide)
    assert not blocked and all(not s._f.id.valid for s in opened)
    assert reads == [(day, 1+i*400, 401+i*400) for day, n in enumerate(totals) for i in range(n)]
    assert report["status"] == "complete" and report["ledger_verified"]
    assert report["research_only"] and report["licence"] == sdk.LICENCE and report["oracle_onsets"]
    assert "simulated" in report["feedback"]
    assert report["before"]["items"] == report["after"]["items"] == sum(PLAN.held)
    first, second = report["sessions"]
    assert first["promoted"] and first["better_only"] == d.CHECK
    assert not second["promoted"] and second["comparison_refused"] and second["worse_only"] == d.CHECK
    assert report["after"]["key_errors"] == 0
    assert report["cpu_budget_s"] == 600 and report["initial_cpu_s"] <= 600
    assert all(0 <= s["adaptation_cpu_s"] <= 600 for s in report["sessions"])
    assert not any(word in json.dumps(report) for word in ("toy-", "Space", "Backspace", "window", "unit"))
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("bad", [
    dict(profile=""), dict(names=("a", "A", "c")), dict(names=PLAN.names[:2]),
    dict(held=[1, 2]), dict(held=(True, 2)), dict(held=(0, 1)), dict(held=(1, -1)),
])
def test_roster_locked_before_open(bad):
    with pytest.raises(ValueError):
        k.replay(replace(PLAN, **bad), lambda i: pytest.fail("opened"))


@pytest.mark.parametrize("issue", [
    "profile", "condition", "rate", "channels", "gap", "duplicate_time", "nonfinite",
    "tie", "unordered", "negative_duration", "bad_signal", "short", "wrong_order",
])
def test_invalid_source(private, issue, monkeypatch):
    path = make(private, int(issue == "wrong_order"), 2, issue)
    reads = []
    original = sdk.Session.read_emg

    def observe(session, lo, hi):
        reads.append(lo)
        return original(session, lo, hi)

    monkeypatch.setattr(sdk.Session, "read_emg", observe)
    with pytest.raises(ValueError, match="^incomplete key session replay$") as exc:
        k.replay(PLAN, lambda i: sdk.Session(path))
    assert exc.value.__context__ is None
    assert reads == {"short": [1, 401], "bad_signal": [1]}.get(issue, [])


@pytest.mark.parametrize("field, duplicate_first", [
    ("key", True), ("key", False), ("start", True),
])
def test_duplicate_held_fields_rejected_before_session_signal(private, monkeypatch, field, duplicate_first):
    plan = replace(PLAN, names=PLAN.names[:2], held=(1,))
    paths = [make(private, 0, d.FIT), make(private, 1, d.FIT + d.CHECK + 1)]
    with h5py.File(paths[1], "r+") as f:
        attrs = f[sdk.GROUP].attrs
        keys = json.loads(attrs["keystrokes"])
        held = keys[-1]
        extra = "Key.backspace" if field == "key" else held[field]
        parts = [json.dumps(held)[1:-1], json.dumps({field: extra})[1:-1]]
        if duplicate_first:
            parts.reverse()
        attrs["keystrokes"] = json.dumps(keys[:-1])[:-1] + ", {" + ", ".join(parts) + "}]"
    original = sdk.Session.read_emg
    opened = []

    def provide(day):
        opened.append(sdk.Session(paths[day]))
        return opened[-1]

    def read(session, lo, hi):
        if session.name == plan.names[1]:
            pytest.fail("read signal from ambiguous session")
        return original(session, lo, hi)

    monkeypatch.setattr(sdk.Session, "read_emg", read)
    with pytest.raises(ValueError, match="^incomplete key session replay$"):
        k.replay(plan, provide)
    assert len(opened) == 2 and all(not s._f.id.valid for s in opened)


def test_overlapping_session_rejected_before_signal(private, monkeypatch):
    paths = [make(private, 0, d.FIT), make(private, 1, 2, "overlap")]
    original = sdk.Session.read_emg

    def read(session, lo, hi):
        if session.name != PLAN.names[0]:
            pytest.fail("overlapping signal")
        return original(session, lo, hi)

    monkeypatch.setattr(sdk.Session, "read_emg", read)
    with pytest.raises(ValueError):
        k.replay(PLAN, lambda i: sdk.Session(paths[i]))


def test_setup_budget_closes_source_without_opening_next(private, monkeypatch):
    path = make(private, 0, d.FIT)
    opened = []

    def provide(day):
        opened.append(sdk.Session(path))
        return opened[-1]

    ticks = iter([0, 601])
    monkeypatch.setattr(d.time, "process_time", lambda: next(ticks))
    report = k.replay(PLAN, provide)
    assert report["status"] == "budget_exceeded" and "after" not in report
    assert len(opened) == 1 and not opened[0]._f.id.valid


@pytest.mark.parametrize("over_budget", [False, True])
def test_fixed_suffix_or_no_result(private, monkeypatch, over_budget):
    # One missing held key. An over-budget adaptation must stop even earlier.
    paths = [make(private, 0, d.FIT), make(private, 1, d.FIT + d.CHECK + 3)]
    ticks = iter([0, 1, 1, 602 if over_budget else 601])
    monkeypatch.setattr(d.time, "process_time", lambda: next(ticks))
    reads = []
    original = sdk.Session.read_emg

    def read(session, lo, hi):
        if session.name == PLAN.names[1]:
            reads.append(lo)
        return original(session, lo, hi)

    def provide(i):
        if i > 1:
            pytest.fail("continued after incomplete session")
        return sdk.Session(paths[i])

    monkeypatch.setattr(sdk.Session, "read_emg", read)
    if over_budget:
        report = k.replay(PLAN, provide)
        assert report["status"] == "budget_exceeded" and report["adaptation_cpu_s"] == 601
        assert "after" not in report and len(reads) == d.FIT + d.CHECK
    else:
        with pytest.raises(ValueError):
            k.replay(PLAN, provide)
        assert len(reads) == d.FIT + d.CHECK + 3


def test_registered_capacity():
    assert training.capacity() == dict(training_sessions=927, profiles=108, setup_plus_one=105,
                                       setup_plus_two=104, later_sessions=819)


def test_changed_split_is_rejected(monkeypatch):
    split = tracks.load_split(training.TRACK)
    split["entries"][0]["fp"] = "0"*16
    split["digest"] = tracks.entries_digest(split["entries"])
    monkeypatch.setattr(tracks, "load_split", lambda _: split)
    with pytest.raises(ValueError):
        training.capacity()


@pytest.mark.parametrize("issue", [None, "test", "val", "group", "size", "prompts", "keys",
                                   "missing", "swapped", "provider"])
def test_admit_before_training(private, monkeypatch, issue):
    counts = [d.FIT, *(d.FIT + d.CHECK + n for n in PLAN.held)]
    paths = [make(private, i, n) for i, n in enumerate(counts)]
    meta = tuple(sdk.MetadataRow(PLAN.profile, name, 1., count+3, 0, "")
                 for name, count in zip(PLAN.names, counts))
    units = [tracks.LocalUnit("session", row.session, row.user,
                             f"{p.stat().st_size}|{row.num_keystrokes}|0", "train")
             for p, row in zip(paths, meta)]
    units.append(tracks.LocalUnit("session", "other", PLAN.profile, "1|0|0", "test"))
    if issue in ("test", "val"):
        units[2] = replace(units[2], split=issue)
    if issue == "group":
        units[2] = replace(units[2], group="wrong")
    if issue == "size":
        units[0] = replace(units[0], payload="1|131|0")
    if issue in ("keys", "prompts"):
        field = "num_keystrokes" if issue == "keys" else "num_prompts"
        meta = (replace(meta[0], **{field: 8}), *meta[1:])
    if issue == "missing":
        meta = meta[:-1]
    if issue == "swapped":
        meta = tuple(reversed(meta))
    split = tracks.make_split(training.TRACK, units)
    monkeypatch.setattr(tracks, "load_split", lambda _: split)
    monkeypatch.setattr(training, "DIGEST", split["digest"])
    opened, reads = [], []
    original = sdk.Session.read_emg

    def provider(day):
        opened.append(sdk.Session(paths[day if issue != "provider" else 1]))
        return opened[-1]

    def observe(session, lo, hi):
        reads.append(True)
        return original(session, lo, hi)

    monkeypatch.setattr(sdk.Session, "read_emg", observe)
    if issue:
        with pytest.raises(ValueError, match="^incomplete training session replay$") as exc:
            training.replay_training(PLAN, meta, provider)
        assert exc.value.__context__ is None
        assert not reads
        if issue in ("test", "val", "group", "missing", "swapped"):
            assert not opened
    else:
        report = training.replay_training(PLAN, meta, provider)
        assert report["status"] == "complete" and report["ledger_verified"]
        assert report["split_version"] == "0.2" and report["split_role"] == "train"
        assert report["research_only"] and report["split_check_cpu_s"] >= 0
        assert len(opened) == 3 and len(reads) == sum(counts)
        assert "toy-" not in json.dumps(report)
    assert all(not s._f.id.valid for s in opened)
