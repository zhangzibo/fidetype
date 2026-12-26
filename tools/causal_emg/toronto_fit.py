"""In-memory Toronto day-one fit for generated fixtures only.

Supply Pins(entries, expected_sha256) with the independent verifier's
pins_digest of the ordered toronto_eval.Pin tuple. Never derive the expected
digest from the candidate at admission. Readers return the observed Key with
each payload, using the evaluation API. The verifier owns source provenance,
channel order, counters, sample-zero alignment and complete sidecar coverage.
No day-two readers, registration, release or weight I/O.
"""

from hashlib import sha256
import re
from typing import Callable, NamedTuple

from fidetype.adapters.toronto_semg import RhdRecording
from fidetype.benchmark import tracks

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


def _frames(pin, read):
    key, recording = read(pin.key)
    if not ev._matches(key, pin.key) or ev.recording_digest(key, recording) != pin.recording_sha256:
        raise ValueError("unexpected recording")
    # Both conversions allocate owned arrays. Only frozen RMS frames survive
    # this call, even if the event reader reuses the original recording buffer.
    samples = toronto.samples(recording)
    samples.setflags(write=False)
    frames = replay.rms_frames(samples, source=ev._TRACK, sample_rate_hz=2000)
    frames.setflags(write=False)
    return frames, recording.n_samples


def fit(pins: Pins, read_recording: Callable[[ev.Key], tuple[ev.Key, RhdRecording]],
        read_events: Callable[[ev.Key], tuple[ev.Key, ev.Events]], *,
        steps: int, seed: int) -> tuple[model.ConvCTC, dict[str, int]]:
    """Validate the complete roster, fit once and return decoder plus totals."""
    if not model._integer(steps) or not model._integer(seed) or steps < 1 or seed < 0:
        raise ValueError("expected positive steps and a nonnegative seed")
    _verify(pins)
    examples = []
    discarded = 0
    for pin in pins.entries:
        frames, n = _frames(pin, read_recording)
        key, events = read_events(pin.key)
        if not ev._matches(key, pin.key) or ev.events_digest(key, n, events) != pin.events_sha256:
            raise ValueError("unexpected event source")
        examples.append((frames, toronto.labels(events, n)))
        discarded += n % replay.BLOCK

    decoder = model.fit(examples, channels=16, classes=len(model.TOKENS), steps=steps, seed=seed)
    return decoder, dict(recordings=len(examples), frames=sum(len(x) for x, _ in examples),
                         discarded_samples=discarded)
