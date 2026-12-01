"""Tests of fidetype.signal: causal streaming stages, sensor presets and the live-source wrapper. CPU only."""

from __future__ import annotations

import numpy as np
import pytest

from fidetype import signal as S
from fidetype.signal import filters as F

RNG = np.random.default_rng(7)


def _sig(n: int, c: int, fs: float, line: float = 50.0, dc: float = 300.0, seed: int = 0) -> np.ndarray:
    r = np.random.default_rng(seed)
    t = np.arange(n)[:, None] / fs
    x = r.standard_normal((n, c)) * 10.0 + dc + 20.0 * np.sin(2 * np.pi * line * t + np.arange(c))
    return x + 5.0 * np.sin(2 * np.pi * 7.0 * t)


def _chunked(stage_or_pipe, x: np.ndarray, sizes) -> np.ndarray:
    stage_or_pipe.reset()
    out, i, k = [], 0, 0
    while i < x.shape[0]:
        m = sizes[k % len(sizes)]
        k += 1
        out.append(stage_or_pipe.process(x[i:i + m]))
        i += m
    return np.concatenate(out) if out else np.zeros((0, x.shape[1]))


SPLITS = [[1], [7, 0, 13, 1, 250], [64], [999, 3]]


# --- filter design -----------------------------------------------------------------------------------


@pytest.mark.parametrize("order", [1, 2, 3, 4, 8])
@pytest.mark.parametrize("kind,cut,fs", [("lowpass", 450.0, 2000.0), ("highpass", 20.0, 2000.0),
                                         ("highpass", 0.5, 1000.0), ("lowpass", 45.0, 256.0)])
def test_butterworth_matches_scipy(order, kind, cut, fs):
    sp = pytest.importorskip("scipy.signal")
    ours = F.butter_sos(order, cut, fs, kind)
    ref = sp.butter(order, cut, kind, fs=fs, output="sos")
    f = np.linspace(0.05, fs / 2 - 0.05, 400)
    _, h = sp.sosfreqz(ref, worN=f, fs=fs)
    np.testing.assert_allclose(np.abs(F.sos_response(ours, f, fs)), np.abs(h), atol=1e-9)


def test_notch_matches_scipy_and_steady_state():
    sp = pytest.importorskip("scipy.signal")
    b, a = sp.iirnotch(60.0, 30.0, fs=2000.0)
    np.testing.assert_allclose(F.notch_sos(60.0, 30.0, 2000.0)[0], np.r_[b, a], atol=1e-12)
    sos = F.butter_sos(4, 20.0, 2000.0, "highpass")
    x0 = np.array([1.0, -3.0, 100.0])
    np.testing.assert_allclose(F.sos_steady_state(sos, x0), sp.sosfilt_zi(sos)[:, :, None] * x0, atol=1e-9)


def test_numpy_path_equals_scipy_path():
    pytest.importorskip("scipy.signal")
    sos = np.concatenate([F.butter_sos(4, 20.0, 2000.0, "highpass"), F.notch_sos(50.0, 30.0, 2000.0)])
    x = RNG.standard_normal((300, 3))
    zi = F.sos_steady_state(sos, x[0])
    y1, z1 = F.sosfilt(sos, x, zi, use_scipy=False)
    y2, z2 = F.sosfilt(sos, x, zi, use_scipy=True)
    np.testing.assert_allclose(y1, y2, atol=1e-10)
    np.testing.assert_allclose(z1, z2, atol=1e-10)


def test_design_rejects_bad_cutoffs():
    with pytest.raises(ValueError):
        F.butter_sos(4, 600.0, 1000.0)
    with pytest.raises(ValueError):
        F.notch_sos(0.0, 30.0, 1000.0)


# --- chunked == offline ---------------------------------------------------------------------------------


