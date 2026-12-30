"""Generated Adam arrays only. No examples, trainer, checkpoints on disk or data readers."""
from hashlib import sha256
from pathlib import Path
import struct
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import fit_state as fs  # noqa: E402

CFG = dict(identity_sha256="a"*64, channels=16, steps=20, frame_counts=(3, 7, 5))


def state(done=2, cursor=1, channels=16):
    shapes = ((3*channels, 32), (32,), (32, 28), (28,))
    rng = np.random.default_rng(4)
    params = tuple(rng.normal(size=s) for s in shapes)
    m = [np.zeros(s) for s in shapes]
    v = [np.zeros(s) for s in shapes]
    for _ in range(done):
        for i, s in enumerate(shapes):
            g = rng.normal(size=s)
            m[i] = .9*m[i] + .1*g
            v[i] = .999*v[i] + .001*g**2
    grads = [rng.normal(size=s) if cursor else np.zeros(s) for s in shapes]
    return fs.State(done, cursor, sum(CFG["frame_counts"][:cursor]), params, m, v, grads)


@pytest.mark.parametrize("channels", [16, 32])
@pytest.mark.parametrize("done,cursor", [(0, 0), (0, 1), (1, 2), (4, 0), (19, 3), (20, 0)])
def test_exact_detached_round_trip(channels, done, cursor):
    cfg = CFG | dict(channels=channels)
    original = state(done, cursor, channels)
    original.params[1][2] = -0.
    raw, pin = fs.capture(original, **cfg)
    assert type(raw) is bytes and sha256(raw).hexdigest() == pin
    assert len(raw) == 56 + 32 * (3*channels*32 + 32 + 32*28 + 28)
    restored = fs.restore(raw, expected_sha256=pin, **cfg)
    assert restored[:3] == original[:3]
    for before, after in zip(original[3:], restored[3:], strict=True):
        for x, y in zip(before, after, strict=True):
            assert x.tobytes() == y.tobytes() and y.flags.owndata and y.flags.writeable
            x.fill(0)
    assert fs.capture(restored, **cfg) == (raw, pin)
    restored.m[0].fill(1)
    assert fs.capture(fs.restore(raw, expected_sha256=pin, **cfg), **cfg) == (raw, pin)


@pytest.mark.parametrize("change", [
    dict(identity_sha256="b"*64), dict(identity_sha256=""), dict(channels=32), dict(channels=16.),
    dict(steps=21), dict(steps=True), dict(frame_counts=(3, 5, 7)), dict(frame_counts=(3, 12)),
    dict(frame_counts=()), dict(frame_counts=(True, 7, 5)), dict(frame_counts=(3, 0, 5)),
])
def test_context(change):
    raw, pin = fs.capture(state(), **CFG)
    with pytest.raises(ValueError):
        fs.restore(raw, expected_sha256=pin, **(CFG | change))


@pytest.mark.parametrize("change", [
    dict(completed=-1), dict(completed=21), dict(completed=True), dict(completed=20),
    dict(cursor=-1), dict(cursor=4), dict(cursor=True), dict(total_frames=3.),
    dict(total_frames=4), dict(cursor=0, total_frames=0), dict(completed=0),
    dict(m=[]), dict(grads=None),
])
def test_progress_and_structure(change):
    with pytest.raises(ValueError):
        fs.capture(state()._replace(**change), **CFG)


@pytest.mark.parametrize("fault", ["shape", "dtype", "view", "alias", "params", "grads", "m", "v",
                                   "negative", "zero", "impossible"])
def test_arrays(fault):
    s = state()
    if fault in ("params", "grads", "m", "v"):
        getattr(s, fault)[-1][-1] = np.nan
    elif fault == "shape":
        s.grads[0] = s.grads[0].reshape(-1)
    elif fault == "dtype":
        s.m[0] = s.m[0].astype(np.float32)
    elif fault == "view":
        s.grads[1] = s.grads[1][::-1]
    elif fault == "alias":
        s.grads[1] = s.params[1].view()
    elif fault == "impossible":
        s.m[1].fill(1e100)
    else:
        s.v[1].fill(-1 if fault == "negative" else 0)
    with pytest.raises(ValueError):
        fs.capture(s, **CFG)


