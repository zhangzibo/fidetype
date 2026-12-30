"""Generated rosters and fake custody. Real 20-step recipe on just two toy inputs."""
from dataclasses import replace
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import traceback

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import toronto_run as r, toronto_eval as ev, toronto_fit, toronto_paired
from tools.causal_emg.test_causal_toronto_fit import EVENTS, recording, forbidden
from tools.causal_emg.test_toronto_fit_resume import inputs
from tools.causal_emg.test_toronto_budget import Meter, STUDY
from tools.causal_emg.test_toronto_store import Authority


@pytest.fixture(scope="module")
def generated():
    train = tuple(ev.Key(f"train{i}", "toy", "generated") for i in range(2))
    test = tuple(ev.Key(f"held{i}", f"group{i}", "generated") for i in range(3))
    args = inputs(dict.fromkeys(train, recording()), dict.fromkeys(train, EVENTS))
    pins, read, labels = inputs(dict.fromkeys(test, recording()), dict.fromkeys(test, EVENTS))
    # Independent reference fits and pin, with no access to runner outputs.
    with pytest.MonkeyPatch.context() as m:
        m.setattr(toronto_fit, "roster", lambda: train)
        m.setattr(ev, "roster", lambda: test)
        nets = [toronto_fit.fit(*args, steps=20, seed=0, role=role)[0] for role in ("signal", "clock")]
        pin = toronto_paired.pins_digest(*nets, pins.entries)
        expected = toronto_paired.evaluate(*nets, pins.entries, read, labels, expected_sha256=pin)
    return train, test, args, r.Evaluation(pins.entries, read, labels, pin), expected


def runner(m):
    return r.Runner(study_sha256=STUDY, history=m.history, activation=len(m.history)+1,
                    start_ns=m.start, latest=lambda: m.pin, read=m.read, interval_ns=100)


@pytest.fixture
def case(generated, monkeypatch):
    train, test, args, evaluation, expected = generated
    monkeypatch.setattr(toronto_fit, "roster", lambda: train)
    monkeypatch.setattr(ev, "roster", lambda: test)
    with TemporaryDirectory() as folder:
        base = Path(folder)
        assert not base.resolve().is_relative_to(Path(__file__).resolve().parents[2])
        authorities = {role: Authority() for role in ("signal", "clock")}
        for role in authorities:
            (base / role).mkdir()

        def slot(role):
            a = authorities[role]
            return r.Store(base / role, a.head, lambda: a.head, a.advance)

        calls = []

        def read(key):
            assert key in test and calls[0] == "reserved"
            calls.append("signal")
            return evaluation.read_recording(key)

        def events(key):
            assert key in test and calls.count("signal") == len(test)
            calls.append("reference")
            return evaluation.read_events(key)

        def reserve(study, first, second):
            assert study == STUDY and first and second and first != second
            assert (first, second) == tuple(a.head for a in authorities.values())
            assert not calls
            calls.append("reserved")
            return replace(evaluation, read_recording=read, read_events=events)

        def options_for_run():
            return dict(signal=slot("signal"), clock=slot("clock"), reserve_test=reserve)

        yield args, options_for_run, calls, authorities, expected


@pytest.mark.parametrize("role", ["signal", "clock"])
def test_resume_seals_both_roles_before_access(case, monkeypatch, role):
    args, options, calls, authorities, expected = case
    m = Meter()
    first = runner(m)
    visits = 0
    ctc = r.model.ctc_loss_grad

    def counted(*a):
        nonlocal visits
        visits += 1
        if visits == (2 if role == "signal" else 42):
            m.advance(100, 500)
        return ctc(*a)

    def pause(arm, done, cursor):
        if arm == role:
            assert (done, cursor) == (0, 2)
            raise r.model.FitInterrupted

    monkeypatch.setattr(r.model, "ctc_loss_grad", counted)
    with pytest.raises(r.model.FitInterrupted):
        first.run(*args, **options(), after_save=pause)
    assert not calls and authorities[role].head
    with pytest.raises(ValueError):
        first.run(*args, **options())
    recovered = runner(m.crash(first.budget.usage, r.toronto_budget.Usage(130, 700)))
    result = recovered.run(*args, **options())
    assert visits == 80 and result == expected
    assert calls == ["reserved"] + ["signal"] * 3 + ["reference"] * 3
    assert recovered.budget.usage == (130, 700)


