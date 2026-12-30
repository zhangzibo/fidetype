"""Aggregate arithmetic only. Synthetic U1 summaries and published cost.md scenarios."""
from dataclasses import replace
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.ubm_meg import cost  # noqa: E402

S = 10**9
ARMS = ("raw", "raw_timing", "ubm", "ubm_timing")


def inputs():
    return dict(fits=[cost.U1(a, 13, 3276, "early_stop", S, 4026) for a in ARMS],
                budget_ns=18000*S, u1_ns=1000*S, train_count=4026, val_count=437,
                overhead_ns=dict(startup=0, validation=0, checkpoint=0, scoring=0),
                adaptation_ns={5: 0, 10: 0, 20: 0, 50: 0})


@pytest.mark.parametrize("epochs,elapsed,visits,raw_u2_ns,hours", [
    (13, 355*S//10, 4026, 16614*S, 4.87),
    (13, 284*S, 4026*15//2, 177216*S//10, 5.20),  # same rate as 568/15
    (13, 1065*S, 4026*13, 38340*S, 11.24),
    (79, 3990*S, 4026*79, 143640*S, 42.12),
])
def test_raw_scenarios(epochs, elapsed, visits, raw_u2_ns, hours):
    # Replay the table's assumed rates, including elapsed profiles, only
    # for arithmetic parity. The other two arms still have to be supplied.
    args = inputs()
    args["u1_ns"] = 9000*S
    for i in range(2):
        args["fits"][i] = cost.U1(ARMS[i], epochs, 252*epochs, "early_stop", elapsed, visits)
    by_arm = cost.project(**args)["training_by_arm_ns"]
    assert by_arm["raw"] == by_arm["raw_timing"] == raw_u2_ns // 2
    assert round(raw_u2_ns * 19 / 18 / S / 3600, 2) == hours
    if hours == 4.87:
        assert args["budget_ns"] - raw_u2_ns == 1386*S
        assert args["budget_ns"] - raw_u2_ns - 923*S == 463*S


def test_distinct_arm_profiles_and_charges():
    args = inputs()
    epochs = (13, 14, 79, 2000)
    args["fits"] = [cost.U1(arm, e, 252*e, "epochs_done" if e == 2000 else "early_stop", i*S, 4026)
                    for i, (arm, e) in enumerate(zip(ARMS, epochs), 1)]
    args["overhead_ns"] = dict(startup=1, validation=2, checkpoint=3, scoring=4)
    args["adaptation_ns"] = {5: 11, 10: 12, 20: 13, 50: 14}
    got = cost.project(**args)
    expected = {a: e*i*18*S for i, (a, e) in enumerate(zip(ARMS, epochs), 1)}
    assert got["training_by_arm_ns"] == expected
    assert got["projected_u2_ns"] == got["known_u2_ns"] == sum(expected.values()) + 60
    assert got["projected_margin_ns"] == 17000*S - got["known_u2_ns"]
    assert got["status"] == "projected_overrun"
    assert (got["source_fits"], got["adaptation_fits"], got["scoring_roles"]) == (76, 304, 380)
    assert got["source_visits"] == 72468*sum(epochs)
    assert got["validation_visits"] == 7866*sum(epochs)
    assert (got["adaptation_visits"], got["adaptation_steps"]) == (64600, 6080)


def test_exact_budget_and_unresolved_costs():
    args = inputs()
    for delta, status in [(-1, "projected_overrun"), (0, "at_budget"), (1, "below_budget")]:
        args["budget_ns"] = (1000 + 4*18*13)*S + delta
        result = cost.project(**args)
        assert result["status"] == status and result["projected_margin_ns"] == delta
    args["overhead_ns"]["validation"] = args["adaptation_ns"][10] = None
    for budget, status in [(18000*S, "unresolved"), (1000*S, "projected_overrun"), (1, "projected_overrun")]:
        result = cost.project(**(args | dict(budget_ns=budget)))
        assert result["status"] == status
        assert result["unresolved"] == ("validation", "adaptation_10")
        assert result["projected_u2_ns"] is result["projected_margin_ns"] is None
        assert result["known_u2_ns"] == 936*S


def test_fractional_nanosecond_overrun_above_float_precision():
    args = inputs()
    args["u1_ns"] = 2**55
    # Four times 13*72468/7 = 538333 + 5/7 ns.
    args["fits"] = [replace(a, steady_ns=1, steady_visits=7) for a in args["fits"]]
    total, rem = divmod(4*13*72468, 7)
    assert rem
    result = cost.project(**(args | dict(budget_ns=args["u1_ns"] + total)))
    assert result["training_ns"] == total + 1
    assert result["projected_margin_ns"] == -1 and result["status"] == "projected_overrun"


@pytest.mark.parametrize("changes", [
    dict(fits=[]), dict(fits=inputs()["fits"][:-1]), dict(fits=inputs()["fits"][:1]*4),
    dict(train_count=4025), dict(val_count=437.), dict(u1_ns=3*S), dict(u1_ns=None),
    dict(budget_ns=0), dict(budget_ns=True), dict(budget_ns=float("inf")),
    dict(overhead_ns={}), dict(adaptation_ns={5: 0, 10: 0, 20: 0}),
    dict(adaptation_ns={0: 0, **inputs()["adaptation_ns"]}),
    dict(overhead_ns=inputs()["overhead_ns"] | dict(cpu=0)),
    dict(overhead_ns=inputs()["overhead_ns"] | dict(scoring=False)),
    dict(adaptation_ns=inputs()["adaptation_ns"] | {50: -1}),
])
def test_invalid_inputs(changes):
    with pytest.raises(ValueError):
        cost.project(**(inputs() | changes))


@pytest.mark.parametrize("changes", [
    dict(arm="extra"), dict(epochs=12, steps=3024), dict(epochs=2001, steps=2001*252),
    dict(epochs=13.), dict(steps=3275), dict(stop_reason="max_minutes"), dict(stop_reason="epochs_done"),
    dict(steady_ns=0), dict(steady_ns=float("nan")), dict(steady_visits=0),
    dict(steady_visits=True), dict(steady_visits=4026*13+1),
])
def test_invalid_arm(changes):
    args = inputs()
    args["fits"][0] = replace(args["fits"][0], **changes)
    with pytest.raises(ValueError):
        cost.project(**args)
