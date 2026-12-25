"""Generated reservations only. No clock, checkpoints, signals or runner."""
from dataclasses import replace
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import budget as b

H = b.HOUR
U1 = tuple(f"{arm}-U1-s{seed}" for arm in ("F", "FB", "SH", "ST", "OR", "CR", "FBX") for seed in (0, 1))


@pytest.fixture(scope="module")
def config():
    return b.s._source("config.json")


def account(rented=False):
    used = (22 if rented else 82) * H
    return b.Entry("fixture", rented, U1, used, (used - 31, 20, 11))


def journal(*rows, rented=False):
    launch = 0
    events = []
    for seq, (elapsed, action, *part) in enumerate(rows, 1):
        launch += action == "open"
        events.append(b.Receipt(seq, launch, "fixture", rented, elapsed, action, *part))
    return tuple(events)


def check(config, events, entry=None):
    return b.reconcile(entry or account(), config, events, expected_events=len(events))


@pytest.mark.parametrize("rented", [False, True])
def test_absolute_entry_floor_and_prior_attempts(config, rented):
    entry = account(rented)
    state = check(config, (), entry)
    assert state.used_ns == entry.used_ns and state.cap_ns == (30 if rented else 90) * H
    assert state.next_part == "base" and state.cap_ns - state.used_ns == 8 * H
    closed = journal((0, "open"), (8 * H, "close"), rented=rented)
    assert check(config, closed, entry).stop == "cap"
    with pytest.raises(ValueError, match="invalid clock receipt"):
        check(config, closed, account(not rented))
    with pytest.raises(ValueError, match="insufficient budget"):
        check(config, (), replace(entry, used_ns=entry.used_ns + 1, launch_ns=(*entry.launch_ns, 1)))
    for bad in (replace(entry, completed=U1[:-1]), replace(entry, completed=U1 + U1[:1]),
                replace(entry, launch_ns=entry.launch_ns[:-1]), replace(entry, launch_ns=()),
                replace(entry, launch_ns=(entry.used_ns + 1, -1)), replace(entry, rented=1),
                replace(entry, platform=""), replace(entry, used_ns=float(entry.used_ns))):
        with pytest.raises(ValueError):
            check(config, (), bad)
    with pytest.raises(ValueError, match="pin"):
        check(config + b" ", (), entry)


def test_every_boundary_and_exact_outcome_suffix(config):
    order = tuple(json.loads(config)["execution_order"])
    assert len(order) == 24 and order[10:12] == ("CR-U1-s0", "CR-U1-s1")
    assert order[-2:] == ("FBX-U1-s0", "FBX-U1-s1")
    rows = [(0, "open")]
    for i, part in enumerate(("base", "guard", "grid", *order)):
        assert check(config, journal(*rows)).next_part == part
        pending = order[max(0, i - 3):]
        # Includes setup and time between parts, even with no fit.
        capped = check(config, journal(*rows, (8 * H, "close")))
        assert capped.outcome() == (True, pending)
        assert capped.used_ns == capped.cap_ns
        with pytest.raises(ValueError, match="cap"):
            check(config, journal(*rows, (8 * H, "start", part)))
        crossing = [*rows, (8 * H - 1, "start", part), (8 * H, "tick")]
        active = check(config, journal(*crossing))
        assert active.active == part and active.next_part is None and active.pending == pending
        with pytest.raises(ValueError):
            active.outcome()
        end = [*crossing, (9 * H, "finish", part)]
        finished = check(config, journal(*end, (9 * H + 1, "close")))
        remaining = order[max(0, i - 2):]
        assert finished.outcome() == (bool(remaining), remaining)
        assert finished.used_ns == finished.cap_ns + H + 1
        if i + 1 < len(order) + 3:
            following = ("base", "guard", "grid", *order)[i + 1]
            with pytest.raises(ValueError, match="cap"):
                check(config, journal(*end, (9 * H, "start", following)))
        rows.extend([(2 * i, "start", part), (2 * i + 1, "finish", part)])
    assert check(config, journal(*rows, (60, "close"))).outcome() == (False, ())