@pytest.mark.parametrize("kind", ["time", "memory"])
@pytest.mark.parametrize("stage", ["train", "publication", "reserve", "held", "release"])
def test_cap_equality_no_release(case, monkeypatch, kind, stage):
    args, options, calls, auth, _ = case
    m = Meter()
    active = runner(m)
    cfg = options()
    limit = (4*3600*10**9, 1) if kind == "time" else (1, 2*1024**3)
    reached = []

    def cap():
        reached.append(True)
        m.advance(*limit)

    reserve = cfg["reserve_test"]

    def test_data(*a):
        data = reserve(*a)
        if stage == "reserve":
            cap()
        if stage == "held":
            def read(key):
                cap()
                return data.read_recording(key)
            return replace(data, read_recording=read)
        return data

    cfg["reserve_test"] = test_data
    if stage == "train":
        original = args[1]

        def recording_reader(key):
            cap()
            return original(key)
        args = args[0], recording_reader, forbidden
    elif stage == "publication":
        def advance(old, new):
            cap()
            return auth["signal"].advance(old, new)
        cfg["signal"] = replace(cfg["signal"], advance=advance)
    elif stage == "release":
        evaluate = toronto_paired.evaluate

        def checked(*a, **kw):
            report = evaluate(*a, **kw)
            cap()
            return report

        monkeypatch.setattr(toronto_paired, "evaluate", checked)

    with pytest.raises(ValueError):
        active.run(*args, **cfg)
    assert reached == [True] and active.budget.usage == limit
    if stage != "release":
        assert "reference" not in calls
    if stage in ("train", "publication"):
        assert not auth["clock"].head and not calls


@pytest.mark.parametrize("fault", ["alias", "stale", "changed", "pin", "foreign", "missing", "error", "false_pause"])
def test_closed_failures(case, fault):
    args, options, calls, auth, _ = case
    cfg = options()
    if fault in ("alias", "stale"):
        cfg["clock"] = replace(cfg["clock"], root=cfg["signal"].root) if fault == "alias" else replace(
            cfg["clock"], head="a"*64)
        args = args[0], forbidden, forbidden
    reserve = cfg["reserve_test"]

    def verify(*a):
        data = reserve(*a)
        if fault == "changed":
            auth["signal"].head = "f"*64
        if fault == "pin":
            return replace(data, expected_sha256="0"*64)
        if fault == "foreign":
            return replace(data, pins=args[0].entries)
        if fault == "missing":
            return None
        if fault == "false_pause":
            raise r.model.FitInterrupted
        if fault == "error":
            raise OSError("synthetic-private-marker")
        return data

    cfg["reserve_test"] = verify
    with pytest.raises(ValueError) as caught:
        runner(Meter()).run(*args, **cfg)
    assert caught.value.__cause__ is caught.value.__context__ is None
    assert "synthetic-private-marker" not in "".join(traceback.format_exception(caught.value))
    assert calls == ([] if fault in ("alias", "stale") else ["reserved"])


@pytest.mark.parametrize("during", ["read_recording", "read_events"])
def test_custody_change_blocks_next_release(case, during):
    args, options, calls, auth, _ = case
    cfg = options()
    reserve = cfg.pop("reserve_test")

    def changed(*a):
        data = reserve(*a)

        def read(key):
            result = getattr(data, during)(key)
            auth["clock"].head = "0"*64
            return result

        return replace(data, **{during: read})

    with pytest.raises(ValueError):
        runner(Meter()).run(*args, **cfg, reserve_test=changed)
    assert calls.count("signal") == 3
    assert calls.count("reference") == (0 if during == "read_recording" else 3)
