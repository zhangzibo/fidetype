"""P11-06 generated inputs only. No events, fitting, recording I/O or scoring.

Use the public SDK roster order. The caller independently authenticates the
recording pin and the two frozen fits (including which used clock noise).
Distinct parameter buffers alone cannot establish fit provenance. Keep all
four results private until the full study is sealed. No release or licence
claim. The shuffled stream is offline relative to the original sample clock.
"""
from dataclasses import replace
import re

import numpy as np
from fidetype.benchmark.timing_only import noise_samples
from fidetype.conformance import check
from fidetype.eval.metrics import ctc_greedy_decode

from . import model, replay, toronto, toronto_eval as ev, toronto_fit, toronto_stream as ts

ARMS = ("signal", "clock", "shuffled", "zero")
_TRAIN = 985


def training_clock(key: ev.Key, *, ordinal: int, n_samples: int) -> np.ndarray:
    """Full sample-major float32 noise. Supply independently verified original N.

    Preserve counters and channels when transposing into a generated SDK
    recording for toronto_fit. Pin that separate training input upstream.
    """
    try:
        if (type(ordinal) is int and 0 <= ordinal < _TRAIN
                and type(n_samples) is int and n_samples >= replay.BLOCK
                and ev._matches(key, toronto_fit.roster()[ordinal])):
            return noise_samples(ordinal, 0, n_samples, 16, seed=0)
    except Exception:
        pass
    raise ValueError("invalid generated Toronto training clock")


def _parameters(decoder):
    if type(decoder) is not model.ConvCTC or type(decoder.channels) is not int or decoder.channels != 16:
        raise ValueError
    params = (decoder.kernel, decoder.bias, decoder.head, decoder.offset)
    shapes = ((48, 32), (32,), (32, 28), (28,))
    if any(type(p) is not np.ndarray or p.shape != shape or p.dtype != np.float64 or not np.isfinite(p).all()
           for p, shape in zip(params, shapes, strict=True)):
        raise ValueError
    return params


def _decode(arm, decoder, x, n):
    packets = ((i, min(i + 37, n)) for i in range(0, n, 37))
    result = ts._pack(decoder, x, n, packets)
    stream = result.stream
    ref = replay.replay(decoder, x, source=ev._TRACK, sample_rate_hz=2000)
    frames, tail = divmod(n, replay.BLOCK)
    if (result.n_samples != n or result.discarded_samples != tail
            or stream.source != "generated-toronto-semg" or stream.meta != ref.meta
            or stream.n_frames != frames or stream.log_probs.shape != ref.log_probs.shape
            or stream.vocab != ref.vocab or stream.blank_id != ref.blank_id
            or stream.frame_period != .02 or stream.latency != 0.
            or not np.array_equal(stream.frame_times, np.arange(1, frames + 1) * replay.BLOCK / 2000)
            or not np.array_equal(stream.frame_times, ref.frame_times)
            or not np.allclose(stream.log_probs, ref.log_probs, rtol=0, atol=1e-6)
            or ctc_greedy_decode(stream) != ctc_greedy_decode(ref)):
        raise ValueError
    meta = {**stream.meta, "toronto.arm": arm}
    if arm == "shuffled":
        meta["decoder.causal"] = False
        del meta["decoder.lookahead_s"]
        stream = replace(stream, latency=None, meta=meta)
    else:
        stream = replace(stream, meta=meta)
    check(stream, level="trust-ready")
    return replace(result, stream=stream)


def four(signal, clock, key, read_recording, *, expected_sha256, ordinal):
    """One authenticated generated recording, one read, four Results in ARMS order."""
    try:
        if (type(ordinal) is not int or not _TRAIN <= ordinal < _TRAIN + 490
                or not ev._matches(key, ev.roster()[ordinal - _TRAIN])
                or type(expected_sha256) is not str or not re.fullmatch("[0-9a-f]{64}", expected_sha256)):
            raise ValueError
        a, b = _parameters(signal), _parameters(clock)
        if any(np.shares_memory(p, q) for p in a for q in b):
            raise ValueError
        # Snapshot both before the reader can reuse any caller-owned buffers.
        signal, clock = (model.ConvCTC(16, *(p.copy() for p in params)) for params in (a, b))
        observed, rec = read_recording(key)
        if not ev._matches(observed, key) or ev.recording_digest(key, rec) != expected_sha256:
            raise ValueError
        x = toronto.samples(rec)
        n = rec.n_samples
        noise = noise_samples(ordinal, 0, n, 16, seed=0)[:len(x)]
        order = np.random.default_rng([1, ordinal]).permutation(n // replay.BLOCK)
        shuffled = x.reshape(-1, replay.BLOCK, 16)[order].reshape(x.shape)
        inputs = (x, noise, shuffled, np.zeros_like(x))
        return tuple(_decode(arm, clock if arm == "clock" else signal, data, n)
                     for arm, data in zip(ARMS, inputs, strict=True))
    except Exception:
        pass
    raise ValueError("generated Toronto controls rejected")
