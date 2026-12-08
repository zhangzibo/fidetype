"""Causal, streaming signal-processing stages.

Data layout: ``(n, C)`` float arrays, time on axis 0 (the layout of
:class:`fidetype.live.sources.Chunk`). Every stage:

- is **causal**: output sample ``t`` uses input samples ``<= t`` only;
- keeps its own state, so ``process(chunk)`` can be called chunk by chunk;
- gives the same output for one call on the whole array as for any split
  into chunks (to float rounding). ``run(x)`` is the offline form: reset,
  then one ``process`` call. This also holds for input with NaN or inf
  samples, but such a sample makes the state of an IIR filter or of the
  z-score non-finite for the rest of the stream. Put :class:`FiniteGuard`
  in front (every preset does).

A stage is set up once for a sample rate and a channel count (:meth:`Stage.setup`).
:class:`Pipeline` chains stages and does the set-up for you.

After a gap in the stream, :meth:`Stage.restart` resets only the stages
that must not join two signals across the hole (the filters, the envelope
and the resampler). The z-score keeps its statistics, and the artifact
flags report the partial block.

Stages: :class:`Scale` (unit conversion), :class:`FiniteGuard` (NaN / inf
policy), :class:`BandPass`, :class:`HighPass`, :class:`LowPass`,
:class:`Notch` (line frequency plus harmonics), :class:`CommonAverage`,
:class:`Bipolar`, :class:`Rectify`, :class:`Envelope` (moving RMS),
:class:`RunningZScore` (online z-score with a warm-up), :class:`RobustZScore`
(online median / IQR z-score), :class:`ArtifactFlags` (clipping, flat
channel, line-noise ratio raw and after the notch, non-finite count; data
pass through unchanged) and :class:`Resample` (rational polyphase FIR).

numpy only (scipy is used for speed when it is installed). Our own code (Apache-2.0).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Sequence

import numpy as np

from fidetype.signal.filters import butter_sos, notch_sos, sos_group_delay_s, sos_steady_state, sosfilt

__all__ = ["Stage", "Scale", "FiniteGuard", "SosFilter", "BandPass", "HighPass", "LowPass", "Notch", "CommonAverage",
           "Bipolar", "Rectify", "Envelope", "RunningZScore", "RobustZScore", "ArtifactFlags", "FlagReport", "Resample", "Pipeline"]


def _as2d(x: Any) -> np.ndarray:
    a = np.asarray(x, dtype=np.float64)
    if a.ndim == 1:
        a = a[:, None]
    if a.ndim != 2:
        raise ValueError("data must be (n, C)")
    return a


class Stage:
    """Base class. Subclasses set :attr:`fs_out` / :attr:`channels_out` in :meth:`_setup` when they change them."""

    name = "stage"
    #: True when the stage must forget its state after a gap (a filter must not join two signals across a hole).
    restart_on_gap = True

    def __init__(self) -> None:
        self.fs: float = 0.0
        self.channels: int = 0
        self.fs_out: float = 0.0
        self.channels_out: int = 0
        self._ready = False

    def setup(self, fs: float, channels: int) -> "Stage":
        if fs <= 0 or channels < 1:
            raise ValueError("sample rate must be > 0 and channels >= 1")
        self.fs, self.channels = float(fs), int(channels)
        self.fs_out, self.channels_out = self.fs, self.channels
        self._setup()
        self._ready = True
        self.reset()
        return self

    def _setup(self) -> None:
        pass

    def reset(self) -> None:
        """Forget the stream state (keep the design)."""

    def restart(self) -> None:
        """Continue after a gap: :meth:`reset` when :attr:`restart_on_gap` is True, else keep the state."""
        if self.restart_on_gap:
            self.reset()

    def process(self, x: Any) -> np.ndarray:
        if not self._ready:
            raise RuntimeError(f"{self.name}: call setup(fs, channels) first (or use a Pipeline)")
        a = _as2d(x)
        if a.shape[1] != self.channels:
            raise ValueError(f"{self.name}: expected {self.channels} channels, got {a.shape[1]}")
        return self._process(a)

    def _process(self, x: np.ndarray) -> np.ndarray:
        raise NotImplementedError

    def run(self, x: Any, fs: float | None = None) -> np.ndarray:
        """Offline: reset and process the whole array. ``fs`` sets the stage up first."""
        a = _as2d(x)
        if fs is not None:
            self.setup(fs, a.shape[1])
        self.reset()
        return self.process(a)

    def src_index(self, out_index: int) -> int:
        """Index of the last input sample that output sample ``out_index`` uses (for time stamps)."""
        return out_index

    def describe(self) -> dict[str, Any]:
        """Parameters of the stage, for provenance records."""
        return {"stage": self.name}


# --- input: unit and non-finite samples -----------------------------------------------------------------


class Scale(Stage):
    """Multiply each channel by a factor (unit conversion, for example tesla to femtotesla). Memoryless.

    ``factor``: one number, or one number per channel.
    """

    name = "scale"

    def __init__(self, factor: float | Sequence[float], unit_in: str | None = None, unit_out: str | None = None) -> None:
        super().__init__()
        self.factor = np.atleast_1d(np.asarray(factor, dtype=np.float64))
        if not np.isfinite(self.factor).all() or (self.factor == 0).any():
            raise ValueError("scale: factors must be finite and non-zero")
        self.unit_in, self.unit_out = unit_in, unit_out

    def _setup(self) -> None:
        if self.factor.size not in (1, self.channels):
            raise ValueError(f"scale: give 1 or {self.channels} factors, not {self.factor.size}")

    def _process(self, x: np.ndarray) -> np.ndarray:
        return x * self.factor

    def describe(self) -> dict[str, Any]:
        f = self.factor.tolist()
        return {"stage": self.name, "factor": f[0] if len(set(f)) == 1 else f, "unit_in": self.unit_in,
                "unit_out": self.unit_out}


class FiniteGuard(Stage):
    """Replace NaN and inf samples, so that the stages after it keep a finite state.

    ``mode="hold"``: a non-finite sample takes the last finite value of its
    channel (0 before the first finite value). ``mode="zero"``: it becomes 0.
    :attr:`replaced` counts the replaced samples per channel since the
    stream start. The state (the last finite value) is kept across a gap.
    :class:`ArtifactFlags` placed before the guard reports the count per block.
    """

    name = "finite"
    restart_on_gap = False

    def __init__(self, mode: str = "hold") -> None:
        super().__init__()
        if mode not in ("hold", "zero"):
            raise ValueError("mode must be 'hold' or 'zero'")
        self.mode = mode

    def reset(self) -> None:
        self._last = np.zeros(self.channels)
        self.replaced = np.zeros(self.channels, dtype=np.int64)

    def _process(self, x: np.ndarray) -> np.ndarray:
        fin = np.isfinite(x)
        if fin.all():
            if x.shape[0]:
                self._last = x[-1].copy()
            return x.copy()
        self.replaced += (~fin).sum(axis=0)
        if self.mode == "zero":
            return np.where(fin, x, 0.0)
        n = x.shape[0]
        idx = np.where(fin, np.arange(n)[:, None], -1)
        np.maximum.accumulate(idx, axis=0, out=idx)
        cols = np.broadcast_to(np.arange(x.shape[1]), x.shape)
        y = np.where(idx >= 0, x[np.maximum(idx, 0), cols], self._last)
        self._last = y[-1].copy()
        return y

    def describe(self) -> dict[str, Any]:
        return {"stage": self.name, "mode": self.mode}


# --- filters ------------------------------------------------------------------------------------------


class SosFilter(Stage):
    """Generic IIR filter from second-order sections built at set-up.

    ``init``: ``"first"`` starts each channel in the steady state of its first
    sample (no start transient from a DC offset), ``"zero"`` starts from zero.
    """

    name = "sos"

    def __init__(self, init: str = "first", use_scipy: bool | None = None) -> None:
        super().__init__()
        if init not in ("first", "zero"):
            raise ValueError("init must be 'first' or 'zero'")
        self.init = init
        self.use_scipy = use_scipy
        self.sos = np.zeros((0, 6))
        self._z: np.ndarray | None = None

    def design(self) -> np.ndarray:
        raise NotImplementedError

    def _setup(self) -> None:
        self.sos = self.design()

    def reset(self) -> None:
        self._z = None

    def _process(self, x: np.ndarray) -> np.ndarray:
        if len(self.sos) == 0 or x.shape[0] == 0:
            return x.copy()
        if self._z is None:
            self._z = (sos_steady_state(self.sos, x[0]) if self.init == "first"
                       else np.zeros((len(self.sos), 2, x.shape[1])))
        y, self._z = sosfilt(self.sos, x, self._z, use_scipy=self.use_scipy)
        return y


class HighPass(SosFilter):
    """Butterworth high-pass (causal)."""

    name = "highpass"

    def __init__(self, cut_hz: float, order: int = 4, **kw: Any) -> None:
        super().__init__(**kw)
        self.cut_hz, self.order = float(cut_hz), int(order)

    def design(self) -> np.ndarray:
        return butter_sos(self.order, self.cut_hz, self.fs, "highpass")

    def describe(self) -> dict[str, Any]:
        return {"stage": self.name, "cut_hz": self.cut_hz, "order": self.order, "init": self.init}


class LowPass(SosFilter):
    """Butterworth low-pass (causal)."""

    name = "lowpass"

    def __init__(self, cut_hz: float, order: int = 4, **kw: Any) -> None:
        super().__init__(**kw)
        self.cut_hz, self.order = float(cut_hz), int(order)

    def design(self) -> np.ndarray:
        return butter_sos(self.order, self.cut_hz, self.fs, "lowpass")

    def describe(self) -> dict[str, Any]:
        return {"stage": self.name, "cut_hz": self.cut_hz, "order": self.order, "init": self.init}


class BandPass(SosFilter):
    """Butterworth band-pass: a high-pass at ``low_hz`` then a low-pass at ``high_hz`` (causal).

    ``high_hz`` above ``max_fraction * fs`` is lowered to that value, so one
    preset works for a 2 kHz and a 500 Hz device (see :meth:`describe`).
    ``None`` drops that side.
    """

    name = "bandpass"

    def __init__(self, low_hz: float | None, high_hz: float | None, order_low: int = 4, order_high: int = 4,
                 max_fraction: float = 0.45, **kw: Any) -> None:
        super().__init__(**kw)
        self.low_hz = None if low_hz is None else float(low_hz)
        self.high_hz = None if high_hz is None else float(high_hz)
        self.order_low, self.order_high = int(order_low), int(order_high)
        self.max_fraction = float(max_fraction)
        self.high_used: float | None = None

    def design(self) -> np.ndarray:
        parts = []
        if self.low_hz is not None:
            parts.append(butter_sos(self.order_low, self.low_hz, self.fs, "highpass"))
        self.high_used = None
        if self.high_hz is not None:
            self.high_used = min(self.high_hz, self.max_fraction * self.fs)
            if self.low_hz is not None and self.high_used <= self.low_hz:
                raise ValueError(f"band {self.low_hz}-{self.high_hz} Hz does not fit a sample rate of {self.fs} Hz")
            parts.append(butter_sos(self.order_high, self.high_used, self.fs, "lowpass"))
        return np.concatenate(parts) if parts else np.zeros((0, 6))

    def describe(self) -> dict[str, Any]:
        return {"stage": self.name, "low_hz": self.low_hz, "high_hz": self.high_hz, "high_hz_used": self.high_used,
                "order_low": self.order_low, "order_high": self.order_high, "init": self.init}


class Notch(SosFilter):
    """Notch filters at the line frequency and its harmonics (causal).

    ``harmonics``: how many multiples of ``line_hz`` (1: only ``line_hz``).
    ``max_hz``: skip multiples above it (for example the top of the pass
    band). Multiples at or above ``0.95 * fs / 2`` are always skipped.
    """

    name = "notch"

    def __init__(self, line_hz: float = 50.0, q: float = 30.0, harmonics: int = 1, max_hz: float | None = None,
                 **kw: Any) -> None:
        super().__init__(**kw)
        if line_hz <= 0 or harmonics < 1:
            raise ValueError("line_hz must be > 0 and harmonics >= 1")
        self.line_hz, self.q, self.harmonics = float(line_hz), float(q), int(harmonics)
        self.max_hz = None if max_hz is None else float(max_hz)
        self.freqs: list[float] = []

    def design(self) -> np.ndarray:
        top = 0.95 * self.fs / 2.0
        if self.max_hz is not None:
            top = min(top, self.max_hz)
        self.freqs = [k * self.line_hz for k in range(1, self.harmonics + 1) if k * self.line_hz < top]
        if not self.freqs:
            return np.zeros((0, 6))
        return np.concatenate([notch_sos(f, self.q, self.fs) for f in self.freqs])

    def describe(self) -> dict[str, Any]:
        return {"stage": self.name, "line_hz": self.line_hz, "q": self.q, "freqs_hz": list(self.freqs),
                "init": self.init}


# --- re-reference -------------------------------------------------------------------------------------


class CommonAverage(Stage):
    """Common-average reference: subtract the mean of the reference channels from every channel.

    ``ref``: indices of the channels in the average (default: all). Use it to
    leave out bad or auxiliary channels. Memoryless, so it is causal.
    """

    name = "car"

    def __init__(self, ref: Sequence[int] | None = None) -> None:
        super().__init__()
        self.ref = None if ref is None else [int(i) for i in ref]

    def _setup(self) -> None:
        if self.ref is not None and (not self.ref or min(self.ref) < 0 or max(self.ref) >= self.channels):
            raise ValueError("car: reference indices out of range")
        if self.ref is None and self.channels < 2:
            raise ValueError("car: a common average of 1 channel makes every output 0; use no reference")

    def _process(self, x: np.ndarray) -> np.ndarray:
        r = x if self.ref is None else x[:, self.ref]
        return x - r.mean(axis=1, keepdims=True)

    def describe(self) -> dict[str, Any]:
        return {"stage": self.name, "ref": self.ref}


class Bipolar(Stage):
    """Bipolar re-reference: one output channel ``x[a] - x[b]`` per pair ``(a, b)``. Memoryless."""

    name = "bipolar"

    def __init__(self, pairs: Sequence[tuple[int, int]]) -> None:
        super().__init__()
        self.pairs = [(int(a), int(b)) for a, b in pairs]
        if not self.pairs:
            raise ValueError("bipolar: give at least one pair")

    def _setup(self) -> None:
        if any(not (0 <= i < self.channels) for p in self.pairs for i in p):
            raise ValueError("bipolar: channel index out of range")
        self.channels_out = len(self.pairs)

    def _process(self, x: np.ndarray) -> np.ndarray:
        a = [p[0] for p in self.pairs]
        b = [p[1] for p in self.pairs]
        return x[:, a] - x[:, b]

    def describe(self) -> dict[str, Any]:
        return {"stage": self.name, "pairs": [list(p) for p in self.pairs]}


# --- EMG envelope ---------------------------------------------------------------------------------------


class Rectify(Stage):
    """Full-wave rectification ``|x|``. Memoryless."""

    name = "rectify"

    def _process(self, x: np.ndarray) -> np.ndarray:
        return np.abs(x)


class Envelope(Stage):
    """Causal moving RMS over the last ``window_s`` seconds (rectify + smooth in one step).

    The first samples average over the samples seen so far. For a smoother
    envelope, chain :class:`Rectify` and :class:`LowPass` instead. Each
    output is the sum over its own window (no running sum), so a NaN or inf
    input affects only the ``window_s`` seconds after it, offline and live.
    """

    name = "envelope"

    def __init__(self, window_s: float = 0.02) -> None:
        super().__init__()
        if window_s <= 0:
            raise ValueError("window_s must be > 0")
        self.window_s = float(window_s)
        self.w = 1

    def _setup(self) -> None:
        self.w = max(1, int(round(self.window_s * self.fs)))

    def reset(self) -> None:
        self._tail = np.zeros((self.w - 1, self.channels))  # the last w - 1 squared samples (zeros before the start)
        self._seen = 0

    def _process(self, x: np.ndarray) -> np.ndarray:
        n = x.shape[0]
        if n == 0:
            return np.zeros((0, self.channels))
        buf = np.concatenate([self._tail, x * x])  # w - 1 + n rows
        win = np.lib.stride_tricks.sliding_window_view(buf, self.w, axis=0)  # (n, C, w)
        cnt = np.minimum(self._seen + np.arange(1, n + 1), self.w)[:, None]
        out = win.sum(axis=-1) / cnt
        self._seen += n
        self._tail = buf[buf.shape[0] - (self.w - 1):]
        return np.sqrt(np.maximum(out, 0.0))

    def describe(self) -> dict[str, Any]:
        return {"stage": self.name, "window_s": self.window_s, "window_samples": self.w}


# --- normalisation --------------------------------------------------------------------------------------


class RunningZScore(Stage):
    """Per-channel online z-score: ``(x - mean) / std``, with statistics from the past only.

    - **Warm-up** (the first ``warmup_s`` seconds): the mean and variance of
      all samples so far, the current one included.
    - **After the warm-up**: the statistics are fixed during each step of
      ``step_s`` seconds and update at the end of the step. With
      ``forget_s`` they are exponential means with time constant
      ``forget_s``; with ``forget_s=None`` they stay at the warm-up values
      (fixed per-session statistics).
    - ``clip``: clamp the output to ``[-clip, clip]`` (``None``: no clamp).
    - A channel with standard deviation below ``min_std`` gets ``std = 1``.
      ``min_std`` is in the unit of the input, so the input must be in a
      unit where real signals are far above it (the presets convert to
      microvolts or femtotesla first; see :class:`Scale`).
    - After a gap (:meth:`restart`) the statistics are kept: the warm-up
      does not start again.
    """

    name = "zscore"
    restart_on_gap = False

    def __init__(self, warmup_s: float = 60.0, forget_s: float | None = 60.0, step_s: float = 0.01,
                 clip: float | None = None, min_std: float = 1e-6) -> None:
        super().__init__()
        if warmup_s < 0 or step_s <= 0 or (forget_s is not None and forget_s <= 0):
            raise ValueError("warmup_s >= 0, step_s > 0 and forget_s > 0 (or None)")
        self.warmup_s, self.forget_s, self.step_s = float(warmup_s), forget_s, float(step_s)
        self.clip, self.min_std = clip, float(min_std)

    def _setup(self) -> None:
        self.warm_n = int(round(self.warmup_s * self.fs))
        self.step_n = max(1, int(round(self.step_s * self.fs)))
        self.alpha = (0.0 if self.forget_s is None
                      else 1.0 - math.exp(-self.step_n / (float(self.forget_s) * self.fs)))

    def reset(self) -> None:
        c = self.channels
        self.n = 0
        self.s1, self.s2 = np.zeros(c), np.zeros(c)
        self.mu, self.var = np.zeros(c), np.ones(c)
        self.bn, self.b1, self.b2 = 0, np.zeros(c), np.zeros(c)

    @property
    def warm(self) -> bool:
        """True when the warm-up is over."""
        return self.n >= self.warm_n

    def _sd(self, var: np.ndarray) -> np.ndarray:
        sd = np.sqrt(np.maximum(var, 0.0))
        return np.where(sd < self.min_std, 1.0, sd)

    def _process(self, x: np.ndarray) -> np.ndarray:
        out = np.empty_like(x)
        i, n = 0, x.shape[0]
        while i < n:
            if self.n < self.warm_n:  # warm-up: cumulative statistics, current sample included
                m = min(n - i, self.warm_n - self.n)
                seg = x[i:i + m]
                c1 = self.s1 + np.cumsum(seg, axis=0)
                c2 = self.s2 + np.cumsum(seg * seg, axis=0)
                cnt = (self.n + np.arange(1, m + 1))[:, None]
                mu = c1 / cnt
                out[i:i + m] = (seg - mu) / self._sd(c2 / cnt - mu * mu)
                self.s1, self.s2 = c1[-1], c2[-1]
                self.n += m
                i += m
                if self.n == self.warm_n:
                    self.mu = self.s1 / self.n
                    self.var = self.s2 / self.n - self.mu * self.mu
                continue
            m = min(n - i, self.step_n - self.bn)  # after the warm-up: fixed within a step
            seg = x[i:i + m]
            out[i:i + m] = (seg - self.mu) / self._sd(self.var)
            self.b1 = self.b1 + seg.sum(axis=0)
            self.b2 = self.b2 + (seg * seg).sum(axis=0)
            self.bn += m
            self.n += m
            i += m
            if self.bn == self.step_n:
                if self.alpha > 0:
                    mb = self.b1 / self.bn
                    vb = self.b2 / self.bn - mb * mb
                    d = mb - self.mu
                    self.mu = self.mu + self.alpha * d
                    self.var = (1 - self.alpha) * (self.var + self.alpha * d * d) + self.alpha * vb
                self.bn, self.b1, self.b2 = 0, np.zeros(self.channels), np.zeros(self.channels)
        if self.clip is not None:
            np.clip(out, -self.clip, self.clip, out=out)
        return out

    def describe(self) -> dict[str, Any]:
        return {"stage": self.name, "warmup_s": self.warmup_s, "forget_s": self.forget_s, "step_s": self.step_s,
                "clip": self.clip, "min_std": self.min_std}


#: Standard normal: IQR = 1.349 sigma, and the density at the median and at the quartiles (the gains below).
_IQR_SIGMA = 1.3489795
_TAUS = np.array([0.25, 0.5, 0.75])
_TAU_GAIN = 1.0 / np.array([0.3177766, 0.3989423, 0.3177766])


class RobustZScore(RunningZScore):
    """Per-channel online robust z-score: ``(x - median) / (IQR / 1.349)``, with statistics from the past only.

    The scale ``IQR / 1.349`` equals the standard deviation for Gaussian
    data, so the output has the same scale as :class:`RunningZScore` on clean
    data. A burst of large samples moves the quartiles by a bounded step per
    update, whatever its amplitude, so it inflates the scale much less than
    it inflates a running variance.

    - **Start** (the first ``init_s`` seconds, rounded up to whole steps): the
      output uses the plain mean and standard deviation of all samples so far
      (as the warm-up of :class:`RunningZScore`). At its end the quartiles
      are the exact sample quartiles of those samples.
    - **Then** each quartile ``q`` follows a stochastic-approximation update
      once per step of ``step_s`` seconds:
      ``q += g * s * (tau - F)``, with ``F`` the share of the step's samples
      below ``q`` (ties count half), ``s`` the current scale and
      ``g = gain(tau) * a``. ``gain(tau)`` is ``1 / pdf(quantile)`` of a
      standard normal, so the time constant on Gaussian data is ``1 / a``
      steps. During the warm-up ``a = max(alpha, 1 / (k + k0))`` (``k``:
      steps since the start window, ``k0``: steps in it), the analogue of a
      cumulative estimate; after it ``a = alpha`` (forgetting time
      ``forget_s``), or 0 with ``forget_s=None`` (fixed statistics).
    - The statistics are fixed during a step; the update uses the samples
      of the finished step only. So the output is causal and the chunked
      output equals the offline output.
    - ``clip``, ``min_std`` and the gap behaviour are those of
      :class:`RunningZScore`.
    """

    name = "zscore"

    def __init__(self, warmup_s: float = 60.0, forget_s: float | None = 60.0, step_s: float = 0.01,
                 clip: float | None = None, min_std: float = 1e-6, init_s: float = 1.0) -> None:
        super().__init__(warmup_s=warmup_s, forget_s=forget_s, step_s=step_s, clip=clip, min_std=min_std)
        if init_s <= 0:
            raise ValueError("init_s must be > 0")
        self.init_s = float(init_s)

    def _setup(self) -> None:
        super()._setup()
        k0 = max(1, -(-int(round(self.init_s * self.fs)) // self.step_n))
        self.init_n = k0 * self.step_n
        self.k0 = k0

    def reset(self) -> None:
        super().reset()
        c = self.channels
        self.q = np.zeros((3, c))  # 25 %, 50 %, 75 % quantiles
        self.k = 0  # steps since the start window
        self._init: list[np.ndarray] = []
        self._pend = np.zeros((0, c))

    def _scale(self) -> np.ndarray:
        s = (self.q[2] - self.q[0]) / _IQR_SIGMA
        return np.where(s < self.min_std, 1.0, s)

    def _update(self, seg: np.ndarray) -> None:
        a = self.alpha
        if self.n - self.step_n < self.warm_n:  # this step ended inside the warm-up
            a = max(a, 1.0 / (self.k + self.k0))
        self.k += 1
        if a <= 0:
            return
        q = self.q[:, None, :]  # (3, 1, C)
        f = (seg[None] < q).mean(axis=1) + 0.5 * (seg[None] == q).mean(axis=1)  # (3, C)
        s = self._scale()
        q_new = self.q + (a * _TAU_GAIN)[:, None] * s * (_TAUS[:, None] - f)
        self.q = np.sort(q_new, axis=0)  # keep q25 <= q50 <= q75

    def _process(self, x: np.ndarray) -> np.ndarray:
        out = np.empty_like(x)
        i, n = 0, x.shape[0]
        while i < n:
            if self.n < self.init_n:  # start window: cumulative mean / std, current sample included
                m = min(n - i, self.init_n - self.n)
                seg = x[i:i + m]
                c1 = self.s1 + np.cumsum(seg, axis=0)
                c2 = self.s2 + np.cumsum(seg * seg, axis=0)
                cnt = (self.n + np.arange(1, m + 1))[:, None]
                mu = c1 / cnt
                out[i:i + m] = (seg - mu) / self._sd(c2 / cnt - mu * mu)
                self.s1, self.s2 = c1[-1], c2[-1]
                self._init.append(seg.copy())
                self.n += m
                i += m
                if self.n == self.init_n:
                    self.q = np.quantile(np.concatenate(self._init), _TAUS, axis=0)
                    self._init = []
                continue
            m = min(n - i, self.step_n - self._pend.shape[0])  # fixed within a step
            seg = x[i:i + m]
            out[i:i + m] = (seg - self.q[1]) / self._scale()
            self._pend = np.concatenate([self._pend, seg])
            self.n += m
            i += m
            if self._pend.shape[0] == self.step_n:
                self._update(self._pend)
                self._pend = np.zeros((0, self.channels))
        if self.clip is not None:
            np.clip(out, -self.clip, self.clip, out=out)
        return out

    def describe(self) -> dict[str, Any]:
        return {**super().describe(), "robust": "median/IQR", "init_s": self.init_s}


# --- artifact flags -------------------------------------------------------------------------------------


@dataclass
class FlagReport:
    """Flags of one block of ``block_s`` seconds, per channel.

    ``start``: index of the first sample of the block (input samples since
    the stream start; a gap does not reset it). ``n``: samples in the block.
    ``partial``: the block was cut short by a gap or a lost stream (``n`` is
    below the block size). ``t_start``: the source time of the first sample
    of the block (set by :class:`~fidetype.signal.stream.ProcessedSource`;
    ``None`` offline). ``nonfinite``: the number of NaN or inf samples.
    The other flags use only the finite samples. ``clipped``: the fraction
    of samples at the rail (``|x| >= clip_level``) or, with no
    ``clip_level``, stuck at the block maximum or minimum, is at least
    ``clip_fraction``. ``flat``: the standard deviation is below
    ``flat_std``. ``line_ratio``: the power within ``+-1 Hz`` of the line
    frequency and its harmonics, divided by the power of the block (DC
    removed), on the **raw** signal (information only when a residual is
    measured). ``line_residual``: the ratio at 50 Hz, 60 Hz and the line
    frequency (and harmonics) on the signal **after** the line filters of
    :class:`ArtifactFlags` (``line_after``; ``None`` when there are none). ``line_noisy``: ``line_residual >= line_residual_max``
    when the residual is measured, else ``line_ratio >= line_ratio_max``.
    A block with fewer than 2 finite samples in a channel is not flat,
    clipped or noisy in that channel.
    """

    start: int
    n: int
    clipped: np.ndarray
    flat: np.ndarray
    line_ratio: np.ndarray
    line_noisy: np.ndarray
    nonfinite: np.ndarray | None = None
    partial: bool = False
    t_start: float | None = None
    extra: dict[str, Any] = field(default_factory=dict)
    line_residual: np.ndarray | None = None

    @property
    def any(self) -> bool:
        bad = self.nonfinite is not None and bool(np.asarray(self.nonfinite).any())
        return bool(self.clipped.any() or self.flat.any() or self.line_noisy.any() or bad)

    def as_dict(self) -> dict[str, Any]:
        nf = [0] * len(self.flat) if self.nonfinite is None else [int(v) for v in self.nonfinite]
        return {"start": self.start, "n": self.n, "t_start": self.t_start, "partial": self.partial,
                "clipped": self.clipped.tolist(), "flat": self.flat.tolist(),
                "line_ratio": [round(float(v), 6) for v in self.line_ratio], "line_noisy": self.line_noisy.tolist(),
                "line_residual": (None if self.line_residual is None
                                  else [round(float(v), 6) for v in self.line_residual]),
                "nonfinite": nf}


class ArtifactFlags(Stage):
    """Simple artifact flags on blocks of ``block_s`` seconds. The data pass through unchanged.

    Put it first in a pipeline, so it sees the raw signal (the rail, the
    line noise and the NaN / inf samples). Each finished block adds a
    :class:`FlagReport` to :attr:`reports`; :meth:`drain` returns and clears
    them. The blocks are counted from the first sample, so the reports do
    not depend on the chunk size. After a gap (:meth:`restart`) the samples
    of the unfinished block go into a partial report, and a new block starts.

    ``flat_std`` and ``clip_level`` are in the unit of the input.

    **Line noise.** With ``line_after`` (a list of filter stages, for
    example the :class:`Notch` and :class:`BandPass` of the chain), the flag
    measures the mains power that is **left after** these filters: the stage
    runs its own copy of them (behind a hold guard for NaN / inf samples) and
    computes ``line_residual`` on the filtered block: the power within
    ``+-1 Hz`` of 50 Hz, 60 Hz, ``line_hz`` and their first ``harmonics``
    multiples, over the filtered block power. ``line_noisy`` then means "the
    notch did not remove the mains": a wrong ``line_hz`` (both mains
    families are checked), a mains frequency off its nominal value, or mains
    so strong that the notch skirts leave a large part of it. Raw mains that the notch removes does not set the
    flag. Without ``line_after``, the flag uses the raw ratio (``line_ratio``
    against ``line_ratio_max``). The raw ratio is always reported.
    The presets pass their own notch and band-pass (P4-31: the raw ratio was
    on for 93-98 % of raw consumer EEG blocks).

    ``clip_fraction`` (default 0.05): the default of the presets (P4-31).
    """

    name = "flags"

    def __init__(self, block_s: float = 1.0, clip_level: float | None = None, clip_fraction: float = 0.05,
                 flat_std: float = 1e-6, line_hz: float | None = 50.0, line_ratio_max: float = 0.5,
                 harmonics: int = 3, line_after: Sequence[Stage] | None = None,
                 line_residual_max: float = 0.5) -> None:
        super().__init__()
        if block_s <= 0 or not 0 < clip_fraction <= 1 or flat_std < 0:
            raise ValueError("block_s > 0, 0 < clip_fraction <= 1, flat_std >= 0")
        self.block_s, self.clip_level, self.clip_fraction = float(block_s), clip_level, float(clip_fraction)
        self.flat_std, self.line_hz, self.line_ratio_max = float(flat_std), line_hz, float(line_ratio_max)
        self.harmonics = int(harmonics)
        self.line_after = None if line_after is None else list(line_after)
        if self.line_after is not None and any(not isinstance(s, SosFilter) for s in self.line_after):
            raise ValueError("line_after: give filter stages (Notch, BandPass, HighPass, LowPass)")
        self.line_residual_max = float(line_residual_max)
        #: The residual looks at both mains families (50 and 60 Hz) and at ``line_hz``, so a notch set to the
        #: wrong mains frequency is also found.
        self.residual_hz = sorted({50.0, 60.0} | ({float(line_hz)} if line_hz else set()))
        self._guard = FiniteGuard("hold")
        self.reports: list[FlagReport] = []

    @property
    def residual(self) -> bool:
        """True when the line flag uses the residual after ``line_after``."""
        return bool(self.line_after) and bool(self.line_hz)

    def _setup(self) -> None:
        self.block_n = max(2, int(round(self.block_s * self.fs)))
        if self.line_after:
            self._guard.setup(self.fs, self.channels)
            for s in self.line_after:
                s.setup(self.fs, self.channels)

    def reset(self) -> None:
        self._buf = np.zeros((0, self.channels))
        self._fbuf = np.zeros((0, self.channels))
        self._start = 0
        self.reports = []
        if self.line_after:
            self._guard.reset()
            for s in self.line_after:
                s.reset()

    def restart(self) -> None:
        if self._buf.shape[0]:
            self.reports.append(self._block(self._buf, self._start, partial=True, filt=self._fbuf))
            self._start += self._buf.shape[0]
            self._buf = np.zeros((0, self.channels))
            self._fbuf = np.zeros((0, self.channels))
        if self.line_after:  # the line filters restart after a gap, as the filters of the chain
            for s in self.line_after:
                s.reset()

    @property
    def pending_start(self) -> int:
        """Input index of the first sample of the unfinished block."""
        return self._start

    def drain(self) -> list[FlagReport]:
        r, self.reports = self.reports, []
        return r

    def _line_ratio(self, b: np.ndarray, ok: np.ndarray, bases: Sequence[float]) -> np.ndarray:
        """Power within +-1 Hz of each base frequency and its harmonics over the block power (DC removed)."""
        n = b.shape[0]
        spec = np.abs(np.fft.rfft(b - b.mean(axis=0), axis=0)) ** 2
        f = np.fft.rfftfreq(n, 1.0 / self.fs)
        sel = np.zeros(len(f), bool)
        for base in bases:
            for k in range(1, self.harmonics + 1):
                sel |= np.abs(f - k * base) <= 1.0
        tot = spec[1:].sum(axis=0)
        return np.where((tot > 0) & ok, spec[sel].sum(axis=0) / np.where(tot > 0, tot, 1.0), 0.0)

    def _block(self, b: np.ndarray, start: int, partial: bool = False,
               filt: np.ndarray | None = None) -> FlagReport:
        n = b.shape[0]
        fin = np.isfinite(b)
        nfin = fin.sum(axis=0)
        ok = nfin >= 2
        if not fin.all():  # the statistics use the finite samples: fill the others with the channel mean
            mean = np.where(fin, b, 0.0).sum(axis=0) / np.maximum(nfin, 1)
            b = np.where(fin, b, mean)
        sd = b.std(axis=0) * np.sqrt(n / np.maximum(nfin, 1))  # the std of the finite samples
        flat = (sd < self.flat_std) & ok
        if self.clip_level is not None:
            frac = ((np.abs(b) >= self.clip_level) & fin).sum(axis=0) / np.maximum(nfin, 1)
        else:
            mx, mn = b.max(axis=0), b.min(axis=0)
            frac = np.maximum(((b == mx) & fin).sum(axis=0), ((b == mn) & fin).sum(axis=0)) / np.maximum(nfin, 1)
            frac = np.where(flat, 0.0, frac)
        clipped = (frac >= self.clip_fraction) & ok
        if self.clip_level is None:
            clipped &= ~flat
        ratio = np.zeros(self.channels)
        resid = None
        if self.line_hz:
            ratio = self._line_ratio(b, ok, [self.line_hz])
            if self.residual and filt is not None:
                resid = self._line_ratio(filt, ok & ~flat, self.residual_hz)
        noisy = (resid >= self.line_residual_max) if resid is not None else (ratio >= self.line_ratio_max)
        return FlagReport(start, n, clipped, flat, ratio, noisy, nonfinite=(n - nfin).astype(np.int64),
                          partial=partial, line_residual=resid)

    def _process(self, x: np.ndarray) -> np.ndarray:
        buf = np.concatenate([self._buf, x])
        fbuf = None
        if self.residual:
            y = self._guard.process(x)
            for s in self.line_after:
                y = s.process(y)
            fbuf = np.concatenate([self._fbuf, y])
        k = 0
        while buf.shape[0] - k >= self.block_n:
            self.reports.append(self._block(buf[k:k + self.block_n], self._start,
                                            filt=None if fbuf is None else fbuf[k:k + self.block_n]))
            self._start += self.block_n
            k += self.block_n
        self._buf = buf[k:]
        if fbuf is not None:
            self._fbuf = fbuf[k:]
        return x.copy()

    def describe(self) -> dict[str, Any]:
        d = {"stage": self.name, "block_s": self.block_s, "clip_level": self.clip_level,
             "clip_fraction": self.clip_fraction, "flat_std": self.flat_std, "line_hz": self.line_hz,
             "line_ratio_max": self.line_ratio_max, "harmonics": self.harmonics}
        if self.line_after:
            d.update(line_flag="residual", line_residual_max=self.line_residual_max, residual_hz=self.residual_hz,
                     line_after=[s.describe() for s in self.line_after])
        else:
            d["line_flag"] = "raw"
        return d


# --- resampling -----------------------------------------------------------------------------------------


class Resample(Stage):
    """Causal rational resampling to ``fs_out`` (polyphase FIR, up by ``L``, down by ``M``).

    The anti-alias filter is a Hamming-windowed sinc with cut-off at the lower
    Nyquist frequency and ``taps_per_phase * 2 * max(L, M) + 1`` taps (gain
    ``L``). Being causal, it delays the signal by ``(taps - 1) / 2``
    up-sampled periods (:attr:`delay_s`). Output sample ``n`` uses the input up
    to sample ``floor(n * M / L)``. A rate that is not a ratio of small
    integers is rounded to ``max_denominator``.

    ``init``: ``"first"`` (default, as the IIR filters) takes the input
    before the stream start equal to the first sample, so a DC offset gives
    no start transient. ``"zero"`` takes it as zero (the filter then rings
    for about :attr:`delay_s` after the start).
    """

    name = "resample"

    def __init__(self, fs_out: float, taps_per_phase: int = 10, max_denominator: int = 1000,
                 init: str = "first") -> None:
        super().__init__()
        if fs_out <= 0:
            raise ValueError("fs_out must be > 0")
        if init not in ("first", "zero"):
            raise ValueError("init must be 'first' or 'zero'")
        self.init = init
        self.target = float(fs_out)
        self.taps_per_phase, self.max_denominator = int(taps_per_phase), int(max_denominator)

    def _setup(self) -> None:
        r = Fraction(self.target / self.fs).limit_denominator(self.max_denominator)
        self.L, self.M = r.numerator, r.denominator
        self.fs_out = self.fs * self.L / self.M
        if self.L == 1 and self.M == 1:
            self.h = np.ones(1)
        else:
            q = max(self.L, self.M)
            ntap = 2 * self.taps_per_phase * q + 1
            t = np.arange(ntap) - (ntap - 1) / 2.0
            self.h = np.sinc(t / q) * np.hamming(ntap) * (self.L / q)
            self.h *= self.L / self.h.sum()
        self.delay_s = (len(self.h) - 1) / 2.0 / (self.fs * self.L)

    def reset(self) -> None:
        self._hist = np.zeros((0, self.channels))  # recent inputs
        self._hist0 = 0  # absolute index of _hist[0]
        self._nin = 0  # inputs seen
        self._nout = 0  # outputs made

    def src_index(self, out_index: int) -> int:
        return (out_index * self.M) // self.L

    def _process(self, x: np.ndarray) -> np.ndarray:
        if self.L == 1 and self.M == 1:
            self._nin += x.shape[0]
            return x.copy()
        K = len(self.h)
        if self._nin == 0 and x.shape[0]:  # the input before the start: the first sample ("first") or zero
            pad = -(-K // self.L)
            self._hist = np.repeat(x[:1] if self.init == "first" else np.zeros((1, self.channels)), pad, axis=0)
            self._hist0 = -pad
        hist = np.concatenate([self._hist, x])
        self._nin += x.shape[0]
        outs = []
        while True:
            j = self._nout * self.M  # up-sampled index of the output sample
            i_hi = j // self.L  # last input it uses
            if i_hi >= self._nin:
                break
            i_lo = -(-(j - K + 1) // self.L)  # first input with j - i L < K (negative: before the start)
            idx = np.arange(i_lo, i_hi + 1)
            taps = self.h[j - idx * self.L]
            outs.append(taps @ hist[idx - self._hist0])
            self._nout += 1
        keep = -(-K // self.L) + 1
        cut = max(0, hist.shape[0] - keep)
        self._hist = hist[cut:]
        self._hist0 += cut
        return np.asarray(outs).reshape(-1, self.channels)

    def describe(self) -> dict[str, Any]:
        return {"stage": self.name, "fs_out": self.fs_out, "up": self.L, "down": self.M, "taps": int(len(self.h)),
                "delay_s": self.delay_s, "init": self.init}


# --- pipeline -------------------------------------------------------------------------------------------


class Pipeline:
    """A chain of stages for one stream, set up for ``fs`` and ``channels``.

    ``process(chunk)`` runs one chunk through every stage. ``run(x)`` is the
    offline form (reset first). ``fs_out`` / ``channels_out`` give the output
    rate and channel count. ``flags()`` drains the artifact reports of every
    :class:`ArtifactFlags` stage. ``describe()`` lists the stages and their
    parameters (put it in a provenance record). ``restart()`` continues
    after a gap (see :meth:`Stage.restart`).

    ``unit_in``: the unit that the pipeline expects at its input (``None``:
    not declared). ``unit``: the unit inside the pipeline, the unit of the
    thresholds. :class:`~fidetype.signal.stream.ProcessedSource` refuses a
    source that declares a different input unit.
    """

    def __init__(self, stages: Sequence[Stage], fs: float, channels: int, name: str = "custom",
                 notes: Sequence[str] = (), unit_in: str | None = None, unit: str | None = None) -> None:
        self.stages = list(stages)
        self.fs, self.channels, self.name = float(fs), int(channels), name
        self.notes = list(notes)
        self.unit_in, self.unit = unit_in, unit
        f, c = self.fs, self.channels
        for s in self.stages:
            s.setup(f, c)
            f, c = s.fs_out, s.channels_out
        self.fs_out, self.channels_out = f, c

    def reset(self) -> None:
        for s in self.stages:
            s.reset()

    def restart(self) -> None:
        """After a gap: reset the filters, the envelope and the resampler; keep the z-score statistics."""
        for s in self.stages:
            s.restart()

    def process(self, x: Any) -> np.ndarray:
        y = _as2d(x)
        for s in self.stages:
            y = s.process(y)
        return y

    def run(self, x: Any) -> np.ndarray:
        self.reset()
        return self.process(x)

    def src_index(self, out_index: int) -> int:
        """Index of the last input sample (pipeline input) that output sample ``out_index`` uses."""
        i = out_index
        for s in reversed(self.stages):
            i = s.src_index(i)
        return i

    def flags(self) -> list[FlagReport]:
        out: list[FlagReport] = []
        for s in self.stages:
            if isinstance(s, ArtifactFlags):
                out += s.drain()
        return out

    @property
    def delay_frequency_hz(self) -> float | None:
        """Common reference frequency for the in-line IIR stages, in Hz."""
        filters = [stage for stage in self.stages if isinstance(stage, SosFilter) and len(stage.sos)]
        if not filters:
            return None
        nyquist = min([self.fs] + [s.fs_out for s in self.stages]) / 2
        low, high = 0.0, nyquist
        notches = set()
        for stage in filters:
            if isinstance(stage, HighPass):
                low = max(low, stage.cut_hz)
            elif isinstance(stage, LowPass):
                high = min(high, stage.cut_hz)
            elif isinstance(stage, BandPass):
                low = max(low, stage.low_hz or 0.0)
                high = min(high, stage.high_used or nyquist)
            elif isinstance(stage, Notch):
                notches.update(stage.freqs)
        if low >= high:  # A custom cascade can have disjoint pass bands.
            low, high = 0.0, nyquist
        edges = [low, *sorted(f for f in notches if low < f < high), high]
        left, right = max(zip(edges, edges[1:]), key=lambda pair: pair[1] - pair[0])
        return (left + right) / 2

    @property
    def delay_s(self) -> float | None:
        """Resampler and IIR group delay in seconds, or None at an undefined filter phase."""
        delay = sum(getattr(s, "delay_s", 0.0) for s in self.stages)
        freq = self.delay_frequency_hz
        if freq is not None:
            for stage in self.stages:
                if isinstance(stage, SosFilter):
                    stage_delay = sos_group_delay_s(stage.sos, freq, stage.fs)
                    if stage_delay is None:
                        return None
                    delay += stage_delay
        return float(delay)

    def describe(self) -> dict[str, Any]:
        return {"pipeline": self.name, "fs_in": self.fs, "channels_in": self.channels, "fs_out": self.fs_out,
                "channels_out": self.channels_out, "unit_in": self.unit_in, "unit": self.unit, "causal": True,
                "delay_s": self.delay_s, "delay_frequency_hz": self.delay_frequency_hz,
                "stages": [s.describe() for s in self.stages],
                "notes": list(self.notes)}
