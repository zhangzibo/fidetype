"""Private in-process integration for an already admitted, ordered assessment."""

from argparse import Namespace
from copy import deepcopy
from dataclasses import dataclass
from itertools import chain
import json
from numbers import Real
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_guard import capture_guard
from fit_counterbalanced import PendingSelection, read_json
from prepare_selector_inputs import prepare
from produce_counterbalanced import ARMS, ROLES, digest, fingerprint, keys, require, roster_hash
from run_counterbalanced import run
from score_assessment import score_arm


@dataclass(frozen=True)
class LoadedGuard:
    """Block-specific identity from the authenticated loader, plus its active updater."""
    artifact: str
    version: object
    config_id: str
    updater: object


@dataclass(frozen=True)
class DecodedItem:
    """Source identity and data carried together by the decoder, before any roster join."""
    id: str
    artifact: str
    version: object
    logits: object


@dataclass(frozen=True)
class Observation:
    arm: str
    role: str
    block: str
    item: dict
    decoded: DecodedItem


def _measure(args, selectors, manifests, bindings, observations, prefix_view, feedback, references, private_dir):
    assignment = read_json(args.assignment)
    registered = read_json(args.settings)
    require(fingerprint(assignment) == registered["assignment"], "assignment mismatch")
    manifests = deepcopy(manifests)
    keys(manifests, ARMS)
    keys(selectors, ARMS)
    expected, blocks, captures = {}, {}, {}
    for arm in ARMS:
        packet = prepare(assignment, arm)
        selector = selectors[arm]
        require(selector["visible_ids"] == packet["visible_ids"] and digest(selector["artifact"])
                and selector["procedure"] == registered["procedure"], "selector mismatch")
        selection = fingerprint(dict(procedure=selector["procedure"], artifact=selector["artifact"],
                                     visible_rosters=list(map(roster_hash, selector["visible_ids"]))))
        manifest = manifests[arm]
        require(manifest["arm"] == arm and manifest["registration"] == registered["registration"],
                "wrong arm manifest")
        for role in ROLES:
            section = manifest["assessments"][role]
            require(section["settings"] == dict(registered["settings"][role], selection=selection),
                    "scored settings mismatch")
            ordered = []
            for assigned, block in zip(assignment[role], section["blocks"], strict=True):
                tag = (arm, role, assigned["block"])
                require(block["block"] == assigned["block"] and block["artifact"] == selector["artifact"],
                        "scored block mismatch")
                blocks[tag] = block
                captures[tag] = []
                ordered.extend((assigned["block"], item) for item in assigned["ids"])
            expected[arm, role] = iter(ordered)
    keys(bindings, blocks)
    admitted_loops = {tag: binding.updater.loop for tag, binding in bindings.items()}
    arm_loops = [{id(loop) for tag, loop in admitted_loops.items() if tag[0] == arm} for arm in ARMS]
    require(arm_loops[0].isdisjoint(arm_loops[1]), "shared arm state")
    for event in observations:
        tag = (event.arm, event.role, event.block)
        item = event.item["id"]
        require(next(expected[event.arm, event.role], None) == (event.block, item)
                and event.decoded.id == item, "observation order or decoder item mismatch")
        binding = bindings[tag]
        loop, guard = admitted_loops[tag], binding.updater.guard
        require(binding.updater.loop is loop, "active loop changed")
        block = blocks[tag]
        require(digest(binding.artifact) and event.decoded.artifact == binding.artifact == block["artifact"]
                and binding.version is not None and event.decoded.version == binding.version == loop.version
                and binding.config_id and guard.config_id == binding.config_id, "active guard mismatch")
        threshold = float(loop.lambda_session) if loop.certified and loop.accepted else None
        require(threshold == block["threshold"], "accepted threshold mismatch")
        view = prefix_view(guard, event.decoded.logits)
        require(binding.updater.loop is loop and binding.updater.guard is guard, "active guard changed")
        row = capture_guard(item, view, loop)
        decision = loop.decide(view["score"], text_ok=bool(view["top1"]), text=view["top1"] or None,
                               guard_risk=view["risk"])
        commit = (threshold is not None and row["gate"] and row["alarm_clear"] and row["score"] is not None
                  and row["score"] >= threshold)
        require(binding.updater.loop is loop and binding.updater.guard is guard
                and decision.version == loop.version == binding.version and guard.config_id == binding.config_id
                and decision.score == view["score"] and decision.commit == commit
                and (not commit or decision.threshold == threshold), "decision mismatch")
        captures[tag].append(row)
        loss = feedback(event, view, decision)
        require(bindings[tag] is binding and binding.updater.loop is loop and binding.updater.guard is guard,
                "feedback binding changed")
        if decision.commit:
            require(isinstance(loss, Real) and loss in (0, 1), "missing or invalid observed commit loss")
        loop.observe(decision, loss if decision.commit else None)
    require(all(next(cursor, None) is None for cursor in expected.values()), "incomplete observations")

    # Only after both trajectories finish may the scorer join independent assessment references.
    with TemporaryDirectory(dir=private_dir) as work:
        scored_paths = {}
        for arm in ARMS:
            manifest = manifests[arm]
            rows = chain.from_iterable(captures.pop((arm, role, block["block"])) for role in ROLES
                                       for block in manifest["assessments"][role]["blocks"])
            scored = score_arm(assignment, chain([manifest], rows), references)
            path = Path(work) / (arm + ".json")
            path.write_text(json.dumps(scored, allow_nan=False), encoding="utf-8")
            scored_paths["scored_" + arm] = path
        return run(Namespace(**(vars(args) | scored_paths)))


def measure(args, selectors, manifests, bindings, observations, *, prefix_view, feedback, references, private_dir):
    """Consume the host's observed sequence once and return the curator's aggregate report."""
    try:
        return _measure(args, selectors, manifests, bindings, observations, prefix_view, feedback, references, private_dir)
    except PendingSelection:
        pending = True
    except Exception:
        # Host and I/O exceptions can carry private text or paths.
        pending = False
    if pending:
        raise PendingSelection("Pending selection: no paired selection.")
    raise ValueError("Incomplete or mismatched measured assessment.")
