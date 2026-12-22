"""Generated arrays only. Import the prior helpers without calling either runner."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest


HERE = Path(__file__).resolve().parent


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


old = _module("previous_methods", HERE.parent / "2026-12-21-ghost-mattered" / "run.py")
analysis = _module("online_analysis", HERE / "analysis.py")


@pytest.fixture
def generated():
    # Interleave the two conditions. In the suffix, both blocks contribute
    # labelled rows. Some people have only four examples of one class.
    p = np.repeat(np.arange(1, 39), 240)
    pos = np.arange(len(p)) % 240
    rank = pos // 2 + 1
    silent = pos % 2 == 0
    lab = np.where(rank % 2 == 0, old.K, old.NA)
    lab[(rank <= 60) & (rank % 4 == 0)] = old.R
    lab[(rank <= 60) & (rank % 4 == 1)] = old.F
    for offset in (60, 90):
        lab[(rank > offset) & (rank <= offset + 2)] = old.R
        lab[(rank > offset + 2) & (rank <= offset + 4)] = old.F
    lab[(p <= 20) & (rank == 119)] = old.R
    lab[(p <= 29) & (rank == 120)] = old.F
    lab[(p > 29) & (rank == 119)] = old.R
    lab[(p <= 7) & (rank == 75)] = old.F
    lab[~silent] = old.R
    a = np.zeros((len(p), 18))
    e = np.zeros((len(p), 224))
    a[:, 0] = p + (rank > 60) * (rank % 7)
    a[:, 1] = np.where(rank > 60, 0.0002, 0)
    a[:, 2] = np.sin(rank + p)
    e[:, 0] = np.cos(rank / 3 + p)
    e[:, -1] = np.sin(rank / 5 - p) + (lab == old.R) * 0.25
    a[~silent], e[~silent] = 1e6, -1e6
    return dict(person=p, cond=pos % 2, block=pos // 60 + 1, trial=pos % 60 + 1,
                lab=lab, ok=np.ones(len(p), bool), onset_ok=np.ones(len(p), bool), A=a, E=e)


@pytest.mark.parametrize("key,value", [
    ("person", 39), ("cond", 1), ("trial", 3), ("block", 4), ("onset_ok", False),
    ("ok", False), ("A", np.nan), ("E", np.inf),
])
def test_bad_silent_inputs_stop(generated, key, value):
    generated[key][0] = value
    with pytest.raises(ValueError):
        analysis.analyse(old, generated)


def test_non_silent_onset_must_also_match(generated):
    assert generated["cond"][1] == 1
    generated["onset_ok"][1] = False
    with pytest.raises(ValueError, match="study onset"):
        analysis.analyse(old, generated)


@pytest.mark.parametrize("key", ["A", "E"])
def test_width_at_entry(generated, key):
    generated[key] = generated[key][:, :-1]
    with pytest.raises(ValueError, match="feature shape"):
        analysis.analyse(old, generated)


def test_no_eligible_people_stops(generated):
    generated["lab"][:] = old.F
    with pytest.raises(ValueError, match="no eligible"):
        analysis.analyse(old, generated)


def test_role_overlap_stops_before_fit(generated, monkeypatch):
    test, cal, fit = old.SPLITS[0]
    bad = cal.copy()
    bad[0] = test[0]
    monkeypatch.setattr(old, "SPLITS", [(test, bad, fit), *old.SPLITS[1:]])
    with pytest.raises(ValueError, match="split membership"):
        analysis.analyse(old, generated)


@pytest.mark.parametrize("mode", ["fixed15", "fixed30", "fixed60", "expanding", "rolling60",
                                   "offline120", "none"])
def test_history_boundaries_and_mutations(mode):
    raw = np.arange(2 * 120 * 2, dtype=float).reshape(2, 120, 2)
    if mode == "none":
        assert analysis._moments(raw, mode) is None
        return
    mu, sd = analysis._moments(raw, mode)
    for t in (60, 61, 93, 119):
        lo, hi = {"fixed15": (0, 15), "fixed30": (0, 30), "fixed60": (0, 60),
                  "expanding": (0, t), "rolling60": (t - 60, t), "offline120": (0, 120)}[mode]
        j = t - 60 if mode in ("expanding", "rolling60") else 0
        window = raw[:, lo:hi]
        np.testing.assert_allclose(mu[:, j], window.mean(1))
        np.testing.assert_allclose(sd[:, j], window.std(1, ddof=0))
        mutated = raw.copy()
        mutated[0, t:] += 1e4
        new_mu, new_sd = analysis._moments(mutated, mode)
        assert (new_mu[0, j, 0] != mu[0, j, 0]) == (mode == "offline120")
        if mode != "offline120":
            np.testing.assert_array_equal(new_sd[0, j], sd[0, j])
        np.testing.assert_array_equal(new_mu[1], mu[1])


def test_registered_pipeline_identical_rows_floors_and_paired_estimates(generated, monkeypatch):
    D = generated
    person = D["person"]
    silent = D["cond"] == 0
    mask = silent & (D["block"] >= 3) & np.isin(D["lab"], [old.R, old.F])
    labels = (D["lab"] == old.R).astype(int)
    eligible = np.arange(1, 21)
    names = ["fixed15", "fixed30", "fixed60", "expanding", "rolling60", "none", "offline120", "A_fixed60"]
    original = old.fit_predict
    calls = []
    scores = {name: np.full(len(person), np.nan) for name in names}
    holds = {name: np.zeros(len(person), bool) for name in names}
    thresholds = {name: np.zeros(len(person)) for name in names}

    def inspect(X, y, fit, cal, pred):
        arm, fold = divmod(len(calls), 8)
        name = names[arm]
        test, calibration, training = old.SPLITS[fold]
        assert X.shape == (len(person), 18 if name == "A_fixed60" else 242)
        np.testing.assert_array_equal(y[mask], labels[mask])
        for split, group in ((fit, training), (cal, calibration), (pred, test)):
            np.testing.assert_array_equal(split, mask & np.isin(person, group))
        # Independently check selected columns from both ends of each feature
        # block, on all three roles. No aloud or non-fit rows contribute to SD.
        raw = D["A"][:, :3]
        cols = [0, 1, 2]
        if name != "A_fixed60":
            raw = np.column_stack((raw, D["E"][:, 0], D["E"][:, -1]))
            cols += [18, 241]
        floor = np.maximum(0.001, 0.1 * raw[silent & np.isin(person, training)].std(0))
        for group in (training, calibration, test):
            loc = np.flatnonzero(silent & (person == group[0]))
            for t in (60, 90, 118):
                end = {"fixed15": 15, "fixed30": 30, "fixed60": 60, "expanding": t,
                       "rolling60": t, "offline120": 120, "A_fixed60": 60}.get(name)
                expected = raw[loc[t]]
                if end is not None:
                    history = raw[loc[t - 60 if name == "rolling60" else 0:end]]
                    expected = (expected - history.mean(0)) / np.maximum(history.std(0), floor)
                np.testing.assert_allclose(X[loc[t], cols], expected, atol=1e-11)
        result = original(X, y, fit, cal, pred)
        scores[name][pred], holds[name][pred], thresholds[name][pred] = result[:3]
        calls.append((name, fold))
        return result

    monkeypatch.setattr(old, "fit_predict", inspect)
    out = analysis.analyse(old, D)
    json.dumps(out, allow_nan=False)
    assert len(calls) == 64
    assert out["n_people"] == 38 and out["n_eligible"] == 20
    assert out["n_scored"] == mask.sum() == out["n_remember"] + out["n_forgotten"]
    assert out["primary"] == "fixed60" and set(out["models"]) == set(names)
    assert set(out["gains"]) == set(names) - {"fixed60"}
    assert out["models"]["fixed15"]["role"] == out["models"]["fixed30"]["role"] == "exploratory"
    assert out["models"]["offline120"]["role"] == "offline diagnostic"
    indices = np.random.default_rng(0).integers(0, 20, (10_000, 20))
    primary = old.person_aucs(D, scores["fixed60"], labels, mask, eligible)
    for name in names:
        m = out["models"][name]
        values = old.person_aucs(D, scores[name], labels, mask, eligible)
        assert m["mean_auc"] == pytest.approx(values.mean())
        np.testing.assert_allclose(m["ci95"], old.ci(values, indices))
        if name != "fixed60":
            delta = values - primary
            assert out["gains"][name]["delta"] == pytest.approx(delta.mean())
            np.testing.assert_allclose(out["gains"][name]["ci95"], old.ci(delta, indices))
        pooled = old.calib_stats(scores[name][mask], labels[mask], holds[name][mask], thresholds[name][mask])
        assert m["n_rows"] == mask.sum()
        for key in ("ece", "brier", "abstain_rate"):
            assert m[key] == pytest.approx(pooled[key])
    assert not ({"people", "_per_person", "predictions", "weights"} & out.keys())
    ref = out["models"]["fixed60"]
    assert out["gate"]["pass"] == (ref["ci95"][0] > 0.5 and ref["ece"] <= 0.1)


def test_diagnostic_against_direct_permutations():
    person = np.repeat([1, 2, 3], [12, 4, 12])
    block = np.repeat([2, 4, 3, 1, 3], [6, 6, 4, 6, 6])
    y = np.array([1, 1, 1, 1, 0, 0, 1, 0, 0, 0, 1, 0] + [0, 1, 1, 1] + [0, 1] * 6)
    p = np.arange(len(y)) % 5 / 5
    eligible = [1, 3]

    def statistic(labels):
        return np.mean([old.auc(p[person == q], labels[person == q]) for q in eligible])

    observed = statistic(y)
    rng = np.random.default_rng(225)
    stats = []
    for _ in range(999):
        perm = y.copy()
        for group in (slice(0, 6), slice(6, 12), slice(12, 16), slice(16, 22), slice(22, 28)):
            rng.shuffle(perm[group])
        stats.append(statistic(perm))
    result = analysis._label_null(person, block, y, p, eligible, observed)
    assert result == analysis._label_null(person, block, y, p, eligible, observed)
    assert result["mean_auc"] == pytest.approx(np.mean(stats))
    assert result["p_ge"] == (1 + sum(v >= observed for v in stats)) / 1000
    tied = analysis._label_null(person, block, y, np.ones_like(p), eligible, 0.5)
    assert tied["mean_auc"] == 0.5 and tied["p_ge"] == 1


@pytest.mark.parametrize("n,lower,ece,expected", [
    (20, 0.50001, 0.10, True), (19, 0.65, 0.01, False),
    (38, 0.50, 0.01, False), (38, 0.70, 0.10001, False),
])
def test_gate(n, lower, ece, expected):
    assert analysis._gate(n, lower, ece)["pass"] is expected


def test_undefined_primary_stops_and_ancillary_is_null(generated, monkeypatch):
    assert analysis._finite({"kept": np.nan, "ci": [np.inf, -np.inf]}) == {"kept": None, "ci": [None, None]}
    size = len(generated["person"])
    entry = np.full(size, 0.5), np.ones(size, bool), np.full(size, 0.5)
    monkeypatch.setattr(analysis, "_predict", lambda *args: {"fixed60": entry})
    monkeypatch.setattr(old, "calib_stats", lambda *args: {"ece": np.nan, "brier": 0.25, "abstain_rate": 1.0})
    with pytest.raises(ValueError, match="undefined primary"):
        analysis.analyse(old, generated)


def test_stronger_comparator_cannot_rescue_primary_and_all_holds_still_score(generated, monkeypatch):
    size = len(generated["person"])
    holds = np.ones(size, bool)
    threshold = np.full(size, 0.5)
    primary = threshold.copy(), holds, threshold
    comparison = (generated["lab"] == old.R).astype(float), holds, threshold
    monkeypatch.setattr(analysis, "_predict", lambda *args: {"fixed60": primary, "offline120": comparison})
    out = analysis.analyse(old, generated)
    assert out["models"]["offline120"]["mean_auc"] == 1.0
    assert out["models"]["fixed60"]["mean_auc"] == 0.5
    assert out["models"]["fixed60"]["bacc_kept"] is None
    assert out["models"]["fixed60"]["abstain_rate"] == 1.0
    assert out["gate"]["pass"] is False and out["label_null"]["p_ge"] == 1.0
    json.dumps(out, allow_nan=False)
