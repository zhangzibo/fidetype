"""Joint scoring for generated Toronto fixtures only, following toronto-plan.md.

Supply an independently retained pins_digest of the two ordered final models
and ordered test Pins. As in toronto_eval, provenance, separate training,
clock alignment, event completeness and independent pin custody are upstream.
four owns packet, control and offline parity checks. No reference reader or
event digest enters inference. No output here authorizes a study or release.
"""
from hashlib import sha256
import re

import numpy as np
from fidetype.benchmark import scoring
from fidetype.eval.metrics import ctc_greedy_decode, edit_distance

from . import model, replay, toronto, toronto_eval as ev, toronto_stream

_ARMS = ("signal", "clock", "shuffled", "zero")


def _params(net):
    if type(net) is not model.ConvCTC or type(net.channels) is not int or net.channels != 16:
        raise ValueError("expected Toronto model")
    arrays = (net.kernel, net.bias, net.head, net.offset)
    for x, shape in zip(arrays, ((48, 32), (32,), (32, 28), (28,))):
        if (type(x) is not np.ndarray or x.shape != shape or x.dtype != np.float64
                or not np.isfinite(x).all()):
            raise ValueError("invalid Toronto parameters")
    return arrays


def pins_digest(signal, clock, pins):
    """Verifier format. Fixed shapes, little-endian float64 in C order, signal first."""
    h = sha256(ev._encoded(("toronto-paired-v1", ev._ORDER, _ARMS, pins)))
    for net in (signal, clock):
        for x in _params(net):
            h.update(x.astype("<f8", copy=False).tobytes())
    return h.hexdigest()


def _freeze(signal, clock, pins, expected):
    keys = ev.roster()
    if (type(pins) is not tuple or len(pins) != len(keys)
            or any(type(p) is not ev.Pin or not ev._matches(p.key, key)
                   or any(type(v) is not str or not re.fullmatch("[0-9a-f]{64}", v) for v in p[1:])
                   for p, key in zip(pins, keys))):
        raise ValueError
    a, b = _params(signal), _params(clock)
    if any(np.shares_memory(x, y) for x in a for y in b):
        raise ValueError
    frozen = tuple(model.ConvCTC(16, *(x.copy() for x in arrays)) for arrays in (a, b))
    if type(expected) is not str or pins_digest(*frozen, pins) != expected:
        raise ValueError
    for net in frozen:
        for x in (net.kernel, net.bias, net.head, net.offset):
            x.setflags(write=False)
    return frozen


def _seal(models, pin, read, ordinal):
    from . import toronto_controls as controls

    if controls.ARMS != _ARMS:
        raise ValueError
    results = controls.four(*models, pin.key, read, expected_sha256=pin.recording_sha256, ordinal=ordinal)
    if type(results) is not tuple or len(results) != 4:
        raise ValueError
    n = results[0].n_samples
    frames, tail = divmod(n, replay.BLOCK)
    predictions = []
    for arm, r in zip(_ARMS, results):
        if (type(r) is not toronto_stream.Result or type(r.n_samples) is not int or r.n_samples != n
                or type(r.discarded_samples) is not int or r.discarded_samples != tail
                or r.stream.source != "generated-toronto-semg" or r.stream.meta.get("toronto.arm") != arm
                or r.stream.meta.get("decoder.causal") is not (arm != "shuffled")
                or frames < 1 or r.stream.n_frames != frames or r.stream.vocab != list(replay.VOCAB)
                or r.stream.blank_id != replay.BLANK_ID or r.stream.log_probs.dtype != np.float32
                or r.stream.log_probs.shape != (frames, len(replay.VOCAB)) or not np.isfinite(r.stream.log_probs).all()
                or not np.array_equal(r.stream.frame_times, np.arange(1, frames + 1) * replay.BLOCK / 2000)):
            raise ValueError
        predictions.append(ctc_greedy_decode(r.stream))
    return pin, n, tuple(predictions)


def _summary(sealed, read_events):
    pairs, clusters = [], []
    frames = tail = 0
    for pin, n, predictions in sealed:
        key, events = read_events(pin.key)
        if not ev._matches(key, pin.key) or ev.events_digest(key, n, events) != pin.events_sha256:
            raise ValueError
        ref = "".join(model.TOKENS[i] for i in toronto.labels(events, n))
        pairs.append((ref, predictions))
        clusters.append({"participant": key.participant})
        frames += n // replay.BLOCK
        tail += n % replay.BLOCK

    # No edit counts until even the final reference has passed every check.
    rows = [(len(ref), *(edit_distance(ref, hyp) for hyp in predictions))
            for ref, predictions in pairs]
    counts = np.asarray(rows, dtype=np.int64)
    exact = counts[:, 1:] == 0

    def rates(weights):
        chars, *errors = weights @ counts
        matches = (weights @ exact) / weights.sum()
        out = {}
        for i, arm in enumerate(_ARMS):
            out[arm + "_cer"] = float(errors[i] / chars)
            out[arm + "_exact"] = float(matches[i])
            if i:
                out[arm + "_gap"] = float((errors[i] - errors[0]) / chars)
        return out

    ci = scoring.bootstrap_ci(rates, "participant", clusters, B=2000, seed=0)
    chars, *errors = map(int, counts.sum(axis=0))
    point = rates(np.ones(len(rows)))
    arms = {}
    for i, arm in enumerate(_ARMS):
        entry = dict(character_edits=errors[i], exact_matches=int(exact[:, i].sum()),
                     cer=point[arm + "_cer"], exact_match=point[arm + "_exact"])
        if i:
            # Compare integer totals at the inclusive five-point boundary.
            gap = arm + "_gap"
            separated = 20 * (errors[i] - errors[0]) >= chars and ci[gap][0] > 0
            entry.update(cer_gap=point[gap], separated=separated)
        arms[arm] = entry
    success = 5 * errors[0] <= 4 * chars and all(arms[a]["separated"] for a in _ARMS[1:])
    return dict(input="generated", recordings=len(rows), participants=len({p.key.participant for p, _, _ in sealed}),
                frames=frames, discarded_samples=tail, reference_characters=chars,
                arms=arms, participant_ci95=ci, timing_unclear=not arms["clock"]["separated"], success=success)


def evaluate(signal, clock, pins, read_recording, read_events, *, expected_sha256):
    """Return aggregate paired estimates only after all 1,960 predictions are sealed."""
    try:
        models = _freeze(signal, clock, pins, expected_sha256)
        sealed = tuple(_seal(models, p, read_recording, i) for i, p in enumerate(pins, 985))
        return _summary(sealed, read_events)
    except Exception:
        pass
    raise ValueError("generated Toronto comparison rejected")
