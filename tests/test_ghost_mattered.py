"""Mattered detector (ghost G2.2) on synthetic epochs. Fast; no ds009147 data needed."""

from __future__ import annotations

import numpy as np
import pytest

from fidetype.ghost.contract import Detector, Epoch, StateEvent, emit
from fidetype.ghost.detectors import MatteredDetector
from fidetype.ghost.detectors.mattered import (
    DS009147_CHANNELS, EEG_CHANNELS, N_ARTEFACT, STRICT_CHANNELS, artefact_names, eeg_columns, eeg_names,
    epoch_features,
)

FS = 500.0
S = 1750  # (-1.0, 2.5) s
CH = list(DS009147_CHANNELS)
T0 = -1.0


def _make(n: int, seed: int, gain: float = 6.0, scale: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """Epochs (n, 31, 1750): class 1 has a parietal positivity 0.5-0.8 s after onset."""
    rng = np.random.default_rng(seed)
    t = T0 + np.arange(S) / FS
    y = np.arange(n) % 2
    x = rng.normal(0.0, 4.0, (n, len(CH), S))
    bump = np.exp(-0.5 * ((t - 0.65) / 0.08) ** 2)
    par = [CH.index(c) for c in ("Pz", "P3", "P4", "CP1", "CP2")]
    for i in range(n):
        if y[i] == 1:
            x[i, par] += gain * bump
    return x * scale, y


def _auc(p: np.ndarray, y: np.ndarray) -> float:
    pos, neg = p[y == 1], p[y == 0]
    return float((pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean())


@pytest.fixture(scope="module")
def data():
    return _make(80, 0), _make(40, 1), _make(40, 2)


@pytest.fixture(scope="module")
def fitted(data):
    (tr, ytr), (ca, yca), _ = data
    return MatteredDetector(needs_baseline=False).fit(tr, ytr, ca, yca)


def _ep(x: np.ndarray, fs: float = FS, channels=None) -> Epoch:
    return Epoch(data=x, fs=fs, channels=CH if channels is None else channels, t0=T0, t1=2.5, marker="item_onset")


def test_protocol_conformance():
    det = MatteredDetector()
    assert isinstance(det, Detector)
    assert det.state == "mattered" and det.sources == ("eeg",)
    assert det.window == (-1.0, 2.5) and det.needs_baseline


def test_feature_shapes_and_names():
    x, _ = _make(3, 9)
    A, E, mx = epoch_features(x, FS, CH, t0=T0)
    assert A.shape == (3, N_ARTEFACT) and E.shape == (3, 224) and mx.shape == (3,)
    assert len(artefact_names()) == N_ARTEFACT and len(eeg_names()) == 224
    assert len(eeg_columns("strict")) == 8 * len(STRICT_CHANNELS) == 176
    assert len(eeg_columns("full")) == 8 * len(EEG_CHANNELS)
    assert np.all(np.isfinite(A)) and np.all(np.isfinite(E))


@pytest.mark.parametrize("fs_, n", [("artefact", 18), ("full", 242), ("strict", 194)])
def test_feature_counts(data, fs_, n):
    (tr, _), _, _ = data
    assert MatteredDetector(feature_set=fs_, needs_baseline=False).raw_features(tr[:2]).shape == (2, n)


def test_reference_invariance():
    """With Fp1 stored, adding one signal to every channel (a reference change) leaves the features unchanged."""
    x, _ = _make(2, 3)
    x = np.concatenate([x, np.random.default_rng(6).normal(0, 30, (2, 1, S))], axis=1)
    common = np.random.default_rng(4).normal(0, 50, S)
    a1, e1, _ = epoch_features(x, FS, CH + ["Fp1"])
    a2, e2, _ = epoch_features(x + common, FS, CH + ["Fp1"])
    assert np.allclose(a1, a2, atol=1e-6) and np.allclose(e1, e2, atol=1e-6)


def test_fp1_channel_used_if_present():
    x, _ = _make(2, 3)
    fp1 = np.random.default_rng(5).normal(0, 30, (2, 1, S))
    a_no, _, _ = epoch_features(x, FS, CH)
    a_yes, _, _ = epoch_features(np.concatenate([x, fp1], axis=1), FS, CH + ["Fp1"])
    assert not np.allclose(a_no[:, 1], a_yes[:, 1])


def test_informative_and_valid(fitted, data):
    _, _, (te, yte) = data
    p = fitted.predict_proba(te)
    assert np.all((p >= 0) & (p <= 1))
    assert _auc(p, yte) > 0.8
    pr, ab = fitted.predict(_ep(te[0]))
    assert 0.0 <= pr <= 1.0 and isinstance(ab, bool)
    assert fitted.calibration_id.startswith("mattered-")


def test_artefact_model_blind_to_parietal_erp(data):
    (tr, ytr), (ca, yca), (te, yte) = data
    det = MatteredDetector(feature_set="artefact", needs_baseline=False).fit(tr, ytr, ca, yca)
    assert _auc(det.predict_proba(te), yte) < 0.75


def test_emit_and_roundtrip(fitted, data):
    _, _, (te, _) = data
    ev = emit(fitted, _ep(te[0]), t_emit=3.0)
    assert isinstance(ev, StateEvent) and ev.state == "mattered"
    fresh = MatteredDetector.from_bytes(fitted.to_bytes())
    assert fresh.calibration_id == fitted.calibration_id
    assert np.allclose(fresh.predict_proba(te[:5]), fitted.predict_proba(te[:5]))
    assert fresh.tau == fitted.tau


def test_calibration_split_only(data):
    (tr, ytr), (ca, yca), _ = data
    det = MatteredDetector(needs_baseline=False)
    det.fit_features(det.raw_features(tr), ytr)
    w = det.w.copy()
    det.calibrate_features(det.raw_features(ca), yca)
    assert np.array_equal(w, det.w)
    # tau is the base rate of fit + calibration rows
    assert det.tau == pytest.approx((ytr.sum() + yca.sum()) / (len(ytr) + len(yca)))


def test_abstain_band(fitted, data):
    (_, _), (ca, _), _ = data
    p = fitted.proba_features(fitted.raw_features(ca))
    rate = fitted.abstains(p).mean()
    assert 0.05 <= rate <= 0.4


def test_one_class_rejected(data):
    (tr, ytr), (ca, _), _ = data
    with pytest.raises(ValueError):
        MatteredDetector(needs_baseline=False).fit(tr, np.zeros_like(ytr), ca, np.ones(len(ca), int))
    det = MatteredDetector(needs_baseline=False)
    det.fit_features(det.raw_features(tr), ytr)
    with pytest.raises(ValueError, match="both classes"):
        det.calibrate_features(det.raw_features(ca), np.ones(len(ca), int))


def test_fs_and_channels_checked(fitted, data):
    _, _, (te, _) = data
    with pytest.raises(ValueError, match="fs"):
        fitted.predict(_ep(te[0], fs=250.0))
    with pytest.raises(ValueError, match="lacks"):
        fitted.predict(_ep(te[0][:-1], channels=CH[:-1]))
    with pytest.raises(ValueError, match="channels must include"):
        MatteredDetector(channels=CH[:-1])
    with pytest.raises(ValueError):
        fitted.predict(_ep(te[0][:, :800]))


def test_non_finite_and_flat_abstain(fitted, data):
    _, _, (te, _) = data
    x = te[0].copy()
    x[3, 10] = np.nan
    assert fitted.predict(_ep(x)) == (0.5, True)
    x = te[0].copy()
    x[5] = 0.0
    assert fitted.predict(_ep(x)) == (0.5, True)


def test_unfitted_raises(data):
    _, _, (te, _) = data
    with pytest.raises(RuntimeError):
        MatteredDetector(needs_baseline=False).predict(_ep(te[0]))


def test_needs_baseline_path(data):
    (tr, ytr), (ca, yca), _ = data
    det = MatteredDetector()
    with pytest.raises(RuntimeError, match="baseline"):
        det.fit(tr, ytr, ca, yca)
    det.set_baseline(tr)
    det.fit(tr, ytr, ca, yca)
    nob = MatteredDetector()
    nob.fit_features(det.features(tr), ytr, population_sd=det.population_sd).calibrate_features(det.features(ca), yca)
    te2, y2 = _make(60, 5, scale=3.0)
    with pytest.raises(RuntimeError, match="baseline"):
        nob.predict(_ep(te2[0]))
    nob.set_baseline(te2)
    p, ab = nob.predict(_ep(te2[0]))
    assert 0.0 <= p <= 1.0 and isinstance(ab, bool)
    assert _auc(nob.predict_proba(te2), y2) > 0.8
    with pytest.raises(ValueError):
        nob.set_baseline()
    with pytest.raises(ValueError):
        nob.set_baseline(features=np.zeros((5, 3)))


def test_set_baseline_needs_flag(data):
    (tr, _), _, _ = data
    with pytest.raises(ValueError, match="needs_baseline"):
        MatteredDetector(needs_baseline=False).set_baseline(tr)


def test_to_bytes_without_baseline(data):
    (tr, ytr), (ca, yca), (te, _) = data
    det = MatteredDetector().set_baseline(tr).fit(tr, ytr, ca, yca)
    full = MatteredDetector.from_bytes(det.to_bytes())
    assert full.baseline_mu is not None and full.calibration_id == det.calibration_id
    bare = MatteredDetector.from_bytes(det.to_bytes(include_baseline=False))
    assert bare.baseline_mu is None and bare.needs_baseline
    with pytest.raises(RuntimeError, match="baseline"):
        bare.predict(_ep(te[0]))
    bare.set_baseline(tr)
    assert bare.calibration_id == det.calibration_id
    assert np.allclose(bare.predict_proba(te[:5]), det.predict_proba(te[:5]))


def test_baseline_needs_min_rows(data):
    (tr, ytr), (ca, yca), _ = data
    det = MatteredDetector()
    with pytest.raises(ValueError, match="at least 60 rows"):
        det.set_baseline(tr[:59])
    det.set_baseline(tr[:60])
    small = MatteredDetector(min_baseline_rows=10).set_baseline(tr[:10])
    assert small.baseline_mu is not None
    with pytest.raises(ValueError):
        MatteredDetector(min_baseline_rows=1)
    det.fit(tr, ytr, ca, yca)
    assert MatteredDetector.from_bytes(det.to_bytes()).min_baseline_rows == 60


def test_flat_baseline_feature_does_not_saturate(data):
    """A baseline whose features are all flat (60 copies of one epoch) stays bounded on a raw epoch."""
    (tr, ytr), (ca, yca), (te, _) = data
    det = MatteredDetector().set_baseline(tr).fit(tr, ytr, ca, yca)
    assert det.population_sd is not None
    flat = np.repeat(te[:1], 60, axis=0)
    det.set_baseline(flat)
    assert np.all(det.baseline_sd < 1e-6)  # SD 0 (+1e-9) before the floor
    sd = det.baseline_sd_effective()
    assert np.all(sd >= 0.1 * det.population_sd - 1e-12) and np.all(sd >= 1e-3)
    z = det.features(te[1:4])
    assert np.all(np.isfinite(z)) and np.abs(z).max() < 1e3  # without the floor: about 1e9
    assert np.all(np.isfinite(det.predict_proba(te[1:4])))
    # One flat feature in an otherwise normal baseline: raw epochs stay unsaturated.
    base = det.raw_features(tr[:60])
    base[:, 0] = base[:, 0].mean()
    det.set_baseline(features=base)
    p = det.predict_proba(te[:10])
    assert np.all(np.isfinite(p)) and np.all((p > 1e-6) & (p < 1 - 1e-6))
    sd = det.baseline_sd_effective()
    # the floor survives serialisation
    fresh = MatteredDetector.from_bytes(det.to_bytes())
    assert np.allclose(fresh.baseline_sd_effective(), sd)

def test_longer_epoch_is_cropped(fitted, data):
    _, _, (te, _) = data
    longer = np.concatenate([te[0], np.random.default_rng(7).normal(0, 500, (te.shape[1], 300))], axis=1)
    assert fitted.predict(_ep(longer)) == fitted.predict(_ep(te[0]))


def test_population_sd_checks_and_warning(data):
    (tr, ytr), (ca, yca), _ = data
    det = MatteredDetector().set_baseline(tr)
    F = det.features(tr)
    with pytest.raises(ValueError, match="population_sd"):
        det.fit_features(F, ytr, population_sd=np.ones(3))
    with pytest.warns(UserWarning, match="population_sd"):
        det.fit_features(F, ytr)
    assert det.population_sd is None
    det.fit_features(F, ytr, population_sd=np.ones(F.shape[1]))
    assert det.population_sd is not None


@pytest.mark.parametrize("bad", [True, 2.5, "60", 1])
def test_min_baseline_rows_validated(bad):
    with pytest.raises(ValueError, match="min_baseline_rows"):
        MatteredDetector(min_baseline_rows=bad)


def test_normalise_per_person_matches_set_baseline(data):
    (tr, ytr), (ca, yca), (te, _) = data
    det = MatteredDetector().set_baseline(tr).fit(tr, ytr, ca, yca)
    raw = det.raw_features(te)
    groups = np.zeros(len(raw), int)
    Z = MatteredDetector.normalise_per_person(raw, groups, population_sd=det.population_sd)
    ref = MatteredDetector.apply_baseline(raw, raw.mean(0), raw.std(0), det.population_sd)
    assert np.allclose(Z, ref)


def test_old_bytes_without_floor_keys_load(data):
    """Bytes from the version before the floor (no psd / min_rows keys) still load, with a new id."""
    import io
    (tr, ytr), (ca, yca), _ = data
    det = MatteredDetector().set_baseline(tr).fit(tr, ytr, ca, yca)
    z = np.load(io.BytesIO(det.to_bytes()), allow_pickle=False)
    old = {k: z[k] for k in z.files if k not in ("psd", "min_rows")}
    buf = io.BytesIO()
    np.savez(buf, **old)
    loaded = MatteredDetector.from_bytes(buf.getvalue())
    assert loaded.population_sd is None and loaded.min_baseline_rows == 60
    assert loaded.calibration_id != det.calibration_id


def test_reference_is_fp1_flag(data):
    (tr, ytr), (ca, yca), _ = data
    with pytest.raises(ValueError, match="FP1"):
        MatteredDetector(reference_is_fp1=False)
    with pytest.raises(ValueError, match="Fp1"):
        epoch_features(tr[:2], FS, CH, reference_is_fp1=False)
    fp1 = np.random.default_rng(8).normal(0, 20, (len(tr), 1, S))
    fpc = np.random.default_rng(9).normal(0, 20, (len(ca), 1, S))
    det = MatteredDetector(channels=CH + ["Fp1"], reference_is_fp1=False, needs_baseline=False)
    det.fit(np.concatenate([tr, fp1], 1), ytr, np.concatenate([ca, fpc], 1), yca)
    fresh = MatteredDetector.from_bytes(det.to_bytes())
    assert fresh.reference_is_fp1 is False and fresh.calibration_id == det.calibration_id
    # the default keeps the earlier serialised form (no extra key)
    import io
    d0 = MatteredDetector(needs_baseline=False).fit(tr, ytr, ca, yca)
    assert "ref_fp1" not in np.load(io.BytesIO(d0.to_bytes())).files
