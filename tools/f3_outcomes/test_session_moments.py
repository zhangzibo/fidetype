"""Generated P11-01 moments only, with the admission helper on synthetic metadata."""
from hashlib import sha256
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from session_moments import Moments, normalization


@pytest.fixture
def layers():
    path = Path(__file__).resolve().parents[2] / "experiments/2026-12-17-training-controls/controls.py"
    spec = importlib.util.spec_from_file_location("training_controls", path)
    controls = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(controls)
    users = [str(i) for i in range(108)]
    excluded = sorted(users, key=lambda u: sha256(b"fidetype-p11-01-2026-11-16" + u.encode()).digest())[:8]
    generic = sorted(set(users) - set(excluded))
    hidden = [dict(session=f"held-{u}-{i}", user=u) for u in excluded for i in range(8)]
    names = ["a", "a-"] + [f"s{i:04}" for i in range(1034)]
    rows = [dict(session=s, user=generic[i % 100], n_frames=413 + i % 3) for i, s in enumerate(names)]
    return controls.session_layers({"sessions": hidden + rows[::-1]},
                                   dict(generic_train=names, test_users=sorted(excluded)))


def sums(x):
    return x.sum(axis=0, dtype=np.float64), np.square(x, dtype=np.float64).sum(axis=0)


def test_original_prep_numeric_parity_and_role_isolation(layers):
    # Each short fixture fits in one original prep block.
    rng = np.random.default_rng(7)
    raw = {n: rng.normal(size=(n, 32, 12)).astype(np.float32) for n in (413, 414, 415)}
    for x in raw.values():
        x[:, 0, 0] = 1.00017  # non-float16 mean, zero variance
    data = {n: sums(x) for n, x in raw.items()}
    seen = []
    admitted = layers.copy()

    def read(name):
        if not seen:
            layers.clear()  # the checked roster must already be frozen
            layers["held"] = (0, 1)
        assert name in admitted
        seen.append(name)
        n = admitted[name][1] + 412
        return Moments(name, n, *data[n])

    mean, std, total = normalization(layers, read)
    assert seen == sorted(admitted, key=lambda s: Path(s + ".done.json"))
    assert seen[:2] == ["a-", "a"]
    # Independent cmd_index arithmetic in sorted marker order.
    s1 = np.zeros((32, 12))
    s2 = np.zeros_like(s1)
    count = 0
    for name in seen:
        n = 413 + admitted[name][0] % 3
        s1 += data[n][0]
        s2 += data[n][1]
        count += n
    expected = s1 / count
    assert total == count
    assert mean.dtype == std.dtype == np.float32 and mean.shape == std.shape == (32, 12)
    np.testing.assert_array_equal(mean, expected.astype(np.float32))
    np.testing.assert_array_equal(std, np.sqrt(np.maximum(s2 / count - expected**2, 1e-8)).astype(np.float32))
    assert std[0, 0] == np.float32(1e-4)
    assert mean[0, 0] != np.float16(raw[413][0, 0, 0])


def test_all_layers_before_any_reader(layers):
    last = next(reversed(layers))
    short = dict(list(layers.items())[:-1])
    cases = [dict(reversed(layers.items())), short, {**layers, "extra": (1036, 1)},
             {**short, "z/held": (1035, 1)}]
    for pair in [(1035, 0), (1035, True), (1035, 1.0), (1034, 1), (1035, 2**53), [1035, 1]]:
        cases.append({**layers, last: pair})
    for bad in cases:
        with pytest.raises(ValueError):
            normalization(bad, lambda _: pytest.fail("premature read"))


@pytest.mark.parametrize("fault", [
    "name", "count", "float_count", "dtype", "shape", "masked", "nan", "inf", "negative",
    "negative_variance", "tiny", "zero_square", "too_large", "overflow",
])
def test_bad_session_rejected_before_pooling(layers, fault):
    def read(name):
        n = layers[name][1] + 412
        s = np.zeros((32, 12))
        q = np.full_like(s, n)
        if fault == "name":
            return Moments("held", n, s, q)
        if fault == "count":
            return Moments(name, n - 412, s, q)
        if fault == "float_count":
            return Moments(name, float(n), s, q)
        if fault == "dtype":
            s = s.astype(np.float32)
        elif fault == "shape":
            q = q[:1]
        elif fault == "masked":
            q = np.ma.array(q)
        else:
            s[0, 0], q[0, 0] = {
                "nan": (np.nan, 1), "inf": (1, np.inf), "negative": (0, -1e-20),
                "negative_variance": (n, n - 1e-7), "tiny": (1e-10, 1e-26),
                "zero_square": (1e-200, 0), "too_large": (0, n * 1e6),
                "overflow": (0, np.finfo(float).max),
            }[fault]
        return Moments(name, n, s, q)

    with pytest.raises(ValueError):
        normalization(layers, read)


def test_roundoff_at_cauchy_bound_gets_registered_floor(layers):
    def read(name):
        n = layers[name][1] + 412
        s = np.full((32, 12), n, np.float64)
        return Moments(name, n, s, np.nextafter(s, 0.))

    stats = normalization(layers, read)
    assert np.all(stats.mean == 1) and np.all(stats.std == np.float32(1e-4))


@pytest.mark.parametrize("power", [1e-6, np.finfo(np.float32).max])
def test_float32_log_endpoints_and_one_ulp_margin(layers, power):
    endpoint = np.log(np.float32(power))
    step = np.spacing(endpoint)  # signed, outward at either endpoint

    def constant(value):
        x = np.full((32, 12), value, np.float64)

        def read(name):
            n = layers[name][1] + 412
            return Moments(name, n, n * x, n * np.square(x))

        return normalization(layers, read)

    for valid in (endpoint, endpoint + step):
        stats = constant(valid)
        assert np.all(stats.mean == valid) and np.all(stats.std == np.float32(1e-4))
    for invalid in (endpoint + step + step, -13.9 if endpoint < 0 else 88.9):
        with pytest.raises(ValueError, match="impossible log-power"):
            constant(invalid)
