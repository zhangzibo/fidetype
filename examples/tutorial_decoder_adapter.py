"""Adapt generated CTC decoder frames to a NeuralTextStream JSON Lines file."""

import argparse
from pathlib import Path

import fidetype


def write_decoder_frames(target, frames):
    """Each input is (end time in milliseconds, logits in blank/a/b order)."""
    meta = fidetype.stream_meta(modality="other", decoder_name="generated-ctc", decoder_version="1")
    with fidetype.StreamWriter(target, vocab=["<blank>", "a", "b"], blank_id=0,
                               source="generated-ctc", frame_period=0.04, meta=meta) as writer:
        last_time = None
        for time_ms, logits in frames:
            last_time = time_ms / 1000
            writer.frame(last_time, logits=logits)
        if last_time is not None:
            writer.segment_end(last_time, unit="utterance")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="a new .jsonl file")
    args = parser.parse_args()
    if args.output.suffix != ".jsonl":
        parser.error("choose a .jsonl output file")
    frames = [(40, [0, 3, 0]), (80, [3, 0, 0]), (120, [0, 0, 3])]
    try:
        with args.output.open("x", encoding="utf-8") as target:
            write_decoder_frames(target, frames)
    except FileExistsError:
        parser.exit(1, "Output already exists. Choose a new file.\n")
    report = fidetype.validate(args.output, level="trust-ready")
    print(f"{len(frames)} frames written; conformance: {report.level}")


if __name__ == "__main__":
    main()
