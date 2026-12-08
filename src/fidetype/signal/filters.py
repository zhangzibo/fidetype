"""IIR filter design and stateful filtering with numpy only.

- :func:`butter_sos`: Butterworth low-pass or high-pass filter as second-order
  sections (bilinear transform with pre-warping, the same maths as
  ``scipy.signal.butter(..., output="sos")``; the section order and the gain
  split can differ, the response is the same).
- :func:`notch_sos`: a second-order notch (the same formula as
  ``scipy.signal.iirnotch``).
- :func:`sos_steady_state`: the filter state for a constant input (the
  equivalent of ``scipy.signal.sosfilt_zi`` scaled by the first sample).
- :func:`sosfilt`: filter ``(n, C)`` data with state ``(S, 2, C)``. It uses
  ``scipy.signal.sosfilt`` when scipy is installed (fast), else a numpy loop
  over the samples. Both give the same numbers to rounding.

scipy is an optional dependency of Fidetype, so nothing here needs it.
Our own code (Apache-2.0).
"""

from __future__ import annotations

import math

import numpy as np

__all__ = ["butter_sos", "notch_sos", "sos_steady_state", "sosfilt", "sos_response"]


def _check_cut(cut_hz: float, fs: float) -> None:
    if not 0.0 < cut_hz < fs / 2.0:
        raise ValueError(f"cut-off {cut_hz} Hz must be in (0, {fs / 2.0}) for a sample rate of {fs} Hz")


