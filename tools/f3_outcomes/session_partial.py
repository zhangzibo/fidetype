"""Generated P15-67 incomplete replay only. No admission or resume authority.

As for session_report, authenticate the source digest, ordered roster, audited
attempts and injected controls and Plan B rules upstream. The clock owner must
independently bind the cap or interruption, source and exact stopping point
to the supplied session_report.evidence_digest, including for an empty prefix.
Never compute the trusted pin from the candidate. Supply finished attempts
only. An interrupted in-flight attempt contributes no result.
"""

import re

from . import session_controls, session_pair, session_report, session_verdict
from .session_prefix import prefix


def report(attempts, *, roster, expected_sha256, source_sha256, controls, rules, reason):
    """Report complete cells and the known unfinished suffix for cap or interruption."""
    if (type(reason) is not str or reason not in ("cap", "interruption")
            or type(source_sha256) is not str or not re.fullmatch("[0-9a-f]{64}", source_sha256)
            or type(attempts) not in (tuple, list) or type(roster) not in (tuple, list)):
        raise ValueError("invalid stop or replay inputs")
    roster = tuple(roster)
    session_pair._references(roster)
    snapshot = tuple(session_report._snapshot(item, roster) for item in tuple(attempts))
    if type(expected_sha256) is not str or session_report.evidence_digest(roster, snapshot) != expected_sha256:
        raise ValueError("changed evidence")
    rows = tuple(a.result for a in snapshot)
    retained, pending = prefix(rows, controls=controls, source_sha256=source_sha256)
    if pending is None:
        raise ValueError("use complete replay for an exhausted schedule")
    if session_report.evidence_digest(roster, snapshot) != expected_sha256:
        raise ValueError("changed attempt during retention")
    trials = {id(a.result): a.trials for a in snapshot}
    if any(id(r) not in trials for r in retained.values()):
        raise ValueError("substituted retained attempt")

    evidence, details, normal = {}, {}, {}
    for key in session_verdict.ALL.controls:
        arm, b = key.split("_")
        cell = [r for r in retained.values() if (r["arm"], r["budget"]) == (arm, int(b))]
        ev, seeds = session_controls.assess(arm, int(b), cell)
        evidence[key] = ev
        details[key] = dict(**ev._asdict(), seeds=seeds)
        normal[key] = tuple(t for r in cell if r["j"] is None for t in trials[id(r)])

    # Count unrun extras only once their retained first draw requires them.
    unfinished = []
    for slot in controls.schedule("emg"):
        key = f"{slot['arm']}_{slot['budget']}"
        if slot["conditional"] and not details[key]["seeds"][slot["seed"]]["triggered"]:
            continue
        if slot["dir"] not in retained:
            unfinished.append({k: slot[k] for k in ("arm", "budget", "seed", "j")})
    if not unfinished or len(unfinished) != sum(len(e.missing) for e in evidence.values()):
        raise ValueError("inconsistent unfinished slots")
    spent = sum(all(r[k] == v for k, v in unfinished[0].items()) for r in rows)
    if pending != dict(unfinished[0], attempt=spent):
        raise ValueError("inconsistent stopping point")

    pairs, gaps = {}, {}
    for key in session_verdict.ALL.arms:
        arm, b = key.split("_")
        baseline = "R_" + b
        if evidence[key].missing or evidence[baseline].missing:
            gaps[key] = (reason,)
        else:
            pairs[key] = session_pair.compare(arm, int(b), normal[key], normal[baseline],
                                              roster=roster, rules=rules)
    decisions = {k: p["verdict"] for k, p in pairs.items()}
    result = session_verdict.classify(decisions, evidence, missing=gaps)
    if result["status"] != "incomplete":
        raise ValueError("expected an incomplete study")
    for key, cell in result["cells"].items():
        if key in pairs:
            pairs[key].update(raw_verdict=cell["raw"], verdict=cell["verdict"])
        for side in ("arm", "baseline"):
            cell[side] = cell[side]._asdict()

    counts = dict(attempts=len(rows), retries=sum(r["attempt"] > 0 for r in rows),
                  normals=sum(r["j"] is None for r in retained.values()),
                  c1_applicable=sum(e.applicable for e in evidence.values()),
                  first_draws=sum(r["j"] == 0 for r in retained.values()),
                  extras=sum(r["j"] in (1, 2) for r in retained.values()),
                  flagged=sum(not r["trained"] for r in retained.values()),
                  unfinished=len(unfinished))
    return dict(result, generated_only=True, source_sha256=source_sha256, reason=reason,
                pending=pending.copy(), unfinished=unfinished, counts=counts,
                controls=details, comparisons=pairs)
