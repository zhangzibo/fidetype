"""Write the first Toronto sEMG key stream from generated windows or a local session."""

import argparse
import tempfile
from pathlib import Path

import numpy as np

import fidetype
import fidetype.pretrained as pretrained


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="output .jsonl file")
    parser.add_argument("--session", type=Path, help="local CleanData/P<n>/T<m> directory")
    parser.add_argument("--weights", type=Path, help="local Toronto CNN release weights")
    args = parser.parse_args()
    if args.weights is not None and args.session is None:
        parser.error("--weights requires --session")
    with tempfile.TemporaryDirectory() as scratch:
        if args.weights is None:
            model = pretrained.toy_model("key-cnn", folder=scratch)
            print("Using a toy CNN with random weights.")
        else:
            model = pretrained.load("toronto-semg-cnn", weights=args.weights)
        if args.session is None:
            windows = np.random.default_rng(7).normal(size=(3, 16, 700)).astype(np.float32)
            stream = model.decode(windows, times=[0.5, 1.5, 2.5])
        else:
            streams = model.decode_file(args.session, limit=1)
            if not streams:
                parser.error("no recording with an aligned, complete key-press window")
            stream = streams[0]
        fidetype.write_stream(stream, args.output)
    report = fidetype.validate(args.output, level="trust-ready")
    print(f"{stream.n_frames} key frames, NTS {report.level}")


if __name__ == "__main__":
    main()
