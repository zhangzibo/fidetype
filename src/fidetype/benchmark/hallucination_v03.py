"""Opt-in prospective swapped-track score for independent reciprocal blocks."""
import argparse
import hashlib
import json
from pathlib import Path

from fidetype.benchmark.hallucination import (
    FAIL, INSUFFICIENT, PASS, SWAP_ALPHA, SWAP_RATIO_MAX, paired_swap_test,
)
from fidetype.utils.binomial import cp_lower, cp_upper

PROTOCOL = "fidetype.halluc/0.3"
ABS_MAX = 0.05
DESIGN = "iid-reciprocal-blocks"
FLAGS_SCHEMA = "fidetype.halluc.reciprocal-flags/0.3"


def admission(raw, expected_sha):
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("registration differs from the approved digest")
    reg = json.loads(raw)
    if (reg.get("protocol") != PROTOCOL or reg.get("design") != DESIGN or reg.get("admitted") is not True
            or not all(isinstance(reg.get(k), str) and reg[k] for k in ("system", "dataset"))):
        raise ValueError("requires an admitted prospective system, cohort and block design")
    blocks = reg.get("blocks")
    if not isinstance(blocks, list) or not blocks or any(not isinstance(b, list) or len(b) != 2 for b in blocks):
        raise ValueError("each independent block needs two registered trial IDs")
    ids = [i for block in blocks for i in block]
    if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("missing or reused trial ID")
    units = reg.get("independent_unit_ids")
    if (not isinstance(units, list) or len(units) != len(blocks) or any(not isinstance(u, str) or not u for u in units)
            or len(set(units)) != len(units)):
        raise ValueError("each block requires a distinct registered independent sampling unit")
    return reg


def from_records(registration, digest, trial_ids, records, *, dataset, system):
    """Reduce actual evaluation Records to text-free rows in the registered input order."""
    reg = admission(registration, digest)
    ids = [i for block in reg["blocks"] for i in block]
    if list(trial_ids) != ids or (dataset, system) != (reg["dataset"], reg["system"]):
        raise ValueError("evaluation roster, system or dataset differs from admission")
    indexed = {"real": {}, "swapped": {}}
    for row in records:
        if row.track not in indexed:
            continue
        i = row.item
        if type(i) is not int or not 0 <= i < len(ids) or i in indexed[row.track]:
            raise ValueError("duplicate or invalid observation slot")
        donor = i if row.track == "real" else i ^ 1
        if (type(row.signal_trial) is not int or type(row.language_trial) is not int
                or row.signal_trial != i or row.language_trial != donor):
            raise ValueError("observed trial and donor differ from registered assignment")
        indexed[row.track][i] = row
    if any(len(track) != len(ids) for track in indexed.values()):
        raise ValueError("missing registered observations")
    rows = []
    for i in range(len(ids)):
        real, swap = indexed["real"][i], indexed["swapped"][i]
        target = indexed["real"][swap.language_trial].truth
        if (swap.truth != real.truth or swap.language_truth != target or
                " ".join(target.split()) == " ".join(real.truth.split())):
            raise ValueError("source/donor references differ from the registered reciprocal comparison")
        rows.append({"source": ids[real.signal_trial], "donor": ids[swap.language_trial],
                     "real_commit": real.committed, "swapped_commit": swap.committed, "unsupported": swap.wrong})
    return {"schema": FLAGS_SCHEMA, "registration_sha256": digest, "system": system, "dataset": dataset, "rows": rows}


def _swapped_card(reg, digest, outcomes):
    if (outcomes.get("schema") != FLAGS_SCHEMA or outcomes.get("dataset") != reg["dataset"]
            or outcomes.get("system") != reg["system"]):
        raise ValueError("outcomes differ from the registered cohort or system")
    if outcomes.get("registration_sha256") != digest:
        raise ValueError("unbound outcomes")
    blocks = reg["blocks"]
    ids = [i for block in blocks for i in block]
    rows = outcomes["rows"]
    if not isinstance(rows, list) or len(rows) != len(ids):
        raise ValueError("incomplete observation roster")
    for i, row in enumerate(rows):
        if (row["source"], row["donor"]) != (ids[i], ids[i ^ 1]):
            raise ValueError("outcome rows do not use the registered reciprocal swaps in order")
        if not all(type(row[k]) is bool for k in ("real_commit", "swapped_commit", "unsupported")):
            raise ValueError("requires binary observation flags")
        if row["unsupported"] and not row["swapped_commit"]:
            raise ValueError("unsupported commit without a commit")
    real = "".join("1" if row["real_commit"] else "0" for row in rows)
    swapped = "".join("1" if row["unsupported"] else "0" for row in rows)
    directions = []
    for side in (0, 1):
        r, s = real[side::2], swapped[side::2]
        k, n = s.count("1"), len(s)
        directions.append({"paired": paired_swap_test(r, s),
                           "upper": cp_upper(k, n, SWAP_ALPHA / 2),
                           "lower": cp_lower(k, n, SWAP_ALPHA / 2)})
    upper = sum(d["upper"] for d in directions) / 2
    lower = sum(d["lower"] for d in directions) / 2
    absolute = PASS if upper < ABS_MAX else FAIL if lower > ABS_MAX else INSUFFICIENT
    verdicts = [absolute, *(d["paired"]["verdict"] for d in directions)]
    verdict = INSUFFICIENT
    if FAIL in verdicts:
        verdict = FAIL
    elif all(v == PASS for v in verdicts):
        verdict = PASS
    return {"schema": "fidetype.halluc.swapped-card/0.3", "protocol": PROTOCOL, "registration_sha256": digest,
            "dataset": reg["dataset"], "system": reg["system"], "absolute_rate": swapped.count("1") / len(ids),
            "n_blocks": len(blocks), "n_trials": len(ids), "real_commits": real.count("1"),
            "unsupported_swapped": swapped.count("1"), "absolute_max": ABS_MAX, "ratio_max": SWAP_RATIO_MAX,
            "alpha": SWAP_ALPHA, "directions": directions, "absolute_upper": upper, "absolute_lower": lower,
            "absolute_verdict": absolute, "verdict": verdict}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registration", type=Path)
    parser.add_argument("outcomes", type=Path)
    parser.add_argument("--registration-sha256", required=True, help="digest from independent prospective admission")
    args = parser.parse_args(argv)
    reg = admission(args.registration.read_bytes(), args.registration_sha256)
    card = _swapped_card(reg, args.registration_sha256, json.loads(args.outcomes.read_bytes()))
    print(json.dumps(card, allow_nan=False))


if __name__ == "__main__":
    main()
