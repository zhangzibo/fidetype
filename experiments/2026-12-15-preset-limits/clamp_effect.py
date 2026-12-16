"""Paired consumer EEG clamp diagnostics. No file readers, recording discovery or sinks."""

import json

import numpy as np

from fidetype.signal import ArtifactFlags, RobustZScore, preset


START_S = 65  # 60 s warm-up + 5 s margin in the preset validation
LIMIT = 5.0


def _pair(fs, channels, line_hz):
    off, on = (preset("eeg-consumer", fs, channels, line_hz=line_hz, **options)
               for options in ({"z_clip": None}, {}))
    descriptions = []
    for pipe, limit in ((off, None), (on, LIMIT)):
        z = pipe.stages[-1]
        if not (isinstance(z, RobustZScore) and z.clip == limit and z.warmup_s == 60
                and pipe.fs_out == fs and pipe.channels_out == channels and pipe.unit_in == "uV"):
            raise RuntimeError("unexpected consumer preset")
        desc = [stage.describe() for stage in pipe.stages]
        del desc[-1]["clip"]
        descriptions.append(desc)
    if descriptions[0] != descriptions[1]:
        raise RuntimeError("unpaired preset parameters")
    return off, on


def _one(reports, start, fs):
    if len(reports) != 1:
        raise RuntimeError("expected one flag report per second")
    report = reports[0]
    if report.partial or report.start != start or report.n != fs:
        raise RuntimeError("misaligned flag interval")
    return report


def _downstream(y, inspector, start):
    """Locate samples at each extreme which independently meets the clip fraction."""
    inspector.process(y)
    report = _one(inspector.drain(), start, len(y))
    mask = np.zeros_like(y, dtype=bool)
    for extreme in (y.min(axis=0), y.max(axis=0)):
        at = y == extreme
        mask |= at & (at.mean(axis=0) >= inspector.clip_fraction) & ~report.flat
    if not np.array_equal(mask.any(axis=0), report.clipped):
        raise RuntimeError("sample mask disagrees with output clip report")
    return report.clipped, mask


def _tally(counts, off, on):
    if off.shape != on.shape:
        raise RuntimeError("unpaired flags")
    counts["both"] += int(np.count_nonzero(off & on))
    counts["off_only"] += int(np.count_nonzero(off & ~on))
    counts["on_only"] += int(np.count_nonzero(on & ~off))
    counts["neither"] += int(np.count_nonzero(~off & ~on))


def measure(samples_uv: np.ndarray, *, fs: int, line_hz: int) -> dict:
    """Read one contiguous time-by-channel array in microvolts. Return aggregate counts only."""
    if (type(fs) is not int or type(line_hz) is not int or line_hz not in (50, 60) or fs <= 2 * line_hz
            or type(samples_uv) is not np.ndarray or samples_uv.ndim != 2
            or samples_uv.dtype.kind not in "fiu" or not samples_uv.shape[1]):
        raise ValueError("expected a real EEG matrix, integer Hz and a mains frequency below Nyquist")
    channels = samples_uv.shape[1]
    seconds, tail = divmod(len(samples_uv), fs)
    if seconds <= START_S:
        raise ValueError("need at least one complete second after 65 seconds")
    pipes = _pair(fs, channels, line_hz)
    inspectors = [ArtifactFlags(line_hz=None, clip_fraction=0.05).setup(fs, channels) for _ in pipes]
    for inspector in inspectors:
        inspector.reset()
    names = ("input_clipped", "input_flat", "input_line_noisy", "output_clipped",
             "output_extreme_samples", "limit_contact_samples")
    pairs = {name: dict(both=0, off_only=0, on_only=0, neither=0) for name in names}
    changed = unflagged = missed = 0
    for sec in range(seconds):
        start = sec * fs
        x = np.array(samples_uv[start:start + fs], dtype=np.float64, copy=True)
        if not np.isfinite(x).all():
            raise ValueError("nonfinite input in a complete block")
        off, on = (pipe.process(x.copy()) for pipe in pipes)
        if (off.shape != x.shape or not np.isfinite(off).all()
                or not np.array_equal(on, np.clip(off, -LIMIT, LIMIT))):
            raise RuntimeError("output differs beyond the final clamp")
        a, b = (pipe.stages[-1] for pipe in pipes)
        if (a.n != b.n or a.n != start + fs or a.k != b.k or not np.array_equal(a.q, b.q)
                or not np.array_equal(a._pend, b._pend)):
            raise RuntimeError("robust scaler state diverged")
        left, right = (_one(pipe.flags(), start, fs) for pipe in pipes)
        if sec < START_S:
            continue
        for field in ("clipped", "flat", "line_noisy"):
            _tally(pairs["input_" + field], getattr(left, field), getattr(right, field))
        delta = off != on
        changed += int(delta.sum())
        unflagged += int((delta & ~(left.clipped | left.flat | left.line_noisy)).sum())
        _tally(pairs["limit_contact_samples"], np.abs(np.abs(off) - LIMIT) <= 1e-9,
               np.abs(np.abs(on) - LIMIT) <= 1e-9)
        # These observers have their own zero-based clock starting at the analysis boundary.
        c0, m0 = _downstream(off, inspectors[0], start - START_S * fs)
        c1, m1 = _downstream(on, inspectors[1], start - START_S * fs)
        missed += int((delta & ~m1).sum())
        _tally(pairs["output_clipped"], c0, c1)
        _tally(pairs["output_extreme_samples"], m0, m1)

    blocks = (seconds - START_S) * channels
    return dict(fs_hz=fs, line_hz=line_hz, channels=channels, excluded_start_s=START_S,
                discarded_tail_frames=tail, channel_blocks=blocks, channel_samples=blocks * fs,
                changed_samples=changed, changed_without_input_flag=unflagged,
                changed_without_output_extreme=missed, paired=pairs)


def generated(fs):
    """Deterministic three-channel tones with a short pulse and a sustained burst."""
    t = np.arange(70 * fs) / fs
    x = 8 * np.sin(2 * np.pi * t[:, None] * [9, 11, 13])
    x[66 * fs:66 * fs + fs // 10, 0] += 300
    x[67 * fs:69 * fs, 1] *= 40
    return x


if __name__ == "__main__":
    print(json.dumps({"synthetic_only": [measure(generated(fs), fs=fs, line_hz=hz)
                                        for fs, hz in ((125, 50), (250, 60))]}, indent=2))
