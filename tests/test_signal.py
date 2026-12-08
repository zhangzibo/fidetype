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
        ("robust-zscore", S.RobustZScore(warmup_s=0.5, forget_s=1.0, step_s=0.01, clip=4.0, init_s=0.2), 1000.0, 3),
        ("robust-zscore-step1", S.RobustZScore(warmup_s=0.5, forget_s=2.0, step_s=0.004, init_s=0.1), 250.0, 2),
        ("robust-zscore-fixed", S.RobustZScore(warmup_s=0.4, forget_s=None, init_s=0.1), 1000.0, 2),
        ("flags", S.ArtifactFlags(block_s=0.1), 1000.0, 3),
        ("flags-residual", S.ArtifactFlags(block_s=0.1, line_after=[S.Notch(50.0, harmonics=2),
                                                                     S.BandPass(0.5, 45.0)]), 1000.0, 3),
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
    assert [s["stage"] for s in d["stages"]] == ["scale", "flags", "finite", "notch", "bandpass", "resample", "zscore"]
    assert d["unit_in"] == "T" and d["stages"][0]["factor"] == 1e15
    assert any("preprocess.py" in n for n in d["notes"])
    assert pipe.src_index(3) == 30
    assert pipe.delay_s > 0


@pytest.mark.parametrize("stages,frequency", [
    ([S.LowPass(80)], 40),
    ([S.HighPass(40)], 270),
    ([S.BandPass(10, 90), S.Notch(50)], 30),
    ([S.LowPass(90), S.Resample(250), S.BandPass(10, 200), S.Notch(50)], 30),
])
def test_pipeline_delay_matches_measured_wave_packet(stages, frequency):
    # Two quadrature channels preserve the packet envelope at every sample.
    pipe = S.Pipeline(stages, fs=1000, channels=2)
    t = np.arange(3000) / pipe.fs
    envelope = np.exp(-0.5 * ((t - 1.5) / 0.15) ** 2)
    phase = 2 * np.pi * frequency * t
    x = envelope[:, None] * np.column_stack((np.cos(phase), np.sin(phase)))
    y = pipe.run(x)
    in_centre = np.average(t, weights=np.sum(x*x, axis=1))
    out_centre = np.average(np.arange(len(y)) / pipe.fs_out, weights=np.sum(y*y, axis=1))
    assert pipe.describe()["delay_frequency_hz"] == frequency
    assert pipe.describe()["delay_s"] == pytest.approx(out_centre - in_centre, abs=3e-5)


def test_bypassed_iir_retains_fir_delay():
    resample = S.Resample(100)
    pipe = S.Pipeline([S.Notch(600), S.BandPass(None, None), resample], fs=1000, channels=1)
    assert pipe.delay_frequency_hz is None
    assert pipe.delay_s == resample.delay_s


def test_custom_filter_zero_has_no_group_delay_at_reference():
    import json

    class CustomNotch(S.SosFilter):
        def design(self):
            return F.notch_sos(self.fs / 4, 30, self.fs)

    pipe = S.Pipeline([CustomNotch()], fs=1000, channels=1)
    with np.errstate(all="raise"):
        description = json.loads(json.dumps(pipe.describe(), allow_nan=False))
    assert description["delay_frequency_hz"] == 250
    assert description["delay_s"] is None


def test_preset_registry_and_sources():
    assert S.list_presets() == ["wrist-semg", "hd-emg", "eeg-consumer", "eeg-research", "meg", "intracortical",
                                "ecog", "fnirs"]
    assert set(S.PRESET_SOURCES) == set(S.PRESETS)
    with pytest.raises(KeyError, match="unknown preset"):
        S.preset("unknown", 1000.0, 4)
    ic = S.preset("intracortical", 50.0, 512)
    assert [s.name for s in ic.stages] == ["finite", "zscore"] and ic.stages[-1].clip == 10.0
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


def test_processed_source_restarts_filters_after_a_gap():
    from fidetype.live.sources import ArraySource

    fs = 250.0
    x = _sig(1000, 2, fs).astype(np.float32)
    pipe = S.preset("eeg-consumer", fs, 2, warmup_s=0.5, flags=False)
    src = S.ProcessedSource(ArraySource(x, fs, speed=0, chunk_s=0.1, gaps=[(500, 10)]), pipe)
    y, _, _ = _drain(src)
    first = pipe.run(x[:500].astype(np.float64))
    pipe.restart()  # the filters start again; the z-score keeps its statistics
    expect = np.concatenate([first, pipe.process(x[500:].astype(np.float64))])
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


