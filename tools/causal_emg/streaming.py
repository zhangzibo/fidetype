"""Bounded in-memory inference for one generated example on the sample clock."""

from collections.abc import Callable

import numpy as np
from numpy.typing import NDArray

from tools.causal_emg import model, replay


class StreamingDecoder:
    """Bind one fitted profile. Consume packets synchronously, starting at sample zero.

    Each emit(time_s, log_probs) receives one independent row in replay.VOCAB
    order. Treat the example as complete only after finish() succeeds. A fault
    closes the instance permanently, including a failure inside the callback.
    """

    def __init__(self, decoder: model.ConvCTC, *, source: str, sample_rate_hz: float):
        profile = replay.PROFILES.get(source) if type(source) is str else None
        if (
            profile is None
            or decoder.channels != profile.N_CHANNELS
            or not isinstance(sample_rate_hz, (int, float, np.integer, np.floating))
            or isinstance(sample_rate_hz, np.timedelta64)
            or sample_rate_hz != profile.SAMPLE_RATE_HZ
            or sample_rate_hz != 2000
        ):
            raise ValueError("expected a matching 2 kHz profile")
        if replay.VOCAB[replay.BLANK_ID] != model.TOKENS[0]:
            raise ValueError("incompatible blank token")
        self._decoder = decoder
        self._source = source
        self._rate = float(sample_rate_hz)
        self._next = 0
        self._closed = False
        self._pending = np.empty((0, decoder.channels), dtype=np.float64)
        self._context = np.empty_like(self._pending)

    def _score(self, block: model.Matrix) -> NDArray[np.float32]:
        x = replay.rms_frames(block, source=self._source, sample_rate_hz=self._rate)
        window = np.vstack((self._context, x))
        scores = self._decoder.logits_for_vocab(window, replay.VOCAB)
        if scores.shape != (len(window), len(replay.VOCAB)) or not np.isfinite(scores).all():
            raise ValueError("invalid frame scores")
        with np.errstate(over="ignore"):
            z = scores[-1] - scores[-1].max()
            logp = z - np.logaddexp.reduce(z)
        if not np.isfinite(logp).all() or np.any(logp < -np.finfo(np.float32).max):
            raise ValueError("invalid frame probabilities")
        self._context = window[-2:].copy()
        return logp.astype(np.float32)  # Same storage precision as NeuralTextStream.

    def push(
        self,
        samples: replay.Samples,
        *,
        start_sample: int,
        emit: Callable[[float, NDArray[np.float32]], None],
    ) -> None:
        """Emit each complete block before inspecting the next block's values."""
        if self._closed:
            raise RuntimeError("stream closed or busy")
        self._closed = True  # Reject re-entry. Reopen only after a successful packet.
        if not model._integer(start_sample) or int(start_sample) != self._next:
            raise ValueError("expected contiguous sample indices")
        if (
            type(samples) is not np.ndarray
            or samples.ndim != 2
            or samples.dtype.kind not in "fiu"
            or samples.shape[1] != self._decoder.channels
            or not len(samples)
            or not callable(emit)
        ):
            raise ValueError("invalid sample packet or callback")

        pos = 0
        while pos < len(samples):
            end = min(len(samples), pos + replay.BLOCK - len(self._pending))
            part = np.asarray(samples[pos:end], dtype=np.float64)
            if not np.isfinite(part).all():
                raise ValueError("nonfinite samples")
            self._pending = np.vstack((self._pending, part))
            self._next += end - pos
            pos = end
            if len(self._pending) == replay.BLOCK:
                block = self._pending
                self._pending = np.empty((0, self._decoder.channels))
                emit(self._next / self._rate, self._score(block))
        self._closed = False

    def finish(self) -> None:
        """Close exactly once. Never pad an incomplete final block."""
        if self._closed:
            raise RuntimeError("stream closed or busy")
        self._closed = True
        if not self._next or len(self._pending):
            raise ValueError("expected at least one block and no incomplete tail")
        self._context = np.empty_like(self._pending)
