"""Generated checks only. Never invoke source() or open an EDF."""
from collections import Counter
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np
import pytest

M = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("run.py"))))


def test_schedule_and_amplitude():
    seconds = np.arange(65, 136)
    t = M.timing()
    starts = [65, 77, 89, 101, 113, 125]
    assert seconds[t["onset"]].tolist() == starts
    assert seconds[t["offset"]].tolist() == [s+6 for s in starts]
    on = [i for s in starts for i in range(s, s+6)]
    assert seconds[t["exposed"]].tolist() == on
    assert np.all(sum(t[k].astype(int) for k in ("onset", "later", "offset", "other")) == 1)
    for shape in M.SHAPES:
        x = M.addition(shape, 100).reshape(136, 256, 32)
        assert np.nonzero(np.any(x != 0, axis=(1, 2)))[0].tolist() == on
        for b, start in enumerate(starts):
            j = (8 - 7*b) % 32
            assert x[start, 0, j] == pytest.approx(100)
            assert x[start+1, 0, j] == pytest.approx(100 if shape == "steady" else 0)
            assert x[start, 1, j] == pytest.approx(100*np.cos(2*np.pi*60/256)
                                                   * (1 if shape == "steady" else np.cos(np.pi/512)**2))


def test_pairing_and_boundaries():
    a = np.array([False, False, True, True, False])
    b = np.array([False, True, False, True, False])
    p = M.pair(a, b)
    assert p == dict(neither=2, mixed_only=1, untouched_only=1, both=1)
    assert M.misses(p) == (2, 3)
    assert M.describe(p)["missed"] == 3
    out = {}
    M.record(out, np.tile(a, (71, 1)), np.tile(b, (71, 1)), np.tile([1, 1.1, 9.9, 10, 11], (71, 1)))
    assert out["onset_low"]["neither"] == 6
    assert out["later_middle"]["untouched_only"] == 30
    assert out["later_high"]["both"] == 30
    assert out["other"] == dict(flagged=58, total=145)
    assert M.misses(Counter(both=1)) == (0, 0)


def arm(missed):
    row = dict(later_high=Counter(neither=missed, mixed_only=20-missed),
               later_low=Counter(neither=1), exposed_low=Counter(neither=1),
               offset=Counter(), other=Counter())
    return dict(all=Counter(), conditions=dict(example=row))


def test_decision_and_vetoes():
    def decision(b):
        return M.choose({0.5: arm(8), 0.25: b})["recommend"]

    assert decision(arm(6)) == .25
    assert decision(arm(7)) == .5
    for key in ("offset", "other"):
        b = arm(6)
        b["conditions"]["example"][key]["flagged"] = 1
        assert decision(b) == .5
    b = arm(6)
    b["all"]["flagged"] = 1
    assert decision(b) == .5
    b = arm(6)
    b["conditions"]["example"]["exposed_low"] = Counter(mixed_only=1)
    assert decision(b) == .5
    b = arm(6)
    b["conditions"]["example"]["later_high"] = Counter(both=20)
    assert decision(b) == .5


def test_generated_filter_path():
    x = np.random.default_rng(15).normal(size=(136*256, 32))
    y, flags = M.evaluate(x)
    expected = M.pipeline()
    expected.run(x)
    np.testing.assert_array_equal(flags, [r.line_residual for r in expected.flags()[65:]])
    added = M.addition("varying", 20)
    z, _ = M.evaluate(x + added)
    rms = M.rms_delta(y, z, added)
    assert rms.shape == (71, 32)
    z[0, 0] += 1
    with pytest.raises(ValueError):
        M.rms_delta(y, z, added)


def test_aggregate_with_fake_front_end(monkeypatch):
    # One synthetic sample per second. The real filters are tested separately.
    g = M.run.__globals__
    monkeypatch.setitem(g, "FS", 1)
    monkeypatch.setitem(g, "addition", lambda *_: np.ones((136, 32)))
    monkeypatch.setitem(g, "evaluate", lambda x: (x, x[65:] * .25))
    monkeypatch.setitem(g, "rms_delta", lambda *_: np.full((71, 32), 10.))
    x = np.zeros((136, 32))
    out = M.run([x]*13)
    for cut, group in out["thresholds"].items():
        assert group["matched"] == dict(flagged=0, total=36*32*13)
        for row in group["conditions"].values():
            p = row["exposed_high"]
            assert p["paired_total"] == 36*32*13
            assert p["paired_missed"] == (0 if cut == .25 else 36*32*13)
    assert not out["decision"]["support"]
    with pytest.raises(ValueError):
        M.run([x]*12)
