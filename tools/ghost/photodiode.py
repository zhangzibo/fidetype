"""Measure light onset relative to screen markers on the same clock.

Input CSV columns: time_s,marker,light. Use a low baseline before the
first flash, at least two pulses and a period greater than twice the
maximum absolute lag. No raw samples are written.
"""
from __future__ import annotations

import argparse
import json

import numpy as np


def rising(signal):
    low, high = signal.min(), signal.max()
    if high <= low:
        raise ValueError("no transitions")
    on = signal >= low + (high - low) / 2
    if on[0]:
        raise ValueError("start recording before the first flash")
    return np.flatnonzero(on[1:] & ~on[:-1]) + 1


def measure(time_s, marker, light, max_lag_ms=200.):
    """Mean signed offset and population SD of paired rising-edge lags."""
    samples = np.asarray([time_s, marker, light], dtype=float)
    if (samples.ndim != 2 or samples.shape[1] < 4 or not np.isfinite(samples).all()
            or not np.isfinite(max_lag_ms) or max_lag_ms <= 0):
        raise ValueError("expected finite aligned samples and positive lag bound")
    t, markers, sensor = samples
    dt = np.diff(t)
    if np.any(dt <= 0) or dt.max() > 1.5 * np.median(dt):
        raise ValueError("nonmonotonic clock or missing samples")
    scheduled = t[rising(markers)]
    observed = t[rising(sensor)]
    if len(scheduled) < 2 or len(scheduled) != len(observed):
        raise ValueError("need at least two flashes and one edge per marker")
    if np.any(np.diff(scheduled) * 1000 <= 2 * max_lag_ms):
        raise ValueError("ambiguous pulses: increase spacing or reduce max lag")
    lags = (observed - scheduled) * 1000
    if np.any(np.abs(lags) > max_lag_ms + 1e-8):
        raise ValueError("no unique match inside lag bound")
    return {"flashes": len(lags), "offset_ms": float(lags.mean()),
            "jitter_ms": float(lags.std()), "sample_ms": float(np.median(dt) * 1000)}


def square_wave():
    ticks = np.arange(5000)
    return ticks / 1000., (ticks - 100) % 500 < 100, (ticks - 137) % 500 < 100


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--csv", type=argparse.FileType("r", encoding="utf-8-sig"))
    group.add_argument("--synthetic", action="store_true")
    parser.add_argument("--max-lag-ms", type=float, default=200.)
    args = parser.parse_args()
    if args.synthetic:
        samples = square_wave()
    else:
        with args.csv as stream:
            if stream.readline().strip() != "time_s,marker,light":
                parser.error("expected time_s,marker,light")
            samples = np.loadtxt(stream, delimiter=",", ndmin=2).T
        if len(samples) != 3:
            parser.error("expected three columns")
    result = measure(*samples, max_lag_ms=args.max_lag_ms)
    print(json.dumps({k: round(v, 8) for k, v in result.items()}, allow_nan=False))


if __name__ == "__main__":
    main()
