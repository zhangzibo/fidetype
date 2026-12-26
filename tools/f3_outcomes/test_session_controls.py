"""Generated retained rows only, including an actual controls schedule."""

import importlib.util
import json
import math
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.f3_outcomes.session_controls import Evidence, assess  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "training_controls", ROOT / "experiments/2026-12-17-training-controls/controls.py")
controls = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)


def cell(normal=0.5, draws=(0.9,)):
    return {(s, j): dict(arm="E0", budget=12, seed=s, j=j, trained=True,
                         test_cer_final=v, c1_shuffled_cer=0.85)
            for s in range(60, 65) for j, v in [(None, normal), *enumerate(draws)]}


def result(rows):
    return assess("E0", 12, reversed(rows.values()))


def test_full_retained_grid_every_e0_trigger_and_retries():
    # Only E0 triggers. Its first derangement exhausts retries at one seed.
    attempts = []
    for slot in controls.schedule("emg"):
        a, j, s, b = (slot[k] for k in ("arm", "j", "seed", "budget"))
        if slot["conditional"] and a != "E0":
            continue
        cer = ({"E0": 0.70, "E": 0.9, "R": 0.4} if j is None else
               {"E0": 0.83, "E": 1.1, "R": 0.83})[a]
        failures = 3 if (a, s, j) == ("E0", 60, 0) else int(a == "E" and j is None)
        for k in range(min(failures + 1, 3)):
            attempts.append(dict(slot, run=slot["dir"] + (f"-a{k}" if k else ""), attempt=k,
                                 init_seed=s + k * 1000, label_deranged=j is not None,
                                 n_train=5 * b, blank_bias=9.6, prior_loss=3.,
                                 source_sha256=None if a == "R" else "a" * 64,
                                 final_train_loss=4. if k == failures else None, trained=k == failures,
                                 test_cer_final=cer if k == failures or (k == 0 and j == 0) else 0.1,
                                 c1_shuffled_cer=0.85))
    retained = controls.validate_attempts("emg", attempts, source_sha256="a" * 64)
    assert len(retained) == 120
    for b in (12, 3, 24):
        for a in ("R", "E0", "E"):
            rows = [r for r in retained.values() if (r["arm"], r["budget"]) == (a, b)]
            evidence, details = assess(a, b, rows)
            assert evidence == Evidence(True, a != "E0", False, (), 0 if a == "E" else 5, 0)
            assert list(details) == list(range(60, 65))
            assert all(d["triggered"] is (a == "E0") for d in details.values())
            assert sum(d["n_draws"] for d in details.values()) == (15 if a == "E0" else 5)
            assert details[60]["flagged_draws"] == ([0] if a == "E0" else [])
            assert details[60]["need"] == pytest.approx({"R": 0.75, "E": 1., "E0": 0.8}[a])


@pytest.mark.parametrize("draws,passed,votes", [
    ((0.72, 0.75, 0.78), True, 2),   # mean and second vote at threshold
    ((0.78, 0.75, 0.70), False, 2),  # votes alone
    ((0.74, 0.74, 0.90), False, 1),  # mean alone
    ((0.75, 0.75, 0.75), True, 3),
    ((0.72 - 5e-13, 0.8, 0.8), True, 2),
    ((0.72 - 2e-12,), False, 0),
    ((0.78 + 2e-12,), True, 1),
])
def test_thresholds_and_margins(draws, passed, votes):
    evidence, details = result(cell(draws=draws))
    d = details[64]
    assert evidence.c2 is d["c2"] is passed
    assert d["votes"] == votes and d["triggered"] is (len(draws) == 3)
    assert d["margins"] == [v - 0.75 for v in draws]
    assert d["margin"] == sum(draws) / len(draws) - 0.75


