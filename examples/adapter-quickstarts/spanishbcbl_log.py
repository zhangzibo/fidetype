"""Read one local SpanishBCBL behavioural log and report counts."""

import argparse
from pathlib import Path

from fidetype.data.spanishbcbl import parse_log


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="one block .mat file from MEG/logs")
    args = parser.parse_args()
    block = parse_log(args.log)
    print(f"{len(block.trials)} trials, {sum(len(t.keys) for t in block.trials)} key presses")


if __name__ == "__main__":
    main()
