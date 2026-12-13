"""Matched session aggregates for frozen first-word policies. No item records are accepted."""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path


# All finite scores that pass the common text/risk gate fall in one of the four intervals.
BANDS = {"excluded": None, "low": (-math.inf, .90), "middle": (.90, .99),
         "high": (.99, .995), "top": (.995, math.inf)}
STAGES = ("fixed", "certified_fixed", "certified_threshold", "deployed")
FACTORS = {"population", "decoder", "partition", "role", "selection", "loss", "score", "gate"}
VARY = {"partition": {"partition"}, "role": {"role"}, "selection": {"selection"},
        "transfer": {"population", "decoder"}, "population": {"population"}, "decoder": {"decoder"}}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def keys(obj, fields):
    require(isinstance(obj, dict) and set(obj) == set(fields), "unexpected or missing fields")


def digest(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) is not None


def rate(numerator, denominator):
    return numerator / denominator if denominator else None


def report(counts, all_items):
    n, w = counts
    return dict(items=all_items, candidates=n, wrong=w, coverage=rate(n, all_items),
                wrong_per_candidate=rate(w, n), wrong_per_item=rate(w, all_items))


def arm_counts(arm):
    keys(arm, ("roster", "items", "threshold", "cells"))
    require(digest(arm["roster"]), "invalid ordered-roster digest")
    require(type(arm["items"]) is int and arm["items"] > 0, "invalid roster size")
    threshold = arm["threshold"]  # null means session did not pass certification and acceptance
    require(threshold is None or (type(threshold) in (int, float) and .90 <= threshold <= 1),
            "invalid accepted session threshold")
    require(isinstance(arm["cells"], list), "expected joint counts")
    stages = {s: [0, 0] for s in STAGES}
    strata = {b: [0, 0] for b in ("high", "top")}
    total, seen = 0, set()
    for cell in arm["cells"]:
        keys(cell, ("band", "passes_threshold", "alarm_clear", "n", "wrong"))
        b, passes, clear, n, w = (cell[k] for k in ("band", "passes_threshold", "alarm_clear", "n", "wrong"))
        require(b in BANDS and type(passes) is bool and type(clear) is bool, "invalid eligibility flags")
        require(type(n) is int and type(w) is int and 0 <= w <= n and n > 0, "invalid joint count")
        require((b, passes, clear) not in seen, "duplicate joint cell")
        seen.add((b, passes, clear))
        if threshold is None or b == "excluded":
            require(not passes, "threshold pass without a candidate and a certified session")
        else:
            lo, hi = BANDS[b]
            require(not (passes and hi <= threshold or not passes and lo >= threshold), "inconsistent score band")
        total += n
        fixed = b in strata
        if fixed:
            strata[b][0] += n
            strata[b][1] += w
        for stage, active in zip(STAGES, (fixed, fixed and threshold is not None, passes, passes and clear)):
            if active:
                stages[stage][0] += n
                stages[stage][1] += w
    require(total == arm["items"], "joint table does not cover the roster")
    return stages, strata


