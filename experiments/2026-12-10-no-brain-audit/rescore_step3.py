"""Descriptive CPU rescore of two immutable step-3 row archives. Aggregate stdout only."""

import argparse
import json
import os
from pathlib import Path

os.environ.update(OMP_NUM_THREADS="1", HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1")

from fidetype.benchmark import no_brain as audit

HISTORY = Path(__file__).resolve().parents[1] / "2026-12-11-gaddy-emg-path/results/step3"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_rows(path):
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


def scores(hyps, refs):
    return audit._scores(sum(audit._item_counts(h, r) for h, r in zip(hyps, refs, strict=True)))


def rescore(archive):
    hist = json.loads((HISTORY / "test-results.json").read_text(encoding="utf-8"))
    card = json.loads((HISTORY / "audit-report-test.json").read_text(encoding="utf-8"))
    n = hist["n_recordings"]
    require(n == hist["text"]["n"] == card["n_items"] == 99 and card["seed"] == 0, "historical split")
    primary = list(read_rows(archive / "rows-test.jsonl"))
    require(len(primary) == n and len({r["id"] for r in primary}) == n, "primary count or duplicate IDs")
    require(all(isinstance(r[k], str) for r in primary for k in ("ref", "hyp", "id")),
            "missing primary text or ID")
    refs = [audit._norm(r["ref"]) for r in primary]
    real = [audit._norm(r["hyp"]) for r in primary]
    conditions = card["conditions"]
    by_condition = {c: {} for c in conditions}
    for row in read_rows(archive / "rows-audit-test.jsonl"):
        c, j = row["condition"], row["item"]
        require(c in by_condition and type(j) is int and 0 <= j < n, "unexpected condition or index")
        require(j not in by_condition[c], "duplicate indexed row")
        require(isinstance(row["truth"], str) and audit._norm(row["truth"]) == refs[j], "reference pairing mismatch")
        h = row["hypothesis"]
        require(isinstance(h, str), "missing audit hypothesis")
        if c == "real":
            require(h == real[j] and row["action"] == primary[j]["action"], "real row mismatch")
        by_condition[c][j] = h
    require(all(len(rows) == n for rows in by_condition.values()), "missing indexed audit rows")

    committed = [j for j, r in enumerate(primary) if r["action"] == "commit"]
    exact = sum(real[j] == refs[j] for j in committed)
    empty = real.count("")
    require((len(committed), exact, empty) ==
            (hist["commit"]["commits"], hist["commit"]["exact_commits"], hist["empty_outputs"]),
            "historical action or empty totals")
    measured = {}
    for c, rows in by_condition.items():
        measured[c] = scores([rows[j] for j in range(n)], refs)
        for metric in ("cer", "wer", "bleu1"):
            require(round(measured[c][metric], 4) == card["per_condition"][c][metric], "audit score mismatch")
    require(all(round(measured["real"][m], 4) == hist["text"][m] for m in ("cer", "wer")), "test score mismatch")
    metric = card["metric"]
    require(metric == "char_accuracy", "unexpected headline metric")
    perm = audit.derangement(refs, card["seed"])
    floor = scores([refs[k] for k in perm], refs)[metric]
    require(round(floor, 4) == card["floor"][metric], "historical floor mismatch")
    real_score = measured["real"][metric]
    shares = {}
    for c in card["lm_share"]["over"]:
        shares[c] = audit._share(measured[c][metric], real_score, floor)
        require(round(shares[c], 4) == card["share"][metric][c], "historical share mismatch")
    winner = max(shares, key=shares.get)
    require(winner == card["lm_share"]["condition"] and round(shares[winner], 4) == card["lm_share"]["value"],
            "historical headline mismatch")
    null = audit._output_length_null(real, refs, card["seed"], metric, real_score, floor)
    return {"items": n, "audit_rows": n * len(conditions), "empty_outputs": empty, "empty_references": refs.count(""),
            "commits": len(committed), "exact_commits": exact, "real_wer": measured["real"]["wer"],
            "real_cer": measured["real"]["cer"], "reference_characters": sum(map(len, refs)),
            "matched_output_characters": sum(map(len, real)), "seed": card["seed"],
            "historical_lm_share": shares[winner], "historical_winning_condition": winner,
            "output_length_null": null}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        result = rescore(args.archive)
    except (KeyError, TypeError, IndexError, OSError, UnicodeError, json.JSONDecodeError):
        raise SystemExit("Archive or aggregate unavailable, malformed or missing required fields.") from None
    print(json.dumps(result, indent=2, allow_nan=False))
