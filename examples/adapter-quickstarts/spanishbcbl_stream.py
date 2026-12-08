"""Write one MEG segment from generated or locally exported log probabilities."""

import argparse
from pathlib import Path

import numpy as np

import fidetype
from fidetype.adapters.spanishbcbl_meg import segment_stream
from fidetype.streams.vocab import VOCAB


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="output .jsonl file")
    parser.add_argument("--log-probs", type=Path, help="(frames, 28) NumPy .npy file")
    parser.add_argument("--period", type=float, default=0.04, help="seconds between frames")
    args = parser.parse_args()
    if not np.isfinite(args.period) or args.period <= 0:
        parser.error("--period must be finite and positive")
    if args.log_probs is None:
        scores = np.full((3, len(VOCAB)), -np.log(len(VOCAB)))
        source = "generated"
    else:
        scores = np.load(args.log_probs, allow_pickle=False)
        source = "local-export"
    if scores.ndim != 2 or scores.shape[0] == 0 or scores.shape[1] != len(VOCAB):
        parser.error(f"expected at least one frame with {len(VOCAB)} log probabilities")
    if not np.allclose(np.logaddexp.reduce(scores, axis=1), 0, atol=1e-5):
        parser.error("each row must contain normalized natural log probabilities")
    stream = segment_stream(scores, args.period, subject="unspecified", session="unspecified",
                            source=source, run_name=source, checkpoint="unspecified")
    fidetype.write_stream(stream, args.output)
    report = fidetype.validate(args.output, level="trust-ready")
    print(f"{stream.n_frames} frames, NTS {report.level}")


if __name__ == "__main__":
    main()
