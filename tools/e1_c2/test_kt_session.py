"""Generated arrays only. The batch oracle has no dependency on streaming power."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from tools.causal_emg.test_kt_power import oracle
    from tools.e1_c2 import kt_labels as labels, kt_session as kt
finally:
    sys.path.pop(0)


def fixture():
    sources = ("b" * 64, "a" * 64)
    rng = np.random.default_rng(123)
    signals = {src: rng.normal(size=(n, 32)).astype("<f4")
               for src, n in zip(sources, (271, 144))}
    signals[sources[1]] *= 5
    sessions = []
    pins = []
    reads = []
    for i, (src, x) in enumerate(signals.items()):
        x[:, 0] = 1  # constant channel exercises variance floor
        origin = (i + 1) * 1_000_000
        events = ((origin, "a"), (origin + 32_500, ("a", "A")[i]))
        s = labels.Session(src, "train", "typed-key-down", 2000, origin, len(x), events)
        sessions.append(s)
        pins.append(kt.Pin(src, len(x), labels.digest(s), sha256(x.tobytes()).hexdigest()))

    def packets(src):
        reads.append(src)
        x = signals[src]
        for start, stop in zip((0, 1, 63, 66), (1, 63, 66, len(x))):
            part = x[start:stop].copy()
            yield src, start, part
            part.fill(np.nan)

    return tuple(sessions), tuple(pins), signals, packets, reads


@pytest.mark.parametrize("block", [13105, 4])
def test_pooled_batch_parity_reset_and_targets(block, monkeypatch):
    assert kt._BLOCK == (262_144 - 64) // 20 + 1
    monkeypatch.setattr(kt, "_BLOCK", block)  # also exercise partial and full flushes cheaply
    sessions, pins, signals, packets, reads = fixture()
    out = kt.prepare(sessions, packets, roster=pins, expected_sha256=kt.roster_digest(pins))
    assert reads == list(signals)
    expected = [oracle(x) for x in signals.values()]
    assert out.lengths == (11, 5)
    mean = sum(f.sum(axis=0, dtype=np.float64) for f in expected) / 16
    square = sum(np.square(f, dtype=np.float64).sum(axis=0) for f in expected) / 16
    std = np.sqrt(np.maximum(square - mean**2, 1e-8)).astype(np.float32)
    mean = mean.astype(np.float32)
    assert not np.array_equal(mean, np.concatenate(expected).astype(np.float16).mean(axis=0, dtype=np.float32))
    np.testing.assert_array_equal(out.mean, mean, strict=True)
    np.testing.assert_array_equal(out.std, std, strict=True)
    assert not out.mean.flags.writeable and not out.std.flags.writeable
    assert np.all(out.std[0] == np.float32(1e-4))
    for i, f in enumerate(expected):
        normalized = (f.astype(np.float16).astype(np.float32) - mean) / std
        np.testing.assert_array_equal(out.frames(i, 0, len(f)), normalized, strict=True)
        out.frames(i, 0, 2).fill(0)
        np.testing.assert_array_equal(out.frames(i, 1, 4), normalized[1:4])
    assert out.targets(0, 0, 3) == (66, 66)
    assert out.targets(1, 0, 2) == (66, 34)
    assert out.targets(1, 2, 5) == ()
    with pytest.raises(ValueError, match="CTC"):
        out.targets(0, 0, 2)
    for fn in (out.frames, out.targets):
        for bounds in ((-1, 0, 1), (True, 0, 1), (1, 0, 6), (2, 0, 2), (0, 1, 1)):
            with pytest.raises(ValueError):
                fn(*bounds)


@pytest.mark.parametrize("case", [
    "order", "omission", "all_reordered", "subset", "repin", "stale", "missing", "identity", "length",
    "held", "clock", "events", "duplicate", "alias", "bad_pin", "empty",
])
def test_preflight_before_any_read(case):
    sessions, pins, _, packets, reads = fixture()
    a, b = sessions
    p, q = pins
    original = kt.roster_digest(pins)
    if case == "order":
        sessions = b, a
    elif case == "omission":
        sessions = (a,)
    elif case == "all_reordered":
        sessions, pins = (b, a), (q, p)
    elif case == "subset":
        sessions, pins = (a,), (p,)
    elif case == "repin":
        pins = p, replace(q, samples_sha256="f" * 64)
    elif case in ("stale", "missing"):
        original = None if case == "missing" else "0" * 64
    elif case == "identity":
        pins = p, replace(q, source_sha256="c" * 64)
    elif case == "length":
        pins = p, replace(q, n_samples=q.n_samples + 1)
    elif case == "held":
        held = replace(b, role="test")
        sessions, pins = (a, held), (p, replace(q, labels_sha256=labels.digest(held)))
    elif case == "clock":
        sessions = a, replace(b, origin_us=b.origin_us - 1)
    elif case == "events":
        sessions = a, replace(b, events=b.events[:-1])
    elif case == "duplicate":
        sessions, pins = (a, a), (p, p)
    elif case == "alias":
        pins = p, replace(q, samples_sha256=p.samples_sha256)
    elif case == "bad_pin":
        pins = p, replace(q, samples_sha256="")
    elif case == "empty":
        sessions = pins = ()
    if case not in ("all_reordered", "subset", "repin", "stale", "missing"):
        original = kt.roster_digest(pins)
    with pytest.raises(ValueError):
        kt.prepare(sessions, packets, roster=pins, expected_sha256=original)
    assert reads == []


@pytest.mark.parametrize("case", ["source", "gap", "short", "extra", "tail", "swap", "nan", "type", "reader"])
def test_stream_faults_withhold_session_set(case):
    sessions, pins, signals, _, reads = fixture()

    def corrupt(src):
        reads.append(src)
        x = signals[src]
        if case == "reader":
            raise RuntimeError(src)
        if case == "tail":
            x[-1, -1] += 1  # outside the last complete feature window
        if case == "nan":
            x[0, 0] = np.nan
        if case == "swap":
            x = x[::-1]
        if case == "type":
            x = x.astype(np.float64)
        if case == "extra":
            x = np.concatenate((x, x[:1]))
        yield (pins[1].source_sha256 if case == "source" else src,
               int(case == "gap"), x[:-1] if case in ("short", "gap") else x)

    with pytest.raises(ValueError) as exc:
        kt.prepare(sessions, corrupt, roster=pins, expected_sha256=kt.roster_digest(pins))
    assert reads == [pins[0].source_sha256]
    assert reads[0] not in str(exc.value) and exc.value.__context__ is None
