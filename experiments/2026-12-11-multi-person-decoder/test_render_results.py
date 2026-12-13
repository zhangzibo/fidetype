"""Synthetic scorer aggregates only."""

import json
from copy import deepcopy
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import render_results as renderer


def generated():
    states = dict.fromkeys(renderer.UNITS, "N")
    states.update({"J-25-s1": "done", "J-25-s2": "cut", "L-100-s1": "failed", "J-200-s2": "CPU cap"})
    guard = dict(label="T-Q", wrong=5, commits=80, items=200, precision=.9375, coverage=.4,
                 lb95=.025, ub95=.13, per_item_ub95=.052)
    cell = dict(decoder={"primary": {"17": [3, 8, 6, 5, 4, 10]}},
                rates={"primary": {"PER": .375, "WER": 1.2, "CER": .4}}, guard=guard,
                calibration={"high": {"0.99": {"n": 0, "error": None}}, "ece": None})
    cells = {"J-25-s1": cell}
    h = {k: {"result": "N"} for k in ("H0", "H1", "H2", "H3", "H4", "HG1", "HG2", "HG3")}
    for suffix in ("", "-W"):
        for name, keys in (("H1", ("25", "50", "100")), ("H2", ("L", "LLONG"))):
            h[name+suffix] = dict(result="N", comparisons={k: {"result": "N"} for k in keys})
    h["HG1"].update(nonvacuous=1, abstention_only=False)
    for name in ("HG2", "HG3"):
        h[name]["seeds"] = ["N", "N"]
    return dict(plan_sha256=renderer.PLAN, decoder_label="M-N", guard_label="G-N", hypotheses=h,
                conditions=cells, units=states, drop_ltt_report_only=.92, threshold_floor=.90)


def test_cli_renders_scorer_states_and_metrics(tmp_path):
    data = generated()
    source = tmp_path / "synthetic.json"
    target = tmp_path / "synthetic.md"
    source.write_text(json.dumps(data))
    subprocess.run([sys.executable, "-I", "-B", str(HERE/"render_results.py"), str(source),
                    "--output", str(target)], check=True)
    report = target.read_text(encoding="utf-8")
    assert "| J-25-s1 | done | 0.375 | 1.2 | 0.4 |" in report
    assert "| J-25-s2 | cut | Not reported |" in report
    assert "| L-100-s1 | failed |" in report and "| J-200-s2 | CPU cap |" in report
    g = data["conditions"]["J-25-s1"]["guard"]
    assert (f"| J-25-s1 | guard | T-Q | 200 | 80 | 5 | 0.9375 | {g['lb95']:.6g} | "
            f"{g['ub95']:.6g} | {g['per_item_ub95']:.6g} | 0.4 |") in report
    assert "**M-N**" in report and "**G-N**" in report and "| H1-W | N |" in report
    assert report.index("| E-O12 (O-full) |") < report.index("| J-25-s1 | guard |")
    assert "LTT threshold (report only): 0.92" in report
    assert "Operational guard threshold floor: 0.9" in report
    assert "eight test sessions and exclude calibration-draw variance" in report
    assert "one-seed comparison covers only that calibration draw" in report


def test_comparisons_qualifiers_abstention_and_empty_denominators():
    data = generated()
    h = data["hypotheses"]
    h["H1-W"]["comparisons"]["25"] = dict(result="pass", delta=-.1, lower=-.15, upper=-.02,
                                            per_seed={"1": -.1})
    h["HG1"].update(result="pass", abstention_only=True, nonvacuous=0)
    h["HG3"].update(result="fail", seeds=["too few items", "too few items"])
    h["HG2"].update(result="fail", seeds=["fail", "fail"])
    data["guard_label"] = "G-V"
    data["qualifiers"] = ["1 seed at K = 25"]
    data["conditions"]["J-25-s1"]["guard"] = dict(label="T-V", wrong=0, commits=0, items=200,
                                                   precision=None, coverage=0, lb95=0, ub95=1, per_item_ub95=.015)
    for uid in renderer.UNITS:
        if uid != "J-25-s2":
            data["units"][uid] = "done"
            if not uid.startswith("LSHUF"):
                data["conditions"][uid] = deepcopy(data["conditions"]["J-25-s1"])
    report = renderer.render(data)
    assert "| H1-W | J-25 − O-25 | WER | pass | -0.1 | -0.15 | -0.02 | -0.1 | Not reported |" in report
    assert "1 seed at K = 25" in report and "passed by abstention only" in report
    assert "| guard | T-V | 200 | 0 | 0 | — | 0 | 1 |" in report and "too few items" in report


def test_only_known_fields_and_unit_names_are_printed():
    data = generated()
    sentinel = "SYNTHETIC_UNREGISTERED"
    data[sentinel] = data["conditions"][sentinel] = data["units"][sentinel] = sentinel
    data["conditions"]["J-25-s1"]["rates"]["primary"][sentinel] = sentinel
    assert sentinel not in renderer.render(data)
    data["conditions"]["J-25-s1"]["rates"]["primary"]["WER"] = sentinel
    with pytest.raises(ValueError, match="invalid aggregate measure") as error:
        renderer.render(data)
    assert sentinel not in str(error.value)


def test_fault_summary_suppresses_reason_and_measurements():
    report = renderer.render(dict(decoder_label="M-X", guard_label="G-X", condition_label="T-X",
                                  reason="SYNTHETIC_DETAIL"))
    assert all(label in report for label in ("M-X", "G-X", "T-X", "No result"))
    assert "SYNTHETIC_DETAIL" not in report and "Primary WER" not in report


