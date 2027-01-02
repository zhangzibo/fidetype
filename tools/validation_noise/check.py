"""Validation-only frame audit for weaker-noise replay. The CLI uses generated inputs."""

from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from itertools import repeat
import json
import math
from pathlib import Path
import sys

import numpy as np

from fidetype.benchmark import hallucination as hb


def _load(name):
    folder = Path(__file__).resolve().parents[2] / "experiments" / "weaker-noise-controls"
    spec = spec_from_file_location(name, folder / f"{name}.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


metadata = _load("validate_inputs")
TRACKS = ("real", "noise_mix_5", "noise_mix_10")
LEVELS = (0.0, 0.05, 0.10)


def _require(ok):
    if not ok:
        raise ValueError("unexpected replay input or event")


def _digest(x):
    return sha256(x.astype(x.dtype.newbyteorder("<"), copy=False).tobytes()).hexdigest()


def _same(actual, expected):
    _require(type(actual) is np.ndarray and actual.dtype == expected.dtype
             and actual.shape == expected.shape and actual.tobytes() == expected.tobytes())


# Independent reference arithmetic. Preserve the protocol's float64 reduction
# order through log normalization, rounding only the final mixed scores.
def _log_probs(scores):
    z = scores.astype(np.float64, copy=False)
    peak = z.max(axis=1, keepdims=True)
    mass = np.exp(z - peak).sum(axis=1, keepdims=True)
    return z - (peak + np.log(mass))


def _draw(rng, shape):
    return _log_probs(0.05 * rng.standard_normal(shape) - math.log(shape[1]))


def _mixed(real, draw, level):
    p = np.exp(_log_probs(real))
    p *= 1 - level
    p += level * np.exp(draw)
    return np.log(np.clip(p, 1e-300, None)).astype(np.float32)


class _Probe:
    """One guard and a local observer of the producer's noise calls."""

    def __getattr__(self, name):
        return getattr(hb, name)

    def __init__(self):
        self.rng = np.random.Generator(np.random.PCG64([0, 13]))
        self.stage = "next"
        self.frames = 0

    def signals(self, rows, trials):
        for i, (row, trial) in enumerate(zip(rows, trials, strict=True)):
            key, shape, draw_pin, real_pin = row
            trial_key, x = trial
            _require(type(trial_key) is str and trial_key == key)
            _require(type(x) is np.ndarray and x.shape == shape and x.dtype == np.float32)
            self.real = x.copy()
            _require(_digest(self.real) == real_pin and not np.isposinf(self.real).any()
                     and not np.isnan(self.real).any() and np.isfinite(self.real).any(axis=1).all())
            self.draw = _draw(self.rng, shape)
            _require(_digest(self.draw) == draw_pin)
            self.frames += shape[0]
            self.index, self.track, self.stage = i, 0, "draw"
            yield self.real.copy()
            _require(self.stage == "next")
        self.stage = "end"

    def noise_matrix(self, rng, T, V, noise):
        _require(self.stage == "draw" and (T, V) == self.real.shape and noise == 0.05)
        self.shared = hb.noise_matrix(rng, T, V, noise=noise)
        _same(self.shared, self.draw)
        self.stage = "guard"
        return self.shared

    def mix_noise(self, x, q, level):
        _require(self.stage == "mix" and level == LEVELS[self.track])
        _require(q is self.shared)
        _same(q, self.draw)
        _same(x, self.real)
        self.stage = "guard"
        return hb.mix_noise(x, q, level)

    def decide(self, x, *, utterance_id):
        _require(self.stage == "guard" and utterance_id == "p15-07")
        expected = self.real if not self.track else _mixed(self.real, self.draw, LEVELS[self.track])
        _same(x, expected)
        self.stage = "record"
        return {"action": "withhold"}

    def record(self, name, event, reference=""):
        _require(self.stage == "record" and name == "check" and type(event) is hb.Record)
        _require(all(type(j) is int for j in (event.item, event.signal_trial, event.language_trial)))
        i = self.index
        _require(event == hb.Record(TRACKS[self.track], i, i, i, "withhold", None, reference))
        self.track += 1
        self.stage = "next" if self.track == len(TRACKS) else "mix"


def _validated_rows(doc, roster_sha256, signal_sha256):
    _require(type(roster_sha256) is str and type(signal_sha256) is dict)
    report = metadata.validate(doc, roster_sha256)
    rows = [(key, (t, v), draw, signal_sha256[key])
            for _, key, t, v, draw in doc["tracks"][TRACKS[1]]]
    _require(len(signal_sha256) == len(rows) and all(type(r[3]) is str for r in rows))
    return report, rows


def check(doc, trials, *, roster_sha256, signal_sha256):
    """Audit ordered (opaque key, float32 matrix) pairs against independent pins."""
    try:
        report, rows = _validated_rows(doc, roster_sha256, signal_sha256)
        probe = _Probe()
        # Isolate instrumentation to this replay. Never patch the shared benchmark.
        replay = _load("replay_v2")
        replay.hb = probe
        for name, event in replay.replay_records(probe.signals(rows, trials),
                                                 repeat("", len(rows)), {"check": probe}):
            probe.record(name, event)
        _require(probe.stage == "end")
        return dict(report, metadata_only=False, frames_per_track=probe.frames,
                    matrices_checked=3 * len(rows))
    except Exception:
        pass
    # Drop any path-bearing exception context, including errors from the input iterator.
    raise ValueError("validation frame check failed")


def _generated(decoder, scores_fn=None):
    split, n, _ = metadata.SPLITS[decoder]
    vocab = len(metadata.SYMBOL_VOCAB)
    rng = np.random.Generator(np.random.PCG64([0, 13]))

    def trials():
        for i in range(n):
            key = sha256(f"{decoder}-{i}".encode()).hexdigest()
            if scores_fn is not None:
                yield key, scores_fn(i, vocab)
                continue
            x = np.arange((1 + i % 3) * vocab, dtype=np.float32).reshape(-1, vocab)
            x = np.sin(x + i)
            x[0, 0] = -np.inf
            yield key, x

    rows, pins = [], {}
    for i, (key, x) in enumerate(trials()):
        role = ("fit_a" if i < n // 2 else "calibration") if decoder == "t12" else split
        rows.append([role, key, *x.shape, _digest(_draw(rng, x.shape))])
        pins[key] = _digest(x)
    tracks = {"real": [r[:4] for r in rows], TRACKS[1]: rows, TRACKS[2]: [r.copy() for r in rows]}
    raw = json.dumps([decoder, split, rows], separators=(",", ":")).encode()
    return dict(decoder=decoder, split=split, tracks=tracks), trials(), sha256(raw).hexdigest(), pins


def main():
    if len(sys.argv) != 1:
        sys.exit("generated demo accepts no arguments")
    reports = []
    try:
        for decoder in ("t15", "m413", "t12"):
            doc, trials, roster, pins = _generated(decoder)
            reports.append(check(doc, trials, roster_sha256=roster, signal_sha256=pins))
    except Exception:
        sys.exit("generated frame check failed")
    print(json.dumps({"generated": True, "checks": reports}))


if __name__ == "__main__":
    main()
