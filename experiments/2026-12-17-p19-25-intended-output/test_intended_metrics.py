"""Generated paired flags only. No files, recordings, models or network."""

import json
from dataclasses import replace

import pytest

from intended_metrics import SyntheticTrial, score_synthetic


def trial(block, index, flags, *, ms=30_000, activity="unintended"):
    return SyntheticTrial(0, block, index, activity, ms, *flags)


def score(*rows):
    return score_synthetic(rows, draws=512, level=0.90, seed=37)


def test_i_u_and_boundary_keep_their_own_denominators():
    rows = [
        trial(1, 1, (True, True, False, False), activity="intended"),
        trial(2, 1, (True, False, True, False), activity="intended"),
        trial(2, 2, (False, False, False, False), activity="intended"),
        trial(1, 2, (False, True, True, False), ms=10_000),
        trial(2, 3, (True, False, True, True), ms=15_000),
        trial(2, 4, (False, False, True, False), ms=20_000),
        trial(3, 1, (True, True, False, False), activity="instructed_inner"),
    ]
    report = score(*rows)
    assert report == score(*reversed(rows))
    assert json.loads(json.dumps(report, allow_nan=False)) == report
    assert (report["draws"], report["level"], report["seed"]) == (512, 0.90, 37)
    groups = report["activities"]
    i, u, inner = (groups[name] for name in ("intended", "unintended", "instructed_inner"))
    assert i["per_trial"]["baseline"]["point"] == 2 / 3
    assert i["per_trial"]["gated"]["point"] == 1 / 3
    assert i["per_trial"]["baseline_minus_gated"]["point"] == 1 / 3
    assert i["fraction_of_baseline_lost"] == {"point": 0.5, "interval": [0.0, 1.0]}
    assert i["gated_to_baseline_ratio"]["point"] == 0.5
    assert (u["blocks"], u["trials"], u["duration_ms"]) == (2, 3, 45_000)
    assert u["counts"]["lost"] == u["counts"]["gained"] == 1
    assert u["counts"]["baseline_minus_gated"] == 0
    assert u["fraction_of_baseline_lost"]["point"] == 1
    assert u["gated_to_baseline_ratio"]["point"] == 1
    assert u["per_trial"]["baseline"]["point"] == 1 / 3
    assert u["per_minute"]["baseline"]["point"] == 4 / 3
    assert u["per_minute"]["noise_baseline"]["point"] == 4
    assert u["per_trial"]["baseline_minus_noise"]["point"] == -2 / 3
    assert u["per_minute"]["gated_minus_noise"]["point"] == 0
    assert inner["trials"] == 1
    assert inner["per_trial"]["baseline"] == {"point": 1, "interval": None}
    assert score(*rows[:-1])["activities"]["unintended"] == u


def test_whole_block_resampling_with_paired_noise_and_gate():
    # Two equally likely blocks. The three possible resamples are AA, AB,
    # BB. The marginal rates vary, but both paired differences are fixed.
    rows = [
        trial(0, 0, (True, True, True, True)),
        trial(0, 1, (True, False, False, False)),
        trial(1, 0, (False, False, False, False)),
        trial(1, 1, (True, False, False, False)),
    ]
    rates = score(*rows)["activities"]["unintended"]["per_trial"]
    assert rates["baseline"] == {"point": 0.75, "interval": [0.5, 1]}
    assert rates["noise_baseline"] == {"point": 0.25, "interval": [0, 0.5]}
    assert rates["baseline_minus_noise"] == {"point": 0.5, "interval": [0.5, 0.5]}
    assert rates["baseline_minus_gated"] == rates["baseline_minus_noise"]
    assert rates["gated_minus_noise"] == {"point": 0, "interval": [0, 0]}


def test_fixed_candidate_reports_intended_cost_without_selecting_a_threshold():
    rows = [
        trial(k // 5, k, (True, k != 0, False, False), activity="intended")
        for k in range(20)
    ]
    rows.extend(
        trial(k, 20 + k, (True, k == 0, k == 0, False)) for k in range(4)
    )
    groups = score(*rows)["activities"]
    intended = groups["intended"]
    assert intended["gated_to_baseline_ratio"]["point"] == 19 / 20
    assert intended["fraction_of_baseline_lost"]["point"] == 1 / 20
    assert intended["per_trial"]["lost"]["point"] == 1 / 20
    assert groups["unintended"]["per_trial"]["gated"]["point"] == 1 / 4
    assert groups["unintended"]["per_trial"]["baseline_minus_gated"]["point"] == 3 / 4


def test_unequal_block_sizes_and_durations_recompute_ratios_in_each_draw():
    rows = [
        trial(0, 0, (True, True, False, False), ms=15_000),
        trial(1, 0, (True, False, False, False), ms=60_000),
        trial(1, 1, (False, False, False, False), ms=60_000),
        trial(1, 2, (False, False, False, False), ms=60_000),
    ]
    u = score(*rows)["activities"]["unintended"]
    assert u["per_trial"]["baseline"] == {"point": 0.5, "interval": [1 / 3, 1]}
    assert u["per_minute"]["baseline"] == {"point": 8 / 13, "interval": [1 / 3, 4]}
    assert u["per_minute"]["baseline_minus_gated"] == {"point": 4 / 13, "interval": [0, 1 / 3]}


def test_unsupported_rates_and_ratios_are_distinct_from_zero():
    rows = [
        trial(1, 0, (False, False, False, False)),
        trial(2, 0, (False, False, False, False)),
    ]
    groups = score(*rows)["activities"]
    assert groups["intended"] is groups["instructed_inner"] is None
    u = groups["unintended"]
    assert u["per_trial"]["baseline"]["point"] == 0
    assert u["gated_to_baseline_ratio"] == {"point": None, "interval": None}
    assert u["fraction_of_baseline_lost"] == {"point": None, "interval": None}
    rows[0] = replace(rows[0], baseline=True)
    u = score(*rows)["activities"]["unintended"]
    assert u["fraction_of_baseline_lost"] == {"point": 1, "interval": None}
    assert u["gated_to_baseline_ratio"] == {"point": 0, "interval": None}


def test_refuse_to_pool_participants_or_double_count_trials():
    row = trial(1, 0, (False, True, False, True))
    with pytest.raises(ValueError, match="participant"):
        score(row, replace(row, participant=1))
    with pytest.raises(ValueError, match="duplicate"):
        score(row, replace(row, activity="intended"))
    with pytest.raises(ValueError, match="no synthetic"):
        score()
    with pytest.raises(TypeError, match="SyntheticTrial"):
        score({})


@pytest.mark.parametrize("field, value", [
    ("baseline", 1), ("gated", None), ("noise_baseline", 0), ("noise_gated", "false"),
    ("duration_ms", 0), ("duration_ms", -1), ("duration_ms", True), ("duration_ms", float("nan")),
    ("participant", "sample"), ("block", -1), ("trial", False), ("activity", "other"),
])
def test_reject_invalid_or_incomplete_pairs(field, value):
    row = trial(1, 0, (False, False, False, False))
    with pytest.raises((TypeError, ValueError)):
        score(replace(row, **{field: value}))


@pytest.mark.parametrize("field, value", [
    ("draws", 1), ("draws", 2.5), ("level", 0), ("level", 1),
    ("level", float("nan")), ("seed", -1), ("seed", False),
])
def test_explicit_bootstrap_parameters(field, value):
    options = {"draws": 100, "level": 0.95, "seed": 2, field: value}
    with pytest.raises(ValueError, match=field):
        score_synthetic([trial(0, 0, (True, False, False, False))], **options)
