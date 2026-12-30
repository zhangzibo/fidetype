"""Prospective D-38 counterpart of measured_caller.measure, for an isolated curator.

Use the same path namespace, loader records, frozen prefix routine and host
feedback. Authenticate registration, immutable private roots, decoder output,
actual exposures and guard/session transitions independently. Only the host
can admit work or restore a failed trajectory. Feedback may already have
advanced loops on failure. Do not also decide or observe in the host.
"""
from argparse import Namespace
from copy import deepcopy
from itertools import chain
import json
from numbers import Real
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from . import counterbalanced as cb
from .counterbalanced import ARMS, ROLES, digest, fingerprint, keys, require

# The frozen helpers import their siblings by bare name.
for _name in ("capture_guard", "run_counterbalanced", "score_assessment", "measured_caller"):
    if _name in sys.modules and Path(getattr(sys.modules[_name], "__file__", "")).resolve() != cb._HERE / (_name + ".py"):
        raise ImportError("expected isolated precision-transfer imports")
_path = sys.path.copy()
try:
    sys.path.insert(0, str(cb._HERE))
    from capture_guard import capture_guard
    from measured_caller import DecodedItem, LoadedGuard, Observation
    from produce_counterbalanced import check_export_ids
    from score_assessment import score_arm
finally:
    sys.path[:] = _path

__all__ = ["DecodedItem", "LoadedGuard", "Observation", "measure"]


def _admit(args, selectors, manifests, bindings):
    reg = cb.read_json(args.settings)
    keys(reg, ("registration", "assignment", "procedure", "settings"))
    require(all(digest(reg[k]) for k in ("registration", "assignment", "procedure")), "missing identity")
    settings = reg["settings"]
    keys(settings, ROLES)
    for spec in settings.values():
        keys(spec, cb.FACTORS - {"selection"})
        require(all(map(digest, spec.values())), "invalid setting")
        require(all(spec[k] == settings["x"][k] for k in cb.FACTORS - {"selection", "role"}),
                "confounded settings")
    require(len({s["role"] for s in settings.values()}) == len(ROLES), "missing role")

    assignment = cb.read_json(args.assignment)
    require(fingerprint(assignment) == reg["assignment"], "assignment mismatch")
    library = cb.read_json(args.library)
    require(cb.procedure(library) == reg["procedure"], "wrong procedure")
    packets = {}
    keys(selectors, ARMS)
    keys(manifests, ARMS)
    for arm in ARMS:
        packets[arm] = cb.prepare(assignment, arm)
        require(cb.read_json(getattr(args, "packet_" + arm)) == packets[arm], "packet mismatch")
        require(selectors[arm]["procedure"] == reg["procedure"], "stale selector")
    # prepare already checks every block and roster digest against all private IDs.
    # Check the remaining exported identities before any host observation.
    item_ids = {item for blocks in assignment.values() for block in blocks for item in block["ids"]}
    check_export_ids([reg["registration"], reg["procedure"], settings], item_ids)
    fitted = cb.fit_pair(library, packets, {a: getattr(args, "evidence_" + a) for a in ARMS})
    require(fitted == selectors, "selector mismatch")

    expected, admitted = {}, {}
    for arm, selector in fitted.items():
        artifact = selector["artifact"]
        selection = fingerprint(dict(procedure=reg["procedure"], artifact=artifact,
                                     visible_rosters=packets[arm]["visible_rosters"]))
        check_export_ids([artifact, selection], item_ids)
        manifest = manifests[arm]
        keys(manifest, ("registration", "arm", "assessments"))
        require(manifest["arm"] == arm and manifest["registration"] == reg["registration"], "manifest mismatch")
        keys(manifest["assessments"], ROLES)
        for role in ROLES:
            section = manifest["assessments"][role]
            keys(section, ("settings", "blocks"))
            require(section["settings"] == dict(settings[role], selection=selection)
                    and isinstance(section["blocks"], list), "settings mismatch")
            ordered = []
            for assigned, block in zip(assignment[role], section["blocks"], strict=True):
                keys(block, ("block", "artifact", "threshold"))
                tag = (arm, role, assigned["block"])
                binding = bindings[tag]
                threshold = block["threshold"]
                require(block["block"] == tag[2] and block["artifact"] == binding.artifact == artifact
                        and binding.version is not None and binding.config_id, "guard binding mismatch")
                require(threshold is None or type(threshold) in (int, float) and .90 <= threshold <= 1,
                        "invalid threshold")
                admitted[tag] = binding, binding.updater.loop, block
                ordered.extend((tag[2], item) for item in assigned["ids"])
            expected[arm, role] = iter(ordered)
    keys(bindings, admitted)
    left, right = ({id(loop) for tag, (_, loop, _) in admitted.items() if tag[0] == arm} for arm in ARMS)
    require(left.isdisjoint(right), "shared arm state")
    return assignment, expected, admitted


