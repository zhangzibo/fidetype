"""Generated fixtures only. No private input discovery."""
import hashlib
import importlib.util
import json
import runpy
import warnings
from pathlib import Path

import numpy as np
import pytest
from scipy import signal

spec = importlib.util.spec_from_file_location("g7_flash_fusion", Path(__file__).with_name("run.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_pins_and_cohort(monkeypatch):
    assert len(m.provenance()["inventories"]) == 3
    assert len(m.roster()) == 6
    monkeypatch.setattr(m, "LOCK", "0" * 64)
    with pytest.raises(ValueError):
        m.provenance()


def test_inventory_identity(tmp_path):
    root = tmp_path.resolve() / "release"
    root.mkdir()
    f = root / "input"
    f.write_bytes(b"abc")
    row = hashlib.sha256(b"abc").hexdigest() + "  release/input"
    manifest = ["input\t3\t900150983cd24fb0d6963f7d28e17f72"]
    assert m.verify_files(root, [row], 1, 3, manifest) == [f]
    assert m.verify_files(root, ["input\t" + row[:64]], 1, 3, manifest) == [f]
    for names in ([row, row], [row.replace("release/", "../release/")], [row.replace("input", "extra")]):
        with pytest.raises((ValueError, OSError)):
            m.verify_files(root, names, 1, 3, manifest)
    with pytest.raises(ValueError):
        m.verify_files(root, [row], 1, 3, [manifest[0].replace("\t3\t", "\t4\t")])
    f.write_bytes(b"abd")
    with pytest.raises(ValueError):
        m.verify_files(root, [row], 1, 3)


def record():
    names = ["EEG_" + c for c in reversed(m.SITES)] + ["CurrentTarget", "DisplayResults", "SelectedTarget"]
    x = np.zeros((1300, 8))
    x[:, :5] = np.arange(1300)[:, None] + np.arange(5)
    for o, sel in [(100, 2), (700, 3)]:
        x[o - 1, 5] = 2
        x[o:o + 300, 6] = 1
        x[o + 176:o + 300, 7] = sel
    return dict(signal=x, labels=names, units=["uV"] * 5, sample_rate=256)


def test_feedback_uses_state_before_edge_and_exact_channel_order():
    rec = record()
    epochs, labels = m.feedback(rec)
    assert labels.tolist() == [False, True]
    assert epochs.shape == (2, 5, 205)
    np.testing.assert_array_equal(epochs[0, :, 0], 276 + np.arange(4, -1, -1))
    assert epochs[1, -1, -1] == 876 + 204
    rec["signal"][275, -1] = 2
    with pytest.raises(ValueError):
        m.feedback(rec)
    for bad in ({"units": ["V"] * 5}, {"sample_rate": 255}, {"labels": ["x"] * 8}):
        with pytest.raises(ValueError):
            m.feedback(dict(record(), **bad))


@pytest.mark.parametrize("fs,n,bins", [(256, 205, 8), (300, 240, 8), (300, 240, 16)])
def test_epoch_boundaries(fs, n, bins):
    x = np.random.default_rng(5).normal(size=(2, 5, n))
    got = m.bins(x, fs, bins == 8)
    sos = signal.butter(4, (1, 10) if bins == 8 else (.5, 15), "bandpass", fs=fs, output="sos")
    filtered = signal.sosfiltfilt(sos, x[0])
    parts = np.split(filtered - filtered.mean(1, keepdims=True),
                     np.linspace(0, n, bins + 1).round().astype(int)[1:-1], axis=1)
    expected = np.stack([part.mean(1) for part in parts], axis=1).ravel()
    np.testing.assert_allclose(got[0], expected, atol=1e-12)
    x[1] *= 1e5
    np.testing.assert_array_equal(m.bins(x, fs, bins == 8)[0], got[0])


def test_streams_and_alignment(tmp_path, monkeypatch):
    # Real MNE BrainVision reader, tiny generated run.
    n = 900
    header = tmp_path / "fake.vhdr"
    header.write_text("Brain Vision Data Exchange Header File Version 1.0\n[Common Infos]\n"
                      "Codepage=UTF-8\nDataFile=fake.eeg\nMarkerFile=fake.vmrk\nDataFormat=BINARY\n"
                      "DataOrientation=MULTIPLEXED\nNumberOfChannels=19\nSamplingInterval=3333.3333333333335\n"
                      "[Binary Infos]\nBinaryFormat=IEEE_FLOAT_32\n[Channel Infos]\n" +
                      "".join(f"Ch{i+1}={ch},,1,µV\n" for i, ch in enumerate(m.MONTAGE)), encoding="utf8")
    header.with_suffix(".vmrk").write_text("Brain Vision Data Exchange Marker File, Version 1.0\n"
                                          "[Common Infos]\nDataFile=fake.eeg\n[Marker Infos]\n")
    np.ones((n, 19), dtype="<f4").tofile(header.with_suffix(".eeg"))
    eye = tmp_path / "eye.tsv"
    eye.write_text("lsl_timestamp\tleft_x\tright_x\tleft_y\tright_y\tleft_pupil\tright_pupil\n"
                   "5\t1\t3\t0\t0\t0\t0\n6\tnan\t4\t0\t0\t0\t0\n")
    x, t, gaze = m.streams(header, eye)
    np.testing.assert_allclose(x, np.ones((19, n)))
    np.testing.assert_array_equal(t, [0, 1])
    np.testing.assert_array_equal(gaze[0], [2, 4])

    sync = runpy.run_path(str(m.C6))["sync_check"]
    rng = np.random.default_rng(10)
    x = rng.normal(size=(2, 300 * 100))
    t = np.arange(60 * 99) / 60
    smooth = signal.sosfiltfilt(signal.butter(2, 3, fs=300, output="sos"), x[0] - x[1])
    gaze = smooth[150::5][:len(t)]
    check = sync(x, ["F7", "F8"], 300, t, gaze)
    assert check["pass"] and check["lag"] == pytest.approx(.5)
    monkeypatch.setattr(m, "roster", lambda: ["expected"])
    monkeypatch.setattr(m, "streams", lambda *args: (x, t, [gaze]))
    with pytest.raises(ValueError):
        m.align({"unexpected": (None, None)}, lambda *args: check)


def test_event_pairing(tmp_path):
    f = tmp_path / "events.tsv"
    s = np.repeat(np.arange(100) * 1000 + 240, 10) + np.tile(np.arange(10) * 75, 100)
    rows = [f"{i}\t{tag}\n" for i in s for tag in ("symbol", "nontarget")]
    f.write_text("sample\ttrial_type\n" + "".join(reversed(rows)))
    args = f, {"symbol": [0, 1]}, s[-1] + 240
    samples, xy, y = m.events(*args)
    np.testing.assert_array_equal(samples, s)
    assert xy.shape == (1000, 2) and not y.any()
    with pytest.raises(ValueError):
        m.events(f, args[1], s[-1] + 239)
    with f.open("a") as stream:
        stream.write("240\ttarget\n")
    with pytest.raises(ValueError):
        m.events(*args)


def test_pupil_baseline_does_not_reuse_last_inquiry_samples():
    t = np.arange(-20, 400) / 60
    g = np.ones((3, len(t)))
    samples = np.r_[np.arange(10) * 75, 990]
    a = m.eye_rows(t, g, samples, np.zeros((11, 2)))
    g[2, t < 3.25] = 999
    b = m.eye_rows(t, g, samples, np.zeros((11, 2)))
    assert a[-1, 6] == b[-1, 6] == 0


def fake_person(n=100, reps=2, full=False):
    rng = np.random.default_rng(8)
    y = np.zeros(10 * n, bool)
    y[10 * np.arange(n) + rng.integers(0, 10, n)] = True
    y[:n] = False
    eye = rng.normal(size=(len(y), 9))
    eye[y, :2] = eye[y, 4:6]
    eye[::15, :2] = np.nan
    p = rng.normal(size=(len(y), 304 if full else 7))
    o = rng.normal(size=(len(y), 68 if full else 4))
    p[:, 0] += y
    r = rng.normal(size=(len(y), 1 + reps))
    return eye, p, o, r, y


def test_inner_and_outer_label_isolation(monkeypatch):
    data = fake_person(n=15)
    eye, p, o, r, y = data
    offsets = m.shifts()[0, :2, :15]
    fold, fit, cal, test = m.roles(len(y), 2)
    assert (len(fit), len(cal), len(test)) == (90, 30, 30)
    calls = []
    original = m.base_scores

    def trace(*args):
        train, labels, held = args[3:]
        assert not set(fold[train]) & set(fold[held])
        assert not set(train) & set(np.r_[cal, test])
        np.testing.assert_array_equal(labels, y[train])
        scored = original(*args)
        calls.append((train, held, scored))
        return scored

    monkeypatch.setattr(m, "base_scores", trace)
    ix, pred = m.fold_predictions(*data, 2, offsets)
    assert [len(row[0]) for row in calls] == [60, 60, 60, 90]
    np.testing.assert_array_equal(np.sort(np.concatenate([c[1] for c in calls[:3]])), fit)
    np.testing.assert_array_equal(ix, test)
    changed = y.copy()
    changed[test] = ~changed[test]
    _, other = m.fold_predictions(eye, p, o, r, changed, 2, offsets)
    np.testing.assert_array_equal(other, pred)
    changed = y.copy()
    changed[cal] = False
    with pytest.raises(ValueError):
        m.fold_predictions(eye, p, o, r, changed, 2, offsets)
    monkeypatch.setattr(m, "base_scores", original)
    no_gaze = np.full_like(eye, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        pred = m.predict_person((no_gaze, p, o, r, y), offsets)
    assert pred.shape == (150, 11) and np.isfinite(pred).all()


def test_failed_fit_stops_without_changing_detector(monkeypatch):
    assert m.errp.optimize is m.optimize
    monkeypatch.setattr(m.optimize, "minimize", lambda *a, **k: m.SimpleNamespace(success=False))
    with pytest.raises(ValueError):
        m.REG.platt_fit(np.arange(4), np.array([0, 1, 0, 1]))


def test_paired_controls():
    y = np.arange(30) % 3 == 0
    strata = [np.arange(0, 12), np.arange(12, 30)]
    original = y.copy()
    result = m.permuted(y, strata, 2)
    rng = np.random.default_rng([20261222, 1, 2])
    for rows in strata:
        np.testing.assert_array_equal(result[rows], rng.permutation(y[rows]))
    np.testing.assert_array_equal(y, original)
    shifts = m.shifts()
    assert shifts.shape == (6, 99, 100) and np.all((shifts >= 1) & (shifts <= 9))
    np.testing.assert_array_equal(shifts[:, 4], np.random.default_rng([20261222, 2, 5]).integers(1, 10, (6, 100)))
    ix = m.roll_index(shifts[5, 4])
    arr = np.arange(1000)
    np.testing.assert_array_equal(ix // 10, arr // 10)
    np.testing.assert_array_equal(ix[:10], np.roll(arr[:10], shifts[5, 4, 0]))
    assert np.all(ix != arr)


def test_maximum_reselected_for_each_paired_draw():
    scores = {k: np.full(6, .5) for k in (*m.ARMS, *m.CONTROLS)}
    scores["E"] = np.array([1., 1, 1, 0, 0, 0])
    scores["P"] = 1 - scores["E"]
    scores["EPR"][:] = .8
    draws = np.array([np.arange(6), np.zeros(6, int), np.ones(6, int) * 5])
    result = m.discrimination(scores, draws)
    assert set(result["best_singles"]) == {"E", "P", "R"}
    assert result["epr_minus_best"]["mean"] == pytest.approx(.3)
    assert result["epr_minus_best"]["ci95"] == pytest.approx([-.2, -.2])
    assert not result["gain_pass"] and not result["specific_pass"]
    draws[1:] = draws[0]
    assert m.discrimination(scores, draws)["specific_pass"]
    scores["sham"][:] = .8
    result = m.discrimination(scores, draws)
    assert result["gain_pass"] and not result["specific_pass"]


def test_bins_cover_edges_signed_gaps_and_suppression():
    p = np.tile(np.arange(11) / 10, (6, 1))
    y = p > .5
    ece, brier, bins = m.reliability(y, p)
    assert [b["count"] for b in bins] == [6] * 9 + [12]
    assert bins[9]["gap"] == pytest.approx(.05)
    assert bins[4]["gap"] == pytest.approx(-.4)
    np.testing.assert_allclose(ece, np.mean(abs(y - p), axis=1))
    np.testing.assert_allclose(brier, np.mean((y - p) ** 2, axis=1))
    p = np.full((6, 8), .5)
    p[0, 0] = .8
    y = np.zeros_like(p)
    y[:3] = 1
    ece, _, bins = m.reliability(y, p)
    assert bins[8] == {"bin": 8, "status": "withheld"}
    assert bins[5] == {"bin": 5, "status": "withheld"}
    assert bins[1]["observed"] is None
    assert ece.mean() > .45


def test_withhold_arm_when_largest_visible_bin_would_reveal_singleton():
    y = np.zeros((6, 1000), bool)
    y[:, :90] = True
    pred = np.full((*y.shape, 205), .09)
    scores = pred[:, :, m.ARMS.index("EPR")]
    scores[:] = np.repeat([.05, .15, .25, .35], 250)
    scores[0, -1] = .95
    private = {}
    report = m.summarize(y, pred, y, private_bins=private)
    detail = private["EPR"]
    # Hiding a largest bin plus the singleton leaves another 1,500 visible.
    assert [r["count"] for r in detail] == [1500, 1500, 1500, 1499, 0, 0, 0, 0, 0, 1]
    assert detail[9]["people"] == 1
    assert report["reliability_bins"]["EPR"] == [dict(bin=j, status="withheld") for j in range(10)]
    assert report["reliability_bins"]["EP"] == private["EP"]
    assert private["EP"][0]["count"] == 6000
    assert private["EP"][1]["status"] == "empty"


def test_withhold_arm_when_all_targets_in_visible_bin_would_reveal_zero_rate(tmp_path, monkeypatch):
    y = np.zeros((6, 1000), bool)
    y[:, :90] = True
    pred = np.full((*y.shape, 205), .05)
    scores = pred[:, :, m.ARMS.index("R")]
    scores[:, :300] = .15
    scores[:2, -6:] = .85
    private = {}
    report = m.summarize(y, pred, y, private_bins=private)
    monkeypatch.setattr(m, "replay", lambda *args: (report, private))
    m.execute(tmp_path.resolve(), "privacy")
    folder = tmp_path / "derived" / m.HERE.name / "privacy"
    diagnostics = json.loads((folder / "private_reliability.json").read_text())
    assert diagnostics == {"private": True, "reliability_bins": private}
    detail = diagnostics["reliability_bins"]["R"]
    assert len(detail) == 10 and detail[1]["count"] * detail[1]["observed"] == 540
    assert detail[8]["people"] == 2 and detail[8]["count"] == 12 and detail[8]["observed"] == 0
    public = json.loads((folder / "aggregate.json").read_text())
    assert public["reliability_bins"]["R"] == [dict(bin=j, status="withheld") for j in range(10)]
    assert public["reliability_bins"]["E"] == private["E"]
    assert public["calibration"]["ece"]["by_arm"]["R"]["mean"] == pytest.approx(
        (4188 * .05 + (540 - 1800 * .15) + 12 * .85) / 6000)
    assert public["calibration"]["brier"]["by_arm"]["R"]["mean"] == pytest.approx(np.mean((y - scores)**2))


def test_synthetic_aggregate_full_shape():
    y = np.zeros((6, 1000), bool)
    y[:, :90] = True
    p = np.full((*y.shape, 205), .09)
    p[:, :, m.ARMS.index("EPR")] = y
    result = m.summarize(y, p, y)
    assert result["calibration"]["pass"]
    assert result["discrimination"]["specific_pass"]
    assert result["discrimination"]["epr_minus_best"]["ci95"] == [.5, .5]
    assert result["controls"]["sham"]["at_least_epr"] == 0
    assert result["discrimination"]["auc"]["raw_R"]["mean"] == 1
    assert "NaN" not in json.dumps(result, allow_nan=False)
    p[:, :, 4] = .99
    assert not m.summarize(y, p, y)["calibration"]["pass"]


def test_generated_feedback_to_flash_scores(tmp_path, monkeypatch):
    rng = np.random.default_rng(12)
    files = [Path(f"p{k % 16}/SE001/Test/CBGazeNo/{k}.edf") for k in range(321)]

    def generated(path, channels):
        # Six feedback edges per input, with 232 errors overall.
        x = np.zeros((3100, 8))
        x[:, :5] = rng.normal(size=(3100, 5))
        for j in range(6):
            o = 100 + 500 * j
            x[o:o+300, 5] = 1
            x[o+176:o+300, 6] = 1 + (j == 0 and int(path.stem) < 232)
            x[o-1, 7] = 1
        return dict(signal=x, labels=channels, units=["uV"] * 5, sample_rate=256)

    monkeypatch.setattr(m, "REPS", 2)
    monkeypatch.setattr(m.edf, "read_edf", generated)
    models = m.external(sorted(files))
    weights = [model.w.copy() for model in models]
    assert len(weights) == 3 and not np.array_equal(weights[1], weights[0])
    path = tmp_path / "events.tsv"
    samples = 240 + np.arange(100)[:, None] * 1000 + np.arange(10) * 75
    y = np.zeros(samples.shape, bool)
    y[10:, 3] = True
    lines = ["sample\ttrial_type"]
    for s, positive in zip(samples.ravel(), y.ravel(), strict=True):
        lines.extend([f"{s}\t{'target' if positive else 'nontarget'}", f"{s}\tdisplay"])
    path.write_text("\n".join(lines))
    x = rng.normal(size=(19, 101000))
    t = np.arange(20300) / 60
    gaze = rng.normal(size=(3, len(t)))
    monkeypatch.setattr(m, "streams", lambda *_: (x, t, gaze))
    power = runpy.run_path(str(m.C6))["band_logpow"]
    data = m.destination((None, None, path), 0, {"display": [0., 0.]}, models, power)
    assert [a.shape[1] for a in data[:-1]] == [9, 304, 68, 3]
    pred = m.predict_person(data, m.shifts()[0])
    assert pred.shape == (1000, 11) and np.isfinite(pred).all()
    for model, w in zip(models, weights, strict=True):
        np.testing.assert_array_equal(model.w, w)
    np.testing.assert_array_equal(data[-1], y.ravel())
    stats = m.summarize([data[-1]] * 6, [pred] * 6, [data[-2][:, 0]] * 6)
    assert stats["targets"] == 540 and stats["replicates"] == 2
    assert set(stats["reliability_bins"]) == set(m.ARMS)


def test_private_output_fails_closed(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    for key in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        monkeypatch.setenv(key, "-1")
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        monkeypatch.setenv(key, "1")

    def broken(root, info):
        print("synthetic-sensitive")
        m.inventory(root, ["synthetic-sensitive"])

    monkeypatch.setattr(m, "replay", broken)
    assert m.main(["--output", "mock"]) == 2
    folder = tmp_path / "derived" / m.HERE.name / "mock"
    assert json.loads((folder / "invalid.json").read_text()) == {"status": "invalid", "stage": "inventory"}
    assert not (folder / "aggregate.json").exists()
    assert "synthetic-sensitive" not in "".join(capsys.readouterr())
    monkeypatch.setattr(m, "replay", lambda *a: ({}, {}))
    assert m.main(["--output", "mock"]) == 2
    assert m.main(["--output", "../escape"]) == 2
    assert m.main(["--output", "ok"]) == 0
    out = json.loads((folder.parent / "ok/aggregate.json").read_text())
    assert out["status"] == "complete"
    assert str(tmp_path) not in json.dumps(out)
