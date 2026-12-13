"""Join privately scored decisions to the assigned rosters and verified selector pair."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import FACTORS, analyze
from fit_counterbalanced import MAX_EPOCHS, PATIENCE, PendingSelection, fit_pair, read_json
from prepare_selector_inputs import prepare
from produce_counterbalanced import ARMS, ROLES, digest, fingerprint, keys, produce, require


class PrivateArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(1, "Invalid command arguments.\n")


def run(args):
    registered = read_json(args.settings)
    keys(registered, ("registration", "assignment", "procedure", "settings"))
    require(all(digest(registered[k]) for k in ("registration", "assignment", "procedure")), "missing identity")
    keys(registered["settings"], ROLES)
    for settings in registered["settings"].values():
        keys(settings, FACTORS - {"selection"})
        require(all(map(digest, settings.values())), "missing setting")

    assignment = read_json(args.assignment)
    require(fingerprint(assignment) == registered["assignment"], "assignment changed")
    packets = {}
    for arm in ARMS:
        packets[arm] = read_json(getattr(args, "packet_" + arm))
        require(packets[arm] == prepare(assignment, arm), "packet differs from assignment")
    library = read_json(args.library)
    # Match the fitter's manifest before it can consult either arm's evidence.
    procedure = fingerprint(dict(library=library, max_epochs=MAX_EPOCHS, patience=PATIENCE,
                                 checkpoint="strictly-lower-pooled-greedy-PER",
                                 beta="maximum-visible-sentence-exact-count"))
    require(procedure == registered["procedure"], "selector procedure changed")
    roots = {arm: getattr(args, "evidence_" + arm) for arm in ARMS}
    selectors = fit_pair(library, packets, roots)

    assessments = {
        role: dict(settings={}, blocks=[dict(block=b["block"], ids=b["ids"]) for b in assignment[role]])
        for role in ROLES
    }
    for arm, selector in selectors.items():
        require(selector["procedure"] == registered["procedure"], "selector procedure changed")
        manifest = dict(procedure=selector["procedure"], artifact=selector["artifact"],
                        visible_rosters=packets[arm]["visible_rosters"])
        selection = fingerprint(manifest)
        scored = read_json(getattr(args, "scored_" + arm))
        keys(scored, ("registration", "arm", "assessments"))
        require(scored["registration"] == registered["registration"] and scored["arm"] == arm,
                "wrong assessment source")
        keys(scored["assessments"], ROLES)
        for role, target in assessments.items():
            record = scored["assessments"][role]
            keys(record, ("settings", "blocks"))
            expected = dict(registered["settings"][role], selection=selection)
            require(record["settings"] == expected, "scored settings differ")
            target["settings"][arm] = record["settings"]
            require(isinstance(record["blocks"], list), "invalid scored blocks")
            for block, row in zip(target["blocks"], record["blocks"], strict=True):
                keys(row, ("block", "artifact", "threshold", "decisions"))
                require(row["block"] == block["block"], "scored block mismatch")
                block[arm] = {k: row[k] for k in ("artifact", "threshold", "decisions")}

    aggregate = produce(dict(registration=registered["registration"], selectors=selectors, assessments=assessments))
    return analyze(aggregate)


def main():
    parser = PrivateArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("settings", "assignment", "library"):
        parser.add_argument("--" + name, required=True, type=Path)
    for arm in ARMS:
        for name in ("packet", "evidence", "scored"):
            parser.add_argument(f"--{name}-{arm}", required=True, type=Path)
    args = parser.parse_args()
    try:
        output = json.dumps(run(args), allow_nan=False, separators=(",", ":"))
    except PendingSelection as error:
        parser.exit(2, str(error) + "\n")
    except (ValueError, TypeError, OSError, KeyError, OverflowError):
        parser.exit(1, "Incomplete or mismatched counterbalanced evidence.\n")
    print(output)


if __name__ == "__main__":
    main()
