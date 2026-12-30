"""Generated KT sessions only. Compare packetized noise with whole SDK calls."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
import pytest
from fidetype.benchmark.timing_only import noise_samples

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from tools.causal_emg.test_kt_power import oracle
    from tools.e1_c2 import kt_labels, kt_noise, kt_session
finally:
    sys.path.pop(0)


def signal(i, n):
    return np.random.default_rng(800 + i).standard_normal((n, 32), dtype=np.float32) * 5


@pytest.fixture(scope="module")
def evidence():
    sessions, pins, noise = [], [], []
    for i in range(15):
        src = sha256(bytes([i])).hexdigest()
        n = 8064 + i * 21  # nonuniform lengths, tails and SDK block crossings
        origin = i * 5_000_000
        events = ((origin, " "), (origin + 120_000, chr(65 + i)), (origin + 150_000, chr(65 + i)))
        s = kt_labels.Session(src, "train", "typed-key-down", 2000, origin, n, events)
        sessions.append(s)
        pins.append(kt_session.Pin(src, n, kt_labels.digest(s), sha256(signal(i, n)).hexdigest()))
        noise.append(sha256(noise_samples(i, 0, n, 32, seed=0)).hexdigest())
    return tuple(sessions), tuple(pins), tuple(noise)


def build(evidence):
    sessions, pins, noise = evidence
    reads = []

    def packets(source):
        i = len(reads)
        assert pins[i].source_sha256 == source
        reads.append(i)
        yield source, 0, signal(i, pins[i].n_samples)

    pools = kt_noise.paired(sessions, packets, roster=pins, expected_sha256=kt_session.roster_digest(pins),
                            noise_sha256=noise)
    assert reads == list(range(15))
    return pools


@pytest.fixture(scope="module")
def pools(evidence):
    return build(evidence)


def test_separate_cache_and_pooled_moments(pools, evidence):
    sessions, _, _ = evidence
    assert pools.signal.lengths == pools.noise.lengths == tuple(range(401, 416))
    assert pools.signal._labels == pools.noise._labels
    assert not np.array_equal(pools.signal.mean, pools.noise.mean)
    for pool, rows in ((pools.signal, signal), (pools.noise, lambda i, n: noise_samples(i, 0, n, 32, seed=0))):
        sums = np.zeros((32, 12), np.float64)
        squares = np.zeros_like(sums)
        count = 0
        for i, s in enumerate(sessions):
            expected = oracle(rows(i, s.n_samples))
            np.testing.assert_array_equal(pool._cache[i], expected.astype(np.float16), strict=True)
            sums += expected.sum(axis=0, dtype=np.float64)
            squares += np.square(expected, dtype=np.float64).sum(axis=0)
            count += len(expected)
        mean = sums / count
        std = np.sqrt(np.maximum(squares / count - mean**2, 1e-8))
        np.testing.assert_array_equal(pool.mean, mean.astype(np.float32), strict=True)
        np.testing.assert_array_equal(pool.std, std.astype(np.float32), strict=True)


@pytest.mark.parametrize("step", [0, 29999])
def test_matched_draws_and_targets(pools, monkeypatch, step):
    draws = []
    original = kt_session.Training.frames

    def observe(self, i, start, stop):
        draws.append((i, start, stop))
        return original(self, i, start, stop)

    monkeypatch.setattr(kt_session.Training, "frames", observe)
    signal_sampler, noise_sampler = pools.samplers()
    batch = signal_sampler.batch_at(step)
    fingerprint = sha256(batch.pop("x")).digest()
    control = noise_sampler.batch_at(step)
    assert len(draws) == 128 and draws[:64] == draws[64:]
    assert sha256(control.pop("x")).digest() != fingerprint
    for key in ("targets", "target_lengths", "step"):
        np.testing.assert_array_equal(control[key], batch[key], strict=True)


@pytest.mark.parametrize("case", [
    "missing", "extra", "held", "wrong_role", "changed_label", "source", "wrong_rows",
    "short", "overlap", "reverse", "reordered", "stale", "no_pin", "noise_count",
    "alias", "noise_duplicate", "noise_format",
])
def test_reject_before_any_packets(evidence, monkeypatch, case):
    sessions, pins, noise = evidence
    old = kt_session.roster_digest(pins)
    s = sessions[-1]
    if case == "missing":
        sessions, pins, noise = sessions[:-1], pins[:-1], noise[:-1]
    elif case == "extra":
        sessions += (s,)
    elif case in ("held", "wrong_role", "short", "overlap"):
        if case in ("held", "wrong_role"):
            s = replace(s, role="test" if case == "held" else "validation")
        elif case == "short":
            s = replace(s, n_samples=8063)
        else:
            prior = sessions[-2]
            delta = prior.origin_us + prior.n_samples * 500 - 1 - s.origin_us
            s = replace(s, origin_us=s.origin_us + delta, events=tuple((t + delta, c) for t, c in s.events))
        sessions = sessions[:-1] + (s,)
        pins = pins[:-1] + (replace(pins[-1], n_samples=s.n_samples, labels_sha256=kt_labels.digest(s)),)
    elif case == "changed_label":
        sessions = sessions[:-1] + (replace(s, events=s.events[:-1]),)
    elif case == "source":
        pins = pins[:-1] + (replace(pins[-1], source_sha256="a" * 64),)
    elif case == "wrong_rows":
        pins = pins[:-1] + (replace(pins[-1], n_samples=s.n_samples + 1),)
    elif case == "reverse":
        sessions, pins, noise = sessions[::-1], pins[::-1], noise[::-1]
    elif case == "reordered":
        pins = pins[::-1]
    elif case == "stale":
        pins = pins[:-1] + (replace(pins[-1], samples_sha256="b" * 64),)
    elif case == "no_pin":
        old = None
    elif case == "noise_count":
        noise = noise[:-1]
    elif case == "alias":
        noise = noise[:-1] + (pins[0].samples_sha256,)
    elif case == "noise_duplicate":
        noise = noise[:-1] + (noise[0],)
    elif case == "noise_format":
        noise = noise[:-1] + ("",)

    def forbidden(*args, **kwargs):
        pytest.fail("unexpected packet request")

    monkeypatch.setattr(kt_noise, "noise_samples", forbidden)
    pin = old if case in ("stale", "no_pin") else kt_session.roster_digest(pins)
    with pytest.raises(ValueError):
        kt_noise.paired(sessions, forbidden, roster=pins, expected_sha256=pin, noise_sha256=noise)


def test_corrupt_final_noise_tail_withholds_both(evidence, monkeypatch):
    last = evidence[0][-1]

    def corrupt(i, start, stop, channels, *, seed):
        rows = noise_samples(i, start, stop, channels, seed=seed)
        if i == 14 and stop == last.n_samples:
            rows[-1, 0] += 1
        return rows

    monkeypatch.setattr(kt_noise, "noise_samples", corrupt)
    with pytest.raises(ValueError, match="unverified"):
        build(evidence)
