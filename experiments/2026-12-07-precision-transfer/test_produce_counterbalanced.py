import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compare import FACTORS, analyze
from produce_counterbalanced import produce


def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@pytest.fixture
def source():
    data = dict(registration=sha("registration"), selectors={}, assessments={})
    for role in ("x", "y", "untouched"):
        blocks = []
        for index in range(2):
            ids = [sha([role, index, i]) for i in range(9)]
            block = dict(block=sha(index), ids=ids)
            for arm in ("a", "b"):
                rows = []
                for i, key in enumerate(ids):
                    state = i // 3 if arm == "a" else i % 3
                    score = (.90, .99, .995)[state]
                    rows.append(dict(id=key, score=score, gate=True, wrong=state == 2, alarm_clear=i != 8))
                block[arm] = dict(artifact=sha(arm), threshold=.995 if index == 0 else None, decisions=rows)
            blocks.append(block)
        data["assessments"][role] = dict(settings={}, blocks=blocks)
    for arm, exposed in (("a", "x"), ("b", "y")):
        visible = [block["ids"].copy() for block in data["assessments"][exposed]["blocks"]]
        data["selectors"][arm] = dict(procedure=sha("procedure"), artifact=sha(arm), visible_ids=visible)
        manifest = dict(procedure=sha("procedure"), artifact=sha(arm), visible_rosters=list(map(sha, visible)))
        for role, assessment in data["assessments"].items():
            cfg = {k: sha(k) for k in FACTORS}
            cfg.update(role=sha(role), selection=sha(manifest))
            assessment["settings"][arm] = cfg
    return data


def test_cli_to_reviewed_comparison(source, tmp_path):
    path = tmp_path / "generated.json"
    path.write_text(json.dumps(source), encoding="utf-8")
    def run(name, input_path):
        return subprocess.check_output([sys.executable, "-I", "-B", str(HERE/name), str(input_path)])
    output = run("produce_counterbalanced.py", path)
    aggregate = json.loads(output)["counterbalanced"]
    for role, assessment in source["assessments"].items():
        for i, block in enumerate(assessment["blocks"]):
            pair = aggregate[role]["pairs"][i]
            assert pair["fixed_joint"] == [[1]*3 for _ in range(3)]
            assert pair["a"]["roster"] == pair["b"]["roster"] == sha(block["ids"])
            assert all(key.encode() not in output for key in block["ids"])
    path.write_bytes(output)
    report = json.loads(run("compare.py", path))["reports"]["x"]["totals"]["a"]
    assert [(report[s]["candidates"], report[s]["wrong"]) for s in
            ("fixed", "certified_fixed", "certified_threshold", "deployed")] == [(12,6),(6,3),(3,3),(2,2)]


@pytest.mark.parametrize("fault", ["partial overlap", "cross-block overlap", "duplicate", "reorder",
                                   "truncated", "exposure", "settings", "artifact", "missing loss"])
def test_invalid_evidence(source, fault):
    x = source["assessments"]["x"]
    block = source["assessments"]["untouched"]["blocks"][0]
    rows = block["b"]["decisions"]
    if fault in ("partial overlap", "cross-block overlap", "duplicate"):
        key = {"partial overlap": x["blocks"][1]["ids"][4],
               "cross-block overlap": source["assessments"]["untouched"]["blocks"][1]["ids"][1],
               "duplicate": block["ids"][1]}[fault]
        block["ids"][0] = key
        for arm in ("a", "b"):
            block[arm]["decisions"][0]["id"] = key
    elif fault == "reorder":
        rows.reverse()
    elif fault == "truncated":
        rows.pop()
    elif fault == "exposure":
        source["selectors"]["a"]["visible_ids"][0].reverse()
    elif fault == "settings":
        x["settings"]["b"]["gate"] = sha("changed")
    elif fault == "artifact":
        block["b"]["artifact"] = sha("other")
    else:
        rows[0]["wrong"] = None
    with pytest.raises(ValueError):
        produce(source)


@pytest.mark.parametrize("field", ["block", "registration", "settings"])
def test_cli_rejects_exported_item_identifier(source, tmp_path, field):
    assessments = source["assessments"]
    item_id = assessments["untouched"]["blocks"][-1]["ids"][-1]
    if field == "registration":
        source["registration"] = item_id
    else:
        for assessment in assessments.values():
            if field == "block":
                assessment["blocks"][0]["block"] = item_id
            else:
                for settings in assessment["settings"].values():
                    settings["gate"] = item_id
    path = tmp_path / "generated.json"
    path.write_text(json.dumps(source), encoding="utf-8")
    run = subprocess.run([sys.executable, "-I", "-B", str(HERE/"produce_counterbalanced.py"), str(path)],
                         capture_output=True)
    assert run.returncode != 0 and run.stdout == b""
    assert b"collides with a private item identifier" in run.stderr
    assert all(key.encode() not in run.stderr for assessment in assessments.values()
               for block in assessment["blocks"] for key in block["ids"])


def test_excluded_and_low_scores(source):
    rows = source["assessments"]["x"]["blocks"][0]["a"]["decisions"]
    rows[6].update(gate=False, wrong=None)
    rows[7].update(score=None, wrong=None)
    rows[8].update(score=.89)
    pair = produce(source)["counterbalanced"]["x"]["pairs"][0]
    assert pair["fixed_joint"] == [[2,2,2],[1,1,1],[0,0,0]]
    cells = {c["band"]: c for c in pair["a"]["cells"]}
    assert (cells["excluded"]["n"], cells["excluded"]["wrong"]) == (2,0)
    assert (cells["low"]["n"], cells["low"]["wrong"]) == (1,1)


def test_paired_errors_and_newly_selected_errors_have_distinct_signs(source):
    block = source["assessments"]["x"]["blocks"][0]
    for index in (1, 3):
        block["a"]["decisions"][index].update(score=.99, wrong=True)
    # Item 1 goes from wrong to right. Item 3 leaves the fixed candidate set.
    report = analyze(produce(source))["per_block"][block["block"]]["assessments"]["x"]
    assert report["common_wrong_per_item"] == pytest.approx(-1/9)
    assert report["selection_wrong_per_item"] == pytest.approx(-1/9)
    assert report["wrong_per_item_difference"] == pytest.approx(-2/9)