# --- review fixes: units, NaN / inf, gaps, options ---------------------------------------------------------


def test_parse_unit_spellings():
    from fidetype.signal.units import parse_unit

    assert parse_unit("uV") == ("V", 1e-6) and parse_unit("µV") == ("V", 1e-6)
    assert parse_unit("microvolts") == ("V", 1e-6) and parse_unit("V") == ("V", 1.0)
    assert parse_unit("fT") == ("T", 1e-15) and parse_unit("T") == ("T", 1.0)
    assert parse_unit("T/m") == ("T/m", 1.0) and parse_unit("fT/cm")[1] == pytest.approx(1e-13)
    assert parse_unit("ADC counts (not microvolts)") is None and parse_unit(None) is None


def test_meg_preset_works_on_data_in_tesla():
    fs = 1000.0
    r = np.random.default_rng(3)
    x = r.standard_normal((6000, 3)) * 1e-12 + 1e-10  # MEG in tesla: std about 1 pT
    pipe = S.preset("meg", fs, 3, warmup_s=1.0)
    z = pipe.run(x)
    reps = pipe.flags()
    assert reps and not any(rep.flat.any() for rep in reps)
    assert (z[200:].std(axis=0) > 0.2).all()  # really scaled (without the conversion the output was about 1e-12)
    zf = S.preset("meg", fs, 3, warmup_s=1.0, unit="fT").run(x * 1e15)  # the same signal sent in femtotesla
    np.testing.assert_allclose(z, zf, rtol=1e-6, atol=1e-6)
    # Gradiometers in T/m and magnetometers in T, per channel.
    pm = S.preset("meg", fs, 3, unit=["T", "T/m", "fT"])
    sc = pm.stages[0]
    assert sc.name == "scale" and sc.factor.tolist() == [1e15, 1e15, 1.0]


def test_eeg_preset_in_volts_and_unit_errors():
    fs = 250.0
    r = np.random.default_rng(4)
    x = r.standard_normal((2500, 2)) * 10e-6  # EEG in volts: std 10 uV
    pipe = S.preset("eeg-consumer", fs, 2, unit="V", warmup_s=1.0)
    z = pipe.run(x)
    assert not any(rep.flat.any() for rep in pipe.flags())
    np.testing.assert_allclose(z[500:].std(axis=0), 1.0, atol=0.25)
    with pytest.raises(ValueError, match="does not fit"):
        S.preset("eeg-consumer", fs, 2, unit="T")
    counts = S.preset("wrist-semg", 2000.0, 2, unit="ADC counts")
    assert counts.stages[0].name == "flags" and any("not a known physical unit" in n for n in counts.notes)


def test_processed_source_checks_the_declared_unit():
    from fidetype.live.sources import ArraySource

    raw = ArraySource(np.zeros((100, 2), np.float32), 250.0, speed=0)
    raw.info["channel_units"] = ["V", "V"]
    with pytest.raises(ValueError, match="declares"):
        S.ProcessedSource(raw, S.preset("eeg-consumer", 250.0, 2))
    src = S.ProcessedSource(raw, S.preset("eeg-consumer", 250.0, 2, unit="V"))
    assert src.info["channel_units"] == ["z-score", "z-score"]


def test_open_processed_uses_the_stream_unit():
    import uuid

    from fidetype.adapters.lsl import LSLStreamInfo, ScriptedInlet

    si = LSLStreamInfo(name="Muse", type="EEG", channel_count=5, nominal_srate=256.0, channel_format="float32",
                       source_id="Muse", uid=uuid.uuid4().hex,
                       channel_labels=["TP9", "AF7", "AF8", "TP10", "Right AUX"], channel_units=["V"] * 5)
    inlet = ScriptedInlet(si, [])
    src = S.open_processed("muse-lsl", inlet=inlet, clock=lambda: 0.0)
    assert src.pipeline.unit_in == "V"
    sc = src.pipeline.stages[0]
    assert sc.name == "scale" and sc.factor.tolist() == [1e6]
    src.close()


