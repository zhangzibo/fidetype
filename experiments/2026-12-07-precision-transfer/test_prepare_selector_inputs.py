import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from prepare_selector_inputs import prepare
from produce_counterbalanced import produce, roster_hash
from test_produce_counterbalanced import sha, source  # shared synthetic decision export fixture


@pytest.fixture
def assignments(source):
    return {
        role: [dict(block=b["block"], ids=b["ids"].copy(), roster=sha(b["ids"]))
               for b in assessment["blocks"]]
        for role, assessment in source["assessments"].items()
    }


def run_cli(src, arm, dest):
    return subprocess.run([sys.executable, "-I", "-B", str(HERE / "prepare_selector_inputs.py"),
                           str(src), "--selector", arm, "--output", str(dest)], capture_output=True)


def test_selector_files_to_producer(tmp_path, assignments, source):
    master = tmp_path / "master.json"
    master.write_text(json.dumps(assignments), encoding="utf-8")
    for arm, role in (("a", "x"), ("b", "y")):
        dest = tmp_path / f"{arm}.json"
        result = run_cli(master, arm, dest)
        assert result.returncode == 0 and result.stdout == result.stderr == b""
        packet = json.loads(dest.read_bytes())
        assert packet == {"visible_ids": [b["ids"] for b in assignments[role]],
                          "visible_rosters": [b["roster"] for b in assignments[role]]}
        source["selectors"][arm]["visible_ids"] = packet["visible_ids"]
    selectors = produce(source)["counterbalanced"]["selectors"]
    for arm in selectors:
        assert selectors[arm]["visible_rosters"] == json.loads((tmp_path / f"{arm}.json").read_bytes())["visible_rosters"]
    original = dest.read_bytes()
    assert run_cli(master, "a", dest).returncode != 0 and dest.read_bytes() == original


@pytest.mark.parametrize("fault", ["overlap", "repeat", "order", "missing", "duplicate block", "budget",
                                   "unseen stale hash", "extra field", "leaking hash", "leaking block"])
def test_reject_entire_assignment_for_either_arm(assignments, fault):
    x, y, held = (assignments[r] for r in ("x", "y", "untouched"))
    if fault == "overlap":
        held[1]["ids"][0] = y[0]["ids"][1]
    elif fault == "repeat":
        x[0]["ids"][0] = x[0]["ids"][1]
    elif fault == "order":
        held.reverse()
    elif fault == "missing":
        y.pop()
    elif fault == "duplicate block":
        for blocks in assignments.values():
            blocks[1]["block"] = blocks[0]["block"]
    elif fault == "budget":
        y[0]["ids"].append(y[1]["ids"].pop())
    elif fault == "unseen stale hash":
        held[0]["ids"].reverse()
    elif fault == "extra field":
        x[0]["outcomes"] = []
    elif fault == "leaking hash":
        held[0]["ids"][0] = x[0]["roster"]
    else:
        for blocks in assignments.values():
            blocks[0]["block"] = held[0]["ids"][0]
    if fault != "unseen stale hash":
        for blocks in assignments.values():
            for b in blocks:
                b["roster"] = sha(b["ids"])
    for arm in ("a", "b"):
        with pytest.raises(ValueError):
            prepare(assignments, arm)


def test_untouched_budget_can_differ(assignments):
    b = assignments["untouched"][0]
    b["ids"].pop()
    b["roster"] = roster_hash(b["ids"])
    assert prepare(assignments, "a")["visible_ids"][0] == assignments["x"][0]["ids"]


def test_duplicate_json_key_leaves_no_output(tmp_path, assignments):
    master, dest = tmp_path / "master.json", tmp_path / "a.json"
    master.write_text('{"x":null,' + json.dumps(assignments)[1:], encoding="utf-8")
    result = run_cli(master, "a", dest)
    assert result.returncode != 0 and not result.stdout and not dest.exists()
    assert not any(item.encode() in result.stderr for b in assignments["untouched"] for item in b["ids"])
