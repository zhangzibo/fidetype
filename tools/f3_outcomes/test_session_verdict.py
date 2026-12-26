"""Generated decisions only. No scores, statistical inference or experiment imports."""
from itertools import product
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.f3_outcomes import session_verdict as v  # noqa: E402
from tools.f3_outcomes.f3_outcomes import Scope, check_table  # noqa: E402


ARMS = ("E0_12", "E_12", "E0_3", "E_3", "E0_24", "E_24")
CONTROLS = ("R_12", "E0_12", "E_12", "R_3", "E0_3", "E_3", "R_24", "E0_24", "E_24")
PASS = v.Evidence(True, True, False, (), 0, 0)
WITHHELD = {"primary", "coverage", "d_core", "d_all"}


def inputs():
    return dict.fromkeys(ARMS, "NULL"), dict.fromkeys(CONTROLS, PASS)


def test_full_registered_table():
    assert v.CORE == v.ALL == Scope(ARMS, ARMS, CONTROLS)
    # Independent flags include H and neg simultaneously, beyond reachable cells.
    assert check_table(v.CORE, v.ALL, v.outcome) == 2_097_152


@pytest.mark.parametrize("name", ARMS)
def test_all_complete_combinations_and_reachability(name):
    baseline = "R_" + name.split("_")[1]
    reached = set()
    cases = product(("WIN", "NEG", "NULL", "INC"), (False, True), (False, True), (False, True))
    for raw, c1, c2, r in cases:
        decisions, evidence = inputs()
        decisions[name] = raw
        evidence[name] = v.Evidence(c1, c2, False, (), 5, int(not c1))
        evidence[baseline] = v.Evidence(False, r, False, (), 1, 1)  # descriptive C1(R)
        report = v.classify(decisions, evidence)
        cell = report["cells"][name]
        expected = {"WIN": "H" if c1 and c2 else "invalid-win", "NEG": "neg",
                    "NULL": "NULL", "INC": "INC"}[raw]
        assert cell["verdict"] == expected and not cell["reasons"]
        assert cell["arm"] == evidence[name] and cell["baseline"] == evidence[baseline]
        assert cell["qualifier"] == ("R-reads" if r else "R-no-read")
        reasons = [f"{expected}({name})"] if expected in ("H", "neg") else []
        reasons += [f"C2-fail({k})" for k in CONTROLS if not evidence[k].c2]
        assert report["coverage"] == (" + ".join(reasons) or "D")
        assert report["d_core"] is report["d_all"] is (not reasons)
        primary = "not-supported"
        if name == "E0_12" and expected in ("H", "INC"):
            primary = "success" if expected == "H" else "inconclusive"
        assert report["primary"] == primary
        reached.add((raw, c1, c2, r))
    assert len(reached) == 32


def test_mixed_causes_shared_baseline_and_primary():
    decisions, evidence = inputs()
    decisions.update(E0_12="WIN", E_12="NEG", E0_3="NEG", E_24="WIN")
    for key in ("E0_3", "R_12", "R_24"):
        evidence[key] = PASS._replace(c2=False)
    report = v.classify(decisions, evidence)
    assert report["coverage"] == ("H(E0_12) + H(E_24) + neg(E_12) + neg(E0_3) + "
                                  "C2-fail(R_12) + C2-fail(E0_3) + C2-fail(R_24)")
    assert report["primary"] == "success"
    assert all(report["cells"][k]["qualifier"] == "R-no-read" for k in ARMS[:2])


def test_cap_incompleteness_precedes_flags_and_preserves_other_cells():
    decisions, evidence = inputs()
    decisions["E0_12"] = "WIN"
    del decisions["E_24"]
    del evidence["R_3"]
    evidence["E_24"] = v.Evidence(None, None, True, ("missing normal", "required extra"), 2, 1)
    evidence["R_24"] = PASS._replace(unstable=True)
    report = v.classify(decisions, evidence, missing={"E_24": ("cap", "pairing", "audit")})
    assert report["status"] == "incomplete" and WITHHELD.isdisjoint(report)
    cells = report["cells"]
    assert tuple(cells) == ARMS and cells["E0_12"]["verdict"] == "H"
    assert cells["E0_24"]["verdict"] == "unstable"
    assert cells["E_24"]["verdict"] == "incomplete"
    assert set(cells["E_24"]["reasons"]) == {
        "cap", "pairing", "audit", "missing decision", "E_24: missing normal", "E_24: required extra",
        "E_24: missing C1", "E_24: missing C2", "E_24: unstable normal", "R_24: unstable normal"}
    for k in ("E0_3", "E_3"):
        assert cells[k]["qualifier"] == "R-not-tested" and "R-not-tested" in cells[k]["reasons"]


@pytest.mark.parametrize("reason", ["cap", "missing pairing", "missing audit"])
def test_pair_gap_alone_withholds_full_study(reason):
    report = v.classify(*inputs(), missing={"E_3": (reason,)})
    assert report["status"] == "incomplete" and WITHHELD.isdisjoint(report)
    assert report["cells"]["E_3"]["reasons"] == (reason,)
    assert report["cells"]["E0_3"]["verdict"] == "NULL"


@pytest.mark.parametrize("key", CONTROLS)
def test_flagged_normal_blocks_exactly_its_pairs(key):
    decisions, evidence = inputs()
    evidence[key] = PASS._replace(unstable=True)
    report = v.classify(decisions, evidence)
    assert report["status"] == "unstable" and WITHHELD.isdisjoint(report)
    affected = [k for k, cell in report["cells"].items() if cell["verdict"] == "unstable"]
    assert affected == ([k for k in ARMS if k.endswith(key[1:])] if key.startswith("R") else [key])
    if key.startswith("R"):
        assert all(report["cells"][k]["qualifier"] is None for k in affected)


def test_stopped_before_downstream_decisions():
    reasons = ("admission", "source failure")
    report = v.classify({}, {}, missing={"E_3": ("cap",)}, stopped=reasons)
    assert report == dict(status="stopped", reasons=reasons)


@pytest.mark.parametrize("change", [dict(c1=None), dict(c2=None), dict(missing=("extra",))])
def test_incomplete_control_cannot_be_vacuous_or_failed(change):
    decisions, evidence = inputs()
    evidence["R_12"] = PASS._replace(**change)
    result = v.classify(decisions, evidence)
    assert result["status"] == "incomplete" and WITHHELD.isdisjoint(result)
    assert all(result["cells"][k]["verdict"] == "incomplete" for k in ARMS[:2])


def test_reject_malformed_or_extra_decisions():
    decisions, evidence = inputs()
    for d, e in [(dict(decisions, E_3="D"), evidence), (dict(decisions, E_6="NEG"), evidence),
                 (decisions, dict(evidence, R_6=PASS))]:
        with pytest.raises(ValueError):
            v.classify(d, e)
    for change in (dict(c1=False), dict(c2=1), dict(applicable=6), dict(failed=True), dict(missing="cap")):
        with pytest.raises(ValueError):
            v.classify(decisions, dict(evidence, E_3=PASS._replace(**change)))
