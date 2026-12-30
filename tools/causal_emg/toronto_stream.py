"""Private packet replay of one generated Toronto recording, entirely in memory.

Pass the independent toronto_eval.Pin's key and recording_sha256 only.
read_recording(key) returns (observed Key, immutable generated RhdRecording).
Packets are contiguous half-open sample ranges covering the original N,
including the discarded suffix. Admission checks the whole recording before
packet replay. Frame times denote causal block ends, not measured latency.

No event input, split access, live acquisition or weight I/O. The caller owns
fixture selection, pin custody and decoder identity. SDK format validation
establishes neither recording provenance nor permission to use any weights.
"""
from copy import deepcopy
from dataclasses import dataclass
import re

import numpy as np
from fidetype.conformance import check
from fidetype.streams.spec import NeuralTextStream

from . import model, replay, toronto, toronto_eval as ev
from .streaming import StreamingDecoder


@dataclass(frozen=True, repr=False)
class Result:
    stream: NeuralTextStream
    n_samples: int
    discarded_samples: int


def stream(decoder: model.ConvCTC, key: ev.Key, read_recording, *, expected_sha256: str, packets) -> Result:
    """Return only a completed, trust-ready generated stream or a sanitized failure."""
    try:
        if (type(key) is not ev.Key or not all(type(s) is str and s.strip() for s in key)
                or type(expected_sha256) is not str or not re.fullmatch("[0-9a-f]{64}", expected_sha256)
                or type(decoder) is not model.ConvCTC or decoder.channels != 16):
            raise ValueError
        fitted = deepcopy(decoder)
        if not all(np.isfinite(p).all() for p in (fitted.kernel, fitted.bias, fitted.head, fitted.offset)):
            raise ValueError
        observed, recording = read_recording(key)
        if not ev._matches(observed, key) or ev.recording_digest(key, recording) != expected_sha256:
            raise ValueError
        samples = toronto.samples(recording)
        return _pack(fitted, samples, recording.n_samples, packets)
    except Exception:
        # Do not propagate reader, iterator or SDK diagnostics (even as a chain).
        pass
    raise ValueError("generated Toronto stream rejected")


def _pack(decoder, samples, n, packets):
    rate = toronto.sdk.SAMPLE_RATE_HZ
    online = StreamingDecoder(decoder, source=ev._TRACK, sample_rate_hz=rate)
    frames, tail = divmod(n, replay.BLOCK)
    times = np.empty(frames, dtype=np.float64)
    rows = np.empty((frames, len(replay.VOCAB)), dtype=np.float32)
    emitted = 0

    def emit(t, row):
        nonlocal emitted
        if (t != (emitted + 1) * replay.BLOCK / rate or row.shape != (len(replay.VOCAB),)
                or row.dtype != np.float32 or not np.isfinite(row).all()):
            raise ValueError
        times[emitted], rows[emitted] = t, row
        emitted += 1

    pos = 0
    for packet in packets:
        if type(packet) is not tuple or len(packet) != 2:
            raise ValueError
        start, stop = packet
        if type(start) is not int or type(stop) is not int or start != pos or not start < stop <= n:
            raise ValueError
        if start < len(samples):
            online.push(samples[start:min(stop, len(samples))], start_sample=start, emit=emit)
        if emitted != stop // replay.BLOCK:
            raise ValueError
        pos = stop
    if pos != n:
        raise ValueError
    online.finish()
    nts = NeuralTextStream(
        log_probs=rows, frame_times=times, vocab=list(replay.VOCAB), blank_id=replay.BLANK_ID,
        frame_period=replay.BLOCK / rate, latency=0.0, source="generated-toronto-semg",
        meta={"device.modality": "emg", "device.channel_count": 16,
              "decoder.name": "causal-emg-ctc", "decoder.causal": True, "decoder.lookahead_s": 0.0,
              "language": "en", "data.derived": True, "calibration.applied": False},
    )
    check(nts, level="trust-ready")
    return Result(nts, n, tail)
