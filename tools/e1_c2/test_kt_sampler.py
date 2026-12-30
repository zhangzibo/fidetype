"""Synthetic session and independent P11-01 draw checks. No trainer imports."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from tools.e1_c2 import kt_labels, kt_sampler, kt_session
finally:
    sys.path.pop(0)


@pytest.fixture(scope="module")
def pool():
    sessions, pins = [], []
    seeds = {}

    def rows(src):
        i = seeds[src]
        return np.random.default_rng(i).standard_normal((8064 + 20*i, 32), dtype=np.float32)

    for i in range(15):
        src = sha256(bytes([i])).hexdigest()
        seeds[src] = i
        data = rows(src)
        origin = 10_000_000 * i
        events = ((origin, "a"),)
        if i % 3:
            # Frames 1, 2, 399, 400 and the final frame. Adjacent repeats stay.
            events += tuple((origin + (63 + 20 * f) * 500, ch)
                            for f, ch in zip((1, 2, 399, 400, 400 + i), "AA \x08\r"))
        s = kt_labels.Session(src, "train", "typed-key-down", 2000, origin, len(data), events)
        sessions.append(s)
        pins.append(kt_session.Pin(src, len(data), kt_labels.digest(s), sha256(data).hexdigest()))
    pins = tuple(pins)
    return kt_session.prepare(tuple(sessions), lambda src: [(src, 0, rows(src))],
                              roster=pins, expected_sha256=kt_session.roster_digest(pins))


@pytest.mark.parametrize("k", [0, 1, 12345, 29999])
def test_draw_order_features_and_packed_ctc(pool, k):
    # Independent inverse CDF for masses 1..15. Draw all sessions before starts.
    rng = np.random.default_rng([0, k])
    indices = np.searchsorted(np.cumsum(np.arange(1, 16)) / 120, rng.random(64), side="right")
    batch = kt_sampler.WindowSampler(pool).batch_at(k)
    assert set(batch) == {"x", "targets", "target_lengths", "step"}
    assert type(batch["step"]) is np.int64 and batch["step"] == k
    assert batch["x"].shape == (64, 400, 32, 12)
    targets, lengths = [], []
    first = last = 0
    for row, i in enumerate(indices):
        start = int(rng.integers(i + 2))
        first += int(start == 0)
        last += int(start == i + 1)
        cached = pool._cache[i][start:start + 400]
        expected = (cached.astype(np.float32) - pool.mean) / pool.std
        np.testing.assert_array_equal(batch["x"][row], expected, strict=True)
        pairs = [(0, 66)]
        if i % 3:
            pairs.extend([(1, 34), (2, 34), (399, 1), (400, 96), (400 + i, 97)])
        ids = [t for f, t in pairs if start <= f < start + 400]
        lengths.append(len(ids))
        targets.extend(ids)
    assert first and last and 0 in lengths and 97 in targets and 34 in targets
    np.testing.assert_array_equal(batch["targets"], np.array(targets, np.int64), strict=True)
    np.testing.assert_array_equal(batch["target_lengths"], np.array(lengths, np.int64), strict=True)


def test_random_access_resume(pool):
    sampler = kt_sampler.WindowSampler(pool)

    def fingerprints(step):
        return tuple(sha256(a).digest() for a in sampler.batch_at(step).values())

    before = fingerprints(29999)
    assert fingerprints(0) != before
    assert fingerprints(29999) == before


@pytest.mark.parametrize("k", [-1, True, 0.0, np.int64(1), 30_000])
def test_step_range(pool, k):
    with pytest.raises(ValueError, match="step"):
        kt_sampler.WindowSampler(pool).batch_at(k)


@pytest.mark.parametrize("count", [14, 16])
def test_required_roster(pool, count):
    with pytest.raises(ValueError, match="15 sessions"):
        kt_sampler.WindowSampler(replace(pool, _cache=(pool._cache * 2)[:count]))


def test_never_drop_short_session(pool):
    with pytest.raises(ValueError, match="401"):
        kt_sampler.WindowSampler(replace(pool, _cache=pool._cache[:-1] + (pool._cache[-1][:400],)))


def test_ctc_check_is_local_to_window(pool):
    # 201 equal tokens require 401 frames. They fit the run but no sampled window.
    lab = kt_labels.Labels(401, tuple(range(20, 221)), (1,) * 201)
    assert len(lab.window(0, 401)) == 201
    sampler = kt_sampler.WindowSampler(replace(pool, _labels=(lab,) + pool._labels[1:]))
    with pytest.raises(ValueError, match="CTC"):
        sampler.batch_at(0)


def test_invalid_values_withhold_batch(pool):
    lab = kt_labels.Labels(401, (100,), (0,))
    with pytest.raises(ValueError, match="target"):
        kt_sampler.WindowSampler(replace(pool, _labels=(lab,) + pool._labels[1:])).batch_at(0)
    with pytest.raises(ValueError, match="features"):
        kt_sampler.WindowSampler(replace(pool, mean=np.full_like(pool.mean, np.nan))).batch_at(0)
