"""Compare coverage of two local benchmark scorecards. Never print unit keys or submission text."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


RESULT = "fidetype.benchmark.result/"
# Mirror scorecard.SCORE_SPECS and TARGETS without importing the scorer.
NORMALIZERS = {
    "b2t25-t15": "words", "b2t24-t12": "words", "willett-hw": "none",
    "toronto-semg": "none", "kt-semg": "keycodes", "spanishbcbl-meg": "char28",
    "emg2qwerty": "keycodes",
}
TARGETS = {"raw_keys": "raw-keys/1", "intended_text": "intended-text/1"}


def require(condition):
    if not condition:
        raise ValueError("invalid coverage evidence")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def parse(text):
    value = json.loads(text, object_pairs_hook=unique_object)
    require(isinstance(value, dict))
    return value


def read(path):
    return parse(path.read_text(encoding="utf-8-sig"))


def target(card):
    # scorecard.resolve_target uses raw keys for older emg2qwerty cards.
    if "target" not in card:
        return ("raw_keys", TARGETS["raw_keys"]) if card["track"] == "emg2qwerty" else None
    block = card["target"]
    require(card["track"] == "emg2qwerty" and block["name"] in TARGETS)
    return block["name"], block["version"]


def check_context(card, scoring_target, digest):
    recipe = card.get("rerun", {})
    split = recipe.get("track", {})
    require(split.get("track", card["track"]) == card["track"])
    require(split.get("digest", digest) == digest)
    require(split.get("digest_kind", "entries") == "entries")
    require(split.get("split_version", "tracks-v0.2") == "tracks-v0.2")
    require(recipe.get("versions", {}).get("benchmark", "0.2") == card["benchmark_version"])
    scorer = recipe.get("scorer", {})
    require(scorer.get("scorer_version", "0.2") == card["scorer_version"])
    if "target" in scorer:
        require(scoring_target is not None and scorer["target"] == scoring_target[1])
    normalizer = NORMALIZERS[card["track"]]
    if scoring_target and scoring_target[0] == "intended_text":
        normalizer = "keycodes_intended"
    for block in (card, card.get("target", {}), scorer):
        require(block.get("normalizer", normalizer) == normalizer)


def counts(card):
    cov = card["coverage"]
    n, total = cov["n_covered"], cov["n_scored_units"]
    require(type(n) is int and type(total) is int and 0 < n <= total)
    require(type(card["n_trials"]) is int and n == card["n_trials"])
    require(cov["partial"] is (n < total))
    check = card.get("check", {})
    for field in ("n_rows", "n_parent_units", "n_parent_covered"):
        if field in check:
            require(type(check[field]) is int and check[field] > 0)
    require(check.get("n_rows", n) == n)
    if card["track"] == "emg2qwerty":
        # A scored parent can supply several prompts, or no eligible prompts.
        require(check.get("n_parent_covered", 1) <= min(n, check.get("n_parent_units", n)))
    else:
        require(check.get("n_parent_units", total) == total)
        require(check.get("n_parent_covered", n) == n)
    return n, total


def row_keys(path, track):
    with path.open(encoding="utf-8-sig") as rows:
        first = True
        for line in rows:
            if not line.strip():
                continue
            row = parse(line)
            if first and "schema" in row:
                require(row["schema"] == "fidetype.benchmark.units/0.2" and "unit" not in row)
                require(row.get("track", track) == track and row.get("kind", "real") == "real")
            else:
                yield row["unit"]
            first = False


def submission_keys(folder, card):
    """Cross-check an operator-supplied submission. No path comes from card contents."""
    manifest = read(folder / "submission.json")
    track = card["track"]
    require(manifest["schema"] == "fidetype.benchmark.submission/0.2")
    require(manifest["track"] == track and manifest.get("benchmark_version", "0.2") == "0.2")
    decoder = manifest["decoder"]["name"]
    require(isinstance(decoder, str) and decoder.strip() and decoder == card["decoder"]["name"])
    # Match the scorer's default entry name when the optional policy is unnamed.
    policy = (manifest.get("policy") or {}).get("name")
    require(policy == card["policy"].get("name"))
    default = f"{track}/{decoder}/{policy or 'policy'}"
    require(isinstance(card["entry_id"], str) and (manifest.get("entry_id") or default) == card["entry_id"])
    require(manifest.get("target") == (card.get("target") or {}).get("name"))
    reason = (manifest.get("coverage") or {}).get("subset")
    require(reason == card["coverage"].get("subset"))
    if card["coverage"]["partial"]:
        require(isinstance(reason, str) and reason.strip())

    rows, streams = folder / "units.jsonl", folder / "streams"
    files = []
    if streams.is_dir():
        files = [p.stem for p in streams.iterdir() if p.is_file() and p.suffix.lower() in {".jsonl", ".npz"}]
    require(rows.is_file() != bool(files))
    fmt = "nts-streams" if files else "units-jsonl"
    check = card.get("check", {})
    require(check.get("format", fmt) == fmt)
    pattern = r"[0-9a-f]{16}" + (r"#[0-9]+" if track == "emg2qwerty" else "")
    keys = set()
    for key in files or row_keys(rows, track):
        require(re.fullmatch(pattern, key) and key not in keys)
        keys.add(key)
    require(len(keys) == card["n_trials"])
    covered = len(parent_keys(keys))
    require(covered == check.get("n_parent_covered", covered))
    return keys


def parent_keys(keys):
    return {k.split("#", 1)[0] for k in keys}


def compare(left, right, left_submission=None, right_submission=None):
    """Return only fixed categories and aggregate counts. An unknown intersection stays null."""
    require((left_submission is None) == (right_submission is None))
    for card in (left, right):
        require(isinstance(card["track"], str) and card["track"].strip())
        require(card["schema"] in (RESULT + "0.1", RESULT + "0.2"))
    if left["track"] != right["track"]:
        return {"status": "mismatched_track"}
    if left["track"] not in NORMALIZERS:
        return {"status": "unknown"}
    if any(left.get(k) != right.get(k) for k in ("schema", "benchmark_version", "scorer_version")):
        return {"status": "mismatched_version"}
    if left["schema"] != RESULT + "0.2" or any(left.get(k) != "0.2" for k in ("benchmark_version", "scorer_version")):
        return {"status": "unknown"}
    scoring_target = target(left)
    if scoring_target != target(right):
        return {"status": "mismatched_target"}
    if scoring_target and scoring_target[1] != TARGETS[scoring_target[0]]:
        return {"status": "unknown"}
    digests = [c.get("track_info", {}).get("split_digest") for c in (left, right)]
    if not all(isinstance(d, str) and re.fullmatch("[0-9a-f]{64}", d) for d in digests):
        return {"status": "unknown"}
    if digests[0] != digests[1]:
        return {"status": "mismatched_split"}
    for card in (left, right):
        check_context(card, scoring_target, digests[0])
    if any("coverage" not in c for c in (left, right)):
        return {"status": "unknown"}
    (a, total), (b, other) = counts(left), counts(right)
    if total != other:
        return {"status": "mismatched_universe"}
    checks = [card.get("check", {}) for card in (left, right)]
    limits = {c["n_parent_units"] for c in checks if "n_parent_units" in c}
    require(len(limits) <= 1)
    parent_limit = next(iter(limits), total)
    require(all(c.get("n_parent_covered", 0) <= parent_limit for c in checks))
    if a == b == total:
        require(len({c["n_parent_covered"] for c in checks if "n_parent_covered" in c}) <= 1)

    common = None
    if left_submission is not None:
        x = submission_keys(left_submission, left)
        y = submission_keys(right_submission, right)
        require(len(x | y) <= total)
        require(len(parent_keys(x | y)) <= parent_limit)
        common = len(x & y)
    if a == b == total:
        status = "full_full"
    elif common == 0:
        status = "disjoint"
    elif a != b:
        status = "partial_different"
    elif common is None:
        status = "partial_unknown"
    else:
        status = "identical_subset" if common == a else "partial_different"
    return {"status": status, "total": total, "left_covered": a, "right_covered": b,
            "common": common, "keys_compared": common is not None}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid arguments. See --help.\n")


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--left-submission", type=Path)
    parser.add_argument("--right-submission", type=Path)
    parser.add_argument("--json", action="store_true", help="print aggregate JSON")
    args = parser.parse_args(argv)
    try:
        report = compare(read(args.left), read(args.right), args.left_submission, args.right_submission)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        print("Invalid or inconsistent scorecard or submission evidence.", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print(" ".join(f"{k}={v if v is not None else 'unknown'}" for k, v in report.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