def _stages():
    return [
        ("bandpass", S.BandPass(20.0, 450.0, order_high=8), 2000.0, 4),
        ("bandpass-numpy", S.BandPass(20.0, 450.0, use_scipy=False), 2000.0, 2),
        ("highpass", S.HighPass(0.5), 250.0, 3),
        ("lowpass-zero-init", S.LowPass(45.0, init="zero"), 250.0, 3),
        ("notch", S.Notch(50.0, harmonics=9), 2000.0, 4),
        ("car", S.CommonAverage(), 1000.0, 8),
        ("car-ref", S.CommonAverage(ref=[0, 2]), 1000.0, 4),
        ("bipolar", S.Bipolar([(0, 1), (2, 3)]), 1000.0, 4),
        ("rectify", S.Rectify(), 2000.0, 2),
        ("envelope", S.Envelope(0.02), 2000.0, 3),
        ("zscore", S.RunningZScore(warmup_s=0.2, forget_s=1.0, step_s=0.01, clip=4.0), 1000.0, 3),
        ("zscore-fixed", S.RunningZScore(warmup_s=0.3, forget_s=None), 1000.0, 3),
        ("flags", S.ArtifactFlags(block_s=0.1), 1000.0, 3),
        ("resample-down", S.Resample(100.0), 1000.0, 3),
        ("resample-ratio", S.Resample(100.0), 256.0, 2),
        ("resample-up", S.Resample(500.0), 200.0, 2),
    ]


@pytest.mark.parametrize("name,stage,fs,c", _stages(), ids=[s[0] for s in _stages()])
def test_every_stage_chunked_equals_offline(name, stage, fs, c):
    x = _sig(1500, c, fs)
    stage.setup(fs, c)
    ref = stage.run(x)
    for sizes in SPLITS:
        got = _chunked(stage, x, sizes)
        assert got.shape == ref.shape
        np.testing.assert_allclose(got, ref, rtol=1e-9, atol=1e-9)


def _presets():
    return [
        ("wrist-semg", 2000.0, 16, {}),
        ("wrist-semg", 2000.0, 4, {"envelope": True, "line_hz": 60.0}),
        ("wrist-semg", 500.0, 8, {}),
        ("hd-emg", 2000.0, 64, {}),
        ("eeg-consumer", 256.0, 4, {}),
        ("eeg-consumer", 250.0, 8, {"line_hz": 60.0, "fs_out": 100.0}),
        ("eeg-research", 1000.0, 32, {}),
        ("meg", 1000.0, 10, {}),
        ("intracortical", 50.0, 20, {}),
    ]


@pytest.mark.parametrize("name,fs,c,kw", _presets(), ids=[f"{p[0]}-{p[1]:g}-{p[2]}" for p in _presets()])
def test_every_preset_chunked_equals_offline(name, fs, c, kw):
    pipe = S.preset(name, fs, c, warmup_s=0.5, **kw)
    x = _sig(int(fs * 2) + 37, c, fs, line=kw.get("line_hz", 50.0))
    ref = pipe.run(x)
    ref_flags = [r.as_dict() for r in pipe.flags()]
    assert ref.shape[1] == pipe.channels_out and np.isfinite(ref).all()
    for sizes in SPLITS:
        got = _chunked(pipe, x, sizes)
        np.testing.assert_allclose(got, ref, rtol=1e-9, atol=1e-9)
        assert [r.as_dict() for r in pipe.flags()] == ref_flags


def test_stages_are_causal():
    pipe = S.preset("meg", 1000.0, 3, warmup_s=0.2)
    x = _sig(3000, 3, 1000.0)
    y = pipe.run(x)
    x2 = x.copy()
    x2[2000:] = RNG.standard_normal((1000, 3)) * 1e4
    y2 = pipe.run(x2)
    k = 2000 * 100 // 1000  # output rows that use only inputs before 2000
    np.testing.assert_array_equal(y[:k], y2[:k])
    assert not np.allclose(y[k + 5:], y2[k + 5:])


# --- what each stage does ------------------------------------------------------------------------------


