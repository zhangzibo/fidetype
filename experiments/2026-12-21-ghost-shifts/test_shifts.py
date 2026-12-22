"""Generated inputs only. No producer entry points, original caches or study reports."""
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("_shifts_cli", HERE / "run.py")
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)
import regenerate as regen
import shift_inputs as source
import shift_stats as stats

Rows = stats.Rows


def example():
    person = np.repeat(np.arange(6), 4)
    visit = np.tile([0, 0, 1, 1], 6)
    return Rows(np.full(24, .5), visit.copy(), np.ones(24, bool), person, visit)


@pytest.mark.parametrize("name", ["offset", "map_shape", "person", "session"])
def test_pure_components_and_exact_addition(name):
    r = example()
    if name == "offset":
        r = r._replace(y=np.ones(24, int))
    if name == "map_shape":
        r = r._replace(p=np.tile([.25, .75], 12), y=np.tile([1, 0], 12))
    if name == "person":
        r = r._replace(y=r.person % 2)
    out = stats.diagnose(r, 1, 15)
    assert out["rows"] == 24 and out["abstention"] == 1
    assert out["terms_pp2"][name]["value"] == out["total_pp2"] == (5625 if name == "map_shape" else 2500)
    assert sum(d["value"] or 0 for d in out["terms_pp2"].values() if d) == out["total_pp2"]
    assert out == stats.diagnose(r, 1, 15)
    assert "private scores" in repr(r)
    json.dumps(out, allow_nan=False)


def test_edges_single_visit_sparse_and_privacy():
    edges = np.arange(1, 10) / 10
    np.testing.assert_equal(stats.bins(np.r_[0., edges, 1.]), np.r_[0, 1:10, 9])
    np.testing.assert_equal(stats.bins(np.nextafter(edges, 0.)), np.arange(9))
    r = example()._replace(visit=None)
    out = stats.diagnose(r, 2, 7)["terms_pp2"]
    assert out["person"] is None and out["session"] is None
    assert out["unresolved"]["value"] == 0
    assert out["map_shape"]["status"] == "unsupported" and out["map_shape"]["value"] is None
    r.p[:4] = .2
    assert stats.diagnose(r, 2, 7)["terms_pp2"]["unresolved"]["supported_fraction"] is None
    with pytest.raises(ValueError):
        stats.diagnose(r._replace(person=r.person % 4), 2, 7)


def test_matched_groups_and_seeded_references():
    r = example()
    r.p[:3] = .1
    b = stats.bins(r.p)
    slot, n, groups = stats.partition(b, r.person)
    assert sorted(n) == [1, 3, 4, 4, 4, 4, 4]
    assert len(groups) == 1 and list(groups[0]) == list(range(3, 24))
    residual = r.y - r.p
    rng = np.random.default_rng([20261221, 1, 2])
    vals = []
    for _ in range(19):
        z = residual.copy()
        z[3:] = rng.permutation(residual[3:])
        vals.append(sum(((z[slot == k].mean() - residual[b == b[slot == k][0]].mean())**2)
                        * size / 24 for k, size in enumerate(n)) * 10000)
    # Check the exact pre-publication calculation even for this sparse fixture.
    out, _ = stats._components(r, 1, 19)
    assert out["person"]["matched"]["mean"] == pytest.approx(np.mean(vals))
    rng = np.random.default_rng([20261221, 1, 4])
    bias = ((rng.random((19, 24)) < r.p) - r.p).mean(1)**2 * 10000
    assert out["offset"]["bernoulli"]["mean"] == pytest.approx(bias.mean())
    for v in out.values():
        if v and "matched" in v:
            assert .05 <= v["matched"]["upper_tail"] <= 1.
    published = stats.diagnose(r, 1, 19)
    assert published["terms_pp2"]["person"]["status"] == "suppressed"
    assert published["terms_pp2"]["session"]["cells"] is None
    assert published["total_pp2"] is None