def test_nonfinite_samples_are_flagged_and_do_not_poison_the_state():
    fs = 1000.0
    x = _sig(3000, 3, fs)
    x[100, 0] = np.nan
    x[1500:1503, 1] = np.inf
    x[2500, 2] = -np.inf
    pipe = S.preset("eeg-research", fs, 3, warmup_s=0.5)
    y = pipe.run(x)
    assert np.isfinite(y).all()
    reps = pipe.flags()
    assert [r.nonfinite.tolist() for r in reps] == [[1, 0, 0], [0, 3, 0], [0, 0, 1]]
    assert all(r.any for r in reps)
    assert not any(r.flat.any() or r.clipped.any() for r in reps)  # the stats use the finite samples only
    for sizes in SPLITS:
        np.testing.assert_allclose(_chunked(pipe, x, sizes), y, rtol=1e-9, atol=1e-9)
    g = S.FiniteGuard().setup(fs, 2)
    out = g.process(np.array([[np.nan, 1.0], [2.0, np.inf], [np.nan, np.nan]]))
    np.testing.assert_array_equal(out, [[0.0, 1.0], [2.0, 1.0], [2.0, 1.0]])
    assert g.replaced.tolist() == [2, 2]
    assert S.FiniteGuard("zero").run(np.array([[np.nan, 1.0]]), fs).tolist() == [[0.0, 1.0]]


def test_envelope_with_inf_chunked_equals_offline():
    fs = 1000.0
    x = _sig(1200, 2, fs)
    x[300, 0] = np.inf
    st = S.Envelope(0.02).setup(fs, 2)
    ref = st.run(x)
    assert np.isinf(ref[300:320, 0]).all() and np.isfinite(ref[320:, 0]).all()  # only one window is affected
    for sizes in SPLITS:
        np.testing.assert_allclose(_chunked(st, x, sizes), ref, rtol=1e-9, atol=1e-9)


def test_gap_keeps_zscore_statistics_and_reports_partial_blocks():
    from fidetype.live.sources import ArraySource

    fs = 250.0
    x = _sig(1000, 2, fs).astype(np.float32)
    pipe = S.preset("eeg-consumer", fs, 2, warmup_s=3.0)  # warm-up 750 samples: past the gaps
    src = S.ProcessedSource(ArraySource(x, fs, speed=0, chunk_s=0.1, t0=5.0, gaps=[(300, 4), (600, 4)]), pipe)
    _drain(src)
    z = next(s for s in pipe.stages if isinstance(s, S.RunningZScore))
    assert z.n == 1000 and z.warm  # the warm-up did not start again at each gap
    reps = src.flag_reports
    assert [(r.start, r.n, r.partial) for r in reps] == [(0, 250, False), (250, 50, True), (300, 250, False),
                                                         (550, 50, True), (600, 250, False), (850, 150, True)][:len(reps)]
    assert len(reps) == 5  # the last 150 samples stay in the unfinished block (no gap after them)
    assert reps[0].t_start == pytest.approx(5.0)
    assert reps[2].t_start == pytest.approx(5.0 + (300 + 4) / fs)  # the source clock, after the 4 missing frames


def test_zscore_citation_says_what_is_traced():
    from pathlib import Path

    from fidetype.signal import presets as P

    joined = " ".join(n for v in P.PRESET_SOURCES.values() for n in v)
    assert "10 ms steps" not in joined and "10 ms step: our choice" in joined
    assert P.Z_STEP_S == 0.01 and P.Z_FORGET_S == 60.0
    doc = (Path(__file__).resolve().parents[1] / "docs" / "signal-processing.md").read_text(encoding="utf-8")
    assert "BlockScaler" in doc and "our choice" in doc.split("**Z-score.**")[1].split("\n")[0]


def test_common_average_needs_three_channels():
    with pytest.raises(ValueError, match="1 channel"):
        S.CommonAverage().setup(100.0, 1)
    p1 = S.preset_for_profile("freeeeg32", channels=1)
    assert p1.name == "eeg-consumer" and "car" not in [s.name for s in p1.stages]
    p2 = S.preset("eeg-research", 250.0, 2)
    assert "car" not in [s.name for s in p2.stages] and any("no common average" in n for n in p2.notes)
    y = S.preset("hd-emg", 2000.0, 1, warmup_s=0.1).run(_sig(2000, 1, 2000.0))
    assert np.abs(y[500:]).max() > 0.1  # not all zeros