def compare(data):
    keys(data, ("schema", "registration", "contrast", "settings", "pairs"))
    require(type(data["schema"]) is int and data["schema"] == 1 and digest(data["registration"]),
            "missing registered design identity")
    contrast = data["contrast"]
    require(contrast in VARY, "unknown contrast")
    settings = data["settings"]
    keys(settings, ("a", "b"))
    for spec in settings.values():
        keys(spec, FACTORS)
        require(all(digest(v) for v in spec.values()), "settings need frozen digests")
    changed = {k for k in FACTORS if settings["a"][k] != settings["b"][k]}
    require(changed == VARY[contrast], "additional or missing varying factors")
    require(isinstance(data["pairs"], list) and data["pairs"], "no paired sessions")
    same_items = contrast in ("selection", "decoder")
    totals = {arm: {s: [0, 0] for s in STAGES} for arm in settings}
    item_totals = dict.fromkeys(settings, 0)
    combined, paired, seen, blocks = [], [], set(), set()
    for pair in data["pairs"]:
        keys(pair, ("block", "a", "b", "fixed_joint") if same_items else ("block", "a", "b"))
        require(digest(pair["block"]) and pair["block"] not in blocks, "invalid or reused matched block")
        blocks.add(pair["block"])
        ids = {pair[k]["roster"] for k in settings}
        require(not ids & seen, "reused recording roster (including repeated seeds)")
        require((len(ids) == 1) == same_items, "contrast requires different roster pairing")
        require(not same_items or pair["a"]["items"] == pair["b"]["items"], "paired denominators differ")
        seen.update(ids)
        strata, rows = {}, {}
        for k in ("a", "b"):
            stages, strata[k] = arm_counts(pair[k])
            n = pair[k]["items"]
            item_totals[k] += n
            rows[k] = {s: report(stages[s], n) for s in STAGES}
            for s, (c, w) in stages.items():
                totals[k][s][0] += c
                totals[k][s][1] += w
        if same_items:
            # Both policies scored the very same items. Rows/columns = excluded, right, wrong.
            joint = pair["fixed_joint"]
            require(isinstance(joint, list) and len(joint) == 3
                    and all(isinstance(row, list) and len(row) == 3
                            and all(type(n) is int and n >= 0 for n in row) for row in joint),
                    "expected a 3 by 3 fixed-candidate transition table")
            for k, matrix in (("a", joint), ("b", zip(*joint))):
                d = rows[k]["fixed"]
                n, w = d["candidates"], d["wrong"]
                require([sum(row) for row in matrix] == [d["items"]-n, n-w, w], "joint margins disagree")
            rows["fixed_joint"] = joint
        paired.append(rows)
        combined.extend((strata["a"][band], strata["b"][band]) for band in ("high", "top"))

    # Symmetric standardization over exactly the same session-pair / fixed-score cells.
    # A one-sided cell has an unobservable counterfactual risk. Never discard it silently.
    a_total, b_total = (totals[k]["fixed"][0] for k in ("a", "b"))
    unsupported = sum(bool(a[0]) != bool(b[0]) for a, b in combined)
    mix = within = None
    if a_total and b_total and not unsupported:
        mix = within = 0.0
        for (na, wa), (nb, wb) in combined:
            if na:
                pa, pb, ra, rb = na/a_total, nb/b_total, wa/na, wb/nb
                mix += (pb-pa) * (ra+rb) / 2
                within += (rb-ra) * (pa+pb) / 2
    return {"paired_sessions": paired, "totals": {k: {s: report(c, item_totals[k]) for s, c in v.items()}
                                                   for k, v in totals.items()},
            "unsupported_cells": unsupported, "fixed_mix_difference": mix,
            "fixed_within_cell_difference": within}


def analyze(data):
    if "counterbalanced" in data:
        keys(data, ("counterbalanced",))
        return counterbalanced(data["counterbalanced"])
    if "visible" not in data:
        return compare(data)
    keys(data, ("visible", "untouched"))
    visible, untouched = data["visible"], data["untouched"]
    require(visible["registration"] == untouched["registration"]
            and visible["contrast"] == untouched["contrast"] == "selection", "selection design changed")
    left, right = compare(visible), compare(untouched)
    for k in ("a", "b"):
        changed = {f for f in FACTORS if visible["settings"][k][f] != untouched["settings"][k][f]}
        require(changed == {"role"}, "selection comparison requires matched partitions and only different roles")
    require([p["block"] for p in visible["pairs"]] == [p["block"] for p in untouched["pairs"]],
            "assessment block pairing differs")
    for k in ("a", "b"):
        rosters = {p[k]["roster"] for p in visible["pairs"]}
        require(all(p[k]["roster"] not in rosters for p in untouched["pairs"]), "assessment overlaps selection")

    def risk_difference(rows):
        a, b = (rows[k]["fixed"]["wrong_per_candidate"] for k in ("a", "b"))
        return None if a is None or b is None else b-a

    def difference_in_differences(lrows, rrows):
        ldiff, rdiff = risk_difference(lrows), risk_difference(rrows)
        return None if ldiff is None or rdiff is None else ldiff-rdiff

    return {"visible": left, "untouched": right,
            "fixed_selection_difference_in_differences": difference_in_differences(left["totals"], right["totals"]),
            "per_block_difference_in_differences": [difference_in_differences(a, b)
                                                    for a, b in zip(left["paired_sessions"], right["paired_sessions"])]}


