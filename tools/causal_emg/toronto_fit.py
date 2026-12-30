"""In-memory Toronto day-one fit for generated fixtures only.

Supply Pins(entries, expected_sha256) with the independent verifier's
pins_digest of the ordered toronto_eval.Pin tuple. Never derive the expected
digest from the candidate at admission. Readers return the observed Key with
each payload, using the evaluation API. The verifier owns source provenance,
channel order, counters, sample-zero alignment and complete sidecar coverage.
Both roles authenticate the original generated recordings and observations.
Clock inputs replace the entire signal with SDK noise before RMS. No day-two
readers, registration, release or weight I/O.
"""

from hashlib import sha256
import re
from typing import Callable, NamedTuple

import numpy as np
from fidetype.adapters.toronto_semg import RhdRecording
from fidetype.benchmark import tracks
from fidetype.benchmark.timing_only import noise_samples

from . import model, replay, toronto, toronto_eval as ev

_ORDER = "fe9580f6af113aa823c4d93ea831bbebfba7a10d74a0fb30a7547613f2ea11bb"


class Pins(NamedTuple):
    entries: tuple[ev.Pin, ...]
    expected_sha256: str


def pins_digest(entries: tuple[ev.Pin, ...]) -> str:
    """Bind both payload hashes to every key in published training order."""
    return sha256(ev._encoded(("toronto-train-v1", _ORDER, entries))).hexdigest()


def roster() -> tuple[ev.Key, ...]:
    split = tracks.load_split(ev._TRACK)
    if split["track"] != ev._TRACK or split["digest"] != ev._SPLIT or tracks.check_split(split):
        raise ValueError("unverified Toronto split")
    keys = tuple(ev.Key(e["h"], e["g"], e["fp"]) for e in split["entries"]
                 if e["u"] == "recording" and e["s"] == "train")
    # The SDK digest is insensitive to permutations.
    if len(keys) != 985 or sha256(ev._encoded(keys)).hexdigest() != _ORDER:
        raise ValueError("unexpected training roster order")
    return keys


def _verify(pins):
    keys = roster()
    if (type(pins) is not Pins or type(pins.entries) is not tuple or len(pins.entries) != len(keys)
            or any(type(p) is not ev.Pin or not ev._matches(p.key, k)
                   or any(type(v) is not str or not re.fullmatch("[0-9a-f]{64}", v) for v in p[1:])
                   for p, k in zip(pins.entries, keys))
            or type(pins.expected_sha256) is not str or pins_digest(pins.entries) != pins.expected_sha256):
        raise ValueError("unverified training pins")


def _frames(pin, read, role, ordinal):
    key, recording = read(pin.key)
    if not ev._matches(key, pin.key) or ev.recording_digest(key, recording) != pin.recording_sha256:
        raise ValueError("unexpected recording")
    # Both conversions allocate owned arrays. Only frozen RMS frames survive
    # this call, even if the event reader reuses the original recording buffer.
    samples = toronto.samples(recording)
    noise_digest = None
    if role == "clock":
        # Same scheme as training_clock. _verify checked every ordinal once.
        noise = noise_samples(ordinal, 0, recording.n_samples, 16, seed=0)
        if (type(noise) is not np.ndarray or noise.dtype != np.float32
                or noise.shape != (recording.n_samples, 16) or not np.isfinite(noise).all()):
            raise ValueError("invalid clock samples")
        noise_digest = sha256(noise.tobytes()).hexdigest()
        samples = noise[:len(samples)]
    samples.setflags(write=False)
    frames = replay.rms_frames(samples, source=ev._TRACK, sample_rate_hz=2000)
    frames.setflags(write=False)
    return frames, recording.n_samples, noise_digest


def _example(pin, ordinal, role, read_recording, read_events):
    # Reader and conversion errors can contain private payloads and paths.
    reason = "unexpected recording"
    try:
        frames, n, noise_digest = _frames(pin, read_recording, role, ordinal)
        reason = "unexpected event source"
        key, events = read_events(pin.key)
        if ev._matches(key, pin.key) and ev.events_digest(key, n, events) == pin.events_sha256:
            return (frames, toronto.labels(events, n)), n, noise_digest
    except Exception:
        pass
    raise ValueError(reason)


def fit(pins: Pins, read_recording: Callable[[ev.Key], tuple[ev.Key, RhdRecording]],
        read_events: Callable[[ev.Key], tuple[ev.Key, ev.Events]], *,
        steps: int, seed: int, role: str = "signal", identity_sha256: str | None = None,
        checkpoint: Callable[[int, int, bytes, str], None] | None = None,
        checkpoint_due: Callable[[int, int], bool] | None = None,
        resume: bytes | None = None, expected_sha256: str | None = None) -> tuple[model.ConvCTC, dict[str, int]]:
    """Prepare one generated role and return the final decoder plus totals.

    For checkpoints supply an independently authenticated run, recipe and
    code identity_sha256. Use model.fit callback semantics and FitInterrupted.
    Resume revalidates every input. expected_sha256 must come from the latest
    external checkpoint head. Persistence, metering and stops are upstream.
    The draft uses 20 steps and seed 0. Smaller fixtures are supported.
    """
    if not model._integer(steps) or not model._integer(seed) or steps < 1 or seed < 0:
        raise ValueError("expected positive steps and a nonnegative seed")
    if type(role) is not str or role not in ("signal", "clock"):
        raise ValueError("invalid training role")
    checkpointing = checkpoint is not None or resume is not None
    if ((checkpoint is not None and not callable(checkpoint))
            or (checkpoint_due is not None and (checkpoint is None or not callable(checkpoint_due)))
            or (identity_sha256 is not None) != checkpointing
            or (checkpointing and (type(identity_sha256) is not str
                                   or not re.fullmatch("[0-9a-f]{64}", identity_sha256)))
            or (resume is None) != (expected_sha256 is None)
            or (resume is not None and (type(resume) is not bytes or type(expected_sha256) is not str
                                        or sha256(resume).hexdigest() != expected_sha256))):
        raise ValueError("invalid Toronto checkpoint arguments")
    _verify(pins)
    examples, sources = [], []
    for i, pin in enumerate(pins.entries):
        example, n, noise_digest = _example(pin, i, role, read_recording, read_events)
        examples.append(example)
        sources.append((n, noise_digest))

    options = {}
    if checkpointing:
        # model.fit additionally binds seed, step budget, ordered RMS and targets.
        binding = ("toronto-fit-v1", identity_sha256, role, pins.expected_sha256, sources)
        options = dict(identity_sha256=sha256(ev._encoded(binding)).hexdigest(),
                       checkpoint=checkpoint, checkpoint_due=checkpoint_due,
                       resume=resume, expected_sha256=expected_sha256)
    decoder = model.fit(examples, channels=16, classes=len(model.TOKENS), steps=steps, seed=seed, **options)
    return decoder, dict(recordings=len(examples), frames=sum(len(x) for x, _ in examples),
                         discarded_samples=sum(n % replay.BLOCK for n, _ in sources))
