"""Select T12 checkpoint and LM weight from private, per-item candidate evidence."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from produce_counterbalanced import ARMS, digest, fingerprint, keys, require, roster_hash, unique_fields


BETAS = ("0", "0.5", "1", "2")
MAX_EPOCHS = 120
PATIENCE = 20


class PendingSelection(ValueError):
    """At least one arm has no unique sentence-exact winner."""


def read_json(path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream, object_pairs_hook=unique_fields)


def visible(packet):
    keys(packet, ("visible_ids", "visible_rosters"))
    blocks = packet["visible_ids"]
    require(isinstance(blocks, list) and blocks, "missing exposure blocks")
    require([roster_hash(block) for block in blocks] == packet["visible_rosters"], "invalid exposure")
    ids = [item for block in blocks for item in block]
    require(len(ids) == len(set(ids)), "duplicate exposure")
    return ids


def select(epochs, ids, root):
    def observation(item, candidate, fields):
        row = read_json(root / item / (candidate + ".json"))
        keys(row, ("item", "candidate", *fields))
        require(row["item"] == item and row["candidate"] == candidate, "candidate evidence mismatch")
        return row

    best_per = float("inf")
    lengths = {}
    for number, epoch in enumerate(epochs, 1):
        edits = phones = 0
        for item in ids:
            row = observation(item, epoch["checkpoint"], ("edits", "phones"))
            require(all(type(row[k]) is int and row[k] >= 0 for k in ("edits", "phones")),
                    "invalid phoneme counts")
            require(lengths.setdefault(item, row["phones"]) == row["phones"], "reference length changed")
            edits += row["edits"]
            phones += row["phones"]
        per = edits / max(1, phones)
        if per < best_per:
            best_per, best_epoch = per, number
        if number - best_epoch >= PATIENCE or number == MAX_EPOCHS:
            break
    else:
        raise ValueError("candidate library ends before historical stopping condition")

    artifacts = epochs[best_epoch - 1]["artifacts"]
    counts = {}
    for beta in BETAS:
        total = 0
        for item in ids:
            exact = observation(item, artifacts[beta], ("exact",))["exact"]
            require(type(exact) is bool, "missing sentence exactness")
            total += exact
        counts[beta] = total
    top = max(counts.values())
    winners = [beta for beta in BETAS if counts[beta] == top]
    if len(winners) != 1:
        raise PendingSelection("Pending selection: tied sentence exact-match counts; no paired selection.")
    return artifacts[winners[0]]


def fit_pair(library, packets, roots):
    keys(library, ("training", "epochs"))
    epochs = library["epochs"]
    require(digest(library["training"]) and isinstance(epochs, list) and 0 < len(epochs) <= MAX_EPOCHS,
            "invalid common training manifest or epoch library")
    for epoch in epochs:
        keys(epoch, ("checkpoint", "artifacts"))
        keys(epoch["artifacts"], BETAS)
        require(digest(epoch["checkpoint"]) and all(map(digest, epoch["artifacts"].values())),
                "invalid candidate identity")
    keys(packets, ARMS)
    keys(roots, ARMS)
    ids = {arm: visible(packets[arm]) for arm in ARMS}
    require(set(ids["a"]).isdisjoint(ids["b"]), "overlapping selector packets")
    blocks = {arm: packets[arm]["visible_ids"] for arm in ARMS}
    require(list(map(len, blocks["a"])) == list(map(len, blocks["b"])), "unequal block budgets")
    procedure = fingerprint(dict(library=library, max_epochs=MAX_EPOCHS, patience=PATIENCE,
                                 checkpoint="strictly-lower-pooled-greedy-PER",
                                 beta="maximum-visible-sentence-exact-count"))
    pair = {}
    pending = None
    for arm in ARMS:
        try:
            artifact = select(epochs, ids[arm], roots[arm])
        except PendingSelection as tie:
            # A tie can only be reported after the other arm's evidence is valid.
            pending = tie
        else:
            pair[arm] = dict(procedure=procedure, visible_ids=blocks[arm], artifact=artifact)
    if pending is not None:
        raise pending
    return pair


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    for arm in ARMS:
        parser.add_argument("--packet-" + arm, required=True, type=Path)
        parser.add_argument("--evidence-" + arm, required=True, type=Path)
    args = parser.parse_args()
    try:
        pair = fit_pair(read_json(args.library), {a: read_json(getattr(args, "packet_" + a)) for a in ARMS},
                        {a: getattr(args, "evidence_" + a) for a in ARMS})
    except PendingSelection as error:
        parser.exit(2, str(error) + "\n")
    except (OSError, ValueError, TypeError, OverflowError):
        parser.exit(1, "Incomplete or invalid selector evidence.\n")
    print(json.dumps(pair, separators=(",", ":")))


if __name__ == "__main__":
    main()
