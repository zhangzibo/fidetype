"""Offline preview for future v0.2 submissions. No changes to the official board."""

import json
import math
from pathlib import Path
import re
import runpy
import sys


# Isolated Python (-I) omits the script directory from sys.path.
coverage = runpy.run_path(str(Path(__file__).with_name("compare_coverage.py")))
require = coverage["require"]
KINDS = ("id", "possible id", "text")
USES = ("train", "tune", "calibration")
REPEATED = {"b2t25-t15"}


def check_counts(summary, findings, field, allowed, total):
    """A unit can occur in multiple findings. Never add their counts as a union."""
    require(isinstance(summary, dict) and set(summary) <= set(allowed))
    require(set(summary) == {row[field] for row in findings})
    for label, count in summary.items():
        parts = [row["n_units"] for row in findings if row[field] == label]
        require(type(count) is int and max(parts) <= count <= min(total, sum(parts)))
    require(max(summary.values(), default=0) <= total <= sum(summary.values()))


def overlap(card, unseen=False):
    """Apply the proposed distinction to a trusted scorer's overlap-check/1 block."""
    block = card.get("overlap_check")
    if not block or block.get("version") != "overlap-check/1":
        return "unknown", {}
    n = block["n_scored_units"]
    require(type(n) is int and n == card["n_trials"])
    if block["status"] == "not checked":
        return "unknown", {}
    total = block["n_overlapping_units"]
    require(type(total) is int and 0 <= total <= n)
    require(block["status"] == ("overlap" if total else "pass") and block["passed"] is (total == 0))
    findings = block["findings"]
    require(isinstance(findings, list) and isinstance(block["unchecked"], list))
    if block["declared"] == "none":
        require(not total and not findings and not block["unchecked"]
                and not block.get("by_kind") and not block.get("by_use"))
        return "declared_none", {}
    require(block["declared"] == "listed")
    for row in findings:
        require(type(row["n_units"]) is int and 0 <= row["n_units"] <= total)
    counts = block["by_kind"]
    check_counts(counts, findings, "kind", KINDS, total)
    check_counts(block["by_use"], findings, "use", USES, total)
    if counts.get("id"):
        return "same_trial", counts
    if counts.get("possible id"):
        return "possible_trial", counts
    if not findings or block["unchecked"] or block["text_checked"] is not True:
        return "unknown", counts

    # A text hash alone says nothing about trial identity. Pair the two
    # checks by use and source. The HDF5 map also has ambiguous candidates.
    evidence = {}
    for row in findings:
        source, part = row["source"], row["partition"]
        if source in ("text_hashes", "unit_ids"):
            require(part is None and row["kind"] == ("id" if source == "unit_ids" else "text"))
            source = "explicit"
        elif source == "b2t25-hdf5":
            require(card["track"] == "b2t25-t15" and isinstance(part, str) and part)
        else:
            require(source == card["track"] and row["kind"] == "id")
        evidence.setdefault((row["use"], source, part), set()).add(row["kind"])
    for (_, source, _), kinds in evidence.items():
        if "id" not in kinds or (source == "b2t25-hdf5" and not set(KINDS) <= kinds):
            return "unknown", counts
        if unseen and "text" not in kinds:
            return "unknown", counts
    if counts.get("text"):
        if unseen or card["track"] not in REPEATED:
            return "text_restricted", counts
        return "repeat_warning", counts
    return "clear", counts


def consistent_training(folder, card, keys):
    """Check inline declarations only. Never open a path from a manifest."""
    decl = coverage["read"](folder / "submission.json").get("training_data")
    block = card["overlap_check"]
    if block["declared"] == "none":
        return isinstance(decl, str) and decl.strip().lower() == "none"
    if not isinstance(decl, dict) or "file" in decl:
        return False
    expected = set()
    for source in decl.get("sources", []):
        if not source.get("partitions"):
            return False
        mapped = source["dataset"] == "b2t25-hdf5"
        for partition in source["partitions"]:
            for kind in KINDS if mapped else ("id",):
                expected.add((source["use"], "b2t25-hdf5" if mapped else card["track"], partition, kind))
    parents = coverage["parent_keys"](keys)
    for field, kind in (("unit_ids", "id"), ("text_hashes", "text")):
        for use, values in decl.get(field, {}).items():
            if not isinstance(values, list) or not values:
                return False
            for value in values:
                require(re.fullmatch(r"[0-9a-f]{16}(?:#[0-9]+)?", value))
                if kind == "id" and (value in keys or value in parents):
                    return False
            expected.add((use, field, None, kind))
    return expected == {(r["use"], r["source"], r["partition"], r["kind"]) for r in block["findings"]}