def transition_summary(joint):
    """B minus A at .99. Joint axes are excluded, correct, wrong."""
    items = sum(map(sum, joint))
    common = sum(sum(row[1:]) for row in joint[1:])
    flips = joint[1][2] - joint[2][1]
    entered_wrong, left_wrong = joint[0][2], joint[2][0]
    na, nb = items - sum(joint[0]), items - sum(row[0] for row in joint)
    wa, wb = sum(joint[2]), sum(row[2] for row in joint)
    return dict(items=items, common=common, entered=sum(joint[0][1:]),
                left=joint[1][0]+joint[2][0], entered_wrong=entered_wrong, left_wrong=left_wrong,
                common_error_difference=rate(flips, common),
                common_wrong_per_item=flips/items,
                selection_wrong_per_item=(entered_wrong-left_wrong)/items,
                wrong_per_candidate_difference=wb/nb-wa/na if na and nb else None,
                wrong_per_item_difference=(wb-wa)/items)


def counterbalanced(data):
    keys(data, ("selectors", "x", "y", "untouched"))
    roles = ("x", "y", "untouched")
    reports = {r: compare(data[r]) for r in roles}
    selectors = data["selectors"]
    keys(selectors, ("a", "b"))
    blocks = [p["block"] for p in data["x"]["pairs"]]
    seen = set()
    for role in roles:
        assessment = data[role]
        require(assessment["contrast"] == "selection" and
                assessment["registration"] == data["x"]["registration"], "selection design changed")
        require([p["block"] for p in assessment["pairs"]] == blocks, "assessment block pairing differs")
        for arm in selectors:
            expected = data["x"]["settings"][arm]
            actual = assessment["settings"][arm]
            require(all(actual[k] == expected[k] for k in FACTORS - {"role"}),
                    "confounded assessment settings")
        rosters = {p["a"]["roster"] for p in assessment["pairs"]}
        require(not seen.intersection(rosters), "assessment rosters overlap")
        seen.update(rosters)
    require(len({data[r]["settings"]["a"]["role"] for r in roles}) == 3, "missing assessment role")
    for x, y in zip(data["x"]["pairs"], data["y"]["pairs"]):
        require(x["a"]["items"] == y["a"]["items"], "development sample budgets differ")
    for arm, exposed in (("a", "x"), ("b", "y")):
        manifest = selectors[arm]
        keys(manifest, ("procedure", "artifact", "visible_rosters"))
        require(digest(manifest["procedure"]) and digest(manifest["artifact"]), "missing selector evidence")
        require(manifest["visible_rosters"] == [p["a"]["roster"] for p in data[exposed]["pairs"]],
                "selector exposure disagrees with assignment")
        encoded = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
        require(hashlib.sha256(encoded).hexdigest() == data["x"]["settings"][arm]["selection"],
                "selector manifest identity differs")
    require(selectors["a"]["procedure"] == selectors["b"]["procedure"], "selector procedure changed")

    if selectors["a"]["artifact"] == selectors["b"]["artifact"]:
        for role in roles:
            for pair in data[role]["pairs"]:
                joint = pair["fixed_joint"]
                require(all(joint[i][j] == 0 for i in range(3) for j in range(3) if i != j),
                        "identical artifacts disagree")
                require(band_totals(pair["a"]) == band_totals(pair["b"]),
                        "identical artifacts disagree on score-band counts or errors")

    def paired_summary(matrices):
        summaries = {r: transition_summary(matrices[r]) for r in roles}
        differences = {}
        for metric in ("wrong_per_candidate_difference", "common_error_difference",
                       "common_wrong_per_item", "selection_wrong_per_item", "wrong_per_item_difference"):
            x, y, u = (summaries[r][metric] for r in roles)
            # Positive means fewer errors for the selector exposed to this block.
            first = x-u if x is not None and u is not None else None
            second = u-y if y is not None and u is not None else None
            differences[metric] = dict(x_minus_untouched=first, untouched_minus_y=second,
                                       balanced=(first+second)/2 if None not in (first, second) else None)
        return dict(assessments=summaries, exposure_contrasts=differences)

    by_block = [{r: data[r]["pairs"][i]["fixed_joint"] for r in roles} for i in range(len(blocks))]
    pooled = {r: [[sum(ms[r][i][j] for ms in by_block) for j in range(3)] for i in range(3)]
              for r in roles}
    return dict(reports=reports, pooled=paired_summary(pooled),
                per_block={b: paired_summary(ms) for b, ms in zip(blocks, by_block)})


def band_totals(arm):
    """Count fixed scoring outcomes independently of threshold and alarm history."""
    totals = {band: [0, 0] for band in BANDS}
    for cell in arm["cells"]:
        counts = totals[cell["band"]]
        counts[0] += cell["n"]
        counts[1] += cell["wrong"]
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("aggregate", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(json.loads(args.aggregate.read_bytes())), allow_nan=False, indent=2))
