"""Generated KT frontend using P11-01 prep.py's frames_from_block at 10cfa34a.

The caller must verify the original channel order, sample clock, total length
and scale. No geometry, voltage conversion or fitted normalization is assumed.
"""
from collections.abc import Callable

import numpy as np

FS, CHANNELS, WIN, HOP = 2000, 32, 64, 20
_EDGES = (1, 2, 3, 4, 5, 6, 8, 10, 13, 16, 20, 25, 33)
_HANN = np.hanning(WIN).astype(np.float32)
_BANDS = np.zeros((WIN // 2 + 1, len(_EDGES) - 1), np.float32)
for _b, (_lo, _hi) in enumerate(zip(_EDGES, _EDGES[1:])):
    _BANDS[_lo:_hi, _b] = 1 / (_hi - _lo)


def _frame(x):
    with np.errstate(over="raise", invalid="raise"):
        centered = x - x.mean(axis=0)
        spec = np.fft.rfft(centered.T * _HANN, axis=1)
        power = (spec.real**2 + spec.imag**2).astype(np.float32)
        result = np.log(power @ _BANDS + 1e-6)
    if not np.isfinite(result).all():
        raise ValueError("invalid log power")
    return result


def _matches(value, expected):
    return (isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.timedelta64))
            and int(value) == expected)


class StreamingPower:
    """Emit (end_seconds, float32[32, 12]) before inspecting later samples.

    Frame k covers [20*k, 20*k + 64). Use float16 only for prep cache parity.
    Use the outputs only after finish succeeds. Discard the run on any fault.
    """

    def __init__(self, *, sample_rate_hz):
        if (not isinstance(sample_rate_hz, (int, float, np.integer, np.floating))
                or isinstance(sample_rate_hz, np.timedelta64) or sample_rate_hz != FS):
            raise ValueError("expected a 2 kHz sample clock")
        self._window = np.empty((WIN, CHANNELS), np.float32)
        self._busy = False
        self._closed = True
        self.reset()

    def reset(self):
        """Begin another independent run after finish or a rejected packet."""
        if self._busy or not self._closed:
            raise RuntimeError("unfinished stream")
        self._next = self._used = 0
        self._closed = False

    def push(self, samples: np.ndarray, *, start_sample: int,
             emit: Callable[[float, np.ndarray], None]) -> None:
        if self._closed or self._busy:
            raise RuntimeError("stream closed or busy")
        self._busy = True
        self._closed = True
        try:
            if (not _matches(start_sample, self._next) or type(samples) is not np.ndarray
                    or samples.ndim != 2 or samples.shape[1] != CHANNELS or not len(samples)
                    or samples.dtype.kind not in "fiu" or not callable(emit)):
                raise ValueError("invalid or discontinuous packet")
            pos = 0
            while pos < len(samples):
                size = min(WIN - self._used, len(samples) - pos)
                part = self._window[self._used:self._used + size]
                with np.errstate(over="raise", invalid="raise"):
                    part[:] = samples[pos:pos + size]
                if not np.isfinite(part).all():
                    raise ValueError("nonfinite sample")
                self._used += size
                self._next += size
                pos += size
                if self._used == WIN:
                    emit(self._next / FS, _frame(self._window))
                    self._window[:-HOP] = self._window[HOP:].copy()
                    self._used -= HOP
            self._closed = False
        finally:
            self._busy = False

    def finish(self, *, n_samples: int) -> int:
        """Check the independent length. Return unused samples, never pad.

        A nonempty run shorter than 64 samples produces no frames and is
        entirely unused. Otherwise the tail excludes the 44 overlap samples.
        """
        if self._closed or self._busy:
            raise RuntimeError("stream closed or busy")
        self._closed = True
        if not self._next or not _matches(n_samples, self._next):
            raise ValueError("incomplete sample stream")
        return self._next if self._next < WIN else (self._next - WIN) % HOP