def test_notch_removes_line_and_harmonics_and_keeps_the_rest():
    fs = 2000.0
    t = np.arange(int(fs * 4)) / fs
    x = (np.sin(2 * np.pi * 50 * t) + np.sin(2 * np.pi * 150 * t) + np.sin(2 * np.pi * 80 * t))[:, None]
    st = S.Notch(50.0, 30.0, harmonics=3)
    y = st.run(x, fs)[int(fs):]  # after the start transient
    spec = np.abs(np.fft.rfft(y[:, 0])) / len(y) * 2
    f = np.fft.rfftfreq(len(y), 1 / fs)
    amp = {h: spec[np.argmin(np.abs(f - h))] for h in (50, 80, 150)}
    assert amp[50] < 0.02 and amp[150] < 0.02 and amp[80] > 0.95
    assert st.describe()["freqs_hz"] == [50.0, 100.0, 150.0]


def test_bandpass_lowers_too_high_cutoff_and_notes_it():
    pipe = S.preset("wrist-semg", 500.0, 8)
    bp = next(s for s in pipe.stages if isinstance(s, S.BandPass))
    assert bp.high_used == pytest.approx(225.0)
    assert any("lowered" in n for n in pipe.notes)


def test_high_pass_start_has_no_dc_transient():
    x = np.full((500, 2), 5000.0) + RNG.standard_normal((500, 2))
    y = S.HighPass(0.5).run(x, 250.0)
    assert np.abs(y).max() < 20.0  # starting from the first sample's steady state: no 5000 uV step


def test_zscore_warmup_then_unit_scale_and_clip():
    fs = 100.0
    x = RNG.standard_normal((6000, 2)) * [3.0, 0.01] + [10.0, -2.0]
    z = S.RunningZScore(warmup_s=10.0, forget_s=30.0).run(x, fs)
    assert z[0].tolist() == [0.0, 0.0]  # one sample: zero deviation
    tail = z[3000:]
    np.testing.assert_allclose(tail.mean(0), 0.0, atol=0.1)
    np.testing.assert_allclose(tail.std(0), 1.0, atol=0.1)
    zc = S.RunningZScore(warmup_s=1.0, clip=0.5).run(x, fs)
    assert np.abs(zc).max() <= 0.5
    flat = S.RunningZScore(warmup_s=1.0).run(np.full((300, 1), 4.0), fs)
    assert np.isfinite(flat).all() and np.abs(flat).max() == 0.0


def test_envelope_of_a_burst():
    fs = 2000.0
    x = np.zeros((4000, 1))
    x[2000:2400, 0] = np.sin(2 * np.pi * 100 * np.arange(400) / fs) * 2.0
    e = S.Envelope(0.02).run(x, fs)[:, 0]
    assert e[:2000].max() == 0.0
    assert e[2100:2400].mean() == pytest.approx(2.0 / np.sqrt(2.0), rel=0.05)
    assert e[2500:].max() == 0.0


def test_car_and_bipolar():
    x = np.array([[1.0, 2.0, 3.0, 6.0]])
    np.testing.assert_allclose(S.CommonAverage().run(x, 100.0), [[-2.0, -1.0, 0.0, 3.0]])
    np.testing.assert_allclose(S.CommonAverage(ref=[0, 1]).run(x, 100.0), [[-0.5, 0.5, 1.5, 4.5]])
    bp = S.Bipolar([(1, 0), (3, 2)])
    np.testing.assert_allclose(bp.run(x, 100.0), [[1.0, 3.0]])
    assert bp.channels_out == 2
    with pytest.raises(ValueError):
        S.Bipolar([(0, 9)]).setup(100.0, 4)


def test_artifact_flags():
    fs = 1000.0
    n = 3000
    t = np.arange(n) / fs
    x = RNG.standard_normal((n, 4))
    x[:, 1] = 0.0  # flat
    x[:, 2] = np.clip(x[:, 2] * 50, -30, 30)  # clipped at the rail
    x[:, 3] += 20 * np.sin(2 * np.pi * 60 * t)  # line noise (60 Hz)
    st = S.ArtifactFlags(block_s=1.0, line_hz=60.0)
    y = st.run(x, fs)
    np.testing.assert_array_equal(y, x)  # data pass through
    reps = st.drain()
    assert len(reps) == 3 and [r.start for r in reps] == [0, 1000, 2000]
    for r in reps:
        assert r.flat.tolist() == [False, True, False, False]
        assert r.clipped.tolist() == [False, False, True, False]
        assert r.line_noisy.tolist() == [False, False, False, True]
        assert r.any
    assert st.drain() == []
    railed = S.ArtifactFlags(block_s=1.0, clip_level=29.0).run(x, fs)
    assert railed.shape == x.shape


