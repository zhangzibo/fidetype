"""CPU checks of the capture boundary with generated inputs only."""

import ast
import copy
import dataclasses
import json
import math
import sys
from itertools import chain
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from fidetype.trust.adaptive import DEFAULT_EVIDENCE_GATE, GuardedUpdateLoop
from fidetype.trust.commit_score import prefix_right
from fidetype.trust.session_risk import SessionRiskMonitor

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from capture_guard import capture_guard
from score_assessment import score_arm
from test_produce_counterbalanced import source
from test_run_counterbalanced import bundle


@pytest.fixture(scope="module")
def original():
    # Execute only these small definitions, never the runners' module-level code or imports.
    env = dict(np=np, math=math, dataclasses=dataclasses, prefix_right=prefix_right)
    for rel, names in [
        ("2026-11-23-e2-self-teaching-t15/e2.py", {"norm"}),
        ("2026-12-04-commit-guard-v2/cg2.py",
         {"prefix_out", "gate_ok", "first_word_right", "fw_entry", "PrecisionEAlarm"}),
    ]:
        path = HERE.parent / rel
        tree = ast.parse(path.read_text(encoding="utf-8"))
        tree.body = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names]
        assert len(tree.body) == len(names)
        exec(compile(tree, str(path), "exec"), env)
        env["E"] = SimpleNamespace(norm=env["norm"])
    return SimpleNamespace(**env)


@pytest.fixture
def loop(original):
    class State:
        gate_violation = GuardedUpdateLoop.gate_violation
        commit_gate = DEFAULT_EVIDENCE_GATE

    state = State()
    state.monitor = SessionRiskMonitor(gamma=.9)
    state.e_alarm = original.PrecisionEAlarm(.05, threshold=1.5)
    return state


def view(original, chosen="first", words=("first", "tail"), risk=.2, scores=(.99, .4)):
    # Supply the decoder-side protocol to the original prefix_out, including capped prefix commits.
    result = SimpleNamespace(choices=[chosen], action="commit", guard_risk=risk, p_top1=.8, commit_score=.6)
    guard = SimpleNamespace(commit_unit="prefix", _layer=None,
                            _codec=SimpleNamespace(events=lambda lp, scale: ([], None)),
                            _run_layer=lambda layer, events: SimpleNamespace(guard=None),
                            _prefix_mono=lambda sd, events: (scores, words),
                            _gate_final=lambda sd, events: (result,), _result=lambda r: r)
    return original.prefix_out(guard, None, None)


@pytest.mark.parametrize(("options", "gate", "score"), [
    ({}, True, .99), ({"scores": (0., 0.)}, True, 0.), ({"risk": 1.0}, False, .99),
    ({"risk": math.nan}, False, .99),
    ({"chosen": ""}, False, .99), ({"chosen": "else"}, True, None),
    ({"scores": None}, True, None), ({"scores": (math.nan, .4)}, True, None),
    ({"scores": (-math.inf, .4)}, True, None), ({"scores": (math.inf, .4)}, True, None),
    ({"chosen": "", "words": (), "scores": None}, False, None),
])
def test_original_view(original, loop, options, gate, score):
    v = view(original, **options)
    row = capture_guard("1" * 64, v, loop)
    assert row["gate"] is original.gate_ok(loop, v) is gate
    assert row == dict(id="1" * 64, words=v["words"], gate=gate, score=score, alarm_clear=True)
    historical, _ = original.fw_entry(v, None, gate)
    assert historical.tolist() == ([score] if gate and score is not None else [])
    v["words"].append("later")
    assert "later" not in row["words"]


@pytest.mark.parametrize("alarm", ["monitor", "e_alarm"])
def test_triggering_item_uses_prior_state(original, loop, alarm):
    v = view(original)
    before = capture_guard("a" * 64, v, loop)
    assert getattr(loop, alarm).update(1)
    after = capture_guard("b" * 64, v, loop)
    assert before["alarm_clear"] is True and after["alarm_clear"] is False
    assert after["score"] == before["score"] and before["gate"] and after["gate"]


def test_bad_state_is_private(original, loop):
    del loop.e_alarm
    with pytest.raises(ValueError, match="^Incomplete or invalid frozen guard capture\\.$") as caught:
        capture_guard("c" * 64, view(original), loop)
    assert caught.value.__context__ is None


def test_capture_then_join(original, loop, bundle, tmp_path):
    files, _ = bundle
    manifest = copy.deepcopy(files["scored-a"])
    rows = []
    for section in manifest["assessments"].values():
        for block in section["blocks"]:
            for d in block.pop("decisions"):
                rows.append(capture_guard(d["id"], view(original), loop))
    # All predictions are frozen before the reference store exists.
    for row in rows:
        (tmp_path / (row["id"] + ".json")).write_text(json.dumps(dict(id=row["id"], truth="first other")))
    scored = score_arm(files["assignment"], chain([manifest], rows), tmp_path)
    decisions = [d for s in scored["assessments"].values() for b in s["blocks"] for d in b["decisions"]]
    assert [d["id"] for d in decisions] == [r["id"] for r in rows]
    assert all(d["wrong"] is False and "words" not in d for d in decisions)
