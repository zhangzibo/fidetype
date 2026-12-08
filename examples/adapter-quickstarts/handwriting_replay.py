"""Replay one closed-loop trial from a local copy of the handwriting dataset."""

import argparse
from pathlib import Path

import fidetype
from fidetype.adapters.willett_handwriting import iter_streams, list_session_files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="directory containing Datasets/<session>/sentences.mat")
    parser.add_argument("output", type=Path, help="output .jsonl file")
    args = parser.parse_args()
    paths = list_session_files(args.root)
    if not paths:
        parser.error("expected Datasets/<session>/sentences.mat")
    for stream, _ in iter_streams(paths):
        if stream.n_frames:
            fidetype.write_stream(stream, args.output)
            report = fidetype.validate(args.output, level="trust-ready")
            print(f"{stream.n_frames} emitted characters, NTS {report.level}")
            return
    parser.error("no included closed-loop trial with emitted characters")


if __name__ == "__main__":
    main()
