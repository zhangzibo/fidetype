"""Decode the numeric signal outlet of OpenViBE Designer's LSL Export box."""

import argparse
import math

ADAPTER_INFO = {
    "id": "openvibe-lsl", "kind": "device-source", "signal": "any", "status": "experimental",
    "target": "OpenViBE Designer LSL Export signal outlet", "support": "synthetic-only", "transport": ["lsl"],
    "licence": "Adapter Apache-2.0. pylsl MIT. OpenViBE runs separately under its AGPL licence.",
    "docs": "docs/toolkit-inputs.md#openvibe", "tests": ["tests/test_toolkit_inputs.py"],
    "extra": "lsl", "real_data_evidence": [], "test_covers": "Generated numeric LSL signal decoded to NTS.",
    "frame_clock": "LSL timestamps locate raw signal samples used for fixed windows. The live guard receives "
                   "n-best text.",
    "limits": "Regularly sampled signals and fixed windows only. Native Designer and devices untested.",
}


def main(argv=None):
    from fidetype.live.__main__ import run_main

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stream-name", required=True, help="Signal stream name configured in Designer")
    parser.add_argument("--model", required=True, help="model matched to the signal channels, units and rate")
    parser.add_argument("--guard", required=True, help="guard calibrated for this model")
    parser.add_argument("--out", required=True, help="NTS JSON Lines output")
    parser.add_argument("--segment-s", required=True, type=float, help="seconds per segment")
    parser.add_argument("--max-decisions", type=int, help="stop after this many segments")
    args = parser.parse_args(argv)
    if not math.isfinite(args.segment_s) or args.segment_s <= 0:
        parser.error("segment-s must be positive and finite")
    if args.max_decisions is not None and args.max_decisions <= 0:
        parser.error("max-decisions must be positive")
    live = ["--source", "lsl", "--stream-name", args.stream_name, "--model", args.model, "--guard", args.guard,
            "--timing", "fixed", "--segment-s", str(args.segment_s), "--markers", "none",
            "--out", args.out, "--decisions-out", "none", "--no-text"]
    if args.max_decisions is not None:
        live.extend(["--max-decisions", str(args.max_decisions)])
    return run_main(live)


if __name__ == "__main__":
    raise SystemExit(main())