def test_every_preset_option_can_be_changed():
    p = S.preset("wrist-semg", 2000.0, 4, low_hz=10.0, high_hz=300.0, order_low=2, order_high=4, notch_q=20.0,
                 harmonics=2, flag_block_s=0.5, flat_std=1e-3, line_ratio_max=0.3, clip_fraction=0.1,
                 flag_harmonics=2, z_step_s=0.05, z_clip=3.0, min_std=1e-4, nonfinite="zero", envelope=True,
                 envelope_s=0.05)
    d = {s["stage"]: s for s in p.describe()["stages"]}
    assert (d["bandpass"]["low_hz"], d["bandpass"]["high_hz"], d["bandpass"]["order_low"],
            d["bandpass"]["order_high"]) == (10.0, 300.0, 2, 4)
    assert d["notch"]["q"] == 20.0 and d["notch"]["freqs_hz"] == [50.0, 100.0]
    assert (d["flags"]["block_s"], d["flags"]["flat_std"], d["flags"]["line_ratio_max"], d["flags"]["clip_fraction"],
            d["flags"]["harmonics"]) == (0.5, 1e-3, 0.3, 0.1, 2)
    assert (d["zscore"]["step_s"], d["zscore"]["clip"], d["zscore"]["min_std"]) == (0.05, 3.0, 1e-4)
    assert d["finite"]["mode"] == "zero" and d["envelope"]["window_s"] == 0.05
    for name, opts in S.PRESET_OPTIONS.items():  # every listed option is accepted with its default
        if name == "fnirs":  # optical intensity has no implicit concentration unit
            opts = dict(opts, unit="uM")
        S.preset(name, 1000.0 if name != "intracortical" else 50.0, 4, **opts)
    with pytest.raises(TypeError, match="unknown option"):
        S.preset("meg", 1000.0, 4, bandwidth=3)
    assert S.preset("intracortical", 50.0, 4, clip=7.0).stages[-1].clip == 7.0  # the older name still works


def test_resample_dc_start_has_no_transient():
    x = np.full((2000, 2), 100.0)
    y = S.Resample(100.0).run(x, 1000.0)
    np.testing.assert_allclose(y, 100.0, rtol=1e-3)
    y0 = S.Resample(100.0, init="zero").run(x, 1000.0)
    assert abs(y0[0, 0]) < 50.0  # the documented transient of init="zero"


def test_gap_missing_frames_are_in_output_frames():
    from fidetype.live.sources import ArraySource

    fs = 1000.0
    x = _sig(2000, 2, fs).astype(np.float32)
    pipe = S.preset("eeg-consumer", fs, 2, fs_out=100.0, warmup_s=0.5)
    src = S.ProcessedSource(ArraySource(x, fs, speed=0, chunk_s=0.05, gaps=[(1000, 50)]), pipe)
    src.start()
    gaps = []
    while (ch := src.poll(0.0)) is not None:
        if ch.gap is not None:
            gaps.append(ch.gap)
    assert len(gaps) == 1
    g = gaps[0]
    assert g["missing_frames"] == 5 and g["source_missing_frames"] == 50
    assert g["sample_rate"] == src.info["sample_rate"] == 100.0 and g["source_sample_rate"] == 1000.0


# --- line flag on the residual, robust z-score, stage defaults (P4-31 follow-up) -------------------------------


def _flag_reports(stage, x, sizes=None):
    if sizes is None:
        stage.run(x)
    else:
        _chunked(stage, x, sizes)
    return stage.drain()


def test_residual_line_flag_chunked_equals_offline_with_nan():
    fs = 1000.0
    x = _sig(3300, 3, fs)
    x[700, 1] = np.nan
    x[2100:2103, 2] = np.inf
    st = S.ArtifactFlags(block_s=0.5, line_after=[S.Notch(50.0, harmonics=2), S.BandPass(0.5, 45.0)]).setup(fs, 3)
    ref = [r.as_dict() for r in _flag_reports(st, x)]
    assert all(d["line_residual"] is not None for d in ref)
    assert all(np.isfinite(d["line_residual"]).all() for d in ref)  # the NaN / inf do not poison the filters
    for sizes in SPLITS:
        assert [r.as_dict() for r in _flag_reports(st, x, sizes)] == ref
    st.reset()  # a gap: the partial block also gets a residual, and the line filters restart
    st.process(x[:1200])
    st.restart()
    st.process(x[1200:])
    reps = st.drain()
    assert reps[2].partial and reps[2].line_residual is not None


