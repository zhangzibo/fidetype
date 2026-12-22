"""Check a single photodiode timing block and align offline markers in memory."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import runpy

import numpy as np

_edges = runpy.run_path(str(Path(__file__).with_name("photodiode.py")))


def align(time_s, marker, light, event_times_s):
    """Return the timing report and corrected same-clock seconds, or None on failure."""
    report = _edges["measure"](time_s, marker, light)
    if not all(math.isfinite(x) for x in report.values()):
        raise ValueError("invalid timing result")
    t = np.asarray(time_s, dtype=float)
    stimulus = np.asarray(marker, dtype=float)
    pulses = t[_edges["rising"](stimulus)]
    sample = report["sample_ms"] / 1000
    # Each edge is rounded to the clock's precision before subtraction.
    tick = math.ulp(float(np.max(np.abs(t))))
    if tick > 1e-6:
        raise ValueError("clock precision too low for millisecond timing")
    if len(pulses) != 100 or np.any(np.abs(np.diff(pulses) - 1.5) > sample + 2 * tick):
        raise ValueError("need 100 markers spaced 1.5 seconds apart within one sample")
    events = np.asarray(event_times_s, dtype=float)
    if events.ndim != 1 or not np.isfinite(events).all() or np.any(np.diff(events) < 0):
        raise ValueError("invalid event timestamps")
    # Allow only floating point roundoff at the inclusive 10 ms boundary.
    if report["jitter_ms"] > 10 + 1000 * tick:
        return dict(report, status="timing_fail"), None
    corrected = events + report["offset_ms"] / 1000
    if not np.isfinite(corrected).all():
        raise ValueError("invalid corrected time")
    return dict(report, status="timing_pass"), corrected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--csv", type=Path)
    mode.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()
    try:
        if args.synthetic:
            ticks = np.arange(30000)
            samples = (ticks / 200, (ticks - 50) % 300 < 20, (ticks - 58) % 300 < 20)
        else:
            with args.csv.open(encoding="utf-8-sig") as stream:
                if stream.readline().strip() != "time_s,marker,light":
                    raise ValueError("wrong header")
                samples = np.loadtxt(stream, delimiter=",", ndmin=2, comments=None).T
        if len(samples) != 3:
            raise ValueError("wrong columns")
        report, _ = align(*samples, [])
    except (OSError, ValueError, OverflowError):
        report = {"status": "timing_fail", "reason": "invalid_capture"}
    print(json.dumps(dict(report, synthetic=args.synthetic), allow_nan=False))
    return 0 if report["status"] == "timing_pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
