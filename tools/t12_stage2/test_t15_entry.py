"""Generated receipts, public config and an empty T12 journal only."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reconcile
import t15_entry as m
from test_budget import H, config  # noqa: F401

U1 = ("F-U1-s0", "FB-U1-s0", "F-U1-s1", "FB-U1-s1",
      "SH-U1-s0", "SH-U1-s1", "ST-U1-s0", "ST-U1-s1", "OR-U1-s0", "OR-U1-s1",
      "CR-U1-s0", "CR-U1-s1", "FBX-U1-s0", "FBX-U1-s1")


def evidence(total=74*H):
    # Switched launch 1 fails. An extra interruption has no speed record.
    charges = (11*H, H, m.budget.SECOND, H, 10*H, 10*H, 20*H-m.budget.SECOND, total-53*H)
    launches = tuple(m.Launch(i, "fixture", False, speed, charge, sum(charges[:i]), f"{i:064x}")
                     for i, (speed, charge) in enumerate(zip((0, 0, 1, 0, 2, 3, 4, 5), charges), 1))
    terminals = tuple(m.Terminal(name, launch, 36, 4495, f"{i+100:064x}")
                      for i, (name, launch) in enumerate(zip(U1, (5,)*6 + (6,)*2 + (7,)*4 + (8,)*2)))
    return launches, terminals


def check(config, launches, terminals):
    return m.preflight(config, launches, terminals, expected_sha256=m.digest(launches, terminals))


def change(rows, i, **fields):
    return rows[:i] + (replace(rows[i], **fields),) + rows[i+1:]


def test_external_pin_to_clock(config):
    launches, terminals = evidence(82*H)
    rows = ["e2-t15-5514397-v1", *[[list(vars(x).values()) for x in group] for group in (launches, terminals)]]
    pin = sha256(json.dumps(rows, separators=(",", ":")).encode("ascii")).hexdigest()
    entry = m.preflight(config, launches, terminals, expected_sha256=pin)
    assert entry.completed == U1 and entry.launch_ns == tuple(x.active_ns for x in launches)
    expected = reconcile.head(m.budget.Entry("fixture", False, U1, 82*H, entry.launch_ns))
    clock = reconcile.Clock(entry, config, entry_sha256=expected, read_clock=lambda: ((), 0),
                            read_meter=lambda: (expected, ()), retain=None)
    assert clock.state().cap_ns - clock.state().used_ns == 8*H
    with pytest.raises(ValueError, match="insufficient budget"):
        check(config, *evidence(82*H+1))


@pytest.mark.parametrize("i", range(14))
def test_every_u1_receipt_required(config, i):
    launches, terminals = evidence()
    with pytest.raises(ValueError):
        check(config, launches, terminals[:i] + terminals[i+1:])


@pytest.mark.parametrize("fields", [
    dict(name="F-U2-s0"), dict(name=U1[0]), dict(sessions=35), dict(sessions=36.0),
    dict(phase_c_items=4494), dict(phase_c_items=4495.0), dict(launch=1), dict(launch=4),
    dict(launch=9), dict(launch=8.0), dict(receipt_sha256=""), dict(receipt_sha256=f"{1:064x}"),
])
def test_wrong_terminal(config, fields):
    launches, terminals = evidence()
    with pytest.raises(ValueError):
        check(config, launches, change(terminals, 8, **fields))


def test_wrong_order_or_extra(config):
    launches, terminals = evidence()
    for bad in ((terminals[1], terminals[0], *terminals[2:]), change(terminals, 8, launch=3),
                terminals + (m.Terminal("F-U2-s0", 8, 36, 4495, "c"*64),)):
        with pytest.raises(ValueError):
            check(config, launches, bad)


@pytest.mark.parametrize("moves", [
    {i: 3 for i in range(14)},  # all on the failed switched resume
    {i: 8 for i in range(14)},  # all on the last switched launch
    {0: 3},                    # first result before the resume fix
    {6: 5},                    # ST s0 on the same launch as SH s1
    {8: 6},                    # OR s0 on the same launch as ST s1
    {12: 7, 13: 7},            # final FBX done before the last switched launch
])
def test_reject_contradictory_chronology_even_when_pinned(config, moves):
    launches, terminals = evidence()
    for i, launch in moves.items():
        terminals = change(terminals, i, launch=launch)
    with pytest.raises(ValueError, match="chronology"):
        check(config, launches, terminals)


def test_last_switched_launch_can_precede_other_charges(config):
    launches, terminals = evidence()
    extra = replace(launches[-1], index=9, speed_record=0, active_ns=H,
                    cumulative_ns=75*H, receipt_sha256="f"*64)
    entry = check(config, launches + (extra,), change(terminals, 12, launch=7))
    assert entry.completed == U1 and entry.used_ns == 75*H


@pytest.mark.parametrize("fields", [
    dict(index=3), dict(platform="changed"), dict(rented=True), dict(speed_record=3),
    dict(speed_record=0), dict(speed_record=2.0), dict(receipt_sha256="g"*64),
    dict(active_ns=0), dict(active_ns=10.*H), dict(cumulative_ns=33*H+1),
])
def test_wrong_charge(config, fields):
    launches, terminals = evidence()
    with pytest.raises(ValueError):
        check(config, change(launches, 4, **fields), terminals)


def test_no_aggregate_or_speed_only_shortcut(config):
    launches, terminals = evidence()
    for partial in ((), (73.0,), (72.998,), (73*H,), launches[2:], launches[:3] + launches[4:]):
        with pytest.raises(ValueError):
            m.preflight(config, partial, terminals, expected_sha256=None)
    with pytest.raises(ValueError, match="coverage"):
        check(config, change(change(launches, 1, speed_record=1), 2, speed_record=0), terminals)
    with pytest.raises(ValueError, match="below reported"):
        check(config, *evidence(72*H))
    with pytest.raises(ValueError, match="insufficient budget"):
        check(config, tuple(replace(x, rented=True) for x in launches), terminals)


def test_display_precision_is_never_spent_as_credit(config):
    floor = 262_792_800_000_000 - 1_800_000_000 - 8*100_000_000
    with pytest.raises(ValueError, match="below reported"):
        check(config, *evidence(floor-1))
    assert check(config, *evidence(floor)).used_ns == floor
    with pytest.raises(ValueError, match="missing T15 evidence"):
        m.preflight(config, {"gpu_hours_wall": 72.998}, U1, expected_sha256="0"*64)


def test_independent_binding(config):
    launches, terminals = evidence()
    pin = m.digest(launches, terminals)
    shifted = (replace(launches[0], active_ns=11*H-1, cumulative_ns=11*H-1),
               replace(launches[1], active_ns=H+1), *launches[2:])
    for changed, rows in ((change(launches, 2, receipt_sha256="e"*64), terminals),
                          (shifted, terminals),
                          (launches, change(terminals, 13, receipt_sha256="b"*64)),
                          (launches, change(terminals, 12, launch=7)), evidence(74*H+1)):
        with pytest.raises(ValueError, match="unverified"):
            m.preflight(config, changed, rows, expected_sha256=pin)
    for missing in (None, "", "0"*64):
        with pytest.raises(ValueError, match="unverified"):
            m.preflight(config, launches, terminals, expected_sha256=missing)
    with pytest.raises(ValueError, match="config pin"):
        check(config+b" ", launches, terminals)
