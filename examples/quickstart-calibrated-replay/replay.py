"""Calibrate on P300 training runs and replay the test characters in three SDKs."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fidetype.demo import p300_speller
from fidetype.trust import load
from fidetype.trust.core_export import core_bundle


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--synthetic", action="store_true", help="use generated flash responses")
    source.add_argument("--data", type=Path, help="local bigP3BCI directory containing StudyA")
    parser.add_argument("output", type=Path, help="new private directory for both SDK inputs")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a new output directory")
    subjects = (p300_speller.synthetic_subjects() if args.synthetic else
                p300_speller.load_subjects(args.data, study="A", paradigm="RC", print_fn=lambda _: None))
    with TemporaryDirectory() as work:
        run_dir = Path(work)
        summary = p300_speller.run(subjects, out=run_dir, print_fn=lambda _: None)
        if summary["guard_refused"]:
            parser.exit(2, "Calibration refused by the replay controls. Nothing typed.\n")
        guard = load(run_dir / "trust-config.json")
        args.output.mkdir(parents=True)
        with (args.output / "decisions.jsonl").open("x", encoding="utf-8") as events, (
            args.output / "native.txt"
        ).open("x", encoding="utf-8") as native:
            print(json.dumps(core_bundle(guard), allow_nan=False), file=native)
            for stream in sorted((run_dir / "nts").glob("run-*.jsonl")):
                for nbest in p300_speller.read_hypotheses(stream):
                    decision = guard.decide(nbest)
                    print(f"{decision.action} p_top1={decision.p_top1:.6f}")
                    print(json.dumps(decision.event, allow_nan=False), file=events)
                    # One log score and P300 symbol per row. A blank row ends the list.
                    for symbol, score in nbest:
                        if any(ch in symbol for ch in "\x00\t\r\n"):
                            raise ValueError("invalid speller symbol")
                        print(f"{score!r}\t{symbol}", file=native)
                    print(file=native)


if __name__ == "__main__":
    main()
