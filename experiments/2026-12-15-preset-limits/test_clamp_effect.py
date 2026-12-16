"""Generated inputs only. No imports from historical experiments or recording readers."""

import json

import numpy as np
import pytest

import clamp_effect as ce


@pytest.mark.parametrize("fs,hz", [(125, 50), (250, 60)])
def test_paired_counts_and_independent_replay(fs, hz):
    x = ce.generated(fs)
    original = x.copy()
    x.flags.writeable = False
    result = ce.measure(x, fs=fs, line_hz=hz)
    assert np.array_equal(x, original)
    assert result["channel_blocks"] == 15
    assert result["channel_samples"] == 15 * fs
    assert result["discarded_tail_frames"] == 0
    assert json.loads(json.dumps(result, allow_nan=False)) == result

    # Replay the complete file independently, with no clamp. Compute expected clipping
    # without the harness's sample mask or its downstream flag stage.
    raw = ce.preset("eeg-consumer", fs, 3, line_hz=hz, z_clip=None).run(x)[65 * fs:]
    expected = int((np.abs(raw) > 5).sum())
    assert expected > 0 and result["changed_samples"] == expected
    assert result["changed_without_input_flag"] == expected
    values = raw.reshape(5, fs, 3)
    counts = [(sign * values >= 5).sum(axis=1) for sign in (1, -1)]
    over = [n >= 0.05 * fs for n in counts]
    n_samples = sum(int(n[m].sum()) for n, m in zip(counts, over))
    n_blocks = int((over[0] | over[1]).sum())
    assert 0 < n_samples < expected
    assert n_blocks == 3
    assert result["changed_without_output_extreme"] == expected - n_samples
    p = result["paired"]
    assert p["output_clipped"]["on_only"] == n_blocks
    assert p["output_extreme_samples"]["on_only"] == n_samples
    assert p["limit_contact_samples"]["on_only"] == expected
    for name, cells in p.items():
        assert sum(cells.values()) == (15 * fs if name.endswith("_samples") else 15)
        assert cells["both"] == cells["off_only"] == 0
        if name.startswith("input_"):
            assert cells["neither"] == 15


def test_warmup_and_tail_excluded_and_no_change_on_flat_channels():
    x = np.zeros((66 * 125 + 124, 2))
    x[:125] = 300
    x[66 * 125:] = 900
    result = ce.measure(x, fs=125, line_hz=50)
    assert result["discarded_tail_frames"] == 124
    assert result["channel_blocks"] == 2 and result["channel_samples"] == 250
    assert result["changed_samples"] == 0
    assert result["paired"]["input_flat"]["both"] == 2
    assert result["paired"]["output_clipped"]["neither"] == 2


def test_flagged_channel_does_not_mask_its_neighbour():
    x = ce.generated(125)
    x[65 * 125:, 2] = 0
    x[67 * 125:67 * 125 + 20, 1] = 500
    result = ce.measure(x, fs=125, line_hz=50)
    assert result["paired"]["input_clipped"]["both"] == 1
    assert result["paired"]["input_flat"]["both"] == 5
    assert 0 < result["changed_without_input_flag"] < result["changed_samples"]


def test_exact_limit_is_not_a_change_and_extrema_use_separate_five_percent_rules():
    y = np.zeros((100, 2))
    y[:, 0] = np.linspace(-1, 1, 100)
    y[:5, 0] = 5
    y[5:9, 0] = -5
    observer = ce.ArtifactFlags(line_hz=None).setup(100, 2)
    observer.reset()
    clipped, mask = ce._downstream(y, observer, 0)
    assert clipped.tolist() == [True, False]
    assert np.array_equal(mask[:, 0], np.arange(100) < 5)
    assert not mask[:, 1].any()
    assert np.array_equal(np.clip(y, -5, 5), y)


@pytest.mark.parametrize("fs,hz,x", [
    (125, 50, np.zeros((66 * 125 - 1, 1))), (125, 50, np.zeros(9000)),
    (125, 50, np.zeros((9000, 0))), (125, 50, np.full((9000, 1), np.nan)),
    (125, 50, np.zeros((9000, 1), dtype=complex)), (100, 50, np.zeros((9000, 1))),
    (125, 55, np.zeros((9000, 1))), (True, 50, np.zeros((9000, 1))),
])
def test_reject_invalid_inputs(fs, hz, x):
    with pytest.raises(ValueError):
        ce.measure(x, fs=fs, line_hz=hz)


@pytest.mark.parametrize("fault", ["state", "output", "interval"])
def test_alignment_fails_closed(monkeypatch, fault):
    off, on = ce._pair(125, 3, 50)
    original = on.process

    def broken(x):
        y = original(x)
        if fault == "state":
            on.stages[-1].q[0, 0] += 1
        elif fault == "output":
            y[0, 0] += 1
        else:
            on.flags()
        return y

    monkeypatch.setattr(on, "process", broken)
    monkeypatch.setattr(ce, "_pair", lambda *_: (off, on))
    with pytest.raises(RuntimeError):
        ce.measure(ce.generated(125), fs=125, line_hz=50)