def test_residual_line_flag_quiet_on_clean_signal_fires_on_mains():
    fs, n = 250.0, 250 * 20
    r = np.random.default_rng(3)
    t = np.arange(n)[:, None] / fs
    clean = r.standard_normal((n, 2)) * 20.0 + 5.0 * np.sin(2 * np.pi * 10.0 * t) + 15000.0  # EEG with a DC offset
    mains = 2000.0 * np.sin(2 * np.pi * 50.0 * t)  # 100x the EEG amplitude: normal on a raw consumer board

    def flags(x, line_hz, **kw):
        pipe = S.preset("eeg-consumer", fs, 2, line_hz=line_hz, warmup_s=1.0, **kw)
        pipe.run(x)
        return pipe.flags()[2:]  # leave out the filter start

    quiet = flags(clean, 50.0)
    assert not any(rep.line_noisy.any() for rep in quiet) and max(rep.line_residual.max() for rep in quiet) < 0.1
    notched = flags(clean + mains, 50.0)  # strong mains that the notch removes: the raw ratio is high, no flag
    assert min(rep.line_ratio.min() for rep in notched) > 0.9
    assert not any(rep.line_noisy.any() for rep in notched)
    wrong = flags(clean + mains, 60.0)  # notch at the wrong mains frequency: the residual flag fires
    assert all(rep.line_noisy.all() for rep in wrong)
    assert all(rep.line_ratio.max() < 0.5 for rep in wrong)  # the old raw flag (at 60 Hz) saw nothing
    off = flags(clean + 0.3 * 2000.0 * np.sin(2 * np.pi * 50.7 * t), 50.0)  # mains off its nominal frequency
    assert all(rep.line_noisy.all() for rep in off)
    raw = flags(clean + mains, 50.0, line_flag="raw")  # the old definition is still an option
    assert all(rep.line_noisy.all() and rep.line_residual is None for rep in raw)
    with pytest.raises(ValueError, match="line_flag"):
        S.preset("eeg-consumer", fs, 2, line_flag="after")


def test_robust_zscore_resists_outlier_bursts():
    fs = 250.0
    r = np.random.default_rng(5)
    x = r.standard_normal((int(fs * 150), 2)) * 30.0 + 7.0
    xb = x.copy()
    for s0 in range(70, 140, 10):  # 1 s bursts at 100x the amplitude, 10 % of the time after the warm-up
        xb[int(s0 * fs):int((s0 + 1) * fs)] *= 100.0
    plain = S.RunningZScore(warmup_s=60.0).setup(fs, 2)
    robust = S.RobustZScore(warmup_s=60.0).setup(fs, 2)
    plain.run(xb)
    robust.run(xb)
    np.testing.assert_allclose(robust._scale(), 30.0, rtol=0.15)  # the scale stays near the true 30
    np.testing.assert_allclose(robust.q[1], 7.0, atol=3.0)
    assert (np.sqrt(plain.var) > 10 * 30.0).all()  # the running variance is inflated by the bursts
    y = S.RobustZScore(warmup_s=60.0).run(x, fs)[int(65 * fs):]  # clean Gaussian data: unit scale, as the plain one
    q25, q75 = np.percentile(y, [25, 75], axis=0)
    np.testing.assert_allclose((q75 - q25) / 1.349, 1.0, atol=0.05)
    np.testing.assert_allclose(y.std(axis=0), 1.0, atol=0.05)
    flat = S.RobustZScore(warmup_s=1.0).run(np.full((500, 1), 4.0), fs)
    assert np.isfinite(flat).all() and np.abs(flat).max() == 0.0  # a dead channel: divided by 1


def test_robust_zscore_is_causal_and_keeps_statistics_after_a_gap():
    fs = 500.0
    x = _sig(2000, 2, fs)
    st = S.RobustZScore(warmup_s=1.0, forget_s=2.0, init_s=0.2).setup(fs, 2)
    ref = st.run(x)
    y = x.copy()
    y[1200:] += 1e6  # a change in the future does not change the past
    np.testing.assert_allclose(st.run(y)[:1200], ref[:1200])
    st.run(x[:900])
    q = st.q.copy()
    st.restart()
    np.testing.assert_array_equal(st.q, q)
    assert st.warm and st.n == 900  # the warm-up does not start again


