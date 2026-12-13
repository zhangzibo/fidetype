"""Generated two-arm decision histories; private references exist only after both captures."""

from argparse import Namespace
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fidetype.trust.adaptive import DEFAULT_EVIDENCE_GATE, GuardedDecision, GuardedUpdateLoop
from fidetype.trust.online_risk import Ticket
from fit_counterbalanced import fit_pair
from measured_caller import DecodedItem, LoadedGuard, Observation, measure
from produce_counterbalanced import ARMS, ROLES
from test_produce_counterbalanced import source
from test_run_counterbalanced import bundle, invoke


class GeneratedLoop:
    gate_violation = GuardedUpdateLoop.gate_violation
    commit_gate = DEFAULT_EVIDENCE_GATE
    certified = accepted = True
    lambda_session = .995

    def __init__(self, arm):
        self.version = "generated-" + arm
        self.monitor = SimpleNamespace(alarmed=False)
        self.e_alarm = SimpleNamespace(alarmed=False)
        self.observed = []

    def decide(self, score, *, text_ok, text, guard_risk):
        assert text_ok and text and guard_risk == .3
        commit = score >= self.lambda_session and not (self.monitor.alarmed or self.e_alarm.alarmed)
        return GuardedDecision(commit, score, self.lambda_session, self.version, "generated")

    def observe(self, decision, loss):
        assert loss == (1 if decision.commit else None)
        self.observed.append(decision)
        if decision.commit:
            alarm = self.monitor if self.version == "generated-a" else self.e_alarm
            alarm.alarmed = True


@pytest.fixture
def case(bundle, tmp_path):
    files, _ = bundle
    paths = {}
    for name, obj in files.items():
        if not name.startswith("scored-"):
            path = tmp_path / (name + ".json")
            path.write_text(json.dumps(obj))
            paths[name.replace("-", "_")] = path
    evidence = {a: tmp_path / ("evidence-" + a) for a in ARMS}
    selectors = fit_pair(files["library"], {a: files["packet-" + a] for a in ARMS}, evidence)
    manifests = {a: deepcopy(files["scored-" + a]) for a in ARMS}
    bindings, streams = {}, {}
    for arm in ARMS:
        paths["evidence_" + arm] = evidence[arm]
        for role in ROLES:
            block, = manifests[arm]["assessments"][role]["blocks"]
            tag = (arm, role, block["block"])
            loop = GeneratedLoop(arm)
            guard = SimpleNamespace(config_id="guard-" + arm)
            artifact = block["artifact"]
            bindings[tag] = LoadedGuard(artifact, loop.version, guard.config_id,
                                        SimpleNamespace(guard=guard, loop=loop))
            streams[tag] = []
            for n, row in enumerate(block.pop("decisions")):
                item = dict(id=row["id"])
                # The fixture's known scoring oracle, independent of the measured capture.
                expected = files["scored-" + arm]["assessments"][role]["blocks"][0]["decisions"][n]
                expected.update(score=.999, gate=True, wrong=(arm == "b"), alarm_clear=(n == 0))
                decoded = DecodedItem(item["id"], artifact, loop.version, (item["id"], arm))
                streams[tag].append(Observation(*tag, item, decoded))
    # Alternate arms and roles in host order, independent of the scorer's X/Y/untouched layout.
    order = [streams[tag][n] for n in range(2) for tag in reversed(streams)]
    refs = tmp_path / "references"
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    trace = []

    def prefix(guard, logits):
        item, arm = logits
        assert guard.config_id == "guard-" + arm
        trace.append(("view", arm, item))
        word = "private-generated" if arm == "a" else "different-generated"
        return dict(top1=word, words=[word], risk=.3, score=.999, mono=np.array([.999]), word_mismatch=False)

    def feedback(event, view, decision):
        assert not refs.exists()
        assert trace[-1] == ("view", event.arm, event.item["id"])
        trace.append(("feedback", event.arm, event.item["id"]))
        return 1 if decision.commit else None

    def observed():
        for event in order:
            loop = bindings[event.arm, event.role, event.block].updater.loop
            count = len(loop.observed)
            yield event
            assert len(loop.observed) == count + 1
        refs.mkdir()
        for e in order:
            (refs / (e.item["id"] + ".json")).write_text(json.dumps(dict(id=e.item["id"], truth="private-generated")))

    return SimpleNamespace(args=Namespace(**paths), files=files, selectors=selectors, manifests=manifests,
                           bindings=bindings, order=order, observed=observed, trace=trace, scratch=scratch,
                           options=dict(prefix_view=prefix, feedback=feedback, references=refs, private_dir=scratch))


