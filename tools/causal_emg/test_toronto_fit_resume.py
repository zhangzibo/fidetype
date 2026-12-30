"""Generated recordings only. No files, durable heads or timing measurements."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys
import traceback

import numpy as np
import pytest
from fidetype.benchmark.timing_only import noise_samples

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import test_causal_toronto_fit as toy
from tools.causal_emg import toronto_controls as controls, toronto_fit as t

RUN = "a" * 64


def inputs(records, events):
    pins = toy.pinned(tuple(t.ev.Pin(k, t.ev.recording_digest(k, rec),
                                     t.ev.events_digest(k, rec.n_samples, events[k]))
                            for k, rec in records.items()))
    return pins, lambda k: (k, records[k]), lambda k: (k, events[k])


@pytest.fixture
def small(monkeypatch):
    # Use a short prefix only for boundary and fault injection tests.
    keys = t.roster()[:3]
    monkeypatch.setattr(t, "roster", lambda: keys)
    records = {k: toy.recording() for k in keys}
    events = {k: toy.EVENTS for k in keys}
    return records, events


def test_full_clock_uses_sdk_noise_before_rms(monkeypatch):
    keys = t.roster()
    raw = toy.recording()
    args = inputs(dict.fromkeys(keys, raw), dict.fromkeys(keys, toy.EVENTS))
    actual = t.model.fit
    requests = []

    def noise(i, start, stop, channels, *, seed):
        requests.append((i, start, stop, channels, seed))
        return noise_samples(i, start, stop, channels, seed=seed)

    def checked(examples, **kwargs):
        assert len(examples) == 985
        for i in (0, 413, 984):
            samples = controls.training_clock(keys[i], ordinal=i, n_samples=167)
            expected = t.replay.rms_frames(samples[:160], source=t.ev._TRACK, sample_rate_hz=2000)
            x, y = examples[i]
            assert not x.flags.writeable and x.tobytes() == expected.tobytes()
            assert y == (27, 1, 1)
        return actual(examples, **kwargs)

    monkeypatch.setattr(t, "noise_samples", noise)
    monkeypatch.setattr(t.model, "fit", checked)
    saved = []
    _, counts = t.fit(*args, steps=1, seed=7, role="clock", identity_sha256=RUN,
                      checkpoint_due=lambda done, cursor: cursor == 0,
                      checkpoint=lambda *row: saved.append(row))
    assert requests == [(i, 0, 167, 16, 0) for i in range(985)]
    assert counts == dict(recordings=985, frames=3940, discarded_samples=6895)
    assert len(saved) == 1 and saved[0][:2] == (1, 0)


def params(net):
    return tuple(a.tobytes() for a in (net.kernel, net.bias, net.head, net.offset))


@pytest.mark.parametrize("role", ["signal", "clock"])
def test_checkpoint_resume_at_every_stage(small, role):
    args = inputs(*small)
    cfg = dict(steps=2, seed=0, role=role)
    plain, counts = t.fit(*args, **cfg)
    if role == "signal":
        default, _ = t.fit(*args, steps=2, seed=0)
        assert params(plain) == params(default)
    cfg["identity_sha256"] = RUN
    continuous, interrupted = [], []
    fitted, totals = t.fit(*args, **cfg, checkpoint=lambda *r: continuous.append(r))
    assert params(fitted) == params(plain)
    assert [r[:2] for r in continuous] == [(0, 1), (0, 2), (0, 3), (1, 0),
                                          (1, 1), (1, 2), (1, 3), (2, 0)]

    def pause(*row):
        interrupted.append(row)
        raise t.model.FitInterrupted

    for expected in continuous:
        with pytest.raises(t.model.FitInterrupted):
            t.fit(*args, **cfg, checkpoint=pause)
        assert interrupted[-1] == expected
        cfg.update(resume=interrupted[-1][2], expected_sha256=expected[3])
    resumed, restored = t.fit(*args, **cfg, checkpoint=toy.forbidden)
    assert interrupted == continuous
    assert params(resumed) == params(plain)
    assert counts == totals == restored


@pytest.mark.parametrize("fault", ["role", "identity", "seed", "steps", "tail", "length",
                                   "event_time", "label", "noise", "noise_sign", "stale"])
def test_resume_binding_before_any_update(small, monkeypatch, fault):
    records, events = small
    for i, rec in enumerate(records.values()):
        rec.amplifier_uv[:] = noise_samples(i, 0, rec.n_samples, 16, seed=0).T
    # Identical inputs under both roles. Neither RMS nor frame counts alone
    # distinguish a role swap, changed suffix or shifted event time.
    cfg = dict(steps=1, seed=0, role="clock", identity_sha256=RUN)
    saved = []
    t.fit(*inputs(records, events), **cfg, checkpoint=lambda *r: saved.append(r))
    cfg.update(resume=saved[0][2], expected_sha256=saved[0][3])
    key = next(iter(records))
    rec = records[key]
    if fault == "role":
        cfg["role"] = "signal"
    elif fault == "identity":
        cfg["identity_sha256"] = "b" * 64
    elif fault in ("steps", "seed"):
        cfg[fault] += 1
    elif fault == "tail":
        rec.amplifier_uv[0, -1] += 1
    elif fault == "length":
        records[key] = replace(rec, amplifier_uv=rec.amplifier_uv[:, :-1], timestamps=rec.timestamps[:-1])
    elif fault in ("event_time", "label"):
        events[key] = ((1, " ") if fault == "event_time" else (0, "b"), *toy.EVENTS[1:])
    elif fault == "noise":
        monkeypatch.setattr(t, "noise_samples", lambda *a, **kw: np.zeros((167, 16), np.float32))
    elif fault == "noise_sign":
        monkeypatch.setattr(t, "noise_samples", lambda *a, **kw: -noise_samples(*a, **kw))
    else:
        cfg["expected_sha256"] = saved[-1][3]
    monkeypatch.setattr(t.model, "_initial", toy.forbidden)
    monkeypatch.setattr(t.model.ConvCTC, "_forward", toy.forbidden)
    with pytest.raises(ValueError, match="checkpoint"):
        t.fit(*inputs(records, events), **cfg, checkpoint=toy.forbidden)


@pytest.mark.parametrize("override", [
    dict(role=None), dict(role=True), dict(role="shuffled"), dict(role="zero"), dict(role="Clock"),
    dict(checkpoint=toy.forbidden), dict(checkpoint_due=toy.forbidden), dict(identity_sha256=RUN),
    dict(checkpoint=True, identity_sha256=RUN), dict(identity_sha256="bad", checkpoint=toy.forbidden),
    dict(identity_sha256=RUN, resume=b"bad"), dict(identity_sha256=RUN, expected_sha256=RUN),
    dict(identity_sha256=RUN, resume=b"bad", expected_sha256=RUN),
    dict(identity_sha256=RUN, resume=bytearray(), expected_sha256=sha256(b"").hexdigest()),
])
def test_invalid_options_before_read(small, override):
    pins, _, _ = inputs(*small)
    with pytest.raises(ValueError):
        t.fit(pins, toy.forbidden, toy.forbidden, steps=1, seed=0, **override)


@pytest.mark.parametrize("fault", ["order", "pin", "recording", "target"])
def test_clock_still_authenticates_original_inputs(small, monkeypatch, fault):
    records, events = small
    pins, read, labels = inputs(*small)
    key = next(iter(records))
    if fault in ("order", "pin"):
        pins = toy.pinned(pins.entries[::-1]) if fault == "order" else pins._replace(expected_sha256=RUN)
        read = labels = toy.forbidden
    elif fault == "recording":
        records[key].amplifier_uv[0, -1] += 1
        labels = toy.forbidden
    else:
        events[key] = ((0, "b"),)
    monkeypatch.setattr(t.model, "fit", toy.forbidden)
    with pytest.raises(ValueError):
        t.fit(pins, read, labels, role="clock", steps=1, seed=0)


@pytest.mark.parametrize("hook", ["read_recording", "read_events", "checkpoint", "checkpoint_due"])
def test_private_callback_error(small, hook):
    pins, read, events = inputs(*small)
    marker = "private-synthetic-marker"

    def broken(*args):
        raise OSError(marker) from RuntimeError(marker)

    args = dict(read_recording=read, read_events=events, checkpoint=toy.forbidden)
    args[hook] = broken
    with pytest.raises(ValueError) as exc:
        t.fit(pins, **args, steps=1, seed=0, role="clock", identity_sha256=RUN)
    assert exc.value.__cause__ is exc.value.__context__ is None
    assert marker not in "".join(traceback.format_exception(exc.value))


@pytest.mark.parametrize("fault", ["size", "dtype", "suffix"])
def test_full_noise_required_before_labels(small, monkeypatch, fault):
    pins, read, _ = inputs(*small)
    x = np.zeros((167, 16), np.float32)
    if fault == "size":
        x = x[:160]
    elif fault == "dtype":
        x = x.astype(np.float64)
    else:
        x[-1, 0] = np.nan
    monkeypatch.setattr(t, "noise_samples", lambda *a, **kw: x)
    with pytest.raises(ValueError, match="recording"):
        t.fit(pins, read, toy.forbidden, role="clock", steps=1, seed=0)
