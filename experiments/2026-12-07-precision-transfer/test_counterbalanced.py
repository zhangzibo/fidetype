import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compare import analyze
from test_compare import arm, cell, make, token


def assessment(role, joint):
    arms = []
    for matrix in (joint, zip(*joint)):
        excluded, right, wrong = map(sum, matrix)
        cells = [cell("high", right + wrong, wrong)] if right + wrong else []
        if excluded:
            cells.append(cell("low", excluded, 0, False))
        arms.append(arm(role, cells))
    result = make(*arms, contrast="selection")
    result["pairs"][0]["fixed_joint"] = joint
    for settings in result["settings"].values():
        settings["role"] = token(role)
    return result


def generated(x, *, identical=False):
    data = {"x": assessment("x", x), "y": assessment("y", list(map(list, zip(*x)))),
            "untouched": assessment("untouched", [[0, 0, 0], [0, 7, 1], [0, 0, 2]])}
    data["selectors"] = {}
    for name, role in (("a", "x"), ("b", "y")):
        manifest = dict(procedure=token("locked"), artifact=token("same" if identical else name),
                        visible_rosters=[token(role)])
        data["selectors"][name] = manifest
        wire = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
        for assessment_role in ("x", "y", "untouched"):
            data[assessment_role]["settings"][name]["selection"] = hashlib.sha256(wire).hexdigest()
    return {"counterbalanced": data}


@pytest.fixture
def identical_fits():
    joint = [[0, 0, 0], [0, 8, 0], [0, 0, 2]]
    data = generated(joint, identical=True)
    for role in ("x", "y", "untouched"):
        pair = data["counterbalanced"][role]["pairs"][0]
        pair["fixed_joint"] = joint
        pair["a"]["cells"] = [cell("high", 6, 2), cell("top", 4, 0)]
        # Same score bands and errors despite different observed alarm histories.
        pair["b"]["cells"] = [cell("top", 4, 0), cell("high", 3, 1), cell("high", 3, 1, clear=False)]
    return data


@pytest.mark.parametrize("role,high_n,high_wrong", [("x", 2, 2), ("y", 6, 1), ("untouched", 2, 2)])
def test_identical_fits_reject_conflicting_band_totals(identical_fits, role, high_n, high_wrong):
    pair = identical_fits["counterbalanced"][role]["pairs"][0]
    pair["b"]["cells"] = [cell("high", high_n, high_wrong), cell("top", 10-high_n, 2-high_wrong)]
    with pytest.raises(ValueError, match="score-band"):
        analyze(identical_fits)


def test_identical_fits_have_zero_decomposition(identical_fits):
    for report in analyze(identical_fits)["reports"].values():
        assert report["fixed_mix_difference"] == 0
        assert report["fixed_within_cell_difference"] == 0


@pytest.mark.parametrize("matrix,common,selection", [
    ([[2, 0, 0], [0, 5, 2], [0, 0, 1]], .2, 0),
    ([[0, 0, 2], [0, 7, 0], [0, 0, 1]], 0, .2),
])
def test_same_excess_errors_distinct_mechanisms(tmp_path, matrix, common, selection):
    path = tmp_path / "generated.json"
    path.write_text(json.dumps(generated(matrix)))
    run = subprocess.run([sys.executable, "-I", str(HERE/"compare.py"), str(path)],
                         capture_output=True, check=True)
    report = json.loads(run.stdout)
    assert report["pooled"] == report["per_block"][token("block")]
    contrasts = report["pooled"]["exposure_contrasts"]
    assert contrasts["common_wrong_per_item"]["balanced"] == pytest.approx(common)
    assert contrasts["selection_wrong_per_item"]["balanced"] == pytest.approx(selection)
    assert contrasts["wrong_per_item_difference"] == pytest.approx(
        dict(x_minus_untouched=.1, untouched_minus_y=.3, balanced=.2))


def test_empty_common_support_and_confounding():
    data = generated([[0, 0, 5], [5, 0, 0], [0, 0, 0]])
    assert analyze(data)["pooled"]["exposure_contrasts"]["common_error_difference"]["balanced"] is None
    for settings in data["counterbalanced"]["y"]["settings"].values():
        settings["partition"] = token("other")
    with pytest.raises(ValueError, match="confounded"):
        analyze(data)


def test_general_difference_between_fits_cancels_in_each_direction():
    joint = [[0, 0, 0], [0, 7, 1], [0, 0, 2]]
    data = generated(joint)
    y = data["counterbalanced"]["y"]
    y["pairs"] = assessment("y", joint)["pairs"]
    pooled = analyze(data)["pooled"]
    assert pooled["assessments"]["untouched"]["wrong_per_candidate_difference"] == pytest.approx(.1)
    assert list(pooled["exposure_contrasts"]["common_error_difference"].values()) == [0, 0, 0]


def test_manifest_drift_and_untouched_reuse():
    data = generated([[0, 0, 0], [0, 10, 0], [0, 0, 0]])
    obj = data["counterbalanced"]
    artifact = obj["selectors"]["b"]["artifact"]
    obj["selectors"]["b"]["artifact"] = token("replacement")
    with pytest.raises(ValueError, match="manifest identity"):
        analyze(data)
    obj["selectors"]["b"]["artifact"] = artifact
    for name in ("a", "b"):
        obj["untouched"]["pairs"][0][name]["roster"] = token("y")
    with pytest.raises(ValueError, match="overlap"):
        analyze(data)


def test_missing_direction_or_unverified_exposure():
    data = generated([[0, 0, 0], [0, 10, 0], [0, 0, 0]])
    obj = data["counterbalanced"]
    y = obj.pop("y")
    with pytest.raises(ValueError, match="missing"):
        analyze(data)
    obj["y"] = y
    obj["selectors"]["b"]["visible_rosters"] = [token("x")]
    with pytest.raises(ValueError, match="exposure"):
        analyze(data)
