"""Four private generated KT streams for one recording. No labels or fitting.

Supply two immutable, independent eval-mode kt_model decoders and their own
training-only moments. The caller authenticates role, model, moments, clock,
chronology and sample pin (SHA-256 of all original little-endian float32 rows
in C order, including the tail). No recording identity enters the output.
Replay uses ordinal 15 after the 15 training runs. Only the shuffle is offline.
"""
from dataclasses import dataclass, replace
from hashlib import sha256

import numpy as np
from fidetype.benchmark.timing_only import noise_samples
from fidetype.conformance import check

try:
    from numpy.lib.array_utils import byte_bounds
except ImportError:  # NumPy 1.x
    from numpy import byte_bounds

from . import kt_stream
from .kt_power import CHANNELS, FS, HOP, WIN, StreamingPower

ARMS = ("signal", "noise", "zero", "shuffled")


@dataclass(frozen=True, repr=False)
class Fit:
    decoder: object
    mean: np.ndarray
    std: np.ndarray


def _spans(fit):
    # Distinct torch storages can wrap shifted views of the same CPU buffer.
    # Include each full storage and the bounds of both (possibly strided) moments.
    spans = []
    for p in fit.decoder.parameters():
        if p.device.type != "cpu":
            raise ValueError
        storage = p.untyped_storage()
        start = storage.data_ptr()
        spans.append((start, start + storage.nbytes()))
    if not spans:
        raise ValueError
    for a in (fit.mean, fit.std):
        if type(a) is not np.ndarray:
            raise ValueError
        spans.append(byte_bounds(a))
    return spans


def _canonical(fit, frames):
    import torch

    with np.errstate(over="raise", invalid="raise"):
        x = (frames.astype(np.float32) - fit.mean) / fit.std
    scores = fit.decoder.canonical(torch.from_numpy(x[None]))
    if (type(scores) is not torch.Tensor or scores.device.type != "cpu" or scores.dtype != torch.float32
            or scores.shape != (1, len(x), 98) or not torch.isfinite(scores).all()):
        raise ValueError
    return scores[0].numpy().copy()


def _online(arm, fit, samples, source):
    n = len(samples)
    packets = ((source, i, samples[i:i+37]) for i in range(0, n, 37))
    result = kt_stream.stream(fit.decoder, packets, source_sha256=source, n_samples=n,
                              sample_rate_hz=FS, mean=fit.mean, std=fit.std)
    nts = result.stream
    times = np.arange(WIN, n + 1, HOP) / FS
    if (result.n_samples != n or result.discarded_samples != (n - WIN) % HOP
            or nts.source != "generated-kt-semg" or nts.vocab != list(kt_stream.VOCAB)
            or nts.blank_id != 0 or nts.frame_period != HOP / FS or nts.latency != 0.
            or nts.meta.get("decoder.causal") is not True or nts.meta.get("decoder.lookahead_s") != 0.
            or nts.log_probs.shape != (len(times), 98) or not np.array_equal(nts.frame_times, times)):
        raise ValueError

    # Separate full-run pass through the frontend and aligned batch model.
    frames = np.empty((len(times), CHANNELS, 12), np.float16)
    used = 0

    def collect(t, row):
        nonlocal used
        if t != times[used]:
            raise ValueError
        frames[used] = row
        used += 1

    power = StreamingPower(sample_rate_hz=FS)
    power.push(samples, start_sample=0, emit=collect)
    if power.finish(n_samples=n) != result.discarded_samples or used != len(times):
        raise ValueError
    batch = _canonical(fit, frames)
    # Argmax equality before CTC collapse also ensures identical greedy IDs.
    if (not np.allclose(nts.log_probs, batch, rtol=0, atol=1e-6)
            or not np.array_equal(nts.log_probs.argmax(1), batch.argmax(1))):
        raise ValueError
    tagged = replace(nts, meta={**nts.meta, "kt.arm": arm})
    check(tagged, level="trust-ready")
    return replace(result, stream=tagged), frames


def _shuffle(signal, original, frames):
    order = np.random.default_rng(1).permutation(len(frames))
    stream = original.stream
    meta = {**stream.meta, "kt.arm": "shuffled", "decoder.causal": False}
    del meta["decoder.lookahead_s"]
    offline = replace(stream, log_probs=_canonical(signal, frames[order]),
                      frame_times=stream.frame_times.copy(), vocab=stream.vocab.copy(),
                      latency=None, meta=meta)
    check(offline, level="trust-ready")
    return replace(original, stream=offline)


def four(signal: Fit, noise: Fit, samples: np.ndarray, *, samples_sha256: str) -> tuple[kt_stream.Result, ...]:
    """Return complete, paired results in ARMS order or a sanitized failure."""
    try:
        if (type(signal) is not Fit or type(noise) is not Fit or type(samples) is not np.ndarray
                or samples.dtype != np.dtype("<f4") or samples.ndim != 2 or samples.shape[1] != CHANNELS
                or len(samples) < WIN or type(samples_sha256) is not str):
            raise ValueError
        x = samples.copy(order="C")
        if sha256(x).hexdigest() != samples_sha256:
            raise ValueError
        left, right = _spans(signal), _spans(noise)
        if any(a < d and c < b for a, b in left for c, d in right):
            raise ValueError
        original, frames = _online("signal", signal, x, samples_sha256)
        shuffled = _shuffle(signal, original, frames)
        del frames
        synthetic = noise_samples(15, 0, len(x), CHANNELS, seed=0)
        if type(synthetic) is not np.ndarray or synthetic.shape != x.shape:
            raise ValueError
        clock = _online("noise", noise, synthetic, samples_sha256)[0]
        del synthetic
        zero = _online("zero", signal, np.zeros_like(x), samples_sha256)[0]
        return original, clock, zero, shuffled
    except Exception:
        pass
    raise ValueError("generated KT controls rejected")
