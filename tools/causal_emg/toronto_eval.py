"""Generated Toronto recording replay only. No recording I/O or fitting.

An independent verifier supplies ordered pins before replay. Readers must return
the observed SDK key with each payload. Upstream must verify original bytes,
sidecars, channel mapping, counters, lag and exhaustive event coverage. Resolve
out-of-recording events against the original clocks before admission, never
clip or silently drop them. Only exclude events proven outside the recording.
These pins bind the supplied in-memory inputs only. The caller is responsible
for decoder provenance and training isolation. Replay emits synthetic NTS.
"""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import re
from typing import Callable, NamedTuple

import numpy as np

from fidetype.adapters.toronto_semg import RhdRecording
from fidetype.benchmark import scoring, tracks
from fidetype.eval.metrics import ctc_greedy_decode, edit_distance

from tools.causal_emg import model, replay, toronto

_TRACK = "toronto-semg"
_SPLIT = "eab0f0f23fe4a712ce7277cd2bef304951863491286424b6e493d3118047c23f"
_ORDER = "8dd5ba6071895d3ac038098b743844e7fe85e52e23972a0631d1ce443a2fa210"
Events = tuple[tuple[int, str], ...]


class Key(NamedTuple):
    recording: str
    participant: str
    fingerprint: str


class Pin(NamedTuple):
    key: Key
    recording_sha256: str
    events_sha256: str


def _encoded(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False).encode("ascii")


def roster() -> tuple[Key, ...]:
    split = tracks.load_split(_TRACK)
    if split["track"] != _TRACK or split["digest"] != _SPLIT or tracks.check_split(split):
        raise ValueError("unverified Toronto split")
    keys = tuple(Key(e["h"], e["g"], e["fp"]) for e in split["entries"]
                 if e["u"] == "recording" and e["s"] == "test")
    # SDK entries_digest sorts entries. Independently bind the published order.
    if len(keys) != 490 or sha256(_encoded(keys)).hexdigest() != _ORDER:
        raise ValueError("unexpected test roster order")
    return keys


def recording_digest(key: Key, recording: RhdRecording) -> str:
    """Pin all counters and microvolts, including the unused sample suffix."""
    if type(recording) is not RhdRecording:
        raise ValueError("expected SDK recording")
    h = sha256(_encoded((_ORDER, "signal", key, recording.sample_rate, recording.channel_names)))
    for x in (recording.timestamps, recording.amplifier_uv):
        if type(x) is not np.ndarray or x.dtype.kind not in "fiu":
            raise ValueError("invalid recording array")
        h.update(_encoded((x.shape, x.dtype.str)))
        h.update(x.tobytes(order="C"))
    return h.hexdigest()


def events_digest(key: Key, n_samples: int, events: Events) -> str:
    """Pin aligned observations to the full original sample count."""
    return sha256(_encoded((_ORDER, "events", key, n_samples, events))).hexdigest()


def _matches(observed, key):
    return type(observed) is Key and all(type(v) is str for v in observed) and observed == key


def _seal(decoder, pin, read):
    key, recording = read(pin.key)
    if not _matches(key, pin.key) or recording_digest(key, recording) != pin.recording_sha256:
        raise ValueError("unexpected recording")
    x = toronto.samples(recording)
    n = recording.n_samples
    frames = n // replay.BLOCK
    # replay checks trust-ready before returning. SDK greedy joins literal tokens.
    stream = replay.replay(decoder, x, source=_TRACK, sample_rate_hz=2000)
    if (stream.n_frames != frames or stream.source != "generated-toronto-semg"
            or not np.array_equal(stream.frame_times, np.arange(1, frames + 1) * replay.BLOCK / 2000)):
        raise ValueError("unexpected replay stream")
    return n, ctc_greedy_decode(stream)


def evaluate(decoder: model.ConvCTC, pins: tuple[Pin, ...],
             read_recording: Callable[[Key], tuple[Key, RhdRecording]],
             read_events: Callable[[Key], tuple[Key, Events]]) -> dict:
    """Report pooled rates and 95% participant bootstrap intervals on generated inputs."""
    keys = roster()
    if type(pins) is not tuple or len(pins) != len(keys) or any(
        type(p) is not Pin or not _matches(p.key, k)
        or any(type(v) is not str or not re.fullmatch("[0-9a-f]{64}", v) for v in p[1:])
        for p, k in zip(pins, keys)
    ):
        raise ValueError("expected independently pinned ordered test recordings")
    if type(decoder) is not model.ConvCTC or decoder.channels != 16:
        raise ValueError("expected Toronto ConvCTC")
    decoder = deepcopy(decoder)
    sealed = tuple(_seal(decoder, p, read_recording) for p in pins)

    rows = []
    for pin, (n, hyp) in zip(pins, sealed, strict=True):
        key, events = read_events(pin.key)
        if not _matches(key, pin.key) or events_digest(key, n, events) != pin.events_sha256:
            raise ValueError("unexpected event source")
        target = toronto.labels(events, n)
        ref = "".join(model.TOKENS[i] for i in target)
        rows.append((edit_distance(ref, hyp), len(ref), int(ref == hyp)))

    counts = np.asarray(rows)
    clusters = [{"participant": k.participant} for k in keys]

    def rates(weights):
        edits, chars, exact = weights @ counts
        return {"cer": float(edits / chars), "exact_match": float(exact / weights.sum())}

    ci = scoring.bootstrap_ci(rates, "participant", clusters, B=2000, seed=0)
    edits, chars, exact = map(int, counts.sum(axis=0))
    return dict(input="generated", recordings=len(keys), participants=len({k.participant for k in keys}),
                frames=sum(n // replay.BLOCK for n, _ in sealed),
                discarded_samples=sum(n % replay.BLOCK for n, _ in sealed),
                character_edits=edits, reference_characters=chars, exact_matches=exact,
                **rates(np.ones(len(keys))), participant_ci95=ci)
