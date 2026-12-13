"""Reduce text-free paired decision exports to the counterbalanced compare.py input."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import BANDS, analyze, digest, keys, require


ROLES = ("x", "y", "untouched")
ARMS = ("a", "b")


def fingerprint(value):
    wire = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(wire).hexdigest()


def roster_hash(ids):
    require(isinstance(ids, list) and ids and all(digest(key) for key in ids),
            "expected a nonempty ordered list of opaque item digests")
    require(len(set(ids)) == len(ids), "duplicate item in roster")
    return fingerprint(ids)


def summarize_arm(export, manifest, ids, roster):
    keys(export, ("artifact", "threshold", "decisions"))
    require(export["artifact"] == manifest["artifact"], "decision artifact differs from selector")
    threshold = export["threshold"]
    require(threshold is None or type(threshold) in (int, float) and .90 <= threshold <= 1,
            "invalid accepted threshold")
    rows = export["decisions"]
    require(isinstance(rows, list) and len(rows) == len(ids), "incomplete decision roster")
    cells, fixed = {}, []
    for expected, row in zip(ids, rows, strict=True):
        keys(row, ("id", "score", "gate", "wrong", "alarm_clear"))
        require(row["id"] == expected, "decision identity or order differs from roster")
        score, gate, wrong, clear = (row[k] for k in ("score", "gate", "wrong", "alarm_clear"))
        require(score is None or type(score) in (int, float) and math.isfinite(score),
                "expected a finite score or null")
        require(type(gate) is bool and type(clear) is bool, "invalid decision gate")
        eligible = gate and score is not None
        require(type(wrong) is bool or wrong is None and not eligible, "missing or invalid loss")
        band = "excluded"
        if eligible:
            band = next(b for b, limits in BANDS.items() if limits and limits[0] <= score < limits[1])
        passes = eligible and threshold is not None and score >= threshold
        counts = cells.setdefault((band, passes, clear), [0, 0])
        counts[0] += 1
        counts[1] += int(eligible and wrong)
        fixed.append(1 + int(wrong) if band in ("high", "top") else 0)
    table = [dict(band=b, passes_threshold=p, alarm_clear=c, n=n, wrong=w)
             for (b, p, c), (n, w) in sorted(cells.items())]
    return dict(roster=roster, items=len(ids), threshold=threshold, cells=table), fixed


def check_export_ids(value, item_ids):
    if isinstance(value, str):
        require(value not in item_ids, "aggregate identifier collides with a private item identifier")
    elif isinstance(value, dict):
        require(item_ids.isdisjoint(value), "aggregate key collides with a private item identifier")
        for child in value.values():
            check_export_ids(child, item_ids)
    elif isinstance(value, list):
        for child in value:
            check_export_ids(child, item_ids)


def produce(source):
    keys(source, ("registration", "selectors", "assessments"))
    keys(source["selectors"], ARMS)
    keys(source["assessments"], ROLES)
    selectors = {}
    for arm, selector in source["selectors"].items():
        keys(selector, ("procedure", "artifact", "visible_ids"))
        visible = selector["visible_ids"]
        require(isinstance(visible, list) and visible, "missing selector exposure")
        selectors[arm] = dict(procedure=selector["procedure"], artifact=selector["artifact"],
                              visible_rosters=[roster_hash(ids) for ids in visible])

    result = {"selectors": selectors}
    seen = set()
    for role in ROLES:
        assessment = source["assessments"][role]
        keys(assessment, ("settings", "blocks"))
        require(isinstance(assessment["blocks"], list) and assessment["blocks"], "missing blocks")
        pairs = []
        result[role] = dict(schema=1, registration=source["registration"], contrast="selection",
                            settings=assessment["settings"], pairs=pairs)
        for block in assessment["blocks"]:
            keys(block, ("block", "ids", "a", "b"))
            ids = block["ids"]
            roster = roster_hash(ids)
            require(seen.isdisjoint(ids), "item appears in multiple assessment rosters")
            seen.update(ids)
            pair = {"block": block["block"]}
            states = {}
            for arm in ARMS:
                pair[arm], states[arm] = summarize_arm(block[arm], selectors[arm], ids, roster)
            if selectors["a"]["artifact"] == selectors["b"]["artifact"]:
                for a, b in zip(block["a"]["decisions"], block["b"]["decisions"], strict=True):
                    require(all(a[k] == b[k] for k in ("gate", "score", "wrong")),
                            "identical artifacts disagree on an item")
            joint = [[0] * 3 for _ in range(3)]
            for a, b in zip(states["a"], states["b"], strict=True):
                joint[a][b] += 1
            pair["fixed_joint"] = joint
            pairs.append(pair)
    aggregate = {"counterbalanced": result}
    check_export_ids(aggregate, seen)
    analyze(aggregate)  # Enforce the reviewed manifest, settings, role and margin checks.
    return aggregate


def unique_fields(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON field")
    return obj


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    with args.source.open(encoding="utf-8") as stream:
        aggregate = produce(json.load(stream, object_pairs_hook=unique_fields))
    print(json.dumps(aggregate, allow_nan=False, separators=(",", ":")))