@pytest.mark.parametrize("contributors", [1, 5])
def test_sparse_session_or_complement_cannot_be_recovered(contributors):
    r = example()
    # Each affected person has both visits in one bin. Others switch bins.
    r.p[:] = np.where((r.person >= contributors) & (r.visit == 1), .75, .25)
    raw, total = stats._components(r, 1, 19)
    hidden = raw["session"]["value"]
    assert hidden == pytest.approx(2500 * contributors / 6)
    assert total - sum(raw[k]["value"] for k in ("offset", "map_shape", "person")) == pytest.approx(hidden)
    assert np.mean((r.y - r.p)**2) * 10000 == pytest.approx(total)
    result = json.loads(json.dumps(stats.diagnose(r, 1, 19), allow_nan=False))
    assert result["terms_pp2"]["session"] == dict(
        status="suppressed", cells=None, supported_fraction=None, value=None)
    assert result["total_pp2"] is None and result["brier"] is None
    assert result["terms_pp2"]["map_shape"] == raw["map_shape"]


def test_single_visit_redacts_unresolved_and_all_references():
    r = example()._replace(visit=None)
    r.p[:4] = .2
    result = stats.diagnose(r, 2, 19)
    assert result["terms_pp2"]["unresolved"] == dict(
        status="suppressed", cells=None, supported_fraction=None, value=None)
    assert result["total_pp2"] is None and result["brier"] is None
    assert result["terms_pp2"]["session"] is None


def test_exact_support_and_complement_floors_still_publish():
    person = np.repeat(np.arange(10), 2)
    visit = np.tile([0, 1], 10)
    p = np.where((person >= 5) & (visit == 1), .75, .25)
    r = Rows(p, visit.copy(), np.zeros(20, bool), person, visit)
    raw, total = stats._components(r, 1, 19)
    result = stats.diagnose(r, 1, 19)
    assert result["terms_pp2"]["session"]["supported_fraction"] == .5
    assert result["terms_pp2"] == raw and result["total_pp2"] == total
    assert result["brier"] == np.mean((r.y - r.p)**2)


@pytest.mark.parametrize("bad", [dict(p=np.full(24, np.nan)), dict(p=np.full(24, 1.01)),
                                dict(y=np.full(24, 2)), dict(abstain=np.ones(23, bool)),
                                dict(visit=np.zeros(24, int))])
def test_invalid_inputs(bad):
    with pytest.raises(ValueError):
        stats.diagnose(example()._replace(**bad), 1, 5)


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setattr(source, "aggregate", lambda _: pytest.fail("must supply a generated anchor"))
    return cli.Inputs(tmp_path, tmp_path)


def save(ctx, study, name="per_trial_predictions", **fields):
    folder = ctx.root / "derived" / study
    folder.mkdir(parents=True, exist_ok=True)
    np.savez(folder / (name + ".npz"), **fields)


def reliability(y, p=.5):
    idx = np.full(len(y), int(10 * p))
    return dict(n=len(y), n_pos=int(y.sum()),
                ece_pooled_from_bins=stats.ece(np.full(len(y), p), y, idx))


def test_error_join_and_wrong_index_or_map(ctx, monkeypatch):
    r = example()
    subject = r.person + 1
    save(ctx, source.ORIGINAL, "epochs_cache", subject=subject, session=r.visit + 1,
         run=np.ones(24, int), y=r.y)
    old = dict(loso__y=r.y, loso__subject=subject)
    save(ctx, source.ORIGINAL, **old, loso__detector_xdawn_ts__p=r.p)
    fields = dict(**old, loso__index=np.arange(24), loso__M0_platt__p=r.p,
                  loso__M1_beta__p=r.p, loso__M1_beta__abstain=r.abstain)
    save(ctx, source.RECAL, **fields)
    ref = dict(ece=0., brier=.25, abstain_rate=1.)
    monkeypatch.setattr(source, "aggregate", lambda _: dict(splits=dict(loso=dict(maps=dict(M1_beta=ref)))))
    np.testing.assert_equal(source.error(ctx).visit, r.visit + 1)
    for bad in [dict(loso__index=np.arange(24)[::-1]), dict(loso__M0_platt__p=r.p + 1e-8)]:
        save(ctx, source.RECAL, **(fields | bad))
        with pytest.raises(ValueError):
            source.error(ctx)


