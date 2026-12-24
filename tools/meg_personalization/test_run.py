"""Generated MEG-shaped arrays only."""

import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().with_name("run.py")
sys.path.insert(0, str(SCRIPT.parents[2]))
from tools.meg_personalization import run as m  # noqa: E402


def sample():
    pool = [next(iter(m.generated(s, "ses1", 1, i))) for i, s in enumerate(("S2", "S3"))]
    return pool, list(m.generated("S1", "ses1", 2, 3)), list(m.generated("S1", "ses2", 3, 4))


def compare(pool, personal, test, **changes):
    opts = dict(sources=("S2", "S3"), target="S1", shots=2, test_trials=3)
    return m.compare(pool, personal, test, **{**opts, **changes})


def test_demo_cli():
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(SCRIPT), "--demo", "--shots", "2"],
        capture_output=True, timeout=30, check=True,
    )
    assert not result.stderr
    report = json.loads(result.stdout)
    assert report == m.demo(2)
    assert report["input"] == "generated" and report["classes"] == 27
    assert report["calibration_keys"] == 12 and report["test_keys"] == 36
    assert set(report["arms"]) == {"frozen", "personal", "target_only"}


def test_fit_and_shared_test(monkeypatch):
    pool, personal, test = sample()
    trained = []
    original = m.fit

    def trace(x, y, initial=None):
        rows = personal if trained else pool
        raw = np.vstack([t.features for t in rows]).astype(float)
        np.testing.assert_allclose(x, raw / np.linalg.norm(raw, axis=1, keepdims=True))
        np.testing.assert_array_equal(y, np.concatenate([t.labels for t in rows]))
        if len(trained) == 1:
            np.testing.assert_array_equal(initial, trained[0])
        else:
            assert initial is None
        w = original(x, y, initial)
        trained.append(w.copy())
        return w

    def held():
        assert len(trained) == 3
        yield from test

    monkeypatch.setattr(m, "fit", trace)
    result = compare(pool, personal, held())
    assert not np.allclose(trained[0], trained[1])
    assert not np.allclose(trained[1], trained[2])
    for name, w in zip(("frozen", "personal", "target_only"), trained, strict=True):
        # Positive row scaling does not change the argmax of this linear model.
        errors = sum(int(np.sum((t.features @ w).argmax(1) != t.labels)) for t in test)
        assert result["arms"][name] == {"errors": errors, "key_error_rate": errors / 18}


def test_gradient_and_frozen_copy(monkeypatch):
    monkeypatch.setattr(m, "STEPS", 1)
    x = np.eye(2)
    frozen = np.zeros((2, 27))
    expected = (np.eye(27)[:2] - 1 / 27) / 2
    np.testing.assert_allclose(m.fit(x, np.array([0, 1]), frozen), expected)
    assert not frozen.any()


def test_scaled_calibration_vectors_in_test():
    pool, _, test = sample()
    personal = list(m.generated("S1", "ses1", 3, 3))
    for i, (train, held) in enumerate(zip(personal, test, strict=True), 1):
        held.features = train.features * (2 ** i)
    x = np.vstack([t.features for t in personal]).astype(float)
    y = np.vstack([t.features for t in test]).astype(float)
    assert len(y) == 18 and np.all(np.any(x != y, axis=1))
    np.testing.assert_array_equal(
        x / np.linalg.norm(x, axis=1, keepdims=True),
        y / np.linalg.norm(y, axis=1, keepdims=True),
    )
    with pytest.raises(ValueError):
        compare(pool, personal, test, shots=3)


def test_signed_zero_created_by_normalization():
    pool, personal, test = sample()
    for trial, sign in ((pool[0], 1), (test[-1], -1)):
        trial.features = trial.features.astype(float)
        # Both small values are nonzero until division by the row norm.
        trial.features[0] = 0
        trial.features[0, :2] = [1e100, sign * 1e-300]
    with np.errstate(under="ignore"), pytest.raises(ValueError):
        compare(pool, personal, test)


@pytest.mark.parametrize("sources", [("S2", "S18"), ("S4", "S14"), ("S10", "S21"), ("S2", "S2"),
                                     ("S2", "S01"), ("S2", "S23"), ("S2",)])
def test_identity_before_consuming_sources(sources):
    def never():
        pytest.fail("invalid roster consumed")
        yield

    with pytest.raises(ValueError):
        compare(never(), never(), never(), sources=sources)


@pytest.mark.parametrize("fault", [
    "foreign", "absent_source", "duplicate_id", "duplicate_feature", "same_session", "practice",
    "forged_split", "incorrect_label", "wrong_width", "nonfinite", "over_budget", "short", "out_of_order",
])
def test_reject_invalid_comparisons(fault):
    pool, personal, test = sample()
    t = test[0]
    if fault == "foreign":
        pool[0].subject = "S1"
    elif fault == "absent_source":
        pool.pop()
    elif fault == "duplicate_id":
        test[1].trial_idx = t.trial_idx
    elif fault == "duplicate_feature":
        t.features[0] = personal[0].features[0]
    elif fault == "same_session":
        t.session = "ses1"
    elif fault == "practice":
        t.is_training = True
    elif fault == "forged_split":
        test[0] = replace(t, target_text=pool[0].target_text.upper())
    elif fault == "incorrect_label":
        t.labels[0] = 26
    elif fault == "wrong_width":
        t.features = t.features[:, :-10]
    elif fault == "nonfinite":
        t.features[0, 0] = np.nan
    elif fault == "over_budget":
        personal.extend(m.generated("S1", "ses1", 1, 9))
        personal[-1].trial_idx = 4
    elif fault == "short":
        test.pop()
    else:
        personal.reverse()
    with pytest.raises(ValueError):
        compare(pool, personal, test)
