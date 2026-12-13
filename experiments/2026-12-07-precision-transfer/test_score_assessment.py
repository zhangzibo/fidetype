"""Generated private inputs only, including both CLI stages of the curator path."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from score_assessment import score_row
from test_produce_counterbalanced import source
from test_run_counterbalanced import bundle, invoke


def run_cli(tmp_path, files, arm, fault=None):
    frozen = json.loads(json.dumps(files["scored-" + arm]))
    rows = []
    for section in frozen["assessments"].values():
        for block in section["blocks"]:
            for decision in block.pop("decisions"):
                wrong = decision.pop("wrong")
                item = decision["id"]
                rows.append(dict(decision, words=["other" if wrong else "Generated", "suffix"]))
                (tmp_path / (item + ".json")).write_text(json.dumps(dict(id=item, truth="Generated target")))
    if fault == "reference":
        (tmp_path / (rows[0]["id"] + ".json")).write_text(json.dumps(dict(id=rows[1]["id"], truth="private")))
    elif fault == "order":
        rows[:2] = reversed(rows[:2])
    elif fault == "missing":
        rows.pop()
    elif fault == "extra":
        rows.append(rows[0])
    elif fault == "selection":
        del frozen["assessments"]["x"]["settings"]["selection"]
    elif fault == "artifact":
        del frozen["assessments"]["untouched"]["blocks"][0]["artifact"]
    manifest = tmp_path / "private-marker.jsonl"
    manifest.write_text("".join(json.dumps(obj) + "\n" for obj in [frozen, *rows]))
    assignment = tmp_path / "assignment.json"
    assignment.write_text(json.dumps(files["assignment"]))
    return subprocess.run([sys.executable, "-I", "-B", str(HERE / "score_assessment.py"),
                           "--assignment", str(assignment), "--references", str(tmp_path),
                           "--frozen", str(manifest)], capture_output=True, timeout=10)


def test_curator_cli(tmp_path, bundle):
    files, expected_report = bundle
    for arm in ("a", "b"):
        proc = run_cli(tmp_path, files, arm)
        assert proc.returncode == 0 and not proc.stderr
        assert b"Generated" not in proc.stdout and b"suffix" not in proc.stdout
        scored = json.loads(proc.stdout)
        assert scored == files["scored-" + arm]
        files["scored-" + arm] = scored
    report = invoke(tmp_path, files)
    assert report.returncode == 0 and json.loads(report.stdout) == expected_report


@pytest.mark.parametrize("fault", ["reference", "order", "missing", "extra", "selection", "artifact"])
def test_refusal(tmp_path, bundle, fault):
    proc = run_cli(tmp_path, bundle[0], "a", fault)
    assert proc.returncode == 1 and proc.stdout == b""
    assert proc.stderr.splitlines() == [b"Incomplete or invalid assessment evidence."]


@pytest.mark.parametrize(("words", "truth", "wrong"), [
    (["Alpha"], " Alpha\t", False), (["Alpha"], "Alpha beta", True),
    (["Alpha", "beta"], "\nAlpha\tgamma ", False), (["Alpha", "beta"], "Alpha", False),
    (["Alpha"], "alpha", True), (["Alpha"], "Alpha!", True), (["Alpha"], None, True),
    (["Alpha"], "", True),
])
def test_loss(tmp_path, words, truth, wrong):
    item = "1" * 64
    (tmp_path / (item + ".json")).write_text(json.dumps(dict(id=item, truth=truth)))
    row = dict(id=item, words=words, score=.2, gate=True, alarm_clear=False)
    assert score_row(row, item, tmp_path)["wrong"] is wrong


@pytest.mark.parametrize(("gate", "score"), [(True, None), (False, .999)])
def test_excluded_needs_no_label(tmp_path, gate, score):
    item = "1" * 64
    row = dict(id=item, words=[], score=score, gate=gate, alarm_clear=False)
    assert score_row(row, item, tmp_path) == dict(id=item, gate=gate, score=score, alarm_clear=False, wrong=None)
