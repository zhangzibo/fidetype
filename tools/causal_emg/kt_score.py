"""Private generated KT holdout check for the unregistered kt-plan.md draft.

Pass the unchanged internal holdout from kt_split.split and two independently
authenticated frozen kt_controls.Fit objects. The caller verifies code, final
steps, training-only moments, model custody, split and sample provenance.
Only four() sees the fits and samples. No event clock or labels enter it.

A separate verifier must bind the complete typed key-down sequence to the
held source and independently retain reference_digest(held, ids). Verify
clock alignment, identities, press semantics and completeness upstream.
read_reference() returns (observed_source_sha256, tuple_of_ids) once after
all predictions are sealed. A matching digest cannot prove these facts.
Generated checks grant no approval, licence clearance or fresh-test claim.
"""

from dataclasses import astuple
from hashlib import sha256
import json

import numpy as np
from fidetype.conformance import check
from fidetype.eval.metrics import ctc_greedy_ids, edit_distance
from fidetype.streams.spec import NeuralTextStream

from tools.e1_c2 import kt_split
from . import kt_controls, kt_stream
from .kt_controls import ARMS
from .kt_power import CHANNELS, FS, HOP, WIN


def reference_digest(held: kt_split.Run, ids: tuple[int, ...]) -> str:
    fields = ["kt-holdout-ids-v1", astuple(held), ids]
    return sha256(json.dumps(fields, separators=(",", ":")).encode("ascii")).hexdigest()


def _greedy(result, arm, n, times):
    if (type(result) is not kt_stream.Result or type(result.n_samples) is not int
            or result.n_samples != n or type(result.discarded_samples) is not int
            or result.discarded_samples != (n - WIN) % HOP):
        raise ValueError
    s = result.stream
    if (type(s) is not NeuralTextStream or s.source != "generated-kt-semg"
            or s.vocab_type != "char" or s.vocab != list(kt_stream.VOCAB)
            or type(s.blank_id) is not int or s.blank_id != 0 or s.frame_period != HOP / FS
            or type(s.frame_times) is not np.ndarray or s.frame_times.dtype != np.float64
            or not np.array_equal(s.frame_times, times)
            or type(s.log_probs) is not np.ndarray or s.log_probs.dtype != np.float32
            or s.log_probs.shape != (len(times), 98) or not np.isfinite(s.log_probs).all()):
        raise ValueError
    m = s.meta
    online = arm != "shuffled"
    if (type(m["kt.arm"]) is not str or m["kt.arm"] != arm or m["decoder.causal"] is not online
            or m["device.modality"] != "emg" or m["device.channel_count"] != CHANNELS
            or m["decoder.name"] != "kt-causal-ctc" or m["data.derived"] is not True
            or m["calibration.applied"] is not False):
        raise ValueError
    if online:
        if (type(s.latency) is not float or s.latency != 0.0
                or type(m["decoder.lookahead_s"]) is not float or m["decoder.lookahead_s"] != 0.0):
            raise ValueError
    elif s.latency is not None or "decoder.lookahead_s" in m:
        raise ValueError
    check(s, level="trust-ready")
    return tuple(ctc_greedy_ids(s))


def _seal(signal, noise, held, samples):
    if (type(held) is not kt_split.Run or type(held.number) is not int
            or held.number not in kt_split._CANDIDATES or held.cleared is not True
            or type(held.role) is not str or held.role != "holdout"
            or type(held.origin_us) is not int or held.origin_us < 0
            or type(held.n_samples) is not int or held.n_samples < WIN
            or held.labels_sha256 is not None or held.noise_sha256 is not None
            or not kt_split._pin(held.source_sha256) or not kt_split._pin(held.samples_sha256)
            or type(samples) is not np.ndarray or samples.dtype != np.dtype("<f4")
            or samples.shape != (held.n_samples, CHANNELS) or not np.isfinite(samples).all()
            or sha256(np.ascontiguousarray(samples)).hexdigest() != held.samples_sha256):
        raise ValueError
    results = kt_controls.four(signal, noise, samples, samples_sha256=held.samples_sha256)
    if type(results) is not tuple or len(results) != len(ARMS):
        raise ValueError
    times = np.arange(WIN, held.n_samples + 1, HOP) / FS
    return tuple(_greedy(r, arm, held.n_samples, times)
                 for arm, r in zip(ARMS, results, strict=True))


def score(signal, noise, held, samples, read_reference, *, expected_sha256):
    """Return aggregate counts and the exact joint decision, or no result."""
    try:
        if not kt_split._pin(expected_sha256) or not callable(read_reference):
            raise ValueError
        predictions = _seal(signal, noise, held, samples)
        observed = read_reference()
        if type(observed) is not tuple or len(observed) != 2:
            raise ValueError
        source, ids = observed
        frames, tail = divmod(held.n_samples - WIN, HOP)
        frames += 1
        if (type(source) is not str or source != held.source_sha256
                or type(ids) is not tuple or not ids or any(type(i) is not int or not 1 <= i <= 97 for i in ids)
                or len(ids) + sum(a == b for a, b in zip(ids, ids[1:])) > frames
                or reference_digest(held, ids) != expected_sha256):
            raise ValueError
        edits = {arm: edit_distance(ids, pred) for arm, pred in zip(ARMS, predictions, strict=True)}
        n, error = len(ids), edits["signal"]
        passed = 5 * error <= 4 * n and all(20 * (edits[a] - error) >= n for a in ARMS[1:])
        return dict(frames=frames, discarded_samples=tail, reference_tokens=n, edits=edits, passed=passed)
    except Exception:
        pass
    raise ValueError("generated KT scoring rejected")
