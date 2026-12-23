"""Only generated recordings, scores and checksum lists."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path

import numpy as np
import pytest
from scipy.special import expit

HERE = Path(__file__).resolve().parent


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


m = load(HERE / "run.py", "topup_g13")
generated = load(HERE.parent / "2026-12-21-ghost-dry-wet/test_dry_wet.py", "topup_generated")
cohort = generated.cohort


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        monkeypatch.setenv(k, "1")
    for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        monkeypatch.setenv(k, "-1")


def test_pins_and_masks(monkeypatch):
    spec, software = m.verify()
    assert spec["study_n"]["edf_count"] == 80
    assert software["run.py"] == m.lf(HERE / "run.py")
    assert m.reader().pins()["inventory_sha256"] == spec["study_n"]["inventory_sha256"]
    monkeypatch.setenv("HIP_VISIBLE_DEVICES", "0")
    with pytest.raises(ValueError):
        m.verify()
    monkeypatch.setenv("HIP_VISIBLE_DEVICES", "-1")
    monkeypatch.setattr(m, "LOCK", "0"*64)
    with pytest.raises(ValueError):
        m.verify()


def test_positions_and_separation(cohort, monkeypatch):
    dry = generated.study
    pairs = dry.verify_inputs(cohort)
    for pair in pairs:
        a, b = m.visits(pair)
        assert a[0].path.parents[2].name == "SE001"
        assert b[0].path.parents[2].name == "SE002"
    pair = pairs[0]
    with pytest.raises(ValueError):
        m.visits(dict(pair, Wet=pair["Wet"][::-1]))
    a, b = m.visits(pair)
    original = dry.load_epochs
    calls = []

    def track(src):
        calls.append(src)
        return original(src)

    monkeypatch.setattr(dry, "load_epochs", track)
    s = m.study_n(pair, dry)
    assert calls == list(a+b)
    assert s.fit_counts[0] == 18 and len(s.ref) == 12
    assert (len(s.top), s.gap, len(s.tail)) == (5, 5, 15)
    assert m.cuts(26) == (6, 11)
    pred = m.arms(s)

    def change(src):
        r = original(src)
        return r._replace(y=1-r.y) if src in b[2:] else r

    monkeypatch.setattr(dry, "load_epochs", change)
    changed = m.study_n(pair, dry)
    assert np.all(changed.y != s.y)
    for key, item in m.arms(changed).items():
        np.testing.assert_array_equal(item.p, pred[key].p)
        np.testing.assert_array_equal(item.abstain, pred[key].abstain)
    # Force T and R into one recording with overlapping epochs.
    monkeypatch.setattr(m, "cuts", lambda n: (1, 2))
    with pytest.raises(ValueError):
        m.study_n(pair, dry)


def series(j=0):
    rng = np.random.default_rng(j)
    ref, t, x = (rng.normal(size=n) for n in (100, 100, 300))
    ref_y = (ref + rng.normal(size=100) > .2).astype(int)
    ty = (t + rng.normal(size=100) > 0).astype(int)
    y = (x + rng.normal(size=300) > 0).astype(int)
    old = m.platt(ref, ref_y)
    return m.Series(ref, t, x, y, m.prob(old, x), old, ty, ref_y, (150, 40), 100)


def test_blend_pool_and_blind_moments():
    s = series()
    maps = m.arms(s)
    top = m.platt(s.top, s.ytop)
    np.testing.assert_allclose(maps["W075"].p, m.prob(.25*s.old + .75*top, s.tail))
    np.testing.assert_allclose(maps["P100"].p, m.prob(m.platt(
        np.r_[s.top, s.ref], np.r_[s.ytop, s.yref]), s.tail), atol=1e-10)
    pooled = m.platt(s.top, s.ytop, np.tile(s.ref, 4), np.tile(s.yref, 4))
    np.testing.assert_allclose(maps["P100"].p, m.prob(pooled, s.tail), atol=1e-10)
    expected = (s.tail-s.top.mean())/s.top.std()*s.ref.std()+s.ref.mean()
    np.testing.assert_allclose(maps["L"].p, m.prob(s.old, expected))
    np.testing.assert_allclose(m.match(s.ref, m.correction(s.ref, 3*s.ref+5), 3*s.tail+5), s.tail)
    altered = m.arms(s._replace(ytop=1-s.ytop))
    for arm in ("L", "M0"):
        np.testing.assert_array_equal(altered[arm].p, maps[arm].p)
        np.testing.assert_array_equal(altered[arm].abstain, maps[arm].abstain)
    assert not np.allclose(altered["W075"].p, maps["W075"].p)
    assert m.auc(maps["L"].p, s.y) == m.auc(maps["M0"].p, s.y)


@pytest.mark.parametrize("pos", [0, 1, 9, 10, 91, 100])
def test_prefix_minimum_and_constant_fallback(pos):
    s = series()
    a = m.arms(s._replace(ytop=(np.arange(100) < pos).astype(int), top=np.ones(100)))
    for arm, flag in (("L", True), ("U20", min(pos, 100-pos) < 10),
                      ("W075", min(pos, 100-pos) < 10), ("P100", pos in (0, 100))):
        assert a[arm].fallback == flag
        if flag:
            np.testing.assert_array_equal(a[arm].p, s.baseline)
            np.testing.assert_array_equal(a[arm].abstain, a["M0"].abstain)


def test_controls_and_order():
    data = [series(i) for i in range(8)]
    rotated = list(m.sham(data, 1, 7))
    rng = np.random.default_rng([1315, 1, 7])
    for item, result in zip(data, rotated, strict=True):
        labels = np.roll(item.ytop, rng.integers(1, 100))
        np.testing.assert_array_equal(result, m.arms(item._replace(ytop=labels))["W075"].p)
    donors = m.donors(8, np.random.default_rng([1315, 2, 9]))
    assert sorted(donors) == list(range(8)) and np.all(donors != np.arange(8))
    for item, j, result in zip(data, donors, m.sham(data, 2, 9), strict=True):
        d = data[j]
        z = (item.tail-item.ref.mean())/item.ref.std()
        point = d.ref.mean()+z*d.ref.std()
        aligned = item.ref.mean()+item.ref.std()*(point-d.top.mean())/d.top.std()
        np.testing.assert_allclose(result, m.prob(item.old, aligned))


def test_metrics_bootstrap_and_bins():
    data = [series(i) for i in range(8)]
    draws = np.random.default_rng(1316).integers(0, 8, (20, 8))
    weights = np.vstack([np.ones(8), np.eye(8)[draws].sum(1)])
    preds = [m.arms(s)["W075"] for s in data]
    got, _, _ = m.estimates(data, preds, weights)
    for j, row in enumerate(draws, 1):
        y = np.concatenate([data[i].y for i in row])
        p = np.concatenate([preds[i].p for i in row])
        high = p >= .5
        assert got["n_high"][j] == high.sum()
        assert got["gap_03"][j] == pytest.approx((p-y)[p >= .3].mean())
        assert got["brier"][j] == pytest.approx(((p-y)**2).mean())
        mass = [abs((p-y)[np.digitize(p, m.EDGES) == k].sum()) for k in range(10)]
        assert got["ece"][j] == pytest.approx(sum(mass)/len(y))
        assert got["hce"][j] == pytest.approx(sum(mass[5:])/high.sum())
    assert m.bins(np.array([0., .5, 1.]), np.ones(3))[0].tolist() == [1,0,0,0,0,1,0,0,0,1]
    assert m.auc(np.ones(4), np.arange(4) % 2) == .5
    assert m.summary(np.array([np.nan, np.nan])) == {"point": None, "ci95": None, "dropped": 1}


def test_clean_thresholds_and_undefined():
    v = dict(hce=np.r_[.1, np.full(10000, .15)], gap_03=np.zeros(10001), n_high=np.array([31]))
    delta = dict(hce=np.full(10001, -.001), ece=np.array([.010]), brier=np.array([.002]))
    test = lambda: m.decide(v, delta, 1001)
    assert test()["clean"]
    assert not m.decide(dict(v, n_high=np.array([30])), delta, 1001)["P4"]
    for sign, flag in ((1, "overconfidence"), (-1, "overshoot")):
        v["gap_03"][:] = sign*.05
        assert test()[flag] and not test()["clean"]
    v["gap_03"][:] = 0
    delta["hce"][:] = 0
    assert not test()["beats"]
    delta["hce"][:501] = np.nan
    assert not test()["evaluable"]


def archives():
    result = []
    for j, count in enumerate((3840, 3483)):
        buf = io.BytesIO()
        sizes = np.full(16, count//16)
        sizes[:count%16] += 1
        who = np.repeat(np.arange(16), sizes)
        idx = who*10000 + j*2000 + np.concatenate([np.arange(n) for n in sizes])
        values = expit(np.sin(idx/4) + j)
        np.savez(buf, person=who, index=idx, M0__p=values, y=idx % 2)
        result.append(buf.getvalue())
    return result


def test_private_receipt_and_cached_tail(tmp_path):
    spec, _ = m.verify()
    pin = spec["sha256_lf"]
    prefix = "experiments/2026-12-21-ghost-conformal/"
    prov = dict(freeze_sha256_lf=pin[prefix+"freeze.json"],
                sources_sha256_lf={n:pin[prefix+n] for n in ("run.py", "conformal_replay.py")})
    signatures = {}
    for key, blob in zip(("S2", "S3"), archives(), strict=True):
        path = tmp_path / spec["archive_pattern"].format(visit=key)
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(blob)
        signatures[key] = hashlib.sha256(blob).hexdigest()
    receipt = tmp_path / spec["cache_receipt"]
    receipt.parent.mkdir(parents=True)
    receipt.write_text(json.dumps(dict(input_sha256=signatures, provenance=prov)))
    data = list(m.cached_series(m.cached_bytes(tmp_path, spec)))
    assert len(data) == 16
    assert set(m.arms(data[0])) == {"L", "M0"}
    assert (len(data[0].ref), len(data[0].top), data[0].gap, len(data[0].tail)) == (240, 44, 44, 130)
    np.testing.assert_array_equal(data[0].baseline, expit(np.sin(np.arange(2088, 2218)/4)+1))
    report = m.report(data, False)
    assert report["clean_primary"] is None and set(report["controls"]) == {"donor_L"}
    assert "top_positive" not in report["counts"]
    assert "rules" not in report["arms"]["L"]
    path.write_bytes(b"changed")
    with pytest.raises(ValueError):
        m.cached_bytes(tmp_path, spec)
    with pytest.raises(ValueError):
        list(m.cached_series(archives()[::-1]))


def test_sparse_support_and_complements(monkeypatch):
    monkeypatch.setattr(m, "REPS", 2)
    series_list = [series(i) for i in range(8)]
    assert not m.safe(np.array([0, 0, 0, 0, 25, 25, 25, 25]))
    assert not m.safe(np.ones(8))
    assert m.safe(np.array([2, 2, 2, 2, 2]))
    old = np.zeros(2)
    modified = []
    for i, s in enumerate(series_list):
        p = np.full(len(s.y), .7)
        if not i:
            p[0] = .2
        modified.append(s._replace(old=old, baseline=p))
    result = m.report(modified, True)
    assert result["clean_primary"] is None
    for row in result["arms"].values():
        assert row["reliability"] is None and "hce" not in row["metrics"]
        assert "n_high" not in row["metrics"] and "gap_03" not in row["metrics"]
        assert "rules" not in row and "vs_U20" not in row
    assert all(row["hce"] is None for row in result["controls"].values())
    assert "hce" not in result["arms"]["L"]["vs_M0"]
    p = np.full((8, 300), .1)
    p[:, 150:] = .8
    p[0, 0] = .2
    _, bins, allowed = m.estimates(series_list, [m.Map(s, False, s < 0) for s in p], np.ones((1, 8)))
    assert allowed and bins is None


@pytest.mark.parametrize("fallbacks, positives", [(7, 0), (7, 5), (1, 5)])
def test_sparse_fallback_hides_dependent_outputs(monkeypatch, fallbacks, positives):
    monkeypatch.setattr(m, "REPS", 3)
    data = [series(i) for i in range(8)]
    for i, s in enumerate(data):
        labels = 1-s.ytop if fallbacks == 7 else s.ytop
        if i < fallbacks:
            labels = (np.arange(len(s.top)) < positives).astype(int)
        data[i] = s._replace(ytop=labels)
    if fallbacks == 7:
        # Even when both high-score cells have support, the totals differ
        # by one person's count and the mean AUC change reveals their change.
        maps = [m.arms(s) for s in data]
        effects = np.array([[(a["W075"].p >= .5).sum() - (a["M0"].p >= .5).sum(),
                             m.auc(a["W075"].p, s.y) - m.auc(a["M0"].p, s.y)]
                            for a, s in zip(maps, data, strict=True)])
        assert not effects[:-1].any() and effects[-1].all()
        np.testing.assert_allclose(effects.mean(0)*8, effects[-1])
    result = m.report(data, True)
    rows = result["arms"]
    assert result["high_support_disclosed"]
    assert rows["M0"]["metrics"]["n_high"] and rows["L"]["vs_M0"]
    assert rows["U20"] is rows["W075"] is None
    assert (rows["P100"] is None) == (positives == 0)
    assert (result["counts"]["top_positive"] is None) == (positives == 0)
    assert all("vs_U20" not in row for row in rows.values() if row is not None)
    assert result["controls"]["rotated_W075"] is None
    assert result["controls"]["donor_L"]["ece"] is not None
    assert result["clean_primary"] == {"W075": None, "L": rows["L"]["rules"]["clean"]}


def test_sparse_label_free_updates_hide_donor_and_verdict(monkeypatch):
    monkeypatch.setattr(m, "REPS", 3)
    data = [series(i) for i in range(8)]
    for i in range(7):
        data[i] = data[i]._replace(ref=np.zeros(100))
    result = m.report(data, True)
    assert result["arms"]["L"] is result["controls"]["donor_L"] is None
    assert result["clean_primary"]["L"] is None
    assert result["clean_primary"]["W075"] == result["arms"]["W075"]["rules"]["clean"]
    assert result["controls"]["rotated_W075"]["ece"] is not None
    cached = list(m.cached_series(archives()))
    for i in range(11):
        cached[i] = cached[i]._replace(top=np.zeros_like(cached[i].top))
    supported = m.report(cached, False)
    assert supported["arms"]["L"]["fallback"] == 11
    assert supported["controls"]["donor_L"] is not None
    for i in range(11, 15):
        cached[i] = cached[i]._replace(top=np.zeros_like(cached[i].top))
    result = m.report(cached, False)
    assert result["arms"]["L"] is result["controls"]["donor_L"] is None
    assert result["arms"]["M0"]["metrics"]["auc"] is not None


def test_generated_end_to_end(cohort, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(m, "reader", lambda: generated.study)
    args = ["--output", "g13-top-01"]
    assert m.main(args) == 0
    out = tmp_path / "derived" / HERE.name / "g13-top-01"
    f, = out.iterdir()
    assert f.name == "aggregate.json"
    before = f.read_bytes()
    data = json.loads(before)
    assert data["p300"]["status"] == "complete"
    # Six later visits have 25 flashes, two have 30 in this fixture.
    assert data["p300"]["counts"]["tail"] == 6*15 + 2*18
    assert data["p300"]["arms"]["W075"]["fallback"] == 8
    assert data["errp_cached"]["status"] == "unavailable"
    assert m.main(args) == 2 and f.read_bytes() == before
    assert m.main(["--output", "../unsafe"]) == 2
    next(cohort.rglob("*.edf")).write_bytes(b"broken")
    assert m.main(["--output", "damaged"]) == 2
    assert not (out.parent / "damaged/aggregate.json").exists()
    logs = str(capsys.readouterr())
    for private in ("N_80", "Train02", str(tmp_path), "Traceback"):
        assert private not in logs + before.decode()


def test_generated_both_tasks_in_one_run(cohort, tmp_path, monkeypatch):
    # Preserve the fixture's genuine EDF inventory and loader. Repeat each
    # generated run in time to exercise the non-fallback supervised fit.
    dry = generated.study
    load_file = dry.load_epochs

    def longer(src):
        run = load_file(src)
        return run._replace(eeg=np.tile(run.eeg, (8, 1, 1)),
                            onset=np.concatenate([run.onset + i*512 for i in range(8)]),
                            y=np.tile(run.y, 8), rail=np.tile(run.rail, (8, 1)))

    monkeypatch.setattr(dry, "load_epochs", longer)
    monkeypatch.setattr(m, "reader", lambda: dry)
    blobs = archives()
    monkeypatch.setattr(m, "cached_bytes", lambda *args: blobs)
    assert m.main(["--output", "both"]) == 0
    result = json.loads((tmp_path / "derived" / HERE.name / "both/aggregate.json").read_text())
    for key in ("p300", "errp_cached"):
        assert result[key]["status"] == "complete"
        assert result[key]["controls"]["donor_L"]["ece"]["undefined"] == 0
    assert result["p300"]["arms"]["W075"]["fallback"] == 0
    assert result["p300"]["controls"]["rotated_W075"]["brier"]["undefined"] == 0
    assert result["errp_cached"]["counts"]["tail"] == 16 * 130


def test_paired_rule_output_and_disclosure():
    data = [series(i) for i in range(8)]
    result = m.report(data, True)
    assert result["high_support_disclosed"]
    assert result["clean_primary"] == {k: result["arms"][k]["rules"]["clean"] for k in ("W075", "L")}
    draws = np.random.default_rng(1316).integers(0, 8, (10000, 8))
    change = np.array([np.mean((m.arms(s)["L"].p-s.y)**2)-np.mean((s.baseline-s.y)**2) for s in data])
    comparison = result["arms"]["L"]["vs_M0"]["brier"]
    assert comparison["point"] == pytest.approx(change.mean())
    np.testing.assert_allclose(comparison["ci95"], np.percentile(change[draws].mean(1), [2.5, 97.5]))
    assert result["arms"]["W075"]["vs_U20"]["hce"]["dropped"] == 0
    json.dumps(result, allow_nan=False)
