"""Generated signals and schedules only."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("covert", Path(__file__).with_name("run.py"))
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


def test_window_boundaries_and_alpha_sign():
    assert len(c.STARTS) == 56 and c.STARTS[27:29] == (280, 310)
    labels = list(c.LEFT + c.RIGHT) + list(map(str, range(54))) + [f"EXG{i}" for i in range(3, 7)]
    x = np.zeros((76800, 68))
    wave = np.sin(2 * np.pi * 10 * np.arange(76800) / 128)
    x[:, 5:10] = wave[:, None]
    x[:, 64] = wave
    x[290*128:310*128, :5] = 100
    a = c.features(x, labels)
    assert a.shape == (56, 41) and np.all(a[:, 0] > 0)
    np.testing.assert_allclose(a[:, 15], np.sqrt(.5), atol=1e-9)
    labels[:10] = c.RIGHT + c.LEFT
    np.testing.assert_allclose(c.features(x, labels)[:, 0], -a[:, 0])
    with pytest.raises(ValueError):
        c.features(x[:, :-1], labels)


def test_side_and_switch_are_required():
    z = dict(fs=128, conditionID=["NoVisuals1"], initAttention=["left"])
    with pytest.raises(ValueError):
        c.trials(z)
    z.update(initAttention=["right"], randomization=[dict(switch_times=290)])
    with pytest.raises(ValueError):
        c.trials(z)


def test_no_held_labels():
    rng = np.random.default_rng(3)
    data = rng.normal(size=(13, 2, 56, 41))
    y = rng.integers(2, size=(13, 2, 56))
    before = c.fold(data, y, 2)
    y[2] = 1 - y[2]
    np.testing.assert_array_equal(c.fold(data, y, 2), before)


def test_balanced_schedules_and_eye_control():
    d = np.zeros((13, 2, 56, 41))
    tie = c.evaluate(d)
    assert tie["p"] == 1 and tie["estimates"]["fixed"]["mean"] == .5
    d[:, 0, :28, 0] = d[:, 1, 28:, 0] = 1
    r = c.evaluate(d)
    assert r["passed"] and r["p"] == 1 / 8192 and r["windows"] == 1456
    d[..., 1] = d[..., 0]
    assert not c.evaluate(d)["passed"]
    d[0] = np.nan
    with pytest.raises(ValueError):
        c.evaluate(d)


def test_source_mismatch(tmp_path):
    for i in range(13):
        (tmp_path / f"{i}.mat").write_bytes(b"bad")
    with pytest.raises(ValueError):
        c.inventory(tmp_path, [(3, "md5:wrong")] * 13)


def test_complete_pairs_only():
    labels = list(c.LEFT + c.RIGHT) + list(map(str, range(54))) + [f"EXG{i}" for i in range(3, 7)]
    channels = [dict(Label=name) for name in labels]
    z = dict(fs=128, conditionID=["NoVisuals1", "NoVisuals2"], initAttention=["right", "left"],
             metadata=[dict(FileHeader=dict(Channels=channels))] * 2,
             randomization=[dict(switch_times=300)] * 2, data=[np.zeros((76800, 67))] * 2)
    with pytest.raises(ValueError):
        c.trials(z)
    assert c.trials(z, True) is None
    z["data"][1] = np.zeros((76800, 68))
    with pytest.raises(ValueError):
        c.trials(z, True)
    d = np.zeros((12, 2, 56, 41))
    with pytest.raises(ValueError):
        c.evaluate(d)
    with pytest.raises(ValueError):
        c.evaluate(d[:-1], True)
    d[:, 0, :28, 0] = d[:, 1, 28:, 0] = 1
    result = c.evaluate(d, True)
    assert result["p"] == 1 / 4096 and result["windows"] == 1344 and result["passed"]


def test_shared_reference_removes_only_p9():
    labels = list(c.LEFT + c.RIGHT) + list(map(str, range(53))) + [f"EXG{i}" for i in range(3, 7)]
    common = []
    def extract(extra):
        names = ["P9"] + labels if extra else labels
        channels = [dict(Label=name) for name in names]
        x = np.zeros((76800, len(names)))
        if extra:
            x[:, 0] = np.sin(np.arange(len(x)))
        return c.trials(dict(fs=128, conditionID=["NoVisuals1", "NoVisuals2"],
                             initAttention=["right", "left"], data=[x, x],
                             metadata=[dict(FileHeader=dict(Channels=channels))] * 2,
                             randomization=[dict(switch_times=300)] * 2), common=common)

    np.testing.assert_array_equal(extract(True), extract(False))
    c.verify_common(common + common[:2] * 11)
    with pytest.raises(ValueError):
        c.verify_common(common[:2] * 13)
    with pytest.raises(ValueError):
        c.verify_common(common[::-1][1:] + common[:2] * 11 + common[-1:])
