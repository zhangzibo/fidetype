"""Generated signals only."""
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np

C = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("check.py"))))


def test_screen_and_no_qualifying_stop():
    x = np.zeros((C.START + 20 * C.FS + 2, 3))
    x[:C.START, 0] = 500
    x[-1, 0] = 500
    x[C.START, 1] = 200
    assert C.run(lambda: [x])["remaining"]["large"] == 1
    x[C.START + C.FS, :2] = 400
    assert C.severity(x) == dict(heavy=True, seconds=20, large=2, multi=1, extreme=1)


def test_car_transfer():
    x = np.zeros((C.START + 10 * C.FS, 3))
    x[C.START, 0] = 360
    delta, below, crossed = C.car_check(x, x, x-x.mean(axis=1, keepdims=True))
    assert below == crossed == 2
    np.testing.assert_array_equal(delta, [120, 120])


def test_paired():
    rng = np.random.default_rng(7)
    x = rng.normal(size=(C.START + C.FS * 10, 4))
    x[C.START, 0] = 500
    y = rng.normal(size=x.shape)
    report = C.run(lambda: [x, y])
    for group in ("high", "remaining"):
        assert report[group]["files"] == 1
        for arm in C.ARMS:
            assert report[group]["metrics"][arm]["values"] == C.FS * 10 * 4
    assert report["high"]["metrics"]["reference"]["eligible"] == 3
    assert report["remaining"]["metrics"]["reference"]["median_change_uv"] is None