def butter_sos(order: int, cut_hz: float, fs: float, kind: str = "lowpass") -> np.ndarray:
    """Butterworth filter of ``order`` as second-order sections ``(ceil(order/2), 6)``.

    ``kind`` is ``"lowpass"`` or ``"highpass"``. A band-pass is a high-pass
    followed by a low-pass (the recipe of the Toronto EMG decoder).
    """
    if order < 1:
        raise ValueError("order must be >= 1")
    if kind not in ("lowpass", "highpass"):
        raise ValueError("kind must be 'lowpass' or 'highpass'")
    _check_cut(cut_hz, fs)
    # Pre-warped analog cut-off for the bilinear transform s = 2 fs (z - 1) / (z + 1).
    k = 2.0 * fs
    wc = k * math.tan(math.pi * cut_hz / fs)
    sections = []
    # Analog prototype poles in the left half plane, unit cut-off.
    for i in range(order // 2):
        theta = math.pi * (2 * i + 1 + order) / (2 * order)
        p = complex(math.cos(theta), math.sin(theta))
        p = p * wc if kind == "lowpass" else wc / p
        z = (k + p) / (k - p)  # bilinear transform of the pole
        a = [1.0, -2.0 * z.real, abs(z) ** 2]
        b = [1.0, 2.0, 1.0] if kind == "lowpass" else [1.0, -2.0, 1.0]
        sections.append(b + a)
    if order % 2:
        p = -wc  # the real prototype pole -1: -1 * wc (low-pass) and wc / -1 (high-pass) are equal
        z = ((k + p) / (k - p)).real
        a = [1.0, -z, 0.0]
        b = [1.0, 1.0, 0.0] if kind == "lowpass" else [1.0, -1.0, 0.0]
        sections.append(b + a)
    sos = np.asarray(sections, dtype=np.float64)
    # Unit gain at DC (low-pass) or at Nyquist (high-pass), section by section.
    zref = 1.0 if kind == "lowpass" else -1.0
    for s in sos:
        num = s[0] + s[1] * zref + s[2] * zref * zref
        den = s[3] + s[4] * zref + s[5] * zref * zref
        s[:3] *= den / num
    return sos


def notch_sos(f0_hz: float, q: float, fs: float) -> np.ndarray:
    """Second-order notch at ``f0_hz`` with quality factor ``q`` (bandwidth ``f0 / q`` at -3 dB); ``(1, 6)``."""
    _check_cut(f0_hz, fs)
    if q <= 0:
        raise ValueError("q must be > 0")
    w0 = 2.0 * f0_hz / fs
    bw = w0 / q
    beta = math.tan(bw * math.pi / 2.0)
    gain = 1.0 / (1.0 + beta)
    c = math.cos(w0 * math.pi)
    b = [gain, -2.0 * gain * c, gain]
    a = [1.0, -2.0 * gain * c, 2.0 * gain - 1.0]
    return np.asarray([b + a], dtype=np.float64)


def sos_steady_state(sos: np.ndarray, x0: np.ndarray) -> np.ndarray:
    """State ``(S, 2, C)`` of a filter that has seen the constant input ``x0`` (shape ``(C,)``) for ever.

    Direct form II transposed: ``y = b0 x + z1``, ``z1' = b1 x - a1 y + z2``,
    ``z2' = b2 x - a2 y``. At steady state ``y = H(1) x``.
    """
    x = np.asarray(x0, dtype=np.float64)
    zi = np.zeros((len(sos), 2, x.shape[0]), dtype=np.float64)
    for i, (b0, b1, b2, a0, a1, a2) in enumerate(sos):
        h1 = (b0 + b1 + b2) / (a0 + a1 + a2)
        y = h1 * x
        zi[i, 1] = b2 * x - a2 * y
        zi[i, 0] = y - b0 * x
        x = y
    return zi


def _sosfilt_numpy(sos: np.ndarray, x: np.ndarray, zi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    y = np.array(x, dtype=np.float64, copy=True)
    z = zi.copy()
    for i, (b0, b1, b2, _a0, a1, a2) in enumerate(sos):
        z1, z2 = z[i, 0].copy(), z[i, 1].copy()
        col = y  # filter in place, row by row
        for t in range(col.shape[0]):
            xt = col[t].copy()
            yt = b0 * xt + z1
            z1 = b1 * xt - a1 * yt + z2
            z2 = b2 * xt - a2 * yt
            col[t] = yt
        z[i, 0], z[i, 1] = z1, z2
    return y, z


def sosfilt(sos: np.ndarray, x: np.ndarray, zi: np.ndarray, *, use_scipy: bool | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Filter ``x`` ``(n, C)`` along axis 0 from state ``zi`` ``(S, 2, C)``; returns ``(y, zf)``.

    ``use_scipy``: ``None`` uses scipy when it is installed, ``False`` forces
    the numpy loop, ``True`` requires scipy.
    """
    x = np.asarray(x, dtype=np.float64)
    if x.shape[0] == 0:
        return x.copy(), zi.copy()
    if use_scipy is not False:
        try:
            from scipy import signal as _sig  # optional dependency
        except ImportError:
            if use_scipy:
                raise
        else:
            # Normalised sections have a0 = 1, so scipy's state layout equals ours.
            y, zf = _sig.sosfilt(sos, x, axis=0, zi=zi)
            return y, zf
    return _sosfilt_numpy(sos, x, zi)


def sos_response(sos: np.ndarray, f_hz: np.ndarray | float, fs: float) -> np.ndarray:
    """Complex frequency response of ``sos`` at ``f_hz`` (for tests and docs)."""
    f = np.atleast_1d(np.asarray(f_hz, dtype=np.float64))
    z = np.exp(1j * 2.0 * np.pi * f / fs)
    h = np.ones_like(z)
    for b0, b1, b2, a0, a1, a2 in sos:
        h *= (b0 + b1 / z + b2 / z ** 2) / (a0 + a1 / z + a2 / z ** 2)
    return h


def sos_group_delay_s(sos: np.ndarray, f_hz: float, fs: float) -> float | None:
    """Group delay in seconds, or None when the phase at this frequency is undefined."""
    z = np.exp(-2j * np.pi * f_hz / fs)
    b0, b1, b2, a0, a1, a2 = sos.T
    # -d(arg H)/d(omega) in samples. Log derivatives add across sections.
    b = b0 + z * (b1 + z * b2)
    a = a0 + z * (a1 + z * a2)
    # Compare each polynomial with the rounding error of its own coefficients.
    tol = 4 * np.finfo(float).eps
    if (np.any(np.abs(b) <= tol * np.abs(sos[:, :3]).sum(axis=1))
            or np.any(np.abs(a) <= tol * np.abs(sos[:, 3:]).sum(axis=1))):
        return None
    numerator = z * (b1 + 2 * b2 * z) / b
    denominator = z * (a1 + 2 * a2 * z) / a
    return float(np.sum((numerator - denominator).real) / fs)