def test_robust_zscore_preset_defaults_and_option():
    def z(name, **kw):
        fs = 50.0 if name == "intracortical" else 1000.0
        return next(s for s in S.preset(name, fs, 4, **kw).stages if isinstance(s, S.RunningZScore))
    for name in ("eeg-consumer", "meg"):
        assert isinstance(z(name), S.RobustZScore) and z(name).describe()["robust"] == "median/IQR"
    for name in ("wrist-semg", "hd-emg", "eeg-research", "intracortical"):
        assert type(z(name)) is S.RunningZScore
        assert isinstance(z(name, z_robust=True), S.RobustZScore)
    assert type(z("eeg-consumer", z_robust=False)) is S.RunningZScore
    assert S.PRESET_OPTIONS["eeg-consumer"]["line_flag"] == "residual"
    d = {s["stage"]: s for s in S.preset("wrist-semg", 2000.0, 4).describe()["stages"]}
    assert d["flags"]["line_flag"] == "residual" and [s["stage"] for s in d["flags"]["line_after"]] == ["bandpass",
                                                                                                          "notch"]


def test_artifact_flags_stage_default_clip_fraction_matches_presets():
    from fidetype.signal import presets as P

    assert S.ArtifactFlags().clip_fraction == P.FLAG_CLIP_FRACTION == 0.05
    for name, opts in S.PRESET_OPTIONS.items():
        if "clip_fraction" in opts:
            assert opts["clip_fraction"] == S.ArtifactFlags().clip_fraction
    with pytest.raises(ValueError, match="filter stages"):
        S.ArtifactFlags(line_after=[S.CommonAverage()])


def _lsl_info(units):
    import uuid

    from fidetype.adapters.lsl import LSLStreamInfo

    return LSLStreamInfo(name="Muse", type="EEG", channel_count=5, nominal_srate=256.0, channel_format="float32",
                         source_id="Muse", uid=uuid.uuid4().hex,
                         channel_labels=["TP9", "AF7", "AF8", "TP10", "Right AUX"], channel_units=units)


@pytest.mark.parametrize("units,expected", [
    (["microvolts"] * 5, ["microvolts"] * 5),
    (["V"], ["V"] * 5),  # one unit for all channels
    ([], None),  # no description
    (["V", "V"], None),  # another length: not used
    (["V", "", "V", "V", "V"], None),  # an empty entry: not used
])
def test_lsl_source_info_reads_channel_units(units, expected):
    from fidetype.adapters.lsl import ScriptedInlet
    from fidetype.live.sources import LSLSource

    src = LSLSource(inlet=ScriptedInlet(_lsl_info(units), []), clock=lambda: 0.0)
    assert src.info.get("channel_units") == expected
    src.close()


def test_open_processed_lsl_units_reach_the_processed_info():
    """The stream unit sets the pipeline input unit and the processed info states the output unit."""
    from fidetype.adapters.lsl import ScriptedInlet

    x = _sig(512, 5, 256.0) * 1e-6  # EEG in volts
    times = [100.0 + i / 256.0 for i in range(512)]
    inlet = ScriptedInlet(_lsl_info(["V"] * 5), [(x[:256].tolist(), times[:256]), (x[256:].tolist(), times[256:])])
    src = S.open_processed("muse-lsl", inlet=inlet, clock=lambda: 0.0, preset_options={"warmup_s": 0.5})
    assert src.source.info["channel_units"] == ["V"] * 5
    assert src.pipeline.unit_in == "V"
    assert src.info["channel_units"] == ["z-score"] * 5
    out = [src.poll(0.01), src.poll(0.01)]
    src.close()
    y = np.concatenate([c.samples for c in out])
    np.testing.assert_allclose(y, src.pipeline.run(x).astype(np.float32), rtol=1e-5, atol=1e-5)
    # A pipeline made for microvolts does not accept the stream in volts.
    from fidetype.live.sources import LSLSource

    raw = LSLSource(inlet=ScriptedInlet(_lsl_info(["V"] * 5), []), clock=lambda: 0.0)
    with pytest.raises(ValueError, match="declares"):
        S.ProcessedSource(raw, S.preset("eeg-consumer", 256.0, 5, unit="uV"))
    raw.close()


