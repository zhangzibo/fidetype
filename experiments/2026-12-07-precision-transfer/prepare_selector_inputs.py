"""Write one private selector input from the curator's ordered role assignments."""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from produce_counterbalanced import ROLES, digest, keys, require, roster_hash, unique_fields


def prepare(assignments, arm):
    require(arm in ("a", "b"), "unknown selector")
    keys(assignments, ROLES)
    seen = set()
    metadata = set()
    visible = {"visible_ids": [], "visible_rosters": []}
    matched_order = []
    development_sizes = []
    for role in ROLES:
        blocks = assignments[role]
        require(isinstance(blocks, list) and blocks, "missing role blocks")
        order = []
        sizes = []
        for block in blocks:
            keys(block, ("block", "ids", "roster"))
            identity, ids = block["block"], block["ids"]
            require(digest(identity), "invalid block identity")
            roster = roster_hash(ids)
            require(roster == block["roster"], "roster hash mismatch")
            require(seen.isdisjoint(ids), "item reused across assignments")
            seen.update(ids)
            metadata.update((identity, roster))
            order.append(identity)
            sizes.append(len(ids))
            if (arm, role) in (("a", "x"), ("b", "y")):
                visible["visible_ids"].append(ids)
                visible["visible_rosters"].append(roster)
        require(len(set(order)) == len(order), "duplicate matched block")
        if role == "x":
            matched_order, development_sizes = order, sizes
        else:
            require(order == matched_order, "unmatched blocks or block order")
            if role == "y":
                require(sizes == development_sizes, "unequal development budgets within matched block")
    require(metadata.isdisjoint(seen), "metadata collides with a private item identity")
    return visible


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assignments", type=Path)
    parser.add_argument("--selector", required=True, choices=("a", "b"))
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        with args.assignments.open(encoding="utf-8") as src:
            result = prepare(json.load(src, object_pairs_hook=unique_fields), args.selector)
        with open(args.output, "x", encoding="utf-8", opener=private_open) as out:
            json.dump(result, out, separators=(",", ":"))
            out.write("\n")
    except (ValueError, OSError):
        parser.exit(1, "Cannot prepare selector input. Check assignments and private destination.\n")


def private_open(path, flags):
    return os.open(path, flags, 0o600)


if __name__ == "__main__":
    main()
