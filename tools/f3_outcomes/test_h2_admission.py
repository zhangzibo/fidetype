"""Generated metadata and cues only, with the registered CPU controls helper."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.f3_outcomes import h2_admission as h  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "training_controls", ROOT / "experiments/2026-12-17-training-controls/controls.py")
controls = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)


def metadata():
    sessions = []
    for i, date in enumerate(controls.DATES["test"]):
        n = controls.COUNTS[date]
        ts = np.arange(5 * n + 1) * 0.02
        trials = tuple(h.Trial(h.Key(date, k, i * 100 + k), ts[5*k] + 0.001, ts[5*k + 5])
                       for k in range(n))
        sessions.append(h.Session(date, ts, trials))
    return tuple(sessions)


def change(sessions, i, j, **fields):
    trials = list(sessions[i].trials)
    trials[j] = trials[j]._replace(**fields)
    return (*sessions[:i], sessions[i]._replace(trials=tuple(trials)), *sessions[i+1:])


@pytest.fixture
def data():
    sessions = metadata()
    train = {t.key: ">aa~" for s in sessions for t in s.trials[:24]}
    test = {t.key: "BB" for s in sessions for t in s.trials[-10:]}
    # Two mapped copies in training, one matching test item in a different session.
    for k in (12, 23):
        train[sessions[0].trials[k].key] = ">Ab~"
    test[sessions[-1].trials[-1].key] = " Ab."
    return sessions, train, test


def digest(refs):
    return h.reference_digest(tuple(refs.items()))


def pins(sessions, train):
    return h.Pins(h.metadata_digest(sessions), digest(train))


def admit(sessions, train, **overrides):
    kw = dict(pins=pins(sessions, train), vocab=h.VOCAB, controls=controls)
    kw.update(overrides)
    return h.admit(sessions, lambda k: (k, train[k]), **kw)


def forbidden(*_):
    pytest.fail("unexpected reference access")


def test_train_only_boundaries_and_all_draws(data):
    sessions, train, test = data
    seen = []

    def read(k):
        seen.append(k)
        return k, train[k]

    def check(mode, by_date, lengths, targets):
        assert mode == "emg" and list(targets) == list(lengths) == list(train)
        assert set(targets).isdisjoint(test)
        assert targets[next(iter(train))] == (1, 66, 66, 15)
        assert targets[sessions[0].trials[12].key] == (1, 34, 67, 15)
        pools, held = controls.prepare_trials(mode, by_date, lengths, targets)
        assert held == list(test) and len(held) == 50
        assert sum(len(orders) - 1 for _, orders in pools.values()) == 45
        return pools, held

    report = h.admit(sessions, read, pins=pins(sessions, train), vocab=h.VOCAB,
                     controls=SimpleNamespace(prepare_trials=check))
    assert seen == list(train) and len(seen) == 120
    assert report == {b: dict(trials=b*5, frames=b*40, characters=b*20, frames_per_character=2.)
                      for b in (3, 12, 24)}
    # Including a timestamp exactly at start adds one bin, i.e. two held frames.
    sessions = change(sessions, 0, 0, start=0.)
    assert admit(sessions, train)[3]["frames"] == 122


def test_last_possible_extra_draw_alone_fails_repeat_feasibility(data):
    sessions, train, _ = data
    orders = [controls.assignment(24, s, j) for s in range(60, 65) for j in range(3)]
    i = next(i for i, k in enumerate(orders[-1]) if i % 24 >= 12 and k % 24 >= 12
             and all(o[i] != k for o in orders[:-1]))
    train[list(train)[orders[-1][i]]] = "aaaa"  # needs seven frames
    admit(sessions, train)
    d, row = divmod(i, 24)
    sessions = change(sessions, d, row, stop=sessions[d].timestamps[5*row + 4])
    with pytest.raises(ValueError, match="CTC"):
        admit(sessions, train)


@pytest.mark.parametrize("fault", ["pool", "held", "extra"])
def test_inconsistent_control_roles_or_incomplete_draws(data, fault):
    sessions, train, _ = data

    def drift(*args):
        pools, held = controls.prepare_trials(*args)
        if fault == "pool":
            pools[12][0].reverse()
        elif fault == "held":
            held.reverse()
        else:
            del pools[24][1][64, 2]
        return pools, held

    with pytest.raises(ValueError):
        admit(sessions, train, controls=SimpleNamespace(prepare_trials=drift))


def test_isolated_overlap_counts_rows_after_mapping(data):
    sessions, train, test = data
    seen = []

    def read_test(k):
        seen.append(k)
        return k, test[k]

    def check():
        return h.audit_overlap(sessions, lambda k: (k, train[k]), read_test,
                               pins=pins(sessions, train), test_sha256=digest(test))

    assert check() == {3: 0, 12: 0, 24: 1}
    assert seen == list(test)
    test[next(iter(test))] = ">Ab~"
    with pytest.raises(ValueError, match="recurrence"):
        check()
    test[next(iter(test))] = "BB"
    train[sessions[0].trials[11].key] = ">Ab~"
    with pytest.raises(ValueError, match="recurrence"):
        check()


@pytest.mark.parametrize("fault", ["order", "count", "extra", "duplicate", "row", "date", "overlap",
                                   "time_order", "empty", "reversed", "timestamps", "nonfinite", "pin", "vocab"])
def test_bad_metadata_before_any_reference(data, fault):
    sessions, train, _ = data
    trusted = pins(sessions, train)
    first, last = sessions[0], sessions[-1]
    key = last.trials[-1].key
    vocab = h.VOCAB.copy()
    if fault == "order":
        sessions = sessions[::-1]
    elif fault == "count":
        sessions = (*sessions[:-1], last._replace(trials=last.trials[:-1]))
    elif fault == "extra":
        sessions += (first,)
    elif fault == "duplicate":
        sessions = change(sessions, 4, -1, key=key._replace(uid=0))
    elif fault == "row":
        sessions = change(sessions, 4, -1, key=key._replace(row=True))
    elif fault == "date":
        sessions = change(sessions, 4, -1, key=key._replace(date=first.date))
    elif fault == "overlap":
        sessions = change(sessions, 0, 23, stop=first.trials[-10].stop)
    elif fault == "time_order":
        sessions = change(sessions, 0, 25, start=first.trials[24].start)
    elif fault == "empty":
        sessions = change(sessions, 0, 0, stop=0.002)
    elif fault == "reversed":
        sessions = change(sessions, 0, 0, stop=0.)
    elif fault == "timestamps":
        first.timestamps[3] = first.timestamps[2]
    elif fault == "nonfinite":
        last.timestamps[-1] = np.nan
    elif fault == "pin":
        last.timestamps[-1] += 0.001
    else:
        vocab[1], vocab[2] = vocab[2], vocab[1]
    if fault not in ("pin", "nonfinite"):
        trusted = pins(sessions, train)
    with pytest.raises(ValueError):
        h.admit(sessions, forbidden, pins=trusted, vocab=vocab, controls=controls)


@pytest.mark.parametrize("cue", ["", "a\n", "\u2603", "aaaaa"])
def test_bad_training_target(data, cue):
    sessions, train, _ = data
    train[next(iter(train))] = cue
    with pytest.raises(ValueError):
        admit(sessions, train)


def test_reference_identity_and_separate_pins(data):
    sessions, train, test = data
    trusted = pins(sessions, train)
    with pytest.raises(ValueError, match="trial"):
        h.admit(sessions, lambda k: (next(iter(test)), train[k]), pins=trusted,
                vocab=h.VOCAB, controls=controls)
    with pytest.raises(ValueError, match="pin"):
        h.audit_overlap(sessions, lambda k: (k, train[k]), lambda k: (k, test[k]),
                        pins=trusted, test_sha256=trusted.training)
    train[next(iter(train))] = " aa."
    with pytest.raises(ValueError, match="pin"):
        h.audit_overlap(sessions, lambda k: (k, train[k]), forbidden,
                        pins=trusted, test_sha256=digest(test))