def test_flash_roster_and_parity(ctx, monkeypatch):
    y = np.tile(np.arange(17) < 2, 13 * 36 * 7)
    rel = reliability(y)
    full = dict(ece=dict(mean=rel["ece_pooled_from_bins"]), abstain_rate=dict(mean=0))
    ref = dict(subjects=13, channels_full=32, reliability_bins=rel, within_subject=dict(full=full))
    monkeypatch.setattr(source, "aggregate", lambda _: ref)
    save(ctx, source.FLASH, subjects=np.arange(13), within_full__subject=np.repeat(np.arange(13), 4284),
         within_full__p=np.full(len(y), .5), within_full__y=y, within_full__abstain=np.zeros_like(y))
    assert source.surprise(ctx).visit is None
    full["ece"]["mean"] += .001
    with pytest.raises(ValueError):
        source.surprise(ctx)


def test_workload_keeps_order_and_isolates_roles(ctx, monkeypatch):
    subject = np.repeat(np.arange(1, 49), 74)
    y = np.tile(np.repeat([0, 1], 37), 48)
    window = np.tile(np.arange(37), 96)
    common = dict(subject=subject, y=y, window=window)
    save(ctx, "ghost-workload", "features_cache", **common, finite=np.ones(len(y), bool))
    save(ctx, "ghost-workload", "per_window_predictions", **common,
         AE__p=np.full(len(y), .5), AE__abstain=np.zeros(len(y), bool))
    folds = source.module(source.TASK).folds()
    ref = dict(folds=folds, reliability_bins=reliability(y),
               primary_fit_split_norm=dict(AE=dict(ece=0., brier=.25, abstain_rate=0.)))
    monkeypatch.setattr(source, "aggregate", lambda _: ref)
    assert source.workload(ctx).visit is None
    folds[0]["cal"][0] = folds[0]["test"][0]
    with pytest.raises(ValueError):
        source.workload(ctx)
    with pytest.raises(ValueError):
        source.check_folds(folds, np.arange(1, 49))