@pytest.mark.parametrize("fault", ["labels only", "wrong pin", "missing H1", "missing HG2",
                                   "unsupported decoder", "unsupported guard", "false fault"])
def test_cli_rejects_unsupported_verdict(tmp_path, fault):
    data = generated()
    if fault == "labels only":
        data = dict(decoder_label="M-P", guard_label="G-P")
    elif fault == "wrong pin":
        data["plan_sha256"] = "0" * 64
    elif fault.startswith("missing "):
        del data["hypotheses"][fault.split()[1]]
    elif fault == "unsupported decoder":
        data["decoder_label"] = "M-P"
    elif fault == "unsupported guard":
        data["guard_label"] = "G-P"
    else:
        data.update(decoder_label="M-X", guard_label="G-P", condition_label="T-X")
    path = tmp_path / "generated.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    result = subprocess.run([sys.executable, "-I", "-B", str(HERE/"render_results.py"), str(path)],
                            capture_output=True)
    assert result.returncode != 0 and result.stdout == b""


def test_observed_partial_failure_and_unreported_thresholds():
    data = generated()
    data["conditions"]["J-25-s1"]["guard"].update(label="T-F", wrong=10, commits=10, precision=0,
                                                  coverage=.05, lb95=.741, ub95=1)
    data["guard_label"] = "G-F"
    # Section 9b: an observed T-F fails HG1 even when other conditions are missing.
    with pytest.raises(ValueError, match="HG1"):
        renderer.render(data)
    data["hypotheses"]["HG1"].update(result="fail", complete=False)
    del data["drop_ltt_report_only"], data["threshold_floor"]
    report = renderer.render(data)
    assert "**G-F**" in report and "| HG1 | fail |" in report
    assert "HG1 failed on an observed T-F condition. Some registered conditions were not scored." in report
    assert "LTT threshold (report only): Not reported" in report
    assert "Operational guard threshold floor: Not reported" in report


def passing_summary():
    data = generated()
    cell = data["conditions"]["J-25-s1"]
    cell["guard"].update(label="T-P", wrong=0, precision=1, lb95=0, ub95=.037, per_item_ub95=.015)
    cell["calibration"].update(ece=.04, high={"0.99": {"n": 40, "error": 0}})
    for uid in renderer.UNITS:
        data["units"][uid] = "done"
        if not uid.startswith("LSHUF"):
            data["conditions"][uid] = deepcopy(cell)
    h = data["hypotheses"]
    passed = dict(result="pass", delta=-.11, lower=-.13, upper=-.09, per_seed={"1": -.11, "2": -.11})
    h["H0"] = deepcopy(passed)
    h["H3"] = dict(passed, per_seed={"1": -.11})
    for name in ("H1", "H2", "H1-W", "H2-W"):
        h[name]["result"] = "pass"
        for key in h[name]["comparisons"]:
            h[name]["comparisons"][key] = deepcopy(passed)
    for name in ("HG2", "HG3"):
        h[name].update(result="pass", seeds=["pass", "pass"])
    h["HG1"].update(result="pass", nonvacuous=len(data["conditions"]))
    data.update(decoder_label="M-P", guard_label="G-P", qualifiers=["+parity"])
    return data


@pytest.mark.parametrize("fault", ["H1 budget", "HG2 seed", "HG2 condition", "HG3 calibration",
                                   "H2 missing seed", "H1-W sign", "H0 bound", "H3 parity", "HG1 incomplete"])
def test_decisive_components_before_publication(tmp_path, fault):
    data = passing_summary()
    assert "**M-P**" in renderer.render(data) and "**G-P**" in renderer.render(data)
    h = data["hypotheses"]
    if fault == "H1 budget":
        h["H1"]["comparisons"]["50"].update(result="fail", upper=.01)
    elif fault == "HG2 seed":
        h["HG2"]["seeds"][1] = "fail"
    elif fault == "HG2 condition":
        data["conditions"]["J-200-s2"]["guard"].update(label="T-Q", wrong=5, precision=.9375,
                                                       lb95=.025, ub95=.13, per_item_ub95=.052)
    elif fault == "HG3 calibration":
        data["conditions"]["J-200-s1"]["calibration"]["high"]["0.99"]["n"] = 29
    elif fault == "H2 missing seed":
        del h["H2"]["comparisons"]["LLONG"]["per_seed"]["2"]
    elif fault == "H1-W sign":
        h["H1-W"]["comparisons"]["25"]["per_seed"]["2"] = .01
    elif fault == "H0 bound":
        h["H0"]["upper"] = 0
    elif fault == "H3 parity":
        h["H3"]["upper"] = .05
    else:
        del data["conditions"]["LIN-200-s1"]
    path, target = tmp_path/"generated.json", tmp_path/"generated.md"
    path.write_text(json.dumps(data))
    target.write_bytes(b"prior")
    run = subprocess.run([sys.executable, "-I", "-B", str(HERE/"render_results.py"), str(path),
                          "--output", str(target)], capture_output=True)
    assert run.returncode != 0 and not run.stdout and target.read_bytes() == b"prior"


def test_cut_label_free_share():
    data = generated()
    data["units"]["JSHUF-200-s1"] = "cut"
    data["label_free_share"] = None
    assert "Descriptive label-free share: N (cut)." in renderer.render(data)
    data["units"]["JSHUF-200-s1"] = "failed"
    assert "Descriptive label-free share: —." in renderer.render(data)
