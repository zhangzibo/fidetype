"""Generated windows only. Independent scalar spectral and calibration checks."""

from dataclasses import replace
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
import pytest
from scipy.special import expit  # type: ignore[import]

from fidetype.ghost.detectors import attention, errp


Float = NDArray[np.float64]


def _windows(n: int = 2) -> Float:
    rng = np.random.default_rng(73)
    x = rng.normal(size=(n, 14, 8192))
    t = np.arange(8192) / 2048
    for i, hz in enumerate((0.5, 4, 8, 13, 1, 30, 3.5, 4, 7.5, 8, 12.5, 13, 29.5, 30)):
        x[:, i] += (i + 1) * (np.sin(2 * np.pi * hz * t) + 0.2 * t)
    x[:, :, 4096:] *= 2.5
    return x


def _reference(window: Float) -> Float:
    # Direct per-lead least squares, explicit periodic taper and FFT density.
    leads = [window[0] - window[1], window[2] - window[3]]
    leads.extend(window[ch] - (window[4] + window[5]) / 2 for ch in range(6, 14))
    t = np.arange(512)
    design = np.column_stack((t, np.ones(512)))
    taper = 0.5 - 0.5 * np.cos(2 * np.pi * t / 512)
    hz = np.fft.rfftfreq(512, d=1 / 256)
    out: list[float] = []
    for channels, edges in ((range(2), (0.5, 4, 8, 13)), (range(2, 10), (1, 4, 8, 13, 30))):
        for start in (0, 4096):
            for ch in channels:
                x = leads[ch][start:start + 4096].reshape(512, 8).mean(1)
                if ch < 2:
                    step = np.diff(x)
                    out.extend(np.log(np.array([np.std(x), x.max() - x.min(),
                                                np.sqrt(step @ step / 511),
                                                np.percentile(abs(step), 95)]) + 1e-6))
                trend = design @ np.linalg.lstsq(design, x, rcond=None)[0]
                power = abs(np.fft.rfft(taper * (x - trend))) ** 2 / (256 * (taper @ taper))
                power[1:-1] *= 2
                for lo, hi in zip(edges, edges[1:]):
                    out.append(np.log(power[(hz >= lo) & (hz < hi)].sum() * 0.5 + 1e-12))
    return np.asarray(out, dtype=np.float64)


def test_window_parity_and_channel_order() -> None:
    assert Path(attention.__file__).resolve() == (
        Path(__file__).resolve().parents[1] / "src/fidetype/ghost/detectors/attention.py")
    assert attention.CHANNELS == ("eog_up", "eog_down", "eog_left", "eog_right", "left_ear",
                                  "right_ear", "Fz", "FCz", "Cz", "CPz", "Pz", "POz", "O1", "O2")
    windows = _windows()
    windows.flags.writeable = False
    x = attention.features(windows)
    assert x.dtype == np.float64 and x.shape == (2, 92)
    np.testing.assert_allclose(x, np.stack([_reference(w) for w in windows]), rtol=1e-11, atol=1e-11)


def test_halves_cutoff_and_batch_isolation(monkeypatch: pytest.MonkeyPatch) -> None:
    rng = np.random.default_rng(22)
    recording = rng.normal(size=(14, 10_000))
    s = 9000
    batch = _windows(3)
    batch[1] = recording[:, s - 8397:s - 205]
    expected = attention.features(batch)
    recording[:, :s - 8397] = np.nan
    recording[:, s - 205:] = np.inf
    batch[1] = recording[:, s - 8397:s - 205]
    batch[0] *= -19
    batch[2, :, 4096:] *= 31
    monkeypatch.setattr(attention, "_BATCH", 1)
    actual = attention.features(batch)
    np.testing.assert_allclose(actual[1], expected[1], rtol=1e-12, atol=1e-12)
    for block in (slice(0, 14), slice(28, 60)):
        np.testing.assert_allclose(actual[2, block], expected[2, block], rtol=1e-12, atol=1e-12)
    assert not np.allclose(actual[2, 14:28], expected[2, 14:28])
    assert not np.allclose(actual[2, 60:], expected[2, 60:])


def test_reference_and_constant_half() -> None:
    raw = _windows(1)
    raw[0, 0, :4096] = raw[0, 1, :4096]
    x = attention.features(raw)[0]
    np.testing.assert_allclose(x[:4], np.log(1e-6))
    np.testing.assert_allclose(x[4:7], np.log(1e-12))
    # A common perturbation on both ears and every scalp lead cancels.
    raw[:, 4:] += np.sin(np.arange(8192) / 11)
    np.testing.assert_allclose(attention.features(raw)[0], x, atol=1e-11)
    raw[:, 4] += np.cos(np.arange(8192) / 79)
    shifted = attention.features(raw)[0]
    np.testing.assert_allclose(shifted[:28], x[:28])
    assert not np.allclose(shifted[28:], x[28:])


def _matrices(width: int) -> tuple[Float, Float, Float, Float]:
    rng = np.random.default_rng(37)
    train = rng.normal(size=(45, width))
    cal = rng.normal(size=(19, width)) + 0.7
    return train, (np.arange(45) % 3 == 0).astype(float), cal, (np.arange(19) % 2).astype(float)


