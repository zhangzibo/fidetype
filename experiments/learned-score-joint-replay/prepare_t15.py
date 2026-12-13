"""Assemble a private replay candidate from independently verified text-free sources."""

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay


REGISTRATION = "0ffedd4494068cdf9d944d7208ea2c8d349bff75"
CHECKPOINT = "8fafe9160616815296a27cab00b16a795dbcbc56dcc52fa75c1c68e82482ac72"
QWEN = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
SIZES = {"val_select": 722, "val_eval": 701, "uniform": 300, "shuffled": 300}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest_key(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON field or source key")
    return result


def take(table, key, partition, position):
    require(key in table, "missing source record")
    record = table.pop(key)
    require(record["partition"] == partition and type(record["position"]) is int
            and record["position"] == position, "source partition or position mismatch")
    return record


def assemble(source):
    head = replay.frozen_head()
    metadata = dict(schema="t15-joint-sources/1", registration=REGISTRATION,
                    checkpoint_sha256=CHECKPOINT, guard_sha256=replay.GUARD_SHA,
                    llm_sha256=QWEN, features=list(head.features))
    require(source["metadata"] == metadata, "source identity or feature order mismatch")
    roster = source["roster"]
    require(set(roster) == set(SIZES), "wrong source partitions")
    for part, size in SIZES.items():
        require(isinstance(roster[part], list) and len(roster[part]) == size
                and all(digest_key(key) for key in roster[part]), "invalid source roster")
    keys = [key for part in SIZES for key in roster[part]]
    require(len(set(keys)) == len(keys), "shared trial or draw identity")

    order = np.random.default_rng(0).permutation(722).tolist()
    positions = (order[:180], order[180:451], order[451:], range(701), range(300), range(300))
    sources = ("val_select", "val_select", "val_select", "val_eval", "uniform", "shuffled")
    for name in ("references", "decisions", "losses"):
        require(isinstance(source[name], dict), f"{name} must be a JSON object")
    references = source["references"].copy()
    decisions = source["decisions"].copy()
    losses = source["losses"].copy()
    parts = {}
    native = {}
    for role, partition, indices in zip(replay.ROLES, sources, positions, strict=True):
        rows = parts[role] = []
        for position in indices:
            key = roster[partition][position]
            row = dict(key=key, position=position)
            if role == "fit":
                ref = take(references, key, partition, position)
                row["reference_logp_per_word"] = ref["reference_logp_per_word"]
            else:
                decision = take(decisions, key, partition, position)
                require(digest_key(decision["candidate"]), "missing candidate identity")
                action = decision["zero_cutoff_action"]
                require(action in ("COMMIT", "OFFER", "ASK", "ABSTAIN"), "invalid whole-sentence action")
                row.update(features=decision["features"], can_commit=action == "COMMIT")
                native[key] = decision["native_score"]
                if role in ("policy", "ltt", "eval"):
                    loss = take(losses, key, partition, position)
                    require(loss["candidate"] == decision["candidate"], "candidate mismatch")
                    require(digest_key(loss["truth"]), "missing reference identity")
                    row["wrong"] = loss["truth"] != decision["candidate"]
                    for field in ("logp_per_word", "sentence_deficit", "max_word_deficit"):
                        row[field] = loss[field]
            rows.append(row)
    require(not (references or decisions or losses), "extra evidence outside its partition")
    projection = dict(schema="t15-learned-bounds/1", config_id=replay.CONFIG_ID, parts=parts)
    decoded, _ = replay.partitions(projection, head)
    for role, items in decoded.items():
        for row, item in zip(parts[role], items, strict=True):
            observed = native[row["key"]]
            require(replay.number(observed) and observed == item.p_top1, "native learned score mismatch")
    return projection


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--sources-sha256", required=True, help="independently verified source bundle digest")
    parser.add_argument("--candidate", type=Path, required=True)
    args = parser.parse_args(argv)
    raw = args.sources.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.sources_sha256, "source digest mismatch")
    projection = assemble(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object))
    data = (json.dumps(projection, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    # Publish only a complete candidate. An existing destination is never replaced.
    with tempfile.NamedTemporaryFile(dir=args.candidate.parent, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        path.write_bytes(data)
        os.link(path, args.candidate)
    finally:
        path.unlink()
    print("Candidate prepared. Independent projection attestation is required for replay.")


if __name__ == "__main__":
    main()
