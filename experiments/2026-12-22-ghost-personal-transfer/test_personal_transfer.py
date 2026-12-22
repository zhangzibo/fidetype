"""Generated inputs only. Never resolve a real data root or open a recording."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("_transfer_cli", Path(__file__).with_name("run.py"))
cli = importlib.util.module_from_spec(spec)
old_path = sys.path.copy()
try:
    spec.loader.exec_module(cli)
finally:
    sys.path[:] = old_path
study = cli.study
NAMES = [f"sub-{s}{j:02d}" for s in "PT" for j in range(28)]
STRATA, FOLDS = cli.parent_module("scoring")._folds(NAMES)


@pytest.fixture(scope="module")
def rows():
    rng = np.random.default_rng(124)
    result = []
    for i in range(56):
        segment = np.repeat(np.arange(15), [26] * 14 + [26 + i])
        x = rng.standard_normal((len(segment), 92))
        y = (x[:, 28] + rng.normal(size=len(x)) > 0).astype(int)
        x[:, [4, 18, 28, 60]] += rng.normal()
        if i == 0:
            y[segment >= 10] = 0
        result.append((segment, y, x))
    return result


@pytest.fixture(scope="module")
def predictions(rows):
    return study.predict(*study.periods(rows), STRATA, FOLDS)


def test_periods_and_layout(rows):
    early, (dp, x, y), (person, late) = study.periods(rows)
    np.testing.assert_array_equal(early[0], rows[0][2][:128])
    np.testing.assert_array_equal(x[dp == 0], rows[0][2][130:260])
    np.testing.assert_array_equal(y[dp == 0], rows[0][1][130:260])
    np.testing.assert_array_equal(late[person == 0], rows[0][2][260:])
    eye, u, v = study.settings(early)
    means = early.mean(axis=1)
    np.testing.assert_allclose(eye, (means[:, :14] + means[:, 14:28]) / 2)
    np.testing.assert_array_equal(u, eye[:, [4, 5, 6, 11, 12, 13]])
    np.testing.assert_allclose(v, (means[:, 28:60] + means[:, 60:]) / 2)
    for start, stop in [(0, 3), (130, 133), (260, 263), (26, 52)]:
        keep = np.ones(390, bool)
        keep[start:stop] = False
        with pytest.raises(study.InsufficientCoverage):
            study.periods([tuple(a[keep] for a in rows[0]), *rows[1:]])
    seg, labels, features = rows[0]
    for bad in [(seg[::-1], labels, features), (seg, labels + 2, features),
                (seg, labels, features.astype("f")), (seg, labels, features * np.nan)]:
        with pytest.raises(ValueError):
            study.periods([bad, *rows[1:]])


def test_held_person_invariance(rows, predictions):
    q, donor, *_ = predictions
    changed = list(rows)
    for i in np.flatnonzero(FOLDS == 0):
        seg, y, x = rows[i]
        z = x.copy()
        z[:128, 28:] += 3
        z[128:260] *= -1
        z[260:, :28] += 5
        changed[i] = seg, 1 - y, z
    early, dev, late = study.periods(changed)
    test = FOLDS[late[0]] == 0
    after, candidates, *_ = study.predict(early, dev, late, STRATA, FOLDS)
    np.testing.assert_array_equal(candidates[test], donor[test])
    for k in ["T", "Z", "C", "S", "E-static"]:
        np.testing.assert_array_equal(after[k][test], q[k][test])
    assert not np.allclose(after["S-own"][test], q["S-own"][test])
    assert not np.allclose(after["E"][test], q["E"][test])
    i = np.flatnonzero(FOLDS == 0)[0]
    early[i, :, 4] += 6
    moved = study.predict(early, dev, late, STRATA, FOLDS)[0]
    assert not np.allclose(moved["T"][late[0] == i], q["T"][late[0] == i])
    np.testing.assert_array_equal(moved["Z"][test], q["Z"][test])
    same = test & (late[0] != i)
    np.testing.assert_array_equal(moved["T"][same], q["T"][same])


def test_wraparound_fold_reference(rows, predictions):
    early, (dp, x, y), (person, late) = study.periods(rows)
    q, donor, baseline, neutral, groups, own = predictions
    fit = (FOLDS != 6) & (FOLDS != 0)
    tr, ca, te = fit[dp], FOLDS[dp] == 0, FOLDS[person] == 6
    assert (fit.sum(), ca.sum(), te.sum()) == (40, 8 * 130, sum(130 + i for i in np.where(FOLDS == 6)[0]))
    _, u, v = study.settings(early)
    norm = (u - u[fit].mean(0)) / u[fit].std(0)
    mu, sd = v[fit].mean(0), v[fit].std(0)
    a = norm[fit]
    w = np.linalg.inv(a.T @ a + 40 * np.eye(6)) @ a.T @ ((v[fit] - mu) / sd)
    est = mu + sd * (norm @ w)
    train = x[tr, 28:] - np.hstack([v[dp[tr]]] * 2)
    m, s = train.mean(0), train.std(0)
    params = cli.errp.logistic_fit((train - m) / s, y[tr], lam=.1, balanced=True)

    def score(z, center):
        return cli.errp.logistic_score((z[:, 28:] - np.hstack([center] * 2) - m) / s, *params)

    platt = cli.errp.platt_fit(score(x[ca], est[dp[ca]]), y[ca], lam=.001)
    np.testing.assert_allclose(q["Z"][te], cli.errp.platt_apply(score(late[te], mu), *platt))
    np.testing.assert_array_equal(q["C"][te], y[tr].mean())
    for g in groups[-2:]:
        for j, i in enumerate(g):
            assert own[i] == j and FOLDS[i] == 6
            np.testing.assert_allclose(baseline[i], (((est[g] - v[i]) / sd) ** 2).mean(1))
            assert neutral[i] == pytest.approx((((mu - v[i]) / sd) ** 2).mean())
            for col, other in enumerate(g):
                expected = cli.errp.platt_apply(score(late[person == i], est[other]), *platt)
                np.testing.assert_allclose(donor[person == i, col], expected)
    assert not q["T"].flags.writeable
    assert study.scale(np.ones((10, 3)))[1].tolist() == [1e-6] * 3
    y[ca] = 0
    with pytest.raises(ValueError):
        study.predict(early, (dp, x, y), (person, late), STRATA, FOLDS)


def test_matched_draws_and_paired_intervals(predictions):
    groups, own = predictions[-2:]
    wrong, boot = study.draws(groups)
    rng = np.random.default_rng(7222)
    codes = np.random.default_rng(7221).integers(0, 9, size=(9999, 14))
    for j, g in enumerate(groups):
        assert np.all(FOLDS[g] == j // 2) and np.all(STRATA[g] == "PT"[j % 2])
        assert np.all(np.diff(g) > 0)
        options = np.unique(wrong[:, g], axis=0)
        assert options.shape == (9, 4) and np.all(options != np.arange(4))
        assert np.all(np.sort(options) == np.arange(4))
        np.testing.assert_array_equal(options[codes[:, j]], wrong[:, g])
        np.testing.assert_array_equal(boot[:, j*4:j*4+4], g[rng.integers(0, 4, size=(10000, 4))])
    tie = np.repeat(np.linspace(.01, .7, 56)[:, None], 4, axis=1)
    assert study.wrong_person(tie, own, wrong, boot)["lower_tail"] == 1
    delta = np.arange(1, 57) / 100
    losses = tie + (own[:, None] != np.arange(4)) * delta[:, None]
    scored = study.wrong_person(losses, own, wrong, boot)
    assert scored["lower_tail"] == .0001 and scored["at_or_below"] == 0
    assert scored["excess"] == pytest.approx(delta.mean())
    np.testing.assert_allclose(scored["gain"]["ci95"], np.percentile(delta[boot].mean(1), [2.5, 97.5]))


def test_bins_and_complements():
    person = np.tile(np.arange(5), 6)
    q = np.repeat([0., .1, 1.], 10)
    y = (q == 1).astype(int)
    summary = study.reliability(person, y, q)
    assert [b["bin"] for b in summary["reliability"]] == [0, 1, 9]
    assert summary["ece"] == pytest.approx(1/30)
    assert summary["bias"] == pytest.approx(-1/30)
    assert study.reliability(person[1:], y[1:], q[1:])["reliability"] is None
    person[:10] %= 4
    assert study.reliability(person, y, q)["reliability"] is None


def test_joint_screen():
    arms = {k: dict(ece=.05, bias=-.03, personal_absolute_bias={"mean": .04}) for k in ("T", "S")}
    gains = {k: dict(mean=.001, ci95=[.0001, .002]) for k in ("S", "Z", "S-own", "E", "E-own", "E-static", "C")}
    wrong = dict(gain=dict(mean=.0002, ci95=[.0001, .0003]), lower_tail=.05)
    assert study.decision(arms, gains, wrong) == {"transfer": True, "stronger": True}
    gains["E"]["ci95"][0] = 0
    assert study.decision(arms, gains, wrong) == {"transfer": True, "stronger": False}
    assert not study.decision(arms, gains, dict(wrong, lower_tail=.0501))["transfer"]
    gains["Z"]["mean"] = .00099
    assert not study.decision(arms, gains, wrong)["transfer"]


@pytest.fixture
def archive(tmp_path, monkeypatch, rows):
    root = tmp_path.resolve()
    parent = cli.parent_module("run")
    modules = {k: cli.parent_module(k) for k in ("recordings", "scoring")}
    modules["run"] = parent
    fake = root / "parent"
    (fake / "results").mkdir(parents=True)
    raw = root / "raw/attlapse/extracted/BIDS"
    raw.mkdir(parents=True)
    suffixes = ["_eeg.bdf", "_channels.tsv", "_events.tsv", "_eeg.json"]
    digest = hashlib.sha256()
    for name in NAMES:
        for ext in sorted(suffixes):
            path = raw / (name + "_generated" + ext)
            path.touch()
            digest.update(f"{hashlib.sha256(b'').hexdigest()}  {path.name}\n".encode())
    pin = dict(suffixes=suffixes, manifest_sha256=digest.hexdigest(), file_count=224, total_bytes=0)
    prov = dict(sources_sha256_lf={}, manifest_sha256=digest.hexdigest())
    gate = {"pass": True, "kept": sum(len(y) for _, y, _ in rows)}
    (fake / "freeze.json").write_text(json.dumps(dict(data=pin)))
    (fake / "results/aggregate.json").write_text(json.dumps(dict(provenance=prov, data_gate=gate)))
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(root))
    monkeypatch.setattr(cli, "PARENT", fake)
    monkeypatch.setattr(cli, "parent_module", modules.get)
    monkeypatch.setattr(cli, "verify", lambda: {"synthetic": True})
    monkeypatch.setattr(parent, "code_hashes", lambda: {})
    monkeypatch.setattr(parent, "data_report", lambda data: {
        "pass": True, "kept": sum(len(y) for _, _, y, _ in data)})
    def make(i):
        counts = dict.fromkeys(parent.REASONS, 0)
        return dict(counts, complete=len(rows[i][1])), *rows[i]
    monkeypatch.setattr(parent, "extract", lambda event, *_: make(NAMES.index(event.name.split("_")[0])))
    signature = hashlib.sha256(json.dumps(prov, sort_keys=True).encode()).hexdigest()
    return root, parent, make, signature


def test_generated_cli(archive, capsys, rows, predictions):
    root, *_ = archive
    folder = root / "derived" / cli.HERE.name / "generated"
    assert cli.main(["--output", "generated"]) == 0
    assert sorted(p.name for p in folder.iterdir()) == ["aggregate.json", "receipt.json"]
    assert json.loads((folder / "receipt.json").read_bytes())["inputs"]["mode"] == "fresh"
    public = (folder / "aggregate.json").read_text()
    result = json.loads(public)["result"]
    assert result["people"] == 56 and result["late_rows"] == sum(range(130, 186))
    q = predictions[0]
    assert set(result["arms"]) == {"T", "Z", "S", "S-own", "E", "E-own", "E-static", "C"}
    person = study.periods(rows)[2][0]
    for arm, p in q.items():
        errors = [p[person == i] - y[seg >= 10] for i, (seg, y, _) in enumerate(rows)]
        metrics = result["arms"][arm]
        assert metrics["brier"]["mean"] == pytest.approx(np.mean([np.mean(e**2) for e in errors]))
        assert metrics["personal_absolute_bias"]["mean"] == pytest.approx(np.mean([abs(e.mean()) for e in errors]))
    assert result["forecast_wrong_person"]["correct"] == result["arms"]["T"]["brier"]
    assert cli.main(["--output", "generated"]) == cli.main(["--output", "../bad"]) == 2
    out, err = capsys.readouterr()
    assert out == "scored\n"
    assert all(k not in public + out + err for k in ("sub-", "part-", "checkpoint_sha256", str(root)))


def test_parent_cache_integrity(archive, monkeypatch):
    root, parent, make, signature = archive
    base = root / "derived/parent"
    folder = base / "generated"
    folder.mkdir(parents=True)
    for i in range(56):
        if i == 55:
            assert cli.completed(base) is None
        parent.checkpoint(folder, i, signature, lambda: make(i))
    monkeypatch.setattr(parent, "extract", lambda *_: pytest.fail("mixed extraction"))
    rows, strata, folds, receipt, check = cli.load(root)
    assert len(rows) == len(receipt["checkpoint_sha256"]) == 56
    assert np.array_equal(strata, STRATA) and np.array_equal(folds, FOLDS)
    check()
    with pytest.raises(ValueError):
        cli.read_part(folder, 0, "incorrect")
    np.savez(folder / "part-00.npz", signature=signature, index=1)
    with pytest.raises(ValueError):
        check()
    extra = base / "extra"
    extra.mkdir()
    for p in folder.iterdir():
        (extra / p.name).touch()
    with pytest.raises(ValueError):
        cli.completed(base)


def test_coverage_and_no_output_on_changed_input(archive, monkeypatch, capsys):
    root, *_ = archive
    folder = root / "derived" / cli.HERE.name
    def stop(*_):
        raise study.InsufficientCoverage
    monkeypatch.setattr(study, "analyse", stop)
    assert cli.main(["--output", "short"]) == 1
    assert json.loads((folder / "short/aggregate.json").read_bytes())["result"] == {"status": "insufficient_coverage"}
    def changed(*_):
        next(root.rglob("*_events.tsv")).write_text("changed")
        return dict(status="scored")
    monkeypatch.setattr(study, "analyse", changed)
    assert cli.main(["--output", "changed"]) == 2
    assert (folder / "changed/receipt.json").is_file()
    assert not (folder / "changed/aggregate.json").exists()
    assert "Invalid replay at final verification" in capsys.readouterr().err