def test_resample_keeps_frequency_and_reports_delay():
    fs = 1000.0
    t = np.arange(int(fs * 3)) / fs
    x = np.sin(2 * np.pi * 7.0 * t)[:, None]
    st = S.Resample(100.0)
    y = st.run(x, fs)
    assert st.fs_out == 100.0 and y.shape == (300, 1)
    seg = y[100:, 0]
    f = np.fft.rfftfreq(len(seg), 1 / 100.0)
    assert f[np.argmax(np.abs(np.fft.rfft(seg)))] == pytest.approx(7.0, abs=0.5)
    assert np.abs(seg).max() == pytest.approx(1.0, abs=0.05)
    assert st.delay_s > 0
    st2 = S.Resample(100.0).setup(256.0, 1)
    assert (st2.L, st2.M) == (25, 64) and st2.fs_out == pytest.approx(100.0)


def test_pipeline_describe_and_src_index():
    pipe = S.preset("meg", 1000.0, 4)
    d = pipe.describe()
    assert d["causal"] and d["fs_out"] == 100.0 and d["channels_out"] == 4
    assert [s["stage"] for s in d["stages"]] == ["flags", "notch", "bandpass", "resample", "zscore"]
    assert any("preprocess.py" in n for n in d["notes"])
    assert pipe.src_index(3) == 30
    assert pipe.delay_s > 0


def test_preset_registry_and_sources():
    assert S.list_presets() == ["wrist-semg", "hd-emg", "eeg-consumer", "eeg-research", "meg", "intracortical"]
    assert set(S.PRESET_SOURCES) == set(S.PRESETS)
    with pytest.raises(KeyError, match="unknown preset"):
        S.preset("ecog", 1000.0, 4)
    ic = S.preset("intracortical", 50.0, 512)
    assert [s.name for s in ic.stages] == ["zscore"] and ic.stages[0].clip == 10.0
    hd = S.preset("hd-emg", 2000.0, 64)
    assert "car" in [s.name for s in hd.stages]
    ws = S.preset("wrist-semg", 2000.0, 16)
    notch = next(s for s in ws.stages if isinstance(s, S.Notch))
    assert notch.freqs == [50.0 * k for k in range(1, 9)]  # 450 Hz is the band edge: not notched
    eeg = S.preset("eeg-consumer", 250.0, 8, line_hz=60.0)
    assert next(s for s in eeg.stages if isinstance(s, S.Notch)).freqs == [60.0]  # 120 Hz is too near Nyquist


def test_preset_for_profile():
    assert S.preset_for_profile("muse-2").name == "eeg-consumer"
    assert S.preset_for_profile("gforce-pro").name == "wrist-semg"
    assert S.preset_for_profile("freeeeg32").name == "eeg-research"
    with pytest.raises(ValueError, match="pass fs and channels"):
        S.preset_for_profile("brainproducts-lsl")
    p = S.preset_for_profile("brainproducts-lsl", fs=500.0, channels=32)
    assert p.name == "eeg-research" and p.fs == 500.0
    with pytest.raises(ValueError, match="no preset for modality"):
        S.preset_for_profile("mendi", fs=10.0, channels=2)


# --- live path -----------------------------------------------------------------------------------------


def _drain(src):
    xs, ts, mks = [], [], []
    src.start()
    while True:
        ch = src.poll(0.0)
        if ch is None:
            break
        xs.append(ch.samples)
        ts.append(ch.times)
        mks += ch.markers
    src.close()
    return np.concatenate(xs), np.concatenate(ts), mks


