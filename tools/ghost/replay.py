"""Replay a local recording through LSL to a non-actuating state guard."""
import argparse
import json
from pathlib import Path

from fidetype.ghost.contract import ConstantDetector
from fidetype.ghost.io.pipeline import replay
from fidetype.ghost.io.privacy import Consent, NOTICE
from fidetype.ghost.io.webcam import local_lsl


def public_excerpt(path):
    from fidetype.adapters.edf import read_edf

    record = read_edf(path)
    if not all(u in {"uV", "µV", "μV"} for u in record["units"]):
        raise ValueError("expected microvolt EEG channels")
    fs = record["sample_rate"]
    # Fixed replay trigger. Never transmit EDF annotations or channel text.
    data = record["signal"][:round(2 * fs)].T
    names = tuple(f"ch{i}" for i in range(len(data)))
    return data, fs, names, [(round(.5 * fs), "cue")]


def main():
    parser = argparse.ArgumentParser(description=NOTICE)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--edf", type=Path, help="public EEG recording in microvolts")
    mode.add_argument("--playback", type=Path, help="BrainFlow recording with markers")
    mode.add_argument("--synthetic", action="store_true", help="stream an in-memory synthetic capture")
    parser.add_argument("--master-id", type=int, default=-1)
    parser.add_argument("--allow-eeg-lsl", action="store_true")
    parser.add_argument("--markers", nargs="+", choices=["ai", "behaviour"], default=[])
    args = parser.parse_args()
    path = args.edf or args.playback
    if path:
        if not args.allow_eeg_lsl:
            parser.error("file input requires --allow-eeg-lsl")
        if str(path).startswith(("//", "\\\\")) or str(path.resolve()).startswith(("//", "\\\\")) or not path.is_file():
            parser.error("local file required")
    lsl = local_lsl()
    if args.edf:
        recording = public_excerpt(args.edf)
    else:
        from fidetype.ghost.io.boards import board_recording, synthetic_replay

        if args.playback:
            recording = board_recording(args.playback, master_id=args.master_id)
        elif args.synthetic:
            recording = board_recording()
        else:
            recording = synthetic_replay()
    source = "eeg" if path else "synthetic"
    consent = Consent({source, "synthetic", *args.markers})
    for item in replay(recording, ConstantDetector(), consent, lsl, source=source):
        print(json.dumps({"model": item.event.model, "decision": item.decision,
                          "abstain": item.event.abstain, "delay_ms": round(item.delay_ms, 3),
                          "marker_to_guard_ms": round(item.marker_to_guard_ms, 3),
                          "below_100_ms": item.delay_ms < 100}))


if __name__ == "__main__":
    main()