@pytest.mark.parametrize("width", [28, 92])
def test_pinned_fit_and_raw_forecast(width: int) -> None:
    train, y, cal, yc = _matrices(width)
    model = attention.AttentionDetector.fit(train, y, cal, yc)
    center = np.mean(train, axis=0)
    sd = np.maximum(np.std(train, axis=0, ddof=0), 1e-6)
    w, b = errp.logistic_fit((train - center) / sd, y, lam=0.1, balanced=True)
    scores = ((cal - center) / sd) @ w + b
    a, c = errp.platt_fit(scores, yc, lam=1e-3)
    q = expit(a * scores + c)
    # Independently check the two penalized score equations, including the
    # unpenalized intercepts and the different weighting at calibration.
    z = (train - center) / sd
    residual = (expit(z @ w + b) - y) / np.where(y == 1, 2 * y.sum(), 2 * (1 - y).sum())
    np.testing.assert_allclose(z.T @ residual + 0.1 * w, 0, atol=3e-5)
    assert abs(residual.sum()) < 3e-5
    assert abs(scores @ (q - yc) / len(yc) + 0.001 * a) < 3e-5
    assert abs((q - yc).mean()) < 3e-5
    threshold = y.sum() / len(y)
    band = np.percentile(abs(q - threshold), 20, method="linear")
    assert model.threshold == threshold and model.abstain_band == pytest.approx(band)
    np.testing.assert_allclose(model.probabilities(cal), q, atol=1e-12)
    raw = _windows()
    independent = np.stack([_reference(w) for w in raw])[:, :width]
    expected = expit(a * (((independent - center) / sd) @ w + b) + c)
    batch = model.probabilities(attention.features(raw)[:, :width])
    np.testing.assert_allclose(batch, expected, atol=1e-10)
    assert batch.shape == (2,) and batch.dtype == np.float64
    for window, risk in zip(raw, batch):
        forecast = model.forecast(window)
        assert forecast.q == pytest.approx(risk)
        assert forecast.abstain is bool(abs(risk - threshold) < band)
    # No caller array is a retained source for the fitted transformation.
    train[:] = cal[:] = np.nan
    y[:] = yc[:] = 0
    np.testing.assert_allclose(model.probabilities(independent), expected, atol=1e-10)
    assert not hasattr(model, "predict")


def test_training_only_scale_floor() -> None:
    train, y, cal, yc = _matrices(28)
    train[:, 0] *= 1e-8
    train[:, 1] = 5
    cal[:, :2] *= 9
    model = attention.AttentionDetector.fit(train, y, cal, yc)
    np.testing.assert_array_equal(model._scale[:2], [1e-6, 1e-6])
    np.testing.assert_allclose(model._center, train.mean(axis=0))


def test_abstention_is_strict() -> None:
    model = attention.AttentionDetector.fit(*_matrices(28))
    model = replace(model, _a=0.0, _c=0.0, threshold=0.25, abstain_band=0.25)
    window = _windows(1)[0]
    assert model.forecast(window) == (0.5, False)
    assert replace(model, abstain_band=0.251).forecast(window) == (0.5, True)


@pytest.mark.parametrize("bad", ["nan", "inf", "physical", "vertical", "horizontal", "short", "width"])
def test_bad_windows_rejected_by_both_arms(bad: str) -> None:
    window = _windows(1)[0]
    if bad in ("nan", "inf"):
        window[-1, -1] = float(bad)
    elif bad == "physical":
        window[7] = 0
    elif bad in ("vertical", "horizontal"):
        channel = 0 if bad == "vertical" else 2
        window[channel] = window[channel + 1]
    elif bad == "short":
        window = window[:, :-1]
    else:
        window = window[:-1]
    with pytest.raises(ValueError):
        attention.features(window[None])
    for width in (28, 92):
        with pytest.raises(ValueError):
            attention.AttentionDetector.fit(*_matrices(width)).forecast(window)


@pytest.mark.parametrize("role", ["fit", "cal"])
@pytest.mark.parametrize("bad", ["width", "missing", "one-class", "fraction", "nonfinite"])
def test_fit_rejects_invalid_roles(role: str, bad: str) -> None:
    train, y, cal, yc = _matrices(28)
    x, labels = (train, y) if role == "fit" else (cal, yc)
    if bad == "width":
        x = x[:, :-1]
    if bad == "missing":
        labels = labels[:-1]
    if bad == "one-class":
        labels[:] = 0
    if bad == "fraction":
        labels[0] = 0.5
    if bad == "nonfinite":
        x[0, 0] = np.nan
    with pytest.raises(ValueError):
        if role == "fit":
            attention.AttentionDetector.fit(x, labels, cal, yc)
        else:
            attention.AttentionDetector.fit(train, y, x, labels)


def test_rejects_nonfinite_parameters_and_scores(monkeypatch: pytest.MonkeyPatch) -> None:
    fit = attention.AttentionDetector.fit
    args = _matrices(28)
    model = fit(*args)
    with pytest.raises(ValueError):
        model.probabilities(np.zeros((1, 92)))
    with pytest.raises(ValueError):
        model.probabilities(np.full((1, 28), np.nan))
    with monkeypatch.context() as patch:
        patch.setattr(errp, "logistic_fit", lambda *a, **kw: (np.zeros(28), np.inf))
        with pytest.raises(ValueError):
            fit(*args)
    with monkeypatch.context() as patch:
        patch.setattr(errp, "platt_fit", lambda *a, **kw: (np.nan, 0.0))
        with pytest.raises(ValueError):
            fit(*args)
    monkeypatch.setattr(errp, "logistic_score", lambda *a: np.array([np.inf]))
    with pytest.raises(ValueError):
        model.probabilities(args[0])
