"""Synthetic two-arm hosts, simulated alarms and independent temporary references."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest
from fidetype.trust.adaptive import DEFAULT_EVIDENCE_GATE, GuardedDecision, GuardedUpdateLoop
from fidetype.trust.online_risk import Ticket

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.precision_transfer import paired_caller as pc
from tools.precision_transfer.test_counterbalanced import generated, pin, rule


class Loop:
    gate_violation = GuardedUpdateLoop.gate_violation
    commit_gate = DEFAULT_EVIDENCE_GATE
    certified = accepted = True
    lambda_session = .99

    def __init__(self, arm):
        self.version = arm
        self.observed = []
        self.monitor = SimpleNamespace(alarmed=False)
        self.e_alarm = SimpleNamespace(alarmed=False)

    def decide(self, score, **kwargs):
        commit = (not self.monitor.alarmed and not self.e_alarm.alarmed
                  and self.gate_violation(**kwargs) is None and score >= .99)
        return GuardedDecision(commit, score, .99, self.version, "generated", Ticket(0, score, 1., False))

    def observe(self, decision, loss):
        self.observed.append(loss)
        if decision.commit:
            alarm = self.monitor if self.version == "a" else self.e_alarm
            alarm.alarmed = True


@pytest.fixture
def case():
    b = generated()  # Ties at (.5, 2) and (1, 2), different winning epochs.
    b.bindings, b.manifests, b.trace = {}, {}, []
    streams = []
    for arm in pc.ARMS:
        manifest = b.manifests[arm] = deepcopy(b.files["scored_" + arm])
        for role, section in manifest["assessments"].items():
            stream = []
            streams.append(stream)
            for block in section["blocks"]:
                tag = arm, role, block["block"]
                guard = SimpleNamespace(config_id="guard-" + arm)
                updater = SimpleNamespace(guard=guard, loop=Loop(arm))
                b.bindings[tag] = pc.LoadedGuard(block["artifact"], arm, guard.config_id, updater)
                for row in block.pop("decisions"):
                    item = row["id"]
                    decoded = pc.DecodedItem(item, block["artifact"], arm, arm)
                    stream.append(pc.Observation(*tag, dict(id=item), decoded))
            # Independent scored oracle, including the alarm after every first item.
            for block in b.files["scored_" + arm]["assessments"][role]["blocks"]:
                block["decisions"][1]["alarm_clear"] = False
    b.events = [e for turn in zip(*reversed(streams), strict=True) for e in turn]

    def observed():
        for event in b.events:
            b.trace.append("next")
            yield event
        b.refs.mkdir()
        for event in b.events:
            item = event.item["id"]
            ref = dict(id=b.ref_id or item, truth="synthetic")
            (b.refs / (item + ".json")).write_text(json.dumps(ref), encoding="utf-8")

    def view(guard, arm):
        assert guard.config_id == "guard-" + arm and not b.refs.exists()
        b.trace.append("view")
        word = "synthetic" if arm == "a" else "alternative"
        return dict(top1=word, words=[word], mono=np.array([.99]), score=.99, risk=.3, word_mismatch=False)

    def feedback(event, view, decision):
        assert not b.refs.exists() and not decision.ticket.commit
        b.trace.append("feedback")
        view["words"].clear()  # the scorer must have detached its prediction
        return 1  # even on A, where the independent reference will agree

    with TemporaryDirectory() as work:
        b.refs, b.scratch = Path(work) / "refs", Path(work) / "scratch"
        b.scratch.mkdir()
        b.references = b.refs
        b.call = lambda: pc.measure(b.args, b.expected, b.manifests, b.bindings, observed(),
                                    prefix_view=b.view, feedback=b.feedback, references=b.references, private_dir=b.scratch)
        b.view, b.feedback, b.ref_id = view, feedback, None
        yield b
        assert not list(b.scratch.iterdir())


def refused(b):
    with pytest.raises(ValueError, match=r"^Incomplete or mismatched measured assessment\.$") as error:
        b.call()
    assert error.value.__context__ is error.value.__cause__ is None


def test_both_ties_and_alarm_paths(case):
    b = case
    report = b.call()
    assert b.trace == ["next", "view", "feedback"] * 24
    assert all(binding.updater.loop.observed == [1, None] for binding in b.bindings.values())
    assert report == pc.cb.run(b.args)
    assert all(report["reports"][r]["totals"][a]["deployed"]["candidates"] == 2
               for a in pc.ARMS for r in pc.ROLES)
    assert all(report["pooled"]["assessments"][r]["common_error_difference"] == 1 for r in pc.ROLES)
    text = json.dumps(report, allow_nan=False)
    assert "synthetic" not in text and "alternative" not in text and all(e.item["id"] not in text for e in b.events)


@pytest.mark.parametrize("fault", ["legacy", "assignment", "packet", "library", "missing", "stale", "higher",
                                   "overlap", "visible", "ordered", "procedure",
                                   "settings", "registration", "role", "block", "threshold", "artifact", "shared"])
def test_preflight_before_first_event(case, fault):
    b = case
    manifest = b.manifests["b"]
    section = manifest["assessments"]["untouched"]
    block = section["blocks"][-1]
    last = ("b", "untouched", block["block"])
    if fault == "legacy":
        b.files["settings"]["procedure"] = rule(b.files["library"])
    elif fault == "assignment":
        b.files["assignment"]["untouched"].reverse()
    elif fault == "overlap":
        a = b.files["assignment"]
        a["untouched"][-1] = deepcopy(a["y"][-1])
        b.files["settings"]["assignment"] = pin(a)
    elif fault == "procedure":
        stale = rule(b.files["library"])
        b.files["settings"]["procedure"] = stale
        for selector in b.expected.values():
            selector["procedure"] = stale
    elif fault == "visible":
        b.expected["b"]["visible_ids"] = b.expected["a"]["visible_ids"]
    elif fault == "ordered":
        section["blocks"].reverse()
    elif fault == "packet":
        b.files["packet_b"]["visible_rosters"].reverse()
    elif fault == "library":
        b.files["library"]["training"] = pin("other")
    elif fault == "missing":
        del b.files[b.requested[-1]]
    elif fault == "stale":
        b.expected["b"]["procedure"] = rule(b.files["library"])
    elif fault == "higher":
        # All supplied identities agree on the losing tie candidate.
        winner = b.files["library"]["epochs"][1]["artifacts"]["2"]
        b.expected["b"]["artifact"] = winner
        selection = pin(dict(procedure=b.expected["b"]["procedure"], artifact=winner,
                             visible_rosters=b.packets["b"]["visible_rosters"]))
        for role, data in manifest["assessments"].items():
            data["settings"]["selection"] = selection
            for row in data["blocks"]:
                row["artifact"] = winner
                tag = ("b", role, row["block"])
                b.bindings[tag] = replace(b.bindings[tag], artifact=winner)
        b.events = [replace(e, decoded=replace(e.decoded, artifact=winner)) if e.arm == "b" else e
                    for e in b.events]
    elif fault == "settings":
        section["settings"]["selection"] = pin("other")
    elif fault == "registration":
        manifest["registration"] = pin("other")
    elif fault == "role":
        del manifest["assessments"]["untouched"]
    elif fault == "block":
        block["block"] = pin("other")
    elif fault == "threshold":
        block["threshold"] = True
    elif fault == "artifact":
        b.bindings[last] = replace(b.bindings[last], artifact=pin("other"))
    else:
        b.bindings[last].updater.loop = b.bindings[("a", *last[1:])].updater.loop
    refused(b)
    assert not b.trace and not b.refs.exists()
    if fault in ("assignment", "packet", "library", "legacy", "stale", "procedure", "overlap"):
        assert not any(k.startswith("evidence_") for k in b.reads)


@pytest.mark.parametrize("fault", ["order", "id", "artifact", "version", "config", "loop", "decision", "alarm",
                                   "binding", "loss", "exception", "partial", "reference"])
def test_live_refusal(case, fault, capsys):
    b = case
    first = b.events[0]
    tag = (first.arm, first.role, first.block)
    binding = b.bindings[tag]
    updater = binding.updater
    loop = updater.loop
    if fault == "order":
        b.events.reverse()
    elif fault in ("id", "artifact", "version"):
        b.events[0] = replace(first, decoded=replace(first.decoded, **{fault: pin("other")}))
    elif fault == "config":
        updater.guard.config_id = "other"
    elif fault == "loop":
        view = b.view

        def swap(*args):
            updater.loop = Loop(first.arm)
            return view(*args)
        b.view = swap
    elif fault == "decision":
        loop.decide = lambda score, **kw: GuardedDecision(True, score, .9, first.arm, "generated")
    elif fault == "alarm":
        loop.e_alarm.alarmed = True
        loop.decide = lambda score, **kw: GuardedDecision(True, score, .99, first.arm, "generated")
    elif fault == "binding":
        def swap_binding(*args):
            b.bindings[tag] = replace(binding)
            return 1
        b.feedback = swap_binding
    elif fault == "loss":
        b.feedback = lambda *args: None
    elif fault == "exception":
        def fail(*args):
            raise OSError("private-marker")
        b.feedback = fail
    elif fault == "partial":
        b.events.pop()
    else:
        b.ref_id = pin("other")
    refused(b)
    if fault == "reference":
        assert b.trace == ["next", "view", "feedback"] * 24
    if fault not in ("partial", "reference"):
        assert not loop.observed and not b.refs.exists()
    if fault not in ("partial", "reference", "loss", "binding", "exception"):
        assert "feedback" not in b.trace
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("field", ["registration", "procedure", "gate", "role", "selection",
                                   "artifact", "block", "roster"])
def test_metadata_collision_before_observation(case, field):
    b = case
    assignment, reg = b.files["assignment"], b.files["settings"]
    settings = b.manifests["b"]["assessments"]["y"]["settings"]
    collision = dict(registration=reg["registration"], procedure=reg["procedure"],
                     artifact=b.expected["b"]["artifact"], block=assignment["x"][0]["block"],
                     roster=assignment["y"][0]["roster"], **settings)[field]
    # Keep the exposure packets and winners valid. Rebind both observation
    # streams and the assignment to a collision in the last untouched block.
    block = assignment["untouched"][-1]
    old = block["ids"][-1]
    block["ids"][-1] = collision
    block["roster"] = pin(block["ids"])
    reg["assignment"] = pin(assignment)
    b.events = [replace(e, item=dict(id=collision), decoded=replace(e.decoded, id=collision))
                if e.item["id"] == old else e for e in b.events]
    b.references = MagicMock()
    b.references.__truediv__.side_effect = b.refs.__truediv__
    refused(b)
    assert b.trace == []  # no iterator advance, prefix view or feedback
    assert all(not binding.updater.loop.observed for binding in b.bindings.values())
    assert not b.references.mock_calls and not b.refs.exists()
