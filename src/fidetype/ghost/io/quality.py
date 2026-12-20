"""Pre-prediction EEG checks for replay. Thresholds are engineering defaults.

Each channel is in microvolts. A single bad lead vetoes the window. Timing
checks use measured sample times when supplied, or acquisition flags in
Epoch.extra. A regular sample count alone cannot establish clock stability.
"""

from collections.abc import Sequence
import math
from numbers import Real

import numpy as np

from fidetype.ghost.contract import Epoch


MAX_DRIFT_PPM = 1000.0
MAX_SD_UV = 100.0
MAX_PEAK_UV = 500.0
MIN_SPAN_UV = 0.1


def sample_bounds(window: tuple[float, float], fs: float, index: int = 0) -> tuple[int, int]:
    """Sample ticks in a half-open window, relative to the marker index."""
    start, stop = window
    if not math.isfinite(start) or not math.isfinite(stop) or start >= stop:
        raise ValueError("invalid detector window")
    return index + math.ceil(start * fs - 1e-9), index + math.ceil(stop * fs - 1e-9)


def _timing(epoch: Epoch, count: int, timestamps, window) -> str | None:
    fs = epoch.fs
    if not math.isfinite(fs) or fs <= 0:
        return "clock_drift"
    if window is None:
        window = (0., epoch.t1 - epoch.t0)
    if not math.isclose(epoch.t1 - epoch.t0, window[1] - window[0],
                        rel_tol=0., abs_tol=1e-6):
        return "clock_drift"
    first, last = sample_bounds(window, fs)
    if count < 2 or count != last - first:
        return "packet_loss"
    if epoch.extra.get("packet_loss", 0) != 0:
        return "packet_loss"
    ppm = epoch.extra.get("clock_drift_ppm", 0)
    if not isinstance(ppm, Real) or not math.isfinite(ppm) or abs(ppm) > MAX_DRIFT_PPM:
        return "clock_drift"
    if timestamps is None:
        return None
    times = np.asarray(timestamps, dtype=float)
    if times.shape != (count,) or not np.isfinite(times).all():
        return "packet_loss"
    steps = np.diff(times) * fs
    if np.any(steps > 1.5) or np.any(steps <= 0):
        return "packet_loss"
    # The first sample is the first tick at or after the window start.
    offset = (times[0] - epoch.t0) * fs - (first - window[0] * fs)
    if abs(offset) > 0.1 or abs(steps.mean() - 1) * 1e6 > MAX_DRIFT_PPM:
        return "clock_drift"
    if np.any(np.abs((times - times[0]) * fs - np.arange(count)) > 0.5):
        return "clock_drift"
    return None


def _mains(centered: np.ndarray, fs: float) -> bool:
    n = centered.shape[1]
    if fs < 100 or n < 16 or n / fs < 0.2:
        return False
    frequencies = np.fft.rfftfreq(n, 1 / fs)
    power = np.abs(np.fft.rfft(centered * np.hanning(n))) ** 2
    total = power.sum(axis=1)
    for hz in (50, 60):
        if hz <= fs / 2:
            band = np.abs(frequencies - hz) <= max(2., fs / n)
            if np.any(power[:, band].sum(axis=1) > 0.5 * total):
                return True
    return False


def check_quality(epoch: Epoch, *, timestamps: Sequence[float] | np.ndarray | None = None,
                  required_channels: Sequence[str] = (),
                  window: tuple[float, float] | None = None) -> str | None:
    """Return a fault code or None. Supply one LSL timestamp per sample.

    Epoch.extra may carry disconnected and packet_loss (nonzero means bad)
    and signed clock_drift_ppm. Supply the detector window for fractional
    start offsets. No sample values or channel IDs are returned.
    """
    x = np.asarray(epoch.data, dtype=float)
    names = tuple(epoch.channels)
    if (epoch.extra.get("disconnected", 0) != 0 or x.ndim != 2 or not names
            or x.shape[0] != len(names) or len(set(names)) != len(names)
            or not set(required_channels).issubset(names)):
        return "disconnected"
    timing = _timing(epoch, x.shape[1], timestamps, window)
    if timing:
        return timing
    if not np.isfinite(x).all():
        return "nonfinite"
    lo, hi = x.min(axis=1), x.max(axis=1)
    if np.any((lo == 0) & (hi == 0)) and np.any(hi != lo):
        return "disconnected"
    if np.any(hi - lo < MIN_SPAN_UV):
        return "flat"

    # A large electrode DC offset alone is normal for some devices. Detect
    # excursions from each channel's own baseline and repeated clipping rails.
    centered = x - x.mean(axis=1, keepdims=True)
    rails = (x[:, 1:] == lo[:, None]) | (x[:, 1:] == hi[:, None])
    repeated = x[:, 1:] == x[:, :-1]
    if (np.any(np.abs(centered) >= MAX_PEAK_UV)
            or np.any((rails & repeated).sum(axis=1) >= max(3, 0.05 * x.shape[1]))):
        return "saturation"
    # A temporary disconnect can hold a value inside the ordinary signal range.
    ticks = max(3, math.ceil(0.1 * epoch.fs))
    if np.any(repeated) and repeated.shape[1] >= ticks:
        changes = np.cumsum(~repeated, axis=1)
        if np.any(changes[:, ticks - 1] == 0) or np.any(changes[:, ticks:] == changes[:, :-ticks]):
            return "flat"
    if np.any(centered.std(axis=1) >= MAX_SD_UV):
        return "high_variance"
    if _mains(centered, epoch.fs):
        return "mains"
    return None
