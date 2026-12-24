"""Generated, in-memory causal sEMG replay. No recording or weight I/O."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from fidetype.adapters import kt_semg, toronto_semg
from fidetype.conformance import check
from fidetype.eval.metrics import ctc_greedy_decode, edit_distance
from fidetype.streams.spec import NeuralTextStream
from fidetype.streams.vocab import BLANK_ID, VOCAB

if not __package__:  # Direct script under python -I.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import model  # noqa: E402

PROFILES = {"kt-semg": kt_semg, "toronto-semg": toronto_semg}
BLOCK = 40
Samples = NDArray[np.number[Any]]
Example = tuple[Samples, tuple[int, ...]]


def rms_frames(samples: Samples, *, source: str, sample_rate_hz: float) -> NDArray[np.float64]:
    """One independent example, in its original amplitude units and channel order."""
    profile = PROFILES.get(source) if type(source) is str else None
    if (profile is None or not isinstance(sample_rate_hz, (int, float, np.integer, np.floating))
            or isinstance(sample_rate_hz, np.timedelta64)
            or sample_rate_hz != profile.SAMPLE_RATE_HZ or sample_rate_hz != 2000):
        raise ValueError("expected a supported 2 kHz source")
    if (type(samples) is not np.ndarray or samples.ndim != 2 or samples.dtype.kind not in "fiu"
            or samples.shape[1] != profile.N_CHANNELS or not len(samples) or len(samples) % BLOCK):
        raise ValueError("expected complete blocks with the source channel count")
    blocks = samples.astype(np.float64).reshape(-1, BLOCK, profile.N_CHANNELS)
    if not np.isfinite(blocks).all():
        raise ValueError("nonfinite samples")
    # Scale each channel in each block only for squaring, then restore its units.
    peak = np.max(np.abs(blocks), axis=1, keepdims=True)
    np.divide(blocks, peak, out=blocks, where=peak != 0)
    return peak[:, 0] * np.sqrt(np.mean(blocks**2, axis=1))


def fit_source(examples: list[Example], *, source: str, sample_rate_hz: float,
               steps: int = 20, seed: int = 0) -> model.ConvCTC:
    """Preserve each complete target, including spaces and repeated labels."""
    if not examples or any(not isinstance(y, tuple) or not y for _, y in examples):
        raise ValueError("expected nonempty examples and label tuples")
    pairs = [(rms_frames(x, source=source, sample_rate_hz=sample_rate_hz), y) for x, y in examples]
    return model.fit(pairs, channels=PROFILES[source].N_CHANNELS, classes=len(model.TOKENS),
                     steps=steps, seed=seed)


def replay(decoder: model.ConvCTC, samples: Samples, *, source: str, sample_rate_hz: float) -> NeuralTextStream:
    """Decode a synthetic example on the sample clock. No event or target input."""
    x = rms_frames(samples, source=source, sample_rate_hz=sample_rate_hz)
    if decoder.channels != x.shape[1]:
        raise ValueError("decoder belongs to a different source")
    if VOCAB[BLANK_ID] != model.TOKENS[0]:
        raise ValueError("incompatible blank token")
    scores = decoder.logits_for_vocab(x, VOCAB)
    if scores.shape != (len(x), len(VOCAB)) or not np.isfinite(scores).all():
        raise ValueError("invalid frame scores")
    with np.errstate(over="ignore"):
        scores = scores - scores.max(axis=1, keepdims=True)
        logp = scores - np.logaddexp.reduce(scores, axis=1, keepdims=True)
    if not np.isfinite(logp).all() or np.any(logp < -np.finfo(np.float32).max):
        raise ValueError("invalid stream log probabilities")
    rate = float(sample_rate_hz)
    stream = NeuralTextStream(
        log_probs=logp, vocab=list(VOCAB), blank_id=BLANK_ID, vocab_type="char",
        frame_times=np.arange(1, len(x) + 1) * BLOCK / rate,
        frame_period=BLOCK / rate, latency=0.0, source=f"generated-{source}",
        meta={"device.modality": "emg", "device.channel_count": decoder.channels,
              "decoder.name": "causal-emg-ctc", "decoder.causal": True, "decoder.lookahead_s": 0.0,
              "language": "en", "data.derived": True, "calibration.applied": False},
    )
    check(stream, level="trust-ready")
    return stream


def _generated(channels: int, seed: int) -> list[Example]:
    rng = np.random.default_rng(seed)
    examples: list[Example] = []
    for _ in range(4):
        # Three fixed-duration pulses. The active channel defines a toy symbol.
        raw = 0.05 * rng.standard_normal((3, 2 * BLOCK, channels))
        peaks = rng.integers(0, 4, size=3)
        raw[np.arange(3), :, peaks] *= 80
        examples.append((raw.reshape(-1, channels), tuple(int(i) + 1 for i in peaks)))
    return examples


def demo() -> dict[str, Any]:
    results = {}
    for source, profile in PROFILES.items():
        channels, rate = profile.N_CHANNELS, profile.SAMPLE_RATE_HZ
        train = _generated(channels, seed=channels)
        probes = _generated(channels, seed=channels + 1)
        decoder = fit_source(train, source=source, sample_rate_hz=rate)
        frames = edits = characters = exact = 0
        for x, labels in probes:
            stream = replay(decoder, x, source=source, sample_rate_hz=rate)
            ref = "".join(model.TOKENS[i] for i in labels)
            hyp = ctc_greedy_decode(stream)
            frames += stream.n_frames
            edits += edit_distance(ref, hyp)
            characters += len(ref)
            exact += ref == hyp
        results[source] = dict(channels=channels, fit_examples=len(train), probe_examples=len(probes),
                               trust_ready_streams=len(probes), frames=frames, exact_matches=exact,
                               character_edits=edits, reference_characters=characters, cer=edits / characters)
    return {"input": "generated", "lookahead_s": 0.0, "sources": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--demo", required=True, action="store_true")
    parser.parse_args()
    print(json.dumps(demo(), allow_nan=False, sort_keys=True))