def test_first_update_moment_relation():
    s = state(1)
    s.m[0].fill(0)
    with pytest.raises(ValueError):
        fs.capture(s, **CFG)


@pytest.mark.parametrize("steps", [1, 20])
def test_underflow_in_second_moment_preserves_tiny_first_moment(steps):
    s = state(steps, cursor=0)
    m = v = 0.
    g = 1e-170
    for _ in range(steps):
        m = .9*m + .1*g
        v = .999*v + .001*g**2
    assert m > 0 and v == 0
    s.m[0].fill(m)
    s.v[0].fill(v)
    raw, pin = fs.capture(s, **CFG)
    restored = fs.restore(raw, expected_sha256=pin, **CFG)
    assert restored.m[0].tobytes() == s.m[0].tobytes()
    assert not restored.v[0].any()


@pytest.mark.parametrize("channels", [16, 32])
def test_subnormal_moment_with_strict_underflow(channels):
    cfg = CFG | dict(channels=channels)
    s = state(done=1, channels=channels)
    g = 1e-160
    s.m[0][0, 0] = .1*g
    s.v[0][0, 0] = .001*g**2
    assert 0 < s.v[0][0, 0] < np.finfo(float).tiny
    with np.errstate(under="raise"):
        raw, pin = fs.capture(s, **cfg)
        restored = fs.restore(raw, expected_sha256=pin, **cfg)
        assert np.geterr()["under"] == "raise"
        assert fs.capture(restored, **cfg) == (raw, pin)


@pytest.mark.parametrize("channels", [16, 32])
@pytest.mark.parametrize("bad_v", [1e308, np.nextafter(np.finfo(float).max * (1 - .999**2), np.inf)])
def test_second_moment_overflows_bias_correction(channels, bad_v):
    cfg = CFG | dict(channels=channels)
    s = state(done=2, channels=channels)
    s.m[0][0, 0] = 0.
    raw, _ = fs.capture(s, **cfg)
    offset = 56 + 2 * sum(a.nbytes for a in s.params)
    bad = raw[:offset] + struct.pack("<d", bad_v) + raw[offset+8:]
    s.v[0][0, 0] = bad_v
    with np.errstate(over="raise"):
        with pytest.raises(ValueError):
            fs.capture(s, **cfg)
        with pytest.raises(ValueError):
            fs.restore(bad, expected_sha256=sha256(bad).hexdigest(), **cfg)


def test_finite_near_limit_moments_round_trip():
    s = state(done=2)
    g = np.sqrt(np.finfo(float).max) * (1 - 1e-12)
    m = v = 0.
    for _ in range(s.completed):
        m = .9*m + .1*g
        v = .999*v + .001*g**2
    assert np.isfinite(v / (1 - .999**s.completed))
    s.m[0][0, 0], s.v[0][0, 0] = m, v
    raw, pin = fs.capture(s, **CFG)
    assert fs.capture(fs.restore(raw, expected_sha256=pin, **CFG), **CFG) == (raw, pin)


def test_external_pin_and_immutable_bytes():
    raw, pin = fs.capture(state(), **CFG)
    for candidate in (bytearray(raw), memoryview(raw), raw[:-1], raw+b"x", raw[:-1]+bytes([raw[-1]^1])):
        with pytest.raises(ValueError):
            fs.restore(candidate, expected_sha256=pin, **CFG)
    with pytest.raises(ValueError):
        fs.restore(raw, expected_sha256="0"*64, **CFG)


def test_revalidate_even_with_matching_checksum():
    raw, _ = fs.capture(state(), **CFG)
    for bad in (raw[:-1], raw+b"x", raw[:32]+struct.pack("<Q", 20)+raw[40:],
                raw[:48]+struct.pack("<Q", 7)+raw[56:], raw[:-8]+struct.pack("<d", np.inf)):
        with pytest.raises(ValueError):
            fs.restore(bad, expected_sha256=sha256(bad).hexdigest(), **CFG)
