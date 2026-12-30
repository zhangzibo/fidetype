"""Private, generated KT signal replay. No labels, acquisition or weight I/O.

Supply an immutable eval-mode kt_model, the signal training pool's mean/std
only, and ordered (source_sha256, start_sample, float32 rows) packets like
kt_session. Each packet must stay stable until the iterator advances. The
caller authenticates the model, training-only moments, identity, sample bytes,
length, channel order, clock and admission. The source tag checks continuity
only. Zero lookahead excludes computation and acquisition delay.
"""
from dataclasses import dataclass
import re

import numpy as np
from fidetype.conformance import check
from fidetype.streams.spec import NeuralTextStream

from tools.e1_c2.kt_labels import VOCAB
from .kt_model import TILE
from .kt_power import CHANNELS, FS, HOP, WIN, StreamingPower


@dataclass(frozen=True, repr=False)
class Result:
    stream: NeuralTextStream
    n_samples: int
    discarded_samples: int


def stream(decoder, packets, *, source_sha256, n_samples, sample_rate_hz, mean, std) -> Result:
    """Return only a complete, trust-ready recording. Discard on any fault."""
    try:
        return _replay(decoder, packets, source_sha256, n_samples, sample_rate_hz, mean, std)
    except Exception:
        # Reader and SDK errors may carry private payloads, even via chaining.
        pass
    raise ValueError("generated KT stream rejected")


def _replay(decoder, packets, source, n, rate, mean, std):
    import torch

    power = StreamingPower(sample_rate_hz=rate)
    if (type(source) is not str or not re.fullmatch("[0-9a-f]{64}", source)
            or type(n) is not int or n < WIN or decoder.rate_hz != FS // HOP
            or decoder.tokens != VOCAB or any(m.training for m in decoder.modules())):
        raise ValueError
    for a in (mean, std):
        if (type(a) is not np.ndarray or a.shape != (CHANNELS, 12)
                or a.dtype != np.float32 or not np.isfinite(a).all()):
            raise ValueError
    if np.any(std < np.float32(1e-4)):
        raise ValueError
    mean, std = mean.copy(), std.copy()
    count, tail = divmod(n - WIN, HOP)
    count += 1
    times = (WIN + HOP * np.arange(count)) / FS
    rows = np.empty((count, len(VOCAB)), np.float32)
    tile = np.zeros((120 + TILE, CHANNELS, 12), np.float32)
    emitted = context = 0

    def emit(time, frame):
        nonlocal emitted, context
        if emitted >= count or time != times[emitted] or any(m.training for m in decoder.modules()):
            raise ValueError
        # Match canonical's run-aligned tile shape even on its first frame.
        # Retain only real history. The unseen right suffix stays zero.
        offset = emitted % TILE
        if emitted and not offset:
            end = context + TILE
            context = min(emitted, 120)
            tile[:context] = tile[end - context:end].copy()
            tile[context:] = 0
        index = context + offset
        with np.errstate(over="raise", invalid="raise"):
            tile[index] = (frame.astype(np.float16).astype(np.float32) - mean) / std
        with torch.no_grad():
            scores = decoder(torch.from_numpy(tile[None, :context + TILE]))
        if (type(scores) is not torch.Tensor or scores.dtype != torch.float32
                or scores.device.type != "cpu" or scores.shape != (1, context + TILE, len(VOCAB))
                or not torch.isfinite(scores).all()):
            raise ValueError
        rows[emitted] = scores[0, index].numpy()
        emitted += 1

    for packet in packets:
        if type(packet) is not tuple or len(packet) != 3:
            raise ValueError
        observed, start, samples = packet
        if (type(observed) is not str or observed != source or type(start) is not int
                or type(samples) is not np.ndarray or samples.dtype != np.float32
                or start + len(samples) > n):
            raise ValueError
        power.push(samples, start_sample=start, emit=emit)
    if power.finish(n_samples=n) != tail or emitted != count:
        raise ValueError
    nts = NeuralTextStream(
        log_probs=rows, frame_times=times, vocab=list(VOCAB), blank_id=0,
        frame_period=HOP / FS, latency=0.0, source="generated-kt-semg",
        meta={"device.modality": "emg", "device.channel_count": CHANNELS,
              "decoder.name": "kt-causal-ctc", "decoder.causal": True, "decoder.lookahead_s": 0.0,
              "language": "und", "data.derived": True, "calibration.applied": False},
    )
    check(nts, level="trust-ready")
    return Result(nts, n, tail)
