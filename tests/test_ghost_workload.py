"""Workload detector (card C5) on synthetic windows. Fast; no STEW data needed."""

from __future__ import annotations

import numpy as np
import pytest

from fidetype.ghost.contract import Detector, Epoch, StateEvent, emit
from fidetype.ghost.detectors import WorkloadDetector
from fidetype.ghost.detectors.workload import EPOC_CHANNELS, N_ARTEFACT

FS = 128.0
S = 512
CH = list(EPOC_CHANNELS)


def _make(n: int, seed: int, alpha_gain: float = 3.0, scale: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """Windows (n, 14, 512): class 0 has strong 10 Hz alpha on posterior channels, class 1 weaker."""
    rng = np.random.default_rng(seed)
    t = np.arange(S) / FS
    y = np.arange(n) % 2
    x = rng.normal(0.0, 5.0, (n, len(CH), S)) + 4000.0
    post = [CH.index(c) for c in ("O1", "O2", "P7", "P8")]
    for i in range(n):
        amp = alpha_gain * (1.0 if y[i] == 0 else 0.3) * 5.0
        ph = rng.uniform(0, 2 * np.pi)
        x[i, post] += amp * np.sin(2 * np.pi * 10.0 * t + ph)
    return x * scale, y


def _auc(p: np.ndarray, y: np.ndarray) -> float:
    pos, neg = p[y == 1], p[y == 0]
    return float((pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean())


@pytest.fixture(scope="module")
def data():
    return _make(120, 0), _make(60, 1), _make(60, 2)


@pytest.fixture(scope="module")
def fitted(data):
    (tr, ytr), (ca, yca), _ = data
    return WorkloadDetector().fit(tr, ytr, ca, yca)


def _ep(x: np.ndarray, fs: float = FS, channels=None) -> Epoch:
    return Epoch(data=x, fs=fs, channels=CH if channels is None else channels, t0=0.0, t1=4.0)


def test_protocol_conformance():
    det = WorkloadDetector()
    assert isinstance(det, Detector)
    assert det.state == "workload" and det.sources == ("eeg",)
    assert det.window == (0.0, 4.0)


@pytest.mark.parametrize("fs_, n", [("artefact", 14), ("full", 70), ("strict", 38)])
def test_feature_counts(data, fs_, n):
    (tr, _), _, _ = data
    F = WorkloadDetector(feature_set=fs_).raw_features(tr[:3])
    assert F.shape == (3, n) and np.all(np.isfinite(F))
    assert N_ARTEFACT == 14


def test_informative_and_valid(fitted, data):
    _, _, (te, yte) = data
    p = fitted.predict_proba(te)
    assert np.all((p >= 0) & (p <= 1))
    assert _auc(p, yte) > 0.9
    single = [fitted.predict(_ep(w)) for w in te[:4]]
    assert np.allclose([s[0] for s in single], p[:4])
    assert all(isinstance(s[1], bool) for s in single)


def test_artefact_model_blind_to_posterior_alpha(data):
    (tr, ytr), (ca, yca), (te, yte) = data
    det = WorkloadDetector(feature_set="artefact").fit(tr, ytr, ca, yca)
    assert abs(_auc(det.predict_proba(te), yte) - 0.5) < 0.2


def test_emit_and_roundtrip(fitted, data):
    _, _, (te, _) = data
    ev = emit(fitted, _ep(te[0]), t_emit=4.01, provenance={"dataset": "synthetic"})
    assert isinstance(ev, StateEvent) and ev.state == "workload"
    assert ev.calibration_id.startswith("workload-")
    assert StateEvent.from_dict(ev.to_dict()) == ev
    again = WorkloadDetector.from_bytes(fitted.to_bytes())
    assert again.calibration_id == fitted.calibration_id
    assert np.allclose(again.predict_proba(te[:5]), fitted.predict_proba(te[:5]))


def test_calibration_split_only(data):
    (tr, ytr), (ca, yca), _ = data
    a = WorkloadDetector().fit(tr, ytr, ca, yca)
    ca2, yca2 = _make(60, 9)
    b = WorkloadDetector().fit(tr, ytr, ca2, yca2)
    assert a.w is not None and b.w is not None
    assert np.array_equal(a.w, b.w) and a.b == b.b
    assert a.platt != b.platt and a.calibration_id != b.calibration_id


def test_abstain_band(fitted, data):
    _, (ca, _), (te, _) = data
    ab_cal = fitted.abstains(fitted.predict_proba(ca))
    assert abs(ab_cal.mean() - 0.20) <= 0.05
    (tr, ytr), (ca2, yca2), _ = data
    none = WorkloadDetector(abstain_fraction=0.0).fit(tr, ytr, ca2, yca2)
    assert not none.abstains(none.predict_proba(te)).any()


def test_one_class_rejected(data):
    (tr, ytr), (ca, _), _ = data
    with pytest.raises(ValueError, match="calibration split needs both classes"):
        WorkloadDetector().fit(tr, ytr, ca[:10], np.zeros(10, dtype=int))
    with pytest.raises(ValueError):
        WorkloadDetector().fit(tr[:10], np.ones(10, dtype=int), ca, np.arange(len(ca)) % 2)


def test_fs_and_channels_checked(fitted, data):
    _, _, (te, _) = data
    with pytest.raises(ValueError):
        fitted.predict(_ep(te[0], fs=256.0))
    with pytest.raises(ValueError):
        fitted.predict(_ep(te[0][:2], channels=["AF3", "F7"]))
    with pytest.raises(ValueError):
        WorkloadDetector(channels=["O1", "O2"])


def test_non_finite_and_flat_abstain(fitted, data):
    _, _, (te, _) = data
    x = te[0].copy()
    x[3, 10] = np.nan
    assert fitted.predict(_ep(x)) == (0.5, True)
    x = te[0].copy()
    x[5] = 1.0
    assert fitted.predict(_ep(x)) == (0.5, True)


def test_unfitted_raises(data):
    _, _, (te, _) = data
    with pytest.raises(RuntimeError):
        WorkloadDetector().predict(_ep(te[0]))


def test_needs_baseline_path(data):
    (tr, ytr), (ca, yca), (te, yte) = data
    det = WorkloadDetector(needs_baseline=True)
    det.set_baseline(tr)
    det.fit(tr, ytr, ca, yca)
    fresh = WorkloadDetector.from_bytes(det.to_bytes())
    assert fresh.needs_baseline and fresh.calibration_id == det.calibration_id
    nob = WorkloadDetector(needs_baseline=True)
    nob.fit_features(det.features(tr), ytr, population_sd=det.population_sd).calibrate_features(det.features(ca), yca)
    with pytest.raises(RuntimeError, match="baseline"):
        nob.predict(_ep(te[0]))
    # A new person with a gain shift (x3 amplitude, +ln 9 on every log power):
    # the per-user baseline is set from their own unlabelled windows.
    te2, y2 = _make(60, 5, scale=3.0)
    nob.set_baseline(te2)
    p, ab = nob.predict(_ep(te2[0]))
    assert 0.0 <= p <= 1.0 and isinstance(ab, bool)
    assert _auc(nob.predict_proba(te2), y2) > 0.8
    with pytest.raises(ValueError):
        nob.set_baseline()


def test_set_baseline_needs_flag(data):
    (tr, _), _, _ = data
    with pytest.raises(ValueError, match="needs_baseline"):
        WorkloadDetector().set_baseline(tr)


def test_to_bytes_without_baseline(data):
    (tr, ytr), (ca, yca), (te, _) = data
    det = WorkloadDetector(needs_baseline=True).set_baseline(tr).fit(tr, ytr, ca, yca)
    full = WorkloadDetector.from_bytes(det.to_bytes())
    assert full.baseline_mu is not None
    bare = WorkloadDetector.from_bytes(det.to_bytes(include_baseline=False))
    assert bare.baseline_mu is None and bare.needs_baseline
    with pytest.raises(RuntimeError, match="baseline"):
        bare.predict(_ep(te[0]))
    bare.set_baseline(tr)
    assert bare.calibration_id == det.calibration_id
    assert np.allclose(bare.predict_proba(te[:5]), det.predict_proba(te[:5]))


def test_baseline_needs_min_rows(data):
    (tr, ytr), (ca, yca), _ = data
    det = WorkloadDetector(needs_baseline=True)
    with pytest.raises(ValueError, match="at least 60 rows"):
        det.set_baseline(tr[:59])
    det.set_baseline(tr[:60])
    assert WorkloadDetector(needs_baseline=True, min_baseline_rows=10).set_baseline(tr[:10]).baseline_mu is not None
    det.fit(tr, ytr, ca, yca)
    assert WorkloadDetector.from_bytes(det.to_bytes()).min_baseline_rows == 60


def test_flat_baseline_feature_does_not_saturate(data):
    """A baseline whose features are all flat (60 copies of one window) stays bounded on a raw window."""
    (tr, ytr), (ca, yca), (te, _) = data
    det = WorkloadDetector(needs_baseline=True).set_baseline(tr).fit(tr, ytr, ca, yca)
    assert det.population_sd is not None
    flat = np.repeat(te[:1], 60, axis=0)
    det.set_baseline(flat)
    assert np.all(det.baseline_sd < 1e-6)  # SD 0 (+1e-9) before the floor
    sd = det.baseline_sd_effective()
    assert np.all(sd >= 0.1 * det.population_sd - 1e-12) and np.all(sd >= 1e-3)
    z = det.features(te[1:4])
    assert np.all(np.isfinite(z)) and np.abs(z).max() < 1e3  # without the floor: about 1e9
    assert np.all(np.isfinite(det.predict_proba(te[1:4])))
    # One flat feature in an otherwise normal baseline: raw windows stay unsaturated.
    base = det.raw_features(tr[:60])
    base[:, 0] = base[:, 0].mean()
    det.set_baseline(features=base)
    p = det.predict_proba(te[:10])
    assert np.all(np.isfinite(p)) and np.all((p > 1e-6) & (p < 1 - 1e-6))
    sd = det.baseline_sd_effective()
    # the floor survives serialisation
    fresh = WorkloadDetector.from_bytes(det.to_bytes())
    assert np.allclose(fresh.baseline_sd_effective(), sd)

def test_no_baseline_bytes_unchanged(fitted):
    """Detectors without a baseline keep their serialised form (and calibration_id) unchanged."""
    import io
    z = np.load(io.BytesIO(fitted.to_bytes()), allow_pickle=False)
    assert "psd" not in z.files and "min_rows" not in z.files


def test_longer_window_is_cropped(fitted, data):
    _, _, (te, _) = data
    longer = np.concatenate([te[0], np.random.default_rng(7).normal(0, 500, (te.shape[1], 100))], axis=1)
    assert fitted.predict(_ep(longer)) == fitted.predict(_ep(te[0]))


def test_population_sd_checks_and_warning(data):
    (tr, ytr), (ca, yca), _ = data
    det = WorkloadDetector(needs_baseline=True).set_baseline(tr)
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
        WorkloadDetector(needs_baseline=True, min_baseline_rows=bad)


def test_normalise_per_person_matches_set_baseline(data):
    (tr, ytr), (ca, yca), (te, _) = data
    det = WorkloadDetector(needs_baseline=True).set_baseline(tr).fit(tr, ytr, ca, yca)
    raw = det.raw_features(te)
    groups = np.zeros(len(raw), int)
    Z = WorkloadDetector.normalise_per_person(raw, groups, population_sd=det.population_sd)
    ref = WorkloadDetector.apply_baseline(raw, raw.mean(0), raw.std(0), det.population_sd)
    assert np.allclose(Z, ref)


def test_old_bytes_without_floor_keys_load(data):
    """Bytes from the version before the floor (no psd / min_rows keys) still load, with a new id."""
    import io
    (tr, ytr), (ca, yca), _ = data
    det = WorkloadDetector(needs_baseline=True).set_baseline(tr).fit(tr, ytr, ca, yca)
    z = np.load(io.BytesIO(det.to_bytes()), allow_pickle=False)
    old = {k: z[k] for k in z.files if k not in ("psd", "min_rows")}
    buf = io.BytesIO()
    np.savez(buf, **old)
    loaded = WorkloadDetector.from_bytes(buf.getvalue())
    assert loaded.population_sd is None and loaded.min_baseline_rows == 60
    assert loaded.calibration_id != det.calibration_id