def test_partial_unit_description_is_not_applied_to_all_channels():
    """Units ['', '', '', '', 'V'] on 5 channels: no declared unit (the EEG preset must not scale all by 1e6)."""
    from fidetype.adapters.lsl import ScriptedInlet
    from fidetype.live.sources import LSLSource
    from fidetype.signal.units import declared_units

    partial = ["", "", "", "", "V"]
    raw = LSLSource(inlet=ScriptedInlet(_lsl_info(partial), []), clock=lambda: 0.0)
    assert "channel_units" not in raw.info and declared_units(raw.info, raw) is None
    raw.close()
    assert declared_units({"channel_units": partial}) is None
    assert declared_units({"channel_units": ["V", "V"]}) == ["V", "V"]
    src = S.open_processed("muse-lsl", inlet=ScriptedInlet(_lsl_info(partial), []), clock=lambda: 0.0)
    assert src.pipeline.unit_in != "V"
    assert not any(s.name == "scale" and 1e6 in np.atleast_1d(s.factor).tolist() for s in src.pipeline.stages)
    src.close()


def test_processed_output_unit_rules():
    from fidetype.live.sources import ArraySource
    from fidetype.signal.stages import Pipeline, Scale

    def processed(units, pipe):
        raw = ArraySource(np.zeros((10, 2), np.float32), 250.0, speed=0)
        raw.info["channel_units"] = units
        return S.ProcessedSource(raw, pipe).info.get("channel_units")

    # the last scaling stage sets the output unit
    assert processed(["V", "V"], Pipeline([Scale(1e6, unit_in="V", unit_out="uV")], 250.0, 2, unit_in="V")) \
        == ["uV", "uV"]
    # no scaling stage, no pipeline unit: the declared unit when all channels share it
    assert processed(["V", "V"], Pipeline([], 250.0, 2)) == ["V", "V"]
    # ... and no unit when they differ
    assert processed(["V", "mV"], Pipeline([], 250.0, 2)) is None


def test_meg_uses_ordered_units_from_fif_metadata(tmp_path):
    mne = pytest.importorskip("mne")
    from fidetype.live.__main__ import wrap_preset
    from fidetype.live.sources import ArraySource

    fs = 500.0
    raw = mne.io.RawArray(np.zeros((3, 32)), mne.create_info(["M", "X", "G"], fs, ["mag", "misc", "grad"]),
                          verbose=False)
    path = tmp_path / "mixed_raw.fif"
    raw.save(path, verbose=False)
    with mne.io.read_raw_fif(path, preload=False, verbose=False) as saved:
        picked = mne.pick_info(saved.info, [2, 0])
        direct = S.preset("meg", fs, 2, info=picked)
        assert direct.unit_in == ["T/m", "T"]
        source = ArraySource(saved.get_data(picks=[2, 0]).T, fs, speed=0)
        source.info["chs"] = picked["chs"]
        wrapped = wrap_preset(source, "meg")
        assert wrapped.pipeline.unit_in == direct.unit_in
        assert wrapped.info["channel_units"] == ["z-score", "z-score"]
        wrapped.close()
        with pytest.raises(ValueError, match="selected sample columns"):
            S.preset("meg", fs, 2, info=saved.info)
        with pytest.raises(ValueError, match="unsupported FIFF channel unit"):
            S.preset("meg", fs, 3, info=saved.info)
    assert S.preset("meg", fs, 2, info={}).unit_in == "T"
    assert S.preset("meg", fs, 2, info=picked, unit="fT").unit_in == "fT"


def test_meg_lsl_uses_each_channel_scale():
    from fidetype.adapters.lsl import LSLStreamInfo, ScriptedInlet
    from fidetype.live.__main__ import wrap_preset
    from fidetype.live.sources import LSLSource

    units = ["T", "T/m", "fT/cm", "pT", "fT"]
    info = LSLStreamInfo(name="mixed-meg", type="MEG", channel_count=len(units), nominal_srate=500.0,
                         channel_units=units)
    source = LSLSource(inlet=ScriptedInlet(info, []), clock=lambda: 0.0)
    processed = wrap_preset(source, "meg")
    try:
        assert processed.pipeline.unit_in == units
        scale = next(stage for stage in processed.pipeline.stages if stage.name == "scale")
        np.testing.assert_allclose(scale.process(np.ones((1, 5))), [[1e15, 1e15, 100, 1000, 1]])
    finally:
        processed.close()
