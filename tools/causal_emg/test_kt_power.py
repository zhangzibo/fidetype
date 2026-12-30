"""Generated KT packets only. No experiment imports or recorded inputs."""
from itertools import cycle
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from tools.causal_emg.kt_power import StreamingPower
finally:
    sys.path.pop(0)


def oracle(x):
    # Batch calculation from P11-01 prep.py, with the bin map built by width.
    widths = [1, 1, 1, 1, 1, 2, 2, 3, 3, 4, 5, 8]
    matrix = np.zeros((33, 12), np.float32)
    matrix[np.arange(1, 33), np.repeat(np.arange(12), widths)] = 1
    matrix /= np.array(widths, np.float32)
    w = np.lib.stride_tricks.sliding_window_view(x.astype(np.float32), 64, axis=0)[::20]
    spec = np.fft.rfft((w - w.mean(axis=2, keepdims=True)) * np.hanning(64).astype(np.float32), axis=2)
    power = (spec.real**2 + spec.imag**2).astype(np.float32)
    return np.log(power @ matrix + 1e-6)


def collect(stream, x, sizes):
    rows = []
    pos = 0
    for size in cycle(sizes):
        packet = x[pos:pos + size].copy()
        stream.push(packet, start_sample=pos, emit=lambda t, f: rows.append((t, f)))
        packet.fill(0)
        pos += len(packet)
        assert len(rows) == max(0, (pos - 64) // 20 + 1)
        if pos == len(x):
            break
    tail = stream.finish(n_samples=pos)
    assert tail == (pos if not rows else pos - (len(rows) - 1) * 20 - 64)
    return rows


@pytest.mark.parametrize("sizes", [(1,), (37,), (63, 1, 19, 2, 183), (4096,)])
def test_exact_batch_and_clock(sizes):
    x = np.random.default_rng(6).normal(size=(2063, 32)).astype(np.float32)
    x[:, 0] = 4
    x[:, -1] = (-1.) ** np.arange(len(x))  # Nyquist
    times, frames = zip(*collect(StreamingPower(sample_rate_hz=2000), x, sizes))
    np.testing.assert_array_equal(times, np.arange(64, len(x) + 1, 20) / 2000)
    actual = np.stack(frames)
    expected = oracle(x)
    np.testing.assert_array_equal(actual, expected, strict=True)
    assert actual.astype(np.float16).tobytes() == expected.astype(np.float16).tobytes()
    assert not np.shares_memory(frames[0], frames[1])


def test_all_tails_and_reset():
    stream = StreamingPower(sample_rate_hz=2000.0)
    rng = np.random.default_rng(8)
    for n in (1, 63, 64, *range(84, 104)):
        x = rng.integers(-20, 20, (n, 32), dtype=np.int16)
        rows = collect(stream, x, [21])
        if n >= 64:
            np.testing.assert_array_equal(np.stack([f for _, f in rows]), oracle(x), strict=True)
        with pytest.raises(RuntimeError):
            stream.finish(n_samples=n)
        stream.reset()


def test_changed_future_samples_do_not_change_the_prefix():
    rng = np.random.default_rng(7)
    x = rng.normal(size=(124, 32))
    changed = x.copy()
    changed[84:] *= 100
    s = StreamingPower(sample_rate_hz=2000)
    a = np.stack([f for _, f in collect(s, x, [124])])
    s.reset()
    b = np.stack([f for _, f in collect(s, changed, [7])])
    np.testing.assert_array_equal(a[:2], b[:2])
    assert not np.array_equal(a[2], b[2])


def test_no_read_ahead_and_fault_latches():
    x = np.random.default_rng(3).normal(size=(85, 32))
    x[84] = np.nan
    rows = []
    stream = StreamingPower(sample_rate_hz=2000)
    with pytest.raises(ValueError):
        stream.push(x, start_sample=0, emit=lambda t, f: rows.append(f))
    np.testing.assert_array_equal(np.stack(rows), oracle(x[:84]))
    with pytest.raises(RuntimeError):
        stream.finish(n_samples=84)
    stream.reset()
    assert len(collect(stream, x[:64], [64])) == 1


def discard(t, f):
    pass


@pytest.mark.parametrize("start", [0, 62, 64, True, 63., np.timedelta64(63, "s")])
def test_bad_position(start):
    s = StreamingPower(sample_rate_hz=2000)
    s.push(np.zeros((63, 32)), start_sample=0, emit=discard)
    with pytest.raises(ValueError):
        s.push(np.zeros((1, 32)), start_sample=start, emit=discard)
    with pytest.raises(RuntimeError):
        s.push(np.zeros((1, 32)), start_sample=63, emit=discard)


@pytest.mark.parametrize("bad", [
    None, np.zeros((0, 32)), np.zeros(32), np.zeros((3, 31)), np.zeros((3, 32, 1)),
    np.zeros((3, 32), complex), np.zeros((3, 32), bool), np.ma.zeros((3, 32)),
    np.eye(64, 32, dtype=np.float32) * 1e25,  # finite samples, overflowing power
    *(np.full((64, 32), v) for v in (np.nan, np.inf, -np.inf, 1e100, 1e38)),
])
def test_invalid_samples(bad):
    s = StreamingPower(sample_rate_hz=2000)
    with pytest.raises((ValueError, FloatingPointError)):
        s.push(bad, start_sample=0, emit=discard)
    with pytest.raises(RuntimeError):
        s.finish(n_samples=64)


@pytest.mark.parametrize("rate", [100, 1999, 2000.1, "2000", np.nan, np.timedelta64(2000, "s")])
def test_invalid_clock(rate):
    with pytest.raises(ValueError):
        StreamingPower(sample_rate_hz=rate)


@pytest.mark.parametrize("length", [0, 63, 65, 64., True])
def test_truncation(length):
    s = StreamingPower(sample_rate_hz=2000)
    s.push(np.zeros((64, 32)), start_sample=0, emit=discard)
    with pytest.raises(ValueError):
        s.finish(n_samples=length)


def test_empty_and_failed_emit():
    s = StreamingPower(sample_rate_hz=2000)
    with pytest.raises(ValueError):
        s.finish(n_samples=0)
    s.reset()

    def abort(t, f):
        with pytest.raises(RuntimeError):
            s.reset()
        raise ArithmeticError

    with pytest.raises(ArithmeticError):
        s.push(np.ones((84, 32)), start_sample=0, emit=abort)
    with pytest.raises(RuntimeError):
        s.finish(n_samples=84)