def test_observed_sequence_to_curator(case, tmp_path):
    report = measure(case.args, case.selectors, case.manifests, case.bindings, case.observed(), **case.options)
    expected = invoke(tmp_path, case.files)
    assert expected.returncode == 0 and report == json.loads(expected.stdout)
    assert "private-generated" not in json.dumps(report)
    assert case.trace == [(stage, e.arm, e.item["id"]) for e in case.order for stage in ("view", "feedback")]
    assert not list(case.scratch.iterdir())


def test_lazy_host_substitutes_same_version_peer_loop(case):
    first = case.order[0]
    tag = (first.arm, first.role, first.block)
    second = next(e for e in case.order[1:] if (e.arm, e.role, e.block) == tag)
    updater = case.bindings[tag].updater
    original = updater.loop
    peer_tag = next(key for key in case.bindings if key[0] != first.arm and key[1:] == tag[1:])
    peer = case.bindings[peer_tag]
    peer.updater.loop.version = original.version
    peer.updater.guard.config_id = updater.guard.config_id
    case.bindings[peer_tag] = replace(peer, version=original.version, config_id=updater.guard.config_id)

    def events():
        yield first
        updater.loop = peer.updater.loop
        yield second

    with pytest.raises(ValueError, match="Incomplete or mismatched measured assessment"):
        measure(case.args, case.selectors, case.manifests, case.bindings, events(), **case.options)
    assert len(original.observed) == 1
    assert peer.updater.loop.observed == []
    assert case.trace == [(stage, first.arm, first.item["id"]) for stage in ("view", "feedback")]


@pytest.mark.parametrize("loss,valid", [(None, False), (0.5, False), (2, False),
                                        (float("nan"), False), ("0", False), (0, True), (1, True)])
def test_live_commit_with_withholding_monitor_requires_observed_loss(case, loss, valid):
    event = case.order[0]
    loop = case.bindings[event.arm, event.role, event.block].updater.loop
    decide = loop.decide
    feedback = case.options["feedback"]
    delivered = []

    def decide_with_ticket(score, **kwargs):
        return replace(decide(score, **kwargs), ticket=Ticket(0, score, 1.0, False))

    def observed_loss(item, view, decision):
        original = feedback(item, view, decision)
        if item is event:
            assert decision.commit and not decision.ticket.commit
            return loss
        return original

    def observe(decision, observed):
        delivered.append(observed)
        loop.observed.append(decision)
        if decision.commit and observed == 1:
            loop.e_alarm.alarmed = True

    loop.decide = decide_with_ticket
    loop.observe = observe
    case.options["feedback"] = observed_loss
    if valid:
        measure(case.args, case.selectors, case.manifests, case.bindings, case.observed(), **case.options)
        assert delivered[0] == loss
    else:
        with pytest.raises(ValueError, match="Incomplete or mismatched measured assessment"):
            measure(case.args, case.selectors, case.manifests, case.bindings, case.observed(), **case.options)
        assert delivered == []
        assert case.trace == [(stage, event.arm, event.item["id"]) for stage in ("view", "feedback")]
        assert not case.options["references"].exists()


@pytest.mark.parametrize("fault", ["wrong item", "source order", "decoded version", "artifact",
                                  "guard config", "returned version", "commit threshold", "shared loop",
                                  "callback", "missing"])
def test_private_failure(case, fault, capsys):
    e = case.order[0]
    tag = (e.arm, e.role, e.block)
    binding = case.bindings[tag]
    if fault == "wrong item":
        e = replace(e, decoded=replace(e.decoded, id="0" * 64))
    elif fault == "source order":
        e = case.order[len(case.order) // 2]
    elif fault == "decoded version":
        e = replace(e, decoded=replace(e.decoded, version="other"))
    elif fault == "artifact":
        e = replace(e, decoded=replace(e.decoded, artifact="0" * 64))
    elif fault == "guard config":
        binding.updater.guard.config_id = "changed"
    elif fault == "returned version":
        binding.updater.loop.decide = lambda score, **kw: GuardedDecision(True, score, .995, "other", "generated")
    elif fault == "commit threshold":
        binding.updater.loop.decide = lambda score, **kw: GuardedDecision(True, score, .9, binding.version, "generated")
    elif fault == "shared loop":
        binding.updater.loop = case.bindings["a", e.role, e.block].updater.loop
    elif fault == "callback":
        def fail(*args):
            raise RuntimeError("private-generated")
        case.options["feedback"] = fail
    with pytest.raises(ValueError, match="^Incomplete or mismatched measured assessment\\.$") as error:
        measure(case.args, case.selectors, case.manifests, case.bindings, [] if fault == "missing" else [e],
                **case.options)
    assert not binding.updater.loop.observed
    assert not any(stage == "feedback" for stage, *_ in case.trace)
    assert error.value.__context__ is None and capsys.readouterr() == ("", "")
    assert not list(case.scratch.iterdir())
