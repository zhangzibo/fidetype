"""Join one private frozen guard stream to keyed references for the curator."""

import json
import math
import sys
from pathlib import Path

from fidetype.trust.commit_score import prefix_right

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import FACTORS
from fit_counterbalanced import read_json
from prepare_selector_inputs import prepare
from produce_counterbalanced import ROLES, digest, keys, require, unique_fields
from run_counterbalanced import PrivateArgumentParser


def score_row(row, item, reference_dir):
    keys(row, ("id", "words", "score", "gate", "alarm_clear"))
    require(digest(item) and row["id"] == item, "invalid or out-of-order guard item")
    score, gate, clear, words = (row[k] for k in ("score", "gate", "alarm_clear", "words"))
    require(type(gate) is bool and type(clear) is bool, "invalid gate or alarm")
    require(score is None or type(score) in (int, float) and math.isfinite(score), "invalid score")
    require(isinstance(words, list) and all(isinstance(w, str) and w.split() == [w] for w in words),
            "invalid guard word sequence")
    wrong = None
    if gate and score is not None:
        require(words, "eligible item lacks a scored prefix")
        ref = read_json(reference_dir / (item + ".json"))
        keys(ref, ("id", "truth"))
        require(ref["id"] == item, "reference identity mismatch")
        truth = ref["truth"]
        require(truth is None or isinstance(truth, str), "invalid reference")
        # cg2.first_word_right uses E.norm(truth).split(), identical to truth.split() for strings.
        wrong = truth is None or not bool(prefix_right(words, truth.split())[0])
    return dict(id=item, score=score, gate=gate, alarm_clear=clear, wrong=wrong)


def score_arm(assignment, records, reference_dir):
    """Consume a frozen manifest followed by its guard rows, in assigned order."""
    manifest = next(records)
    keys(manifest, ("registration", "arm", "assessments"))
    prepare(assignment, manifest["arm"])  # validates the complete disjoint, ordered assignment
    require(digest(manifest["registration"]), "invalid registration")
    keys(manifest["assessments"], ROLES)
    selected = artifact = None
    for role in ROLES:
        section = manifest["assessments"][role]
        keys(section, ("settings", "blocks"))
        settings = section["settings"]
        keys(settings, FACTORS)
        require(all(map(digest, settings.values())), "invalid setting")
        require(selected is None or selected == settings["selection"], "selection changed")
        selected = settings["selection"]
        require(isinstance(section["blocks"], list), "invalid blocks")
        for block, assigned in zip(section["blocks"], assignment[role], strict=True):
            keys(block, ("block", "artifact", "threshold"))
            require(block["block"] == assigned["block"] and digest(block["artifact"]), "invalid block or artifact")
            require(artifact is None or artifact == block["artifact"], "artifact changed")
            artifact = block["artifact"]
            threshold = block["threshold"]
            require(threshold is None or type(threshold) in (int, float) and .90 <= threshold <= 1,
                    "invalid accepted threshold")
            block["decisions"] = [score_row(next(records), item, reference_dir) for item in assigned["ids"]]
    require(next(records, ...) is ..., "extra guard record")
    return manifest


def main():
    parser = PrivateArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("assignment", "frozen", "references"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    try:
        with args.frozen.open(encoding="utf-8") as stream:
            records = (json.loads(line, object_pairs_hook=unique_fields) for line in stream)
            arm = score_arm(read_json(args.assignment), records, args.references)
        output = json.dumps(arm, separators=(",", ":"), allow_nan=False)
    except (OSError, ValueError, TypeError, OverflowError, StopIteration, RecursionError):
        parser.exit(1, "Incomplete or invalid assessment evidence.\n")
    print(output)


if __name__ == "__main__":
    main()