def test_processed_array_source_equals_offline():
    from fidetype.live.sources import ArraySource

    fs = 1000.0
    x = _sig(2500, 3, fs).astype(np.float32)
    pipe = S.preset("eeg-research", fs, 3, warmup_s=0.5, fs_out=100.0)
    ref = pipe.run(x.astype(np.float64)).astype(np.float32)
    src = S.ProcessedSource(ArraySource(x, fs, markers=[(10.5, "keypress")], speed=0, chunk_s=0.033, t0=10.0), pipe)
    assert src.info["sample_rate"] == 100.0 and src.info["channels"] == 3
    assert src.info["signal_pipeline"]["pipeline"] == "eeg-research"
    y, t, mks = _drain(src)
    np.testing.assert_allclose(y, ref, rtol=1e-6, atol=1e-6)
    assert mks == [(10.5, "keypress")]
    # Output n has the time of input sample floor(n * 10): the source clock is kept.
    np.testing.assert_allclose(t, 10.0 + np.arange(len(y)) * 10 / fs)
    assert len(src.flag_reports) == 2


def test_processed_source_resets_after_a_gap():
    from fidetype.live.sources import ArraySource

    fs = 250.0
    x = _sig(1000, 2, fs).astype(np.float32)
    pipe = S.preset("eeg-consumer", fs, 2, warmup_s=0.5, flags=False)
    src = S.ProcessedSource(ArraySource(x, fs, speed=0, chunk_s=0.1, gaps=[(500, 10)]), pipe)
    y, _, _ = _drain(src)
    expect = np.concatenate([pipe.run(x[:500].astype(np.float64)), pipe.run(x[500:].astype(np.float64))])
    np.testing.assert_allclose(y, expect.astype(np.float32), rtol=1e-6, atol=1e-6)


def test_processed_source_refuses_a_mismatched_pipeline():
    from fidetype.live.sources import ArraySource

    with pytest.raises(ValueError, match="pipeline is for"):
        S.ProcessedSource(ArraySource(np.zeros((10, 4), np.float32), 250.0), S.preset("eeg-consumer", 256.0, 4))


def test_open_processed_brainflow_fake_board():
    from fidetype.adapters import brainflow_bridge as B

    board = B.FakeBoard(n_eeg=16, srate=250.0)
    src = S.open_processed("brainflow-synthetic", board=board, descr=board.descr, board_id=-1, poll_s=0.01,
                           preset_options={"warmup_s": 0.2})
    assert src.pipeline.name == "eeg-consumer" and src.info["channels"] == 16
    assert src.info["meta"]["fidetype.device_profile"] == "brainflow-synthetic"
    import time

    n = 0
    end = time.monotonic() + 0.4
    while time.monotonic() < end:
        ch = src.poll(0.02)
        assert np.isfinite(ch.samples).all()
        n += ch.samples.shape[0]
    src.close()
    assert n > 0


def test_open_processed_lsl_scripted_inlet():
    import uuid

    from fidetype.adapters.lsl import LSLStreamInfo, ScriptedInlet

    si = LSLStreamInfo(name="Muse", type="EEG", channel_count=5, nominal_srate=256.0, channel_format="float32",
                       source_id="Muse", uid=uuid.uuid4().hex,
                       channel_labels=["TP9", "AF7", "AF8", "TP10", "Right AUX"], channel_units=[])
    x = _sig(512, 5, 256.0)
    times = [100.0 + i / 256.0 for i in range(512)]
    inlet = ScriptedInlet(si, [(x[:256].tolist(), times[:256]), (x[256:].tolist(), times[256:])])
    src = S.open_processed("muse-lsl", inlet=inlet, clock=lambda: 0.0, preset_options={"warmup_s": 0.5})
    assert src.pipeline.name == "eeg-consumer" and src.pipeline.channels == 5
    out = [src.poll(0.01), src.poll(0.01)]
    src.close()
    y = np.concatenate([c.samples for c in out])
    np.testing.assert_allclose(y, src.pipeline.run(x).astype(np.float32), rtol=1e-5, atol=1e-5)
