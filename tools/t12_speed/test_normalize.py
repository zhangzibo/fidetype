"""Generated raw bins only. Public SDK metadata supplies the role windows."""
from itertools import groupby
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from tools.t12_speed import normalize, selection


@pytest.fixture(scope="module")
def plan():
    return selection.plan()


def raw(index):
    # Unequal weights, a silent channel, tiny SD and a large outgoing square.
    n = 1 + index % 5
    x = np.arange(n * 512, dtype=np.float32).reshape(n, 512)
    x = (x % 37) + (index % 11)
    x[:, 0] = 7
    x[:, 1] = (index % 2) * 1e-7
    x[:, 3] = 2 ** 21 + (index % 3) * .25
    if index % 31 == 0:
        x[:, 2] = 2 ** 34
    return x


def reference(current, window):
    # Historical prep.py arithmetic, independently indexed by session position.
    bins = sum(len(a) for a in window)
    mean = sum(a.astype(np.float64).sum(axis=0) for a in window) / bins
    second = sum((a.astype(np.float64) ** 2).sum(axis=0) for a in window) / bins
    sd = np.sqrt(np.maximum(second - mean ** 2, 0.0))
    sd[sd < 1e-6] = 1.0
    return np.clip((current - mean) / sd, -10, 10).astype(np.float16)


@pytest.mark.parametrize("role,targets,reads", [
    ("fit", 6460, 6460), ("selection", 480, 960), ("cal", 880, 1360),
])
def test_full_role_stream(plan, role, targets, reads):
    support = [r for r in plan if r.role in (role, role + "_history")]
    windows = [r for r in support if r.role == role]
    calls = 0
    buffer = np.empty((5, 512), np.float32)

    def read(unit):
        nonlocal calls
        row = support[calls]
        assert unit == row.unit
        x = raw(calls)
        buffer.fill(np.nan)
        buffer[:len(x)] = x
        calls += 1
        return unit, row.group, len(x), buffer[:len(x)]

    stream = normalize.iter_features(role, iter(windows), read=read)
    assert calls == 0
    emitted = 0
    for _, group in groupby(enumerate(support), key=lambda pair: pair[1].group):
        recent = []
        for j, (i, row) in enumerate(group):
            current = raw(i)
            if row.role == role:
                key, session, n, z = next(stream)
                assert (key, session, n) == (row.unit, row.group, len(current))
                assert z.dtype == np.float16 and z.shape == current.shape
                assert z.flags.owndata and not np.shares_memory(z, buffer)
                assert calls == i + 1 + max(0, 19 - j)
                history = [raw(i - j + k) for k in range(20)] if j < 20 else recent
                assert z.tobytes() == reference(current, history).tobytes()
                z.fill(np.nan)  # Normalized outputs cannot affect later statistics.
                emitted += 1
            recent = recent[-19:] + [current]
    assert next(stream, None) is None
    assert emitted == targets and calls == reads


def test_constant_history_floor_and_clipping(plan):
    windows = [r for r in plan if r.role == "selection"]
    first = windows[0]

    def read(h):
        x = np.zeros((2, 512), np.float32, order="F")
        x[1, :2] = [1e-6, 4e-6]
        if h == first.unit:
            x[0, :4] = [1, 6e-6, 30, -30]
        return h, first.group, 2, x

    _, _, _, z = next(normalize.iter_features("selection", windows, read=read))
    assert z[0, :4].tolist() == [1, 2, 10, -10]


@pytest.mark.parametrize("bad", ["late_order", "duplicate", "missing", "alias", "test", "holdout"])
def test_complete_role_before_read(plan, bad):
    windows = [r for r in plan if r.role == "fit"]
    if bad == "late_order":
        windows[-2:] = windows[-2:][::-1]
    elif bad == "duplicate":
        windows[-1] = windows[0]
    elif bad == "missing":
        windows.pop()
    elif bad == "alias":
        foreign = next(r.unit for r in plan if r.role == "cal")
        windows[-1] = windows[-1]._replace(history=(*windows[-1].history[:-1], foreign))
    role = bad if bad in ("test", "holdout") else "fit"
    with pytest.raises(ValueError):
        next(normalize.iter_features(role, windows, read=lambda _: pytest.fail("early read")))


@pytest.mark.parametrize("bad", ["missing", "unit", "group", "length", "bool", "empty", "width", "dtype",
                                 "masked", "nan", "inf"])
def test_bad_raw_history(plan, bad):
    windows = [r for r in plan if r.role == "cal"]
    first = windows[0]

    def read(h):
        assert h == first.history[0]
        if bad == "missing":
            return None
        x = np.zeros((1, 512), np.float32)
        if bad in ("nan", "inf"):
            x[0, -1] = float(bad)
        elif bad == "empty":
            x = x[:0]
        elif bad == "width":
            x = x[:, :-1]
        elif bad == "dtype":
            x = x.astype(np.float16)
        elif bad == "masked":
            x = np.ma.array(x)
        n = {"length": 2, "bool": True}.get(bad, len(x))
        return first.unit if bad == "unit" else h, "" if bad == "group" else first.group, n, x

    with pytest.raises(ValueError, match="raw"):
        next(normalize.iter_features("cal", windows, read=read))


def test_bad_current_target_is_not_yielded(plan):
    windows = [r for r in plan if r.role == "fit"]
    bad = windows[20].unit

    def read(h):
        return h, windows[0].group, 1, np.full((1, 512), np.nan if h == bad else 1, np.float32)

    stream = normalize.iter_features("fit", windows, read=read)
    for _ in range(20):
        next(stream)
    with pytest.raises(ValueError, match="raw"):
        next(stream)