def test_c1_counts_and_flagged_normal_keeps_scheduling():
    rows = cell(0.70, (0.83, 0.9, 0.9))
    rows[60, None].update(trained=False, c1_shuffled_cer=math.nextafter(0.85, 0))
    rows[61, None].update(test_cer_final=math.nextafter(0.70, 1), c1_shuffled_cer=0)
    evidence, details = result(rows)
    assert evidence == Evidence(False, True, True, (), 4, 1)
    assert details[60]["triggered"] and details[60]["flagged_normal"]
    assert not details[61]["applicable"]


@pytest.mark.parametrize("j", [0, 1, 2])
def test_flagged_derangement_fails_one_seed_without_instability(j):
    rows = cell(draws=(0.75, 0.8, 0.8))
    rows[64, j]["trained"] = False
    evidence, details = result(rows)
    assert evidence == Evidence(True, False, False, (), 5, 0)
    assert details[64]["flagged_draws"] == [j] and details[64]["c2"] is False


def test_cap_and_missing_precede_failures_and_keep_reasons():
    rows = cell(draws=(0.75, 0.8, 0.8))
    rows[60, 0]["trained"] = False
    rows[60, None].update(trained=False, c1_shuffled_cer=0.5)
    del rows[61, None]["c1_shuffled_cer"]
    del rows[62, 1], rows[62, 2]
    rows[63, 0]["partial"] = True
    del rows[64, None], rows[64, 0]
    evidence, details = result(rows)
    assert evidence.c1 is evidence.c2 is None and evidence.unstable
    assert (evidence.applicable, evidence.failed) == (4, 1)
    assert len(evidence.missing) == 6 and len(details) == 5
    assert details[60]["c2"] is False and details[62]["n_draws"] == 1
    assert details[63]["triggered"] is None and details[64]["need"] is None
    assert details[63]["n_draws"] == 0
    empty, _ = assess("R", 3, [])
    assert empty.c1 is empty.c2 is None and len(empty.missing) == 10


@pytest.mark.parametrize("bad", [None, math.nan, math.inf, -math.inf, True, -0.1, "1"])
def test_invalid_evidence_and_no_substitution(bad):
    rows = cell(draws=(0.75, 0.8, 0.8))
    rows[60, 2]["test_cer_final"] = bad
    rows[61, None]["test_cer_final"] = bad
    rows[62, None]["c1_shuffled_cer"] = bad
    rows[63, 0]["test_cer_final"] = bad
    rows[64, 1]["trained"] = 1
    evidence, details = result(rows)
    assert evidence.c1 is evidence.c2 is None and len(evidence.missing) == 5
    assert details[62]["c2"] and all(details[s]["c2"] is None for s in (60, 61, 63, 64))
    json.dumps(details, allow_nan=False)


def test_incomplete_c1_or_c2_preserves_other_control():
    rows = cell()
    del rows[63, None]["c1_shuffled_cer"]
    evidence, _ = result(rows)
    assert evidence.c1 is None and evidence.c2 is True
    rows = cell(0.9, (1., 1., 1.))
    del rows[61, 2]
    evidence, details = result(rows)
    assert evidence.c2 is None and evidence.c1 is True and evidence.applicable == 0
    assert details[61]["triggered"] and details[61]["n_draws"] == 2


def test_nonfinite_draw_mean_is_incomplete():
    evidence, details = result(cell(draws=(0.75, 1e308, 1e308)))
    assert evidence.c2 is None and len(evidence.missing) == 5
    json.dumps(details, allow_nan=False)


def test_untriggered_extras_cannot_rescue_or_spoil():
    rows = cell(draws=(0.6, 1., 1.))
    assert result(rows)[0].c2 is False
    rows = cell(draws=(1., 0., 0.))
    rows[61, 2]["trained"] = False
    evidence, details = result(rows)
    assert evidence.c2 and details[61]["draws"] == [1.]


@pytest.mark.parametrize("change", [dict(seed=65), dict(seed=60.), dict(arm="E"), dict(budget=3),
                                     dict(j=True), dict(j=3), dict(seed=61)])
def test_wrong_or_duplicate_slot(change):
    rows = cell()
    rows[60, 0].update(change)
    with pytest.raises(ValueError):
        result(rows)