def _observe(event, tag, bindings, admitted, prefix_view, feedback):
    binding, loop, block = admitted
    threshold = block["threshold"]
    guard = binding.updater.guard

    def active():
        return (bindings[tag] is binding and binding.updater.loop is loop and binding.updater.guard is guard
                and binding.artifact == block["artifact"] and loop.version == binding.version
                and guard.config_id == binding.config_id
                and (float(loop.lambda_session) if loop.certified and loop.accepted else None) == threshold)

    require(event.decoded.artifact == binding.artifact and event.decoded.version == binding.version
            and active(), "observation mismatch")
    view = prefix_view(guard, event.decoded.logits)
    require(active(), "guard changed")
    row = capture_guard(event.decoded.id, view, loop)
    decision = loop.decide(view["score"], text_ok=bool(view["top1"]), text=view["top1"] or None,
                           guard_risk=view["risk"])
    commit = (threshold is not None and row["gate"] and row["alarm_clear"]
              and row["score"] is not None and row["score"] >= threshold)
    require(active() and decision.version == binding.version and decision.score == view["score"]
            and decision.commit == commit and (not commit or decision.threshold == threshold),
            "decision mismatch")
    loss = feedback(event, view, decision)
    require(active(), "feedback binding changed")
    if decision.commit:
        require(isinstance(loss, Real) and loss in (0, 1), "missing observed commit loss")
    loop.observe(decision, loss if decision.commit else None)
    return row


def _measure(args, selectors, manifests, bindings, observations, prefix_view, feedback, references, private_dir):
    args, manifests = Namespace(**vars(args)), deepcopy(manifests)
    assignment, expected, admitted = _admit(args, selectors, manifests, bindings)
    captures = {tag: [] for tag in admitted}
    for event in observations:
        tag = (event.arm, event.role, event.block)
        item = event.item["id"]
        require(next(expected[event.arm, event.role], None) == (event.block, item)
                and event.decoded.id == item, "observation order mismatch")
        captures[tag].append(_observe(event, tag, bindings, admitted[tag], prefix_view, feedback))
    require(all(next(cursor, None) is None for cursor in expected.values()), "incomplete observations")

    # Independent labels are available only to the post-trajectory scorer.
    with TemporaryDirectory(dir=private_dir) as work:
        for arm in ARMS:
            manifest = manifests[arm]
            rows = chain.from_iterable(captures.pop((arm, role, block["block"])) for role in ROLES
                                       for block in assignment[role])
            scored = score_arm(assignment, chain([manifest], rows), references)
            path = Path(work) / (arm + ".json")
            path.write_text(json.dumps(scored, allow_nan=False), encoding="utf-8")
            setattr(args, "scored_" + arm, path)
        return cb.run(args)


def measure(args, selectors, manifests, bindings, observations, *, prefix_view, feedback, references, private_dir):
    """Validate both D-38 winners before requesting the first event. Return only aggregates."""
    try:
        return _measure(args, selectors, manifests, bindings, observations, prefix_view, feedback, references, private_dir)
    except Exception:
        pass
    raise ValueError("Incomplete or mismatched measured assessment.")