def test_interrupted_replay_charges_final_tail_and_retry(config):
    order = tuple(json.loads(config)["execution_order"])
    history = [(0, "open"), (1, "start", "base"), (2, "finish", "base"),
               (3, "start", "guard"), (4, "finish", "guard"), (5, "start", "grid"),
               (6, "finish", "grid"), (H, "start", order[0]), (2 * H, "tick")]
    with pytest.raises(ValueError, match="unreconciled"):
        check(config, journal(*history, (0, "open")))
    with pytest.raises(ValueError, match="unfinished"):
        check(config, journal(*history, (4 * H, "close")))
    retry = [*history, (4 * H, "interrupt"), (0, "open")]
    state = check(config, journal(*retry))
    assert state.next_part == order[0] and state.open_launch == 2
    assert state.used_ns == account().used_ns + 4 * H
    for wrong in (order[1], "grid"):
        with pytest.raises(ValueError):
            check(config, journal(*retry, (1, "start", wrong)))
    end = check(config, journal(*retry, (1, "start", order[0]), (4 * H, "finish", order[0]),
                                (4 * H + 3, "close")))
    assert end.used_ns == end.cap_ns + 3 and end.outcome() == (True, order[1:])
    assert check(config, journal(*history, (8 * H, "interrupt"))).outcome() == (True, order)
    with pytest.raises(ValueError, match="launch blocked"):
        check(config, journal(*history, (8 * H, "interrupt"), (0, "open")))


@pytest.mark.parametrize("part", ["guard", "grid"])
def test_interrupted_preparation_keeps_original_floor_and_budget(config, part):
    rows = [(0, "open"), (1, "start", "base"), (2, "finish", "base")]
    if part == "grid":
        rows.extend([(3, "start", "guard"), (4, "finish", "guard")])
    rows.extend([(5, "start", part), (7 * H, "interrupt"), (0, "open")])
    assert check(config, journal(*rows)).next_part == part
    assert check(config, journal(*rows, (H - 1, "start", part))).active == part
    with pytest.raises(ValueError, match="cap"):
        check(config, journal(*rows, (H, "start", part)))
    with pytest.raises(ValueError, match="invalid clock receipt"):
        events = journal(*rows)
        check(config, (*events[:-1], replace(events[-1], platform="other")))


def test_partial_base_stops_for_review(config):
    rows = [(0, "open"), (1, "start", "base"), (2 * H, "interrupt")]
    state = check(config, journal(*rows))
    assert state.stop == "partial base" and state.next_part is None
    assert state.used_ns == account().used_ns + 2 * H
    with pytest.raises(ValueError):
        state.outcome()
    with pytest.raises(ValueError):
        check(config, journal(*rows, (0, "open")))


@pytest.mark.parametrize("reason", ["base stop", "calibration refusal", "S7 commit floor"])
def test_registered_stop_cannot_be_restarted(config, reason):
    rows = [(0, "open"), (0, "start", "base")]
    if reason != "base stop":
        rows.extend([(1, "finish", "base"), (2, "start", "guard")])
    rows.extend([(8 * H, reason, rows[-1][-1]), (8 * H, "close")])
    state = check(config, journal(*rows))
    assert state.stop == reason and state.outcome() == (False, tuple(json.loads(config)["execution_order"]))
    with pytest.raises(ValueError):
        check(config, journal(*rows, (0, "open")))


def test_incomplete_or_contradictory_history(config):
    events = journal((0, "open"), (1, "start", "base"), (2, "tick"), (3, "finish", "base"), (4, "close"))
    with pytest.raises(ValueError, match="incomplete clock"):
        b.reconcile(account(), config, events[:-1], expected_events=len(events))
    with pytest.raises(ValueError, match="unfinished"):
        check(config, events).outcome()
    for change in (dict(platform="other"), dict(seq=2), dict(launch=2), dict(elapsed_ns=0),
                   dict(elapsed_ns=True), dict(elapsed_ns=2.0), dict(elapsed_ns=-1),
                   dict(action="start", part="base"), dict(action="finish", part="guard"),
                   dict(action="S7 commit floor", part="base"), dict(action="skip", part="base")):
        with pytest.raises(ValueError):
            check(config, (*events[:2], replace(events[2], **change), *events[3:]))
    for bad in (events[1:], events[:1] + events[2:], events + events, events[::-1]):
        with pytest.raises(ValueError):
            check(config, bad)