def preview(entries, *, unseen=False):
    """Return only input positions, fixed labels, metrics and counts. No private keys."""
    groups, universes, seen = {}, {}, set()
    rows = []
    for index, (card, folder) in enumerate(entries, 1):
        row = {"position": index, "rank": None, "group": None, "reason": "unknown_context"}
        rows.append(row)
        # Reuse the reviewed version, normalizer, target, digest and count checks.
        match = coverage["compare"](card, card)
        if match["status"] == "unknown":
            continue
        track = card["track"]
        context = (track, card["track_info"]["split_digest"], coverage["target"](card))
        n, total = match["left_covered"], match["total"]
        row.update(track=track, covered=n, total=total, partial=n < total,
                   target=context[2][0] if context[2] else None)
        status, counts = overlap(card, unseen)
        row.update(overlap=status, overlap_counts=counts)
        if status not in ("clear", "declared_none", "repeat_warning"):
            row["reason"] = "overlap_unresolved_or_restricted"
            continue
        if folder is None:
            row["reason"] = "no_key_proof"
            continue
        keys = frozenset(coverage["submission_keys"](folder, card))
        if not consistent_training(folder, card, keys):
            row["reason"] = "training_unverified"
            continue
        identity = (context, card["entry_id"])
        require(identity not in seen)
        seen.add(identity)
        # Enforce the comparator's universe limits across *all* entries.
        state = universes.setdefault(context, {"total": total, "keys": set(), "limits": set()})
        require(state["total"] == total)
        state["keys"].update(keys)
        parents = card.get("check", {}).get("n_parent_units")
        if parents is not None:
            state["limits"].add(parents)
        require(len(state["limits"]) <= 1 and len(state["keys"]) <= total)
        require(len(coverage["parent_keys"](state["keys"])) <= next(iter(state["limits"]), total))
        score = card.get("metrics", {}).get("ewpm", {}).get("value")
        if card.get("status") != "scored" or card.get("controls", {}).get("passed") is not True:
            row["reason"] = "controls_or_status"
            continue
        if type(score) not in (float, int) or not math.isfinite(score):
            row["reason"] = "missing_score"
            continue
        row.update(ewpm=score, reason="no_matched_peer")
        groups.setdefault((context, keys), []).append(row)
    for number, peers in enumerate(groups.values(), 1):
        if len(peers) < 2:
            continue
        rank = 0
        previous = None
        for place, row in enumerate(sorted(peers, key=lambda r: -r["ewpm"]), 1):
            if row["ewpm"] != previous:
                rank, previous = place, row["ewpm"]
            row.update(group=number, rank=rank, reason="matched_subset" if row["partial"] else "full")
    return {"proposal_only": True, "variant": "unseen_text" if unseen else "standard", "rows": rows}


def main(argv=None):
    parser = coverage["Parser"](description=__doc__, allow_abbrev=False)
    parser.add_argument("--future", nargs=2, action="append", required=True, metavar=("CARD", "FOLDER"),
                        help="repeat per future submission, use - for unavailable originals")
    parser.add_argument("--unseen-text", action="store_true", help="separate unseen-text proposal preview")
    args = parser.parse_args(argv)
    try:
        entries = [(coverage["read"](Path(c)), None if f == "-" else Path(f)) for c, f in args.future]
        result = preview(entries, unseen=args.unseen_text)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
        print("Invalid or inconsistent preview evidence.", file=sys.stderr)
        return 2
    print(json.dumps(result, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
