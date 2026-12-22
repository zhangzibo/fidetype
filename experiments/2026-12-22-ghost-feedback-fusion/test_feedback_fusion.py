"""Generated EDF and score fixtures only. Never resolves the private data root."""
import importlib.util
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("feedback_fusion_run", Path(__file__).with_name("run.py"))
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


def generated(seed=0, train=False):
    # Three noncollinear keys, five flashes per phase, one incomplete response.
    n = 3072
    rng = np.random.default_rng(seed)
    sig = {"EEG_" + k: rng.normal(size=n) for k in r.SITES}
    states = ("StimulusBegin", "StimulusType", "CurrentTarget", "PhaseInSequence",
              "DisplayResults", "SelectedTarget", "FakeFeedback")
    sig.update({k: np.zeros(n) for k in states})
    grid = [f"x_{i//8+1}_{i%8+1}" for i in range(72)]
    sig.update({k: np.zeros(n) for k in grid})
    for side in ("ETLeft", "ETRight"):
        sig[side + "EyeValid"] = np.ones(n)
        sig[side + "PupilSize"] = np.ones(n)*4
        for c in "XY":
            sig[side + "EyeGaze" + c] = np.zeros(n)
    for j, key in enumerate([1, 2, 9]):
        a = j*1024+32
        b = a+512
        sig["PhaseInSequence"][a:b] = 2
        sig["CurrentTarget"][a:b] = key
        for side in ("ETLeft", "ETRight"):
            sig[side + "EyeGazeX"][a:b] = .25+.125*((key-1)%8)
            sig[side + "EyeGazeY"][a:b] = .25+.125*((key-1)//8)
        for k in range(5):
            s = a + 100*k
            sig["StimulusBegin"][s] = 1
            sig["StimulusType"][s] = (k % 2 == 0)
            sig[grid[key-1 if k % 2 == 0 else 20]][s] = 1
        if not train:
            sig["DisplayResults"][b:b+430] = 1
            sig["SelectedTarget"][b+176:b+430] = 3 if j == seed % 3 else key
    return sig


def generated_set(root, people=1, file_start=False):
    d = r.pins()["data"].copy()
    d.update(people=people, train={"CB": 2*people}, test=dict.fromkeys(d["test"], people))
    records = []
    for role, mode_counts in [("Train", d["train"]), ("Test", d["test"])]:
        for mode, n in mode_counts.items():
            for i in range(n):
                who = f"H_{i % people:02d}"
                name = f"bigP3BCI-data/StudyH/{who}/SE001/{role}/{mode}/{who}_SE001_{mode}_{role}{i:02d}.edf"
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                sig = generated(len(records), role == "Train")
                if file_start and i == 0 and mode in ("CB", "CBGazeNo"):
                    sig["PhaseInSequence"][:8] = 2
                r.p3.write_edf(path, np.column_stack(list(sig.values())), list(sig), 256)
                records.append((name, r.digest(path.read_bytes())))
    b = "".join(f"{h}  {k}\n" for k, h in sorted(records)).encode()
    (root / d["manifest"]).write_bytes(b)
    d.update(manifest_bytes=len(b), manifest_sha256=r.digest(b), edf_count=len(records),
             total_bytes=sum((root/k).stat().st_size for k, _ in records), inventory_sha256=r.digest(b))
    return d


def test_inventory_edf_and_extraction(tmp_path):
    d = generated_set(tmp_path)
    roster = r.inventory(tmp_path, d)
    event = dict(selections=12, errors=4, CBGazeNo_selections=3, CBGazeNo_errors=1)
    data, flashes = r.extract(roster, dict(data=d, event=event))
    assert data["E"].shape == data["P"].shape == (12, 56)
    assert data["M"].shape == (12, 5) and data["O"].shape == (12, 35)
    assert flashes["CB"] == {"retained": 24, "truncated": 6}
    assert all(flashes[k] == {"retained": 12, "truncated": 3} for k in d["test"])
    np.testing.assert_allclose(data["G"][:, 1], 1-data["y"])
    with pytest.raises(r.Invalid):
        r.check_counts(data["mode"], data["y"], dict(event, errors=3))
    path, h = roster[0][1][0]
    extra = path.with_name("extra.edf")
    extra.write_bytes(b"")
    with pytest.raises(r.Invalid, match="file set"):
        r.inventory(tmp_path, d)
    extra.unlink()
    b = path.read_bytes()[:-1] + bytes([path.read_bytes()[-1] ^ 1])
    path.write_bytes(b)
    with pytest.raises(r.Invalid, match="file digest"):
        r.inventory(tmp_path, d)
    with pytest.raises(r.Invalid, match="EDF"):
        r.read(path, h)
    path.write_bytes(b[:-1])
    with pytest.raises(r.Invalid, match="EDF length"):
        r.read(path, r.digest(b[:-1]))


@pytest.mark.parametrize("channel,index,value", [
    ("DisplayResults", 544, 0), ("SelectedTarget", 719, 3), ("SelectedTarget", 720, 0),
    ("FakeFeedback", 924, 1), ("DisplayResults", 924, 0), ("SelectedTarget", 720, 73),
    ("PhaseInSequence", 543, 0)])
def test_clock_rejections(channel, index, value):
    sig = generated()
    sig[channel][index] = value
    with pytest.raises(r.Invalid):
        r.events(sig, False)


def test_blind_features_and_exact_cutoffs():
    sig = generated()
    a, b, key = r.events(sig, False)
    assert r.outcomes(sig, b, key).tolist() == [1, 0, 0]
    assert b.tolist() == [544, 1568, 2592]
    with pytest.raises(r.Invalid):
        r.events(sig, True)

    class Lda:
        def score(self, x):
            return x[:, 0]

        def llr(self, s):
            return s

    def features():
        z = r.signals(sig, a, b, Counter())
        return r.blocks(z, a, b, key, (Lda(), np.zeros(2), np.eye(2)))

    out = features()
    del sig["CurrentTarget"], sig["StimulusType"], sig["SelectedTarget"]
    assert all(np.array_equal(v, features()[k]) for k, v in out.items())
    # Last retained flash stops at 537. Change EEG after the choice, then past feedback.
    t = b[0] + 176
    sig["EEG_Fz"][t:t+26] += 5
    sig["ETLeftEyeGazeX"][t:t+205] += 1
    changed = features()
    for k in "MGP":
        np.testing.assert_array_equal(changed[k], out[k])
    np.testing.assert_allclose(changed["E"][0]-out["E"][0], [5]+[0]*55, atol=1e-12)
    assert changed["O"][0, -3] != out["O"][0, -3]
    for name, v in sig.items():
        if name != "StimulusBegin":
            v[t+205:] = 44
    later = features()
    for k in out:
        np.testing.assert_array_equal(later[k][0], changed[k][0])


def test_missing_gaze_and_machine_prior():
    sig = generated()
    a, b, key = r.events(sig, False)
    sig["ETLeftEyeValid"][:] = 0
    sig["ETRightEyeValid"][:1024] = 0
    z = r.signals(sig, a, b, Counter())
    assert np.isnan(z.gaze[:1024]).all() and np.isfinite(z.gaze[1024:]).all()
    lda = r.SimpleNamespace(score=lambda x: np.zeros(len(x)), llr=lambda x: x)
    x = r.blocks(z, a, b, key, (lda, np.zeros(2), np.eye(2)))
    np.testing.assert_allclose(x["G"][0], [np.nan, np.nan, np.nan, 1])
    np.testing.assert_allclose(x["O"][0, -3:], [np.nan, np.nan, 1])
    np.testing.assert_allclose(x["M"][0], [np.log(.5/72), np.log(.5/72), 0, 0, np.log(.5)])
    model = r.standard_fit(x["G"], np.array([1, 0, 0]), True)
    assert np.isfinite(model(x["G"])).all()
    with pytest.raises(r.Invalid):
        r.standard_fit(x["G"], np.array([1, 0, 0]))


def fake_rows():
    rng = np.random.default_rng(903)
    p = np.repeat(np.arange(16), 24)
    y = np.tile([0, 1, 0, 0, 1, 0], 64)
    data = {k: rng.normal(size=(len(p), n)) + .2*y[:, None]
            for k, n in zip(r.BLOCKS, (5, 4, 56, 35, 56))}
    data["G"][::40, 1] = np.nan
    return dict(**data, person=p, y=y, file=np.arange(len(p))//6,
                mode=np.tile(np.repeat(list("abcd"), 6), 16))


def test_nested_fits_and_truth_mutation(monkeypatch):
    data = fake_rows()
    p = data["person"]
    fit, cal, test = r.roles(p, 14)
    assert set(p[cal]) == {15, 0, 1, 2}
    assert np.all(fit.astype(int) + cal + test == 1)
    original = r.standard_fit
    seen = []

    def record(x, y, missing=False):
        seen.append((x.copy(), y.copy()))
        return original(x, y, missing)

    monkeypatch.setattr(r, "standard_fit", record)
    q, best, (x, score, ab) = r.fold(data, 14)
    assert len(seen) == 5*12+5
    np.testing.assert_array_equal(q["MGE"], r.errp.platt_apply(score(x), *ab))
    np.testing.assert_array_equal(q["chosen"], q[best])
    for j, person in enumerate(np.unique(p[fit])):
        mask = fit & (p != person)
        np.testing.assert_array_equal(seen[j][0], data["M"][mask])
        np.testing.assert_array_equal(seen[j][1], data["y"][mask])
        expected = original(data["M"][mask], data["y"][mask])(data["M"][p == person])
        np.testing.assert_array_equal(seen[-4][0][p[fit] == person, 0], expected)
    np.testing.assert_array_equal(seen[11][0], data["M"][fit])
    data["y"][test] = 0
    after, choice, _ = r.fold(data, 14)
    assert choice == best
    for arm in q:
        np.testing.assert_array_equal(q[arm], after[arm])
    with pytest.raises(r.Invalid, match="whole-person"):
        r.discrimination(p, data["y"], {}, np.empty(0))


def test_matching_and_ties():
    files = np.repeat([0, 1, 2], [1, 4, 5])
    risk = np.array([1., .1, .2, .1, .2, .5, .3, .1, .3, .4])
    assert [g.tolist() for g in r.matched_groups(files, risk)] == [[0], [1, 3], [2, 4], [7, 6], [8, 9, 5]]
    y = np.array([1, 1, 0, 0])
    assert r.auc(y, np.array([2, 1, 1, 0])) == .875
    assert r.auc(y, np.ones(4)) == .5
    data = dict(person=np.repeat(np.arange(16), 4), file=np.repeat(np.arange(16), 4),
                y=np.tile(y, 16))
    replay = (np.zeros((4, 3)), lambda x: x[..., 2], (1., 0.))
    match = r.alignment(data, {"MG": np.zeros(64)}, [replay]*16, 0., draws=13)
    assert match == dict(draws=13, movable_rows=64, null_mean=0., observed=0., p=1.)


def test_tied_nonzero_gain_counts_every_permutation():
    p = np.repeat(np.arange(16), 4)
    y = np.tile([0, 0, 1, 0], 16)
    x = np.column_stack([np.arange(4), np.zeros((4, 2))])
    replay = (x, lambda z: z[..., 0] + z[..., 2], (1., 0.))
    observed = float(np.mean([2/3 - .5] * 16))
    result = r.alignment(dict(person=p, file=p, y=y), {"MG": np.zeros(len(p))},
                         [replay]*16, observed)
    assert result["draws"] == 999 and result["movable_rows"] == 64
    assert result["null_mean"] == pytest.approx(observed)
    assert result["p"] == 1.


def test_mode_pool_has_same_eligible_rows_as_individual_mean():
    p = np.repeat(np.arange(4), 2)
    y = np.array([0, 1]*3 + [0, 0])
    q = np.array([.1, .6, .2, .8, .3, .9, .8, .05])
    assert r.auc(y, q) == .9
    result = r.discrimination(p, y, dict.fromkeys(r.ARMS, q))
    assert (result["contributors"], result["selections"], result["errors"]) == (3, 6, 3)
    assert set(result["mean_auc"].values()) == set(result["pooled_auc"].values()) == {1.}


def test_full_report_does_not_reveal_single_excluded_complement():
    data = fake_rows()
    data["y"][(data["person"] == 0) & (data["mode"] == "b")] = 0
    report = r.analyse(data)
    mode = report["modes"]["b"]
    assert mode["rows"] == 96 and mode["errors"] == 30
    assert "selections" not in mode["discrimination"] and "errors" not in mode["discrimination"]
    assert report["discrimination"]["selections"] == 384
    assert report["discrimination"]["errors"] == 126


@pytest.mark.parametrize("excluded", [1, 2])
def test_mode_complement_cannot_be_recovered_from_totals_or_other_modes(excluded):
    # All 16 people contribute six selections per mode. Only one mode has exclusions.
    data = fake_rows()
    p, y, mode = (data[k] for k in ("person", "y", "mode"))
    affected = mode == "b"
    y[affected & (p < excluded)] = 0
    if excluded == 2:
        y[affected & (p == 0)] = 1
    q = dict.fromkeys(r.ARMS, y.astype(float))
    before = r.mode_reports(p, y, mode, q)
    assert before["b"]["rows"] == 96 and before["b"]["errors"] == (30 if excluded == 1 else 34)
    assert before["b"]["discrimination"]["counts_suppressed"] is True
    assert not {"contributors", "selections", "errors", "pooled_auc"} & before["b"]["discrimination"].keys()
    assert before["b"]["discrimination"]["mean_auc"]["MGE"] == 1.
    assert all(before[k]["discrimination"]["selections"] == 96 for k in "acd")
    # Move a correct or wrong selection across the eligibility boundary. Even knowing the
    # overall totals and all other mode reports cannot distinguish the two cases.
    moved = p.copy()
    moved[np.flatnonzero(affected & (p == 0))[-1]] = excluded
    assert np.sum(affected & (moved < excluded)) == 6*excluded - 1
    assert r.mode_reports(moved, y, mode, q) == before


def test_mode_count_privacy_boundary():
    data = fake_rows()
    p, y, mode = (data[k] for k in ("person", "y", "mode"))
    y[(mode == "a") & (p < 3)] = 0
    y[(mode == "b") & (p < 14)] = 1
    report = r.mode_reports(p, y, mode, dict.fromkeys(r.ARMS, y.astype(float)))
    safe = report["a"]["discrimination"]
    assert (safe["contributors"], safe["selections"], safe["errors"]) == (13, 78, 26)
    assert report["b"]["discrimination"] == {"suppressed": True}


def test_unsafe_bin_withholds_complement_but_keeps_all_row_metrics():
    p = np.repeat(np.arange(16), 2)
    y = np.tile([0, 1], 16)
    q = np.full(32, .5)
    q[:2] = .25
    result = r.calibration(p, y, q, np.ones((1, 16)))
    assert result["bins"] == [{"suppressed": True}] * 10
    assert result["ece"]["estimate"] == .5 / 32
    assert result["brier"]["estimate"] == np.mean((q-y)**2)


def test_alignment_against_explicit_pair_comparisons():
    person = np.repeat(np.arange(16), 5)
    y = np.tile([1, 0, 1, 0, 0], 16)
    data = dict(person=person, file=person, y=y)
    x = np.column_stack([np.zeros((5, 2)), [2., 0., 3., 1., 4.]])
    replay = (x, lambda z: z[..., 2], (1., 0.))
    scores = {"MG": np.zeros(len(y))}
    rng = np.random.default_rng(712)
    null = []
    for _ in range(51):
        aucs = []
        for _ in range(16):
            a, b, c, d, e = x[np.r_[rng.permutation([0, 1]), rng.permutation([2, 3, 4])], 2]
            aucs.append(sum(i > j for i in (a, c) for j in (b, d, e))/6)
        null.append(np.mean(aucs)-.5)
    result = r.alignment(data, scores, [replay]*16, .04, draws=51)
    assert result["null_mean"] == pytest.approx(np.mean(null))
    assert result["p"] == (1+sum(v >= .04 for v in null))/52


def test_reliability_and_thresholds():
    y = np.tile([0, 1, 0, 1], 16)
    p = np.repeat(np.arange(16), 4)
    q = np.tile([0., .1, .3, 1.], 16)
    weights = np.ones((1, 16))
    cal = r.calibration(p, y, q, weights)
    assert cal["bins"][2] == dict(rows=0, errors=0, mean_q=None, rate=None)
    assert [v["rows"] for v in cal["bins"]] == [16, 16, 0, 16, 0, 0, 0, 0, 0, 16]
    assert cal["ece"]["estimate"] == pytest.approx(.3)
    assert cal["brier"]["lower"] == pytest.approx(.225)
    q[:2] = .25
    assert r.calibration(p, y, q, weights)["bins"][2] == {"suppressed": True}
    gains = {k: dict(lower=.01) for k in r.contrasts(dict.fromkeys(r.ARMS, 0))}
    models = dict(MGE=dict(ece=dict(estimate=.05), brier=dict(estimate=.1)),
                  constant=dict(brier=dict(estimate=.11)))
    assert all(r.decisions(gains, dict(movable_rows=1, p=.05), models).values())
    gains["MGE-MGO"]["lower"] = 0
    assert not r.decisions(gains, dict(movable_rows=1, p=.05), models)["robust_to_controls"]
    gains["MGE-best_fixed"]["lower"] = 0
    assert not r.decisions(gains, dict(movable_rows=1, p=.05), models)["fusion"]


def test_generated_entry_and_privacy(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    (tmp_path / "raw/bigp3bci").mkdir(parents=True)
    monkeypatch.setattr(r, "inventory", lambda *args: [])
    monkeypatch.setattr(r, "extract", lambda *args: (fake_rows(), {}))
    assert r.main(["--output", "mock-01"]) == 0
    result = tmp_path / "derived" / r.HERE.name / "mock-01/aggregate.json"
    report = json.loads(result.read_bytes())
    assert report["alignment"]["movable_rows"] == 384
    assert report["alignment"]["draws"] == 999
    assert report["alignment"]["observed"] == pytest.approx(
        report["discrimination"]["contrasts"]["MGE-MG"]["estimate"])
    assert report["roles"]["evaluation"]["selections_across_folds"] == 384
    assert report["missing_by_column"]["G"] == [0, 10, 0, 0]
    assert sum(report["chosen_counts"].values()) == 16
    assert all(m["discrimination"]["contributors"] == 16 for m in report["modes"].values())
    assert set(report["calibration"]) == set(r.ARMS)
    assert set(report["verdicts"]) == {"fusion", "robust_to_controls", "calibration"}
    assert r.main(["--output", "mock-01"]) == 1
    assert r.main(["--output", "../other"]) == 1
    assert str(tmp_path) not in capsys.readouterr().out
    assert list(result.parent.iterdir()) == [result]
    assert all(k not in report for k in ("y", "person", "file", "scores", "predictions"))


def test_all_folds_from_generated_edfs(tmp_path, monkeypatch):
    lock = r.pins()
    lock["data"] = generated_set(tmp_path / "raw/bigp3bci", people=16)
    lock["event"].update(selections=192, errors=64, CBGazeNo_selections=48, CBGazeNo_errors=16)
    monkeypatch.setattr(r, "pins", lambda: lock)
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    assert r.main(["--output", "generated"]) == 0
    folder = tmp_path / "derived" / r.HERE.name / "generated"
    report = json.loads((folder / "aggregate.json").read_bytes())
    assert report["roles"]["evaluation"]["errors_across_folds"] == 64
    assert report["alignment"]["movable_rows"] == 192
    assert report["discrimination"]["mean_auc"]["G"]["estimate"] == 1
    assert report["flashes"]["CB"] == {"retained": 384, "truncated": 96}
    assert report["modes"]["CBGazeNo"]["discrimination"]["errors"] == 16


@pytest.mark.parametrize("train", [True, False])
def test_exact_file_start_only_and_original_clock(train):
    sig = generated(train=train)
    expected = r.events(sig, train)
    sig["PhaseInSequence"][:8] = 2
    if train:
        a, b, _ = r.events(sig, True)
        with pytest.raises(r.Invalid, match="no complete flash"):
            r.signals(sig, a, b, Counter())
    else:
        with pytest.raises(r.Invalid, match="phase alignment"):
            r.events(sig, False)
    del sig["CurrentTarget"], sig["StimulusType"]
    timing = Counter()
    actual = r.events(sig, train, timing)
    assert timing == dict(files=1, raw_phases=4, omitted=1, phases=3, displays=0 if train else 3)
    for value, reference in zip(actual, expected):
        np.testing.assert_array_equal(value, reference)
    z = r.signals(sig, actual[0], actual[1], Counter())
    np.testing.assert_array_equal(z.s, [j*1024+32+k*100 for j in range(3) for k in range(4)])


@pytest.mark.parametrize("start,stop,flash,display", [
    (0, 7, None, None), (0, 9, None, None), (1, 9, None, None),
    (0, 8, 0, None), (0, 8, 7, None), (0, 8, None, 0), (0, 8, None, 8)])
def test_amendment_cannot_remove_other_phases(start, stop, flash, display):
    sig = generated()
    sig["PhaseInSequence"][start:stop] = 2
    if flash is not None:
        sig["StimulusBegin"][flash] = 1
    if display is not None:
        sig["DisplayResults"][display] = 1
    timing = Counter()
    with pytest.raises(r.Invalid):
        a, b, _ = r.events(sig, False, timing)
        r.signals(sig, a, b, Counter())
    assert timing["omitted"] == 0


def test_amendment_keeps_lag_and_flash_gate():
    sig = generated()
    sig["PhaseInSequence"][:8] = 2
    sig["SelectedTarget"][719] = 3
    with pytest.raises(r.Invalid, match="choice lag"):
        r.events(sig, False, Counter())
    sig["SelectedTarget"][719] = 0
    sig["StimulusBegin"][:432] = 0
    a, b, choice = r.events(sig, False, Counter())
    assert len(choice) == 3
    with pytest.raises(r.Invalid, match="no complete flash"):
        r.signals(sig, a, b, Counter())


def test_amendment_pins(monkeypatch):
    spec = r.amendment_pins()
    assert spec["sha256_lf"]["freeze.json"] == r.FREEZE
    assert spec["timing"]["test"]["displays"] == r.pins()["event"]["selections"]
    source = r.source
    monkeypatch.setattr(r, "source", lambda path: "changed" if path.name == "amendment-1.md" else source(path))
    with pytest.raises(r.Invalid, match="amendment source"):
        r.amendment_pins()


def test_amended_generated_entry(tmp_path, monkeypatch, capsys):
    root = tmp_path / "raw/bigp3bci"
    lock = r.pins()
    lock["data"] = generated_set(root, people=16, file_start=True)
    lock["event"].update(selections=192, errors=64, CBGazeNo_selections=48, CBGazeNo_errors=16)
    monkeypatch.setattr(r, "pins", lambda: lock)
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    out = tmp_path / "derived" / r.HERE.name
    assert r.main(["--output", "original"]) == 1
    assert json.loads(capsys.readouterr().out)["reason"] == "no complete flash"
    assert not list((out / "original").iterdir())
    timing = dict(train=dict(files=32, raw_phases=97, omitted=1, phases=96, displays=0,
                             retained=384, truncated=96),
                  test=dict(files=64, raw_phases=193, omitted=1, phases=192, displays=192,
                            retained=768, truncated=192))
    monkeypatch.setattr(r, "amendment_pins", lambda: {"timing": timing})
    assert r.main(["--amendment-1", "--output", "amended"]) == 0
    report = json.loads((out / "amended/aggregate.json").read_bytes())
    assert report["timing"] == timing
    assert report["amendment"] == 1 and report["amendment_sha256_lf"] == r.AMENDMENT_1
    assert report["freeze_sha256_lf"] == r.FREEZE
    assert report["discrimination"]["selections"] == 192
    assert report["discrimination"]["errors"] == 64
    assert not list((out / "original").iterdir())
    capsys.readouterr()
    timing["test"]["omitted"] = 2
    monkeypatch.setattr(r, "analyse", lambda *_: pytest.fail("scored before timing check"))
    assert r.main(["--amendment-1", "--output", "wrong-count"]) == 1
    assert json.loads(capsys.readouterr().out)["reason"] == "amendment timing"
    assert not list((out / "wrong-count").iterdir())