def test_confirm_replays_features_before_assigning_visits(ctx, monkeypatch):
    src = source.module(source.TYPING)
    src.CH = src.CH[:2]
    people = [f"X{i}" for i in range(19)]
    sessions = [dict(participant=q, session=v) for q in people for v in [0, 1]]
    base = ctx.root / "cache/ghost-emg-confirm/v1"
    base.mkdir(parents=True)
    (base / "sessions.json").write_text(json.dumps(sessions))
    rng = np.random.default_rng(3)
    visit = np.repeat(np.arange(38), 12)
    kind = np.tile(np.arange(6), 76)
    f = rng.normal(size=(len(kind), 24)).astype(np.float32)
    baseline = rng.normal(size=(38, 2))
    np.savez(base / "features.npz", F=f, session=visit, kind=kind, log_baseline=baseline)
    x = f.astype(float) - np.repeat(baseline[visit], 12, axis=1)
    folds = src.make_folds(19)
    prob, flags, indices = [], [], []
    for fold in folds:
        det = src.EmgConfirmDetector(src.CH, src.FS, window=(-.2, .3), needs_baseline=True)
        for method, role in [(det.fit_lda, "fit"), (det.calibrate, "cal")]:
            mask = np.isin(visit // 2, fold[role]) & (kind < 3)
            method(x[mask], kind[mask] == 0)
        for j in fold["test"]:
            ix = np.flatnonzero((visit // 2 == j) & (kind < 3))
            indices.extend(ix)
            prob.extend(det.proba_features(x[ix]))
            flags.extend(det.abstains(det.proba_features(x[ix])))
    p, y, g = np.array(prob), kind[indices] == 0, visit[indices] // 2
    idx = np.minimum((p * 10).astype(int), 9)
    eces = [stats.ece(p[g == i], y[g == i], idx[g == i]) for i in range(19)]
    ref = dict(people=people, folds=[{k: [people[i] for i in v] for k, v in d.items()} for d in folds],
               reliability_bins=dict(n=len(p), n_pos=int(y.sum()), ece_pooled_from_bins=stats.ece(p, y, idx)),
               results=dict(real=dict(ece=dict(mean=np.mean(eces)), abstain_rate=dict(mean=np.mean(flags)))))
    monkeypatch.setattr(source, "module", lambda _: src)
    monkeypatch.setattr(source, "aggregate", lambda _: ref)
    save(ctx, source.TYPING, people=people, real__person=g, real__kind=kind[indices],
         real__p=p, real__y=y, real__abstain=flags)
    np.testing.assert_equal(source.confirm(ctx).visit, visit[indices])
    baseline[0] += .2
    np.savez(base / "features.npz", F=f, session=visit, kind=kind, log_baseline=baseline)
    with pytest.raises(ValueError):
        source.confirm(ctx)


def test_memory_registered_mask_chronology_and_folds(ctx):
    old = source.module(regen.MEMORY)
    analysis = source.module(regen.ONLINE, "analysis")
    n = 38 * 120
    person = np.repeat(np.arange(1, 39), 120)
    data = dict(person=person, cond=np.zeros(n), onset_ok=np.ones(n), ok=np.ones(n),
                lab=np.tile([old.R, old.F, old.K, old.NA], n // 4),
                block=np.tile(np.repeat([1, 2], 60), 38), trial=np.tile(np.arange(1, 61), 76),
                A=np.zeros((n, 18)), E=np.zeros((n, 224)))
    seen = []

    def fit(x, y, train, cal, test):
        roles = [set(person[m]) for m in (train, cal, test)]
        assert len(roles[1]) == 7 and sum(map(len, roles)) == len(set.union(*roles)) == 38
        assert (data["block"][train | cal | test] == 2).all()
        seen.append(roles[2])
        return np.full(test.sum(), .25), np.zeros(test.sum(), bool), .5, None

    old.fit_predict = fit
    rows = regen.memory_scores(old, analysis, data)
    assert len(rows.p) == 38 * 30 and rows.y.sum() == 38 * 15
    assert set.union(*seen) == set(range(1, 39))
    data["onset_ok"][0] = 0
    with pytest.raises(ValueError):
        regen.memory_scores(old, analysis, data)


def test_generated_attention_replay(ctx, monkeypatch):
    parent = source.module(regen.LAPSE)
    parent.HERE = ctx.root
    pin = dict(suffixes=["_events.tsv", "_channels.tsv", "_eeg.bdf", "_eeg.json"], manifest_sha256="test")
    (ctx.root / "freeze.json").write_text(json.dumps(dict(data=pin)))
    data = ctx.root / "raw/attlapse/extracted/BIDS"
    data.mkdir(parents=True)
    for prefix in "PT":
        for i in range(28):
            for suffix in pin["suffixes"]:
                (data / f"sub-{prefix}{i:02d}_x{suffix}").touch()
    parent.verify_inputs = lambda root, pin: {p: parent.stamp(p) for p in root.iterdir()}
    parent.code_hashes = lambda: {}
    parent.data_report = lambda rows: {"n": len(rows), "pass": True}
    counts = dict(complete=20, nonfinite=0, constant_physical=0, constant_bipolar=0)
    part = (counts, np.arange(20) // 2, np.arange(20) % 2, np.zeros((20, 92)))
    parent.extract = lambda *args: part
    prov = dict(sources_sha256_lf={}, manifest_sha256="test")
    metric = dict(ece=0., abstention=0., brier=.25)
    ref = dict(provenance=prov, data_gate=parent.data_report(range(56)),
               analysis=dict(status="scored", eligibility_pass=True, eligible=56, rows=1120,
                             eligible_by_prefix=dict(P=28, T=28), prevalence=.5, E=metric, **{"E+S": metric}))
    monkeypatch.setattr(regen, "aggregate", lambda _: ref)
    monkeypatch.setattr(regen, "module", lambda s, file="run": parent if file == "run" else source.module(s, file))
    values = regen.attention_inputs(ctx)
    model, person, folds, x, y, a = values
    for arm in [6, 7]:
        rows = regen.forecast(values, arm)
        np.testing.assert_allclose(rows.p, .5)
        assert rows.abstain.sum() == 0
    duplicate = folds.copy()
    duplicate[0] = (duplicate[0] + 1) % 7
    with pytest.raises(ValueError):
        regen.forecast((model, person, duplicate, x, y, a), 6)

    base = ctx.root / "derived" / regen.LAPSE
    folder = base / "generated"
    folder.mkdir(parents=True)
    signature = regen.hashlib.sha256(json.dumps(prov, sort_keys=True).encode()).hexdigest()
    for i in range(56):
        assert regen.completed(base) is None
        np.savez(folder / f"part-{i:02d}.npz", index=i, signature=signature, counts=json.dumps(counts),
                 segments=part[1], y=part[2], x=part[3])
    parent.extract = lambda *args: pytest.fail("complete set must be reused")
    same_set = regen.attention_inputs(ctx)
    np.testing.assert_equal(same_set[2], folds)
    assert regen.completed(base) == folder
    for index, sig in [(0, "wrong"), (1, signature)]:
        np.savez(folder / "part-00.npz", index=index, signature=sig)
        with pytest.raises(ValueError):
            regen.attention_inputs(ctx)
    other = base / "duplicate"
    other.mkdir()
    for i in range(56):
        (other / f"part-{i:02d}.npz").touch()
    with pytest.raises(ValueError):
        regen.completed(base)


def test_private_run_and_failure_isolation(ctx, monkeypatch, capsys):
    pins = json.loads((HERE / "freeze.json").read_bytes())
    monkeypatch.setattr(cli, "verify", lambda: (pins, {"synthetic": True}))
    (ctx.root / "derived").mkdir()
    private = ctx.root / "sensitive"
    private.write_bytes(b"initial")

    def damaged(c):
        raise ValueError("sensitive")

    def changed(c):
        c.file("sensitive")
        private.write_bytes(b"replaced")
        return example()

    monkeypatch.setattr(source, "error", changed)
    monkeypatch.setattr(source, "surprise", damaged)
    monkeypatch.setattr(source, "confirm", lambda c: example())
    monkeypatch.setattr(source, "workload", lambda c: c.file("missing"))
    monkeypatch.setattr(regen, "mattered", damaged)
    monkeypatch.setattr(regen, "attention_inputs", damaged)
    monkeypatch.setattr(sys, "argv", ["run.py", "--output", "fake"])
    assert cli.main() == 1
    folder = ctx.root / "derived" / HERE.name / "fake"
    text = (folder / "aggregate.json").read_text()
    out = list(json.loads(text)["arms"].values())
    assert out[0] == {"status": "invalid", "stage": "recheck"}
    assert out[2]["status"] == "scored" and out[3]["status"] == "unavailable"
    assert out[-1] == out[-2] == out[1] == {"status": "invalid", "stage": "inputs"}
    assert "sensitive" not in text + str(capsys.readouterr())
    assert str(ctx.root) not in text
    assert cli.main() == 2
    monkeypatch.setattr(sys, "argv", ["run.py", "--output", "../escape"])
    assert cli.main() == 2


def test_forecast_separation_and_abstention_boundaries():
    # Index the person only in this generated probe to audit the three roles.
    person = np.repeat(np.arange(56), 2)
    folds = np.arange(56) % 7
    x = np.broadcast_to(person[:, None], (112, 92))
    y = np.tile([0, 1], 56)
    calls = []

    class Probe:
        threshold, abstain_band = .5, .25

        @classmethod
        def fit(cls, fit, yf, cal, yc):
            k = len(calls) % 7
            assert set(fit[:, 0]) == set(np.flatnonzero((folds != k) & (folds != (k + 1) % 7)))
            assert set(cal[:, 0]) == set(np.flatnonzero(folds == (k + 1) % 7))
            calls.append(fit.shape[1])
            return cls()

        def probabilities(self, test):
            assert set(test[:, 0]) == set(np.flatnonzero(folds == (len(calls) - 1) % 7))
            return np.tile([.25, .5], 8)

    metric = dict(ece=.375, abstention=.5, brier=.15625)
    ref = dict(rows=112, prevalence=.5, E=metric, **{"E+S": metric})
    for arm in (6, 7):
        out = regen.forecast((Probe, person, folds, x, y, ref), arm)
        np.testing.assert_equal(out.abstain, y.astype(bool))
    assert calls == [28] * 7 + [92] * 7
