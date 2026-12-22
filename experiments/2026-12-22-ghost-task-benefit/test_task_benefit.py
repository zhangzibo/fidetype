"""Generated matrix recordings only. No study replay or access to the private input tree."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("_test_symbol_benefit_runner", HERE / "run.py")
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setenv("_MNE_FAKE_HOME_DIR", str(tmp_path))
    monkeypatch.setattr(b, "c6_stage", lambda: pytest.fail("use a generated roster"))


def generated_events():
    rows = []
    for i in range(100):
        for j in range(10):
            t = str(300 + 650*i + 32*j)
            target = i < 90 and j == (7*i + 2) % 10
            for kind in (f"slot{j}", "target" if target else "nontarget"):
                rows.append(dict(sample=t, trial_type=kind))
    return rows


def positions():
    return {f"slot{i}": [i / 10, -.2] for i in range(10)}


def make_recording(folder, channels, seed):
    folder.mkdir()
    rng = np.random.default_rng(seed)
    header = folder / "generated_eeg.vhdr"
    labels = "".join(f"Ch{i+1}={c},,1,µV\n" for i, c in enumerate(channels[::-1]))
    header.write_text(
        "Brain Vision Data Exchange Header File Version 1.0\n[Common Infos]\nCodepage=UTF-8\n"
        "DataFile=generated_eeg.eeg\nMarkerFile=generated_eeg.vmrk\nDataFormat=BINARY\n"
        "DataOrientation=MULTIPLEXED\nNumberOfChannels=19\nSamplingInterval=3333.3333333333335\n"
        "[Binary Infos]\nBinaryFormat=INT_16\n[Channel Infos]\n" + labels, encoding="utf-8")
    header.with_suffix(".vmrk").write_text(
        "Brain Vision Data Exchange Marker File, Version 1.0\n[Common Infos]\n"
        "DataFile=generated_eeg.eeg\n[Marker Infos]\nMk1=New Segment,,1,1,0\n")
    x = rng.integers(-25, 26, (66000, 19), dtype="<i2")
    gaze = b.signal.sosfiltfilt(b.signal.butter(2, 1., fs=300, output="sos"),
                               rng.normal(size=len(x)))
    x[:, channels[::-1].index("F7")] = np.rint(gaze * 500)
    x[:, channels[::-1].index("F8")] = 1
    x.tofile(header.with_suffix(".eeg"))
    t = np.arange(0, len(x), 5)
    np.savetxt(folder / "generated_eyetracking.tsv",
               np.column_stack([t / 300 + 100, gaze[t], gaze[t], gaze[t], gaze[t]]),
               delimiter="\t", header="lsl_timestamp\tleft_x\tright_x\tleft_y\tright_y", comments="")
    (folder / "generated_events.tsv").write_text("sample\ttrial_type\n" + "".join(
        f"{r['sample']}\t{r['trial_type']}\n" for r in generated_events()))
    return header


def lists(root, data):
    base = root / data["root"]
    total = 0
    lines, hashes = ["path\tsize\tmd5\n"], []
    for p in sorted(base.rglob("*")):
        if p.is_file():
            name = p.relative_to(base).as_posix()
            content = p.read_bytes()
            total += len(content)
            lines.append(f"ds006593/{name}\t{len(content)}\t{hashlib.md5(content).hexdigest()}\n")
            hashes.append(f"{b.sha(content)}  {name}\n")
    for k, values in (("manifest", lines), ("checksum_list", hashes)):
        path = root / data[k]
        path.write_bytes("".join(values).encode())
        data[k + "_sha256"] = b.sha(path.read_bytes())
    data.update(files=len(hashes), bytes=total)


def test_pins_and_integrity(tmp_path):
    data = b.verify()[0]["data"]
    base = tmp_path / data["root"]
    base.mkdir(parents=True)
    f = base / "invented"
    f.write_bytes(b"old")
    lists(tmp_path, data)
    assert b.inventory(tmp_path, data) == (base, {f})
    f.write_bytes(b"new")
    with pytest.raises(ValueError):
        b.inventory(tmp_path, data)
    f.write_bytes(b"old")
    checksum = tmp_path / data["checksum_list"]
    checksum.write_bytes(checksum.read_bytes() * 2)
    with pytest.raises(ValueError):
        b.inventory(tmp_path, data)
    data["checksum_list_sha256"] = b.sha(checksum.read_bytes())
    with pytest.raises(ValueError):
        b.inventory(tmp_path, data)
    for path in ("../other", "/outside", "raw/ds006593/../other", "C:/escape"):
        with pytest.raises(ValueError):
            b.relative(path)


def test_eeg_units_order_and_companion_paths(tmp_path):
    channels = b.verify()[0]["data"]["eeg_channels"]
    header = make_recording(tmp_path / "generated", channels, 10)
    expected = np.fromfile(header.with_suffix(".eeg"), dtype="<i2").reshape(-1, 19).T[::-1]
    np.testing.assert_allclose(b.read_eeg(header, channels), expected, rtol=1e-12)
    text = header.read_text(encoding="utf-8")
    for field in ("DataFile", "MarkerFile"):
        header.write_text(text.replace(field + "=", field + "=../"), encoding="utf-8")
        with pytest.raises(ValueError, match="study gate failed"):
            b.read_eeg(header, channels)


def test_generated_command(tmp_path, monkeypatch, capsys):
    spec, code = b.verify()
    data = spec["data"]
    base = tmp_path / data["root"]
    pos = base / "sourcedata/bcipy_metadata/symbol_positions.json"
    pos.parent.mkdir(parents=True)
    pos.write_text(json.dumps(positions()))
    keys = [f"sub-generated{i:02}" for i in range(21)]
    for i, key in enumerate(keys):
        if i < 6:
            make_recording(base / key, data["eeg_channels"], i)
        else:
            (base / key).mkdir()
            (base / key / "ignored").write_bytes(b"unused")
    lists(tmp_path, data)
    stage = dict(n_people_used=6, n_people_total=21, n_flashes=6000, n_targets=540,
                 sync=dict(passed=keys[:6][::-1], failed=keys[6:]))
    monkeypatch.setattr(b, "c6_stage", lambda: stage)
    monkeypatch.setattr(b, "verify", lambda: (spec, code))
    args = ["--output", "generated"]
    assert b.main(args) == 0
    folder = tmp_path / "derived" / HERE.name / "generated"
    path, = folder.iterdir()
    text = path.read_text()
    report = json.loads(text)
    assert report["private"] and report["complete"]["ceiling_per_100"] == 90
    assert report["complete"]["budgets"]["2"]["arms"]["Order"]["successes"] == 108
    assert b.main(args) == 1 and path.read_text() == text
    assert b.main(["--output", "../unsafe"]) == 1
    stage["sync"]["failed"][0] = keys[0]
    assert b.main(["--output", "broken"]) == 1
    assert not (folder.parent / "broken/aggregate.json").exists()
    stage["sync"]["failed"][0] = keys[6]

    def change_input(cohort):
        assert len(cohort) == 6
        pos.write_bytes(b"{}")
        return {}, {}

    monkeypatch.setattr(b, "predict_person", lambda *args: None)
    monkeypatch.setattr(b, "summarize", change_input)
    assert b.main(["--output", "changed"]) == 1
    assert pos.read_bytes() == b"{}"
    assert not (folder.parent / "changed/aggregate.json").exists()
    logs = str(capsys.readouterr())
    for private in ("sub-generated", "slot0", "generated_eeg", str(tmp_path), "Traceback"):
        assert private not in text + logs


def test_events_pairing_windows_and_order():
    rows = generated_events()
    t, ids, xy, y = b.flashes(reversed(rows), positions(), 66000)
    assert t.size == 1000 and y.sum() == 90 and ids.shape == (100, 10)
    assert np.all(xy[2] == [.2, -.2])
    with pytest.raises(ValueError):
        b.flashes(rows, positions(), t[-1] + 239)
    assert b.flashes(rows, positions(), t[-1] + 240)[3].sum() == 90
    for broken in (rows[1:], rows + [rows[1]], rows + [rows[0]], rows[2:]):
        with pytest.raises(ValueError):
            b.flashes(broken, positions(), 66000)
    for j, key, value in [(0, "trial_type", "slot2"), (1, "trial_type", "target"),
                           (0, "sample", "300.5"), (0, "trial_type", "unknown")]:
        bad = generated_events()
        bad[j][key] = value
        with pytest.raises(ValueError):
            b.flashes(bad, positions(), 66000)
    for j in (20, 21):
        rows[j]["sample"] = str(t[9] + 300)
    with pytest.raises(ValueError):
        b.flashes(rows, positions(), 66000)


def test_alignment_and_missing_gaze(tmp_path):
    path = tmp_path / "generated.tsv"
    text = ("lsl_timestamp\tleft_x\tright_x\tleft_y\tright_y\n"
            "10\t1\t2\tnan\t0\n10.25\t3\tnan\tnan\tnan\n10.5\t4\t6\t3\t5\n")
    path.write_text(text)
    result = dict(lag=.5, r=-.1, lag_h1=.5, lag_h2=.6)
    sync = lambda *args: {**result, "pass": True}
    clock, xy = b.aligned_eye(path, None, None, sync)
    np.testing.assert_equal(clock, [.5, .75, 1.])
    np.testing.assert_equal(xy, [[1.5, 0], [3, np.nan], [5, 4]])
    result["lag_h2"] = .61
    with pytest.raises(ValueError):
        b.aligned_eye(path, None, None, sync)
    result["lag_h2"] = .6
    path.write_text(text.replace("10.25", "9.25"))
    with pytest.raises(ValueError):
        b.aligned_eye(path, None, None, sync)
    out = b.gaze_windows(np.array([0, 300]), np.array([0., .3, .8]), xy)
    np.testing.assert_equal(out[0], xy[:2])
    assert np.isnan(out[1]).all()
    z = b.standardize(np.array([[1, np.nan], [3, np.nan], [np.nan, 3.]]),
                      np.array([True, True, False]))
    np.testing.assert_equal(z, [[-1, 0], [1, 0], [0, 3]])
    eye = b.eye_features(out, np.zeros((2, 2)), np.array([1, 1]), np.array([True, False]))
    np.testing.assert_equal(eye[:, 2:], [[0, 1], [1, 1]])
    assert eye[0, 0] == 0


def test_filter_never_borrows_adjacent_samples():
    x = np.random.default_rng(12).normal(size=(19, 2000))
    s = np.arange(10) * 60
    t = np.r_[s, 1000 + s]
    before = b.scalp_windows(t, x)
    x[:, s[-1]+240:] *= 20
    after = b.scalp_windows(t, x)
    np.testing.assert_array_equal(before[:10], after[:10])
    assert not np.allclose(before[10:], after[10:])
    with pytest.raises(ValueError):
        b.scalp_windows(np.r_[s, s[-1]+239+s], x)


def test_fit_roles_inner_isolation_and_test_mutation(monkeypatch):
    rng = np.random.default_rng(7)
    channels = b.verify()[0]["data"]["eeg_channels"]
    gaze, xy = rng.normal(size=(1000, 2, 2)), rng.normal(size=(1000, 2))
    scalp = rng.normal(size=(1000, 304))
    y = (np.arange(1000) % 10 == 2).astype(int)
    for k in range(5):
        fit, cal, test = b.roles(k)
        assert [a.sum() for a in (fit, cal, test)] == [600, 200, 200]
        assert np.array_equal(np.flatnonzero(test.reshape(-1, 10).all(1)), np.arange(k, 100, 5))
        assert np.all(fit.astype(int) + cal + test == 1)
        assert np.all(b.GROUP[cal] == (k+1) % 5)
    training, coefficients = [], []
    orig_lda, orig_logistic, orig_platt = b.p300.P300Detector.fit_lda, b.errp.logistic_fit, b.errp.platt_fit

    def lda(self, x, targets):
        training.append(x.copy())
        model = orig_lda(self, x, targets)
        coefficients.extend((self.w, self.mu, self.sd, self.b))
        return model

    def logit(x, targets, **kwargs):
        w, intercept = orig_logistic(x, targets, **kwargs)
        coefficients.extend((w, intercept))
        return w, intercept

    def platt(x, targets):
        pair = orig_platt(x, targets)
        coefficients.extend(pair)
        return pair

    monkeypatch.setattr(b.p300.P300Detector, "fit_lda", lda)
    monkeypatch.setattr(b.errp, "logistic_fit", logit)
    monkeypatch.setattr(b.errp, "platt_fit", platt)
    a = b.fold_scores(4, gaze, xy, scalp, y, channels)
    for mat, skip in zip(training, (1, 2, 3, -1), strict=True):
        np.testing.assert_array_equal(mat, scalp[fit & (b.GROUP != skip)])
    assert a.shape == (6, 20, 10) and (a[1, :, 2] == 80).all()
    old = coefficients.copy()
    coefficients.clear()
    y[test] = np.roll(y[test], 3)
    changed = b.fold_scores(4, gaze, xy, scalp, y, channels)
    np.testing.assert_array_equal(a, changed)
    for before, after in zip(old, coefficients, strict=True):
        np.testing.assert_array_equal(before, after)
    y[cal] = 0
    with pytest.raises(ValueError):
        b.fold_scores(4, gaze, xy, scalp, y, channels)


def test_ties_repeats_and_absent():
    symbols = np.array([[2, 2, 2, 1, 0, 3, 4, 5, 6, 7]] * 2)
    scores = np.zeros_like(symbols, float)
    scores[0, 2] = 1
    y = np.zeros_like(symbols)
    y[0, 3] = 1
    assert b.rank(scores, symbols).tolist() == [[2, 3, 4], [0, 3, 4]]
    assert b.hits(scores, symbols, y).tolist() == [[False, True, True], [False]*3]
    with pytest.raises(ValueError):
        b.rank(scores, symbols * 0)


def sample():
    rng = np.random.default_rng(714)
    scores = rng.integers(0, 5, (6, 6, 100, 10)).astype(float)
    symbols = np.broadcast_to(np.array([0, 1, 2, 3, 4, 5, 6, 7, 8, 8]), (6, 100, 10))
    y = np.zeros_like(symbols)
    for a in y:
        a[np.arange(90), rng.integers(0, 8, 90)] = 1
    return scores, symbols, y


def test_budget_denominators_shifts_and_paired_draws():
    scores, symbols, y = sample()
    full, _ = b.summarize(zip(scores, symbols, y))
    assert full["ceiling_per_100"] == 90
    primary = full["budgets"]["2"]
    for k in (1, 2, 3):
        table = full["budgets"][str(k)]
        assert table["chance_per_100"] == pytest.approx(10*k)
        for arm in table["arms"].values():
            assert arm["attempts"] == 600 and arm["slots"] == 600*k
            assert arm["successes"] + arm["present_misses"] == 540 and arm["absent_misses"] == 60
            assert arm["present_hit_fraction"] == arm["successes"]/540

    def hit(i, query, score):
        shown = set()
        for j in sorted(range(10), key=lambda j: -score[j]):
            shown.add(symbols[i, query, j])
            if y[i, query, j]:
                return 1
            if len(shown) == 2:
                break
        return 0

    direct = np.array([[sum(hit(i, r, scores[i, a, r]) for r in range(100))
                        for a in [5, 1]] for i in range(6)])
    assert direct[:, 0].sum() == primary["arms"]["Combined"]["successes"]
    gain = direct[:, 0] - direct[:, 1]
    draws = np.random.default_rng(7302).integers(0, 6, (10000, 6))
    observed = primary["differences_pp"]["Combined - Fixed"]
    assert observed["mean"] == gain.mean()
    np.testing.assert_allclose(observed["ci95"], np.percentile(gain[draws].mean(1), [2.5, 97.5]))
    # Independent scalar lists, with the same registered order of random draws.
    lookup = np.array([[[[hit(i, r, scores[i, 5, s]) for s in range(k, 100, 5)]
                         for r in range(k, 100, 5)] for k in range(5)] for i in range(6)])
    rng = np.random.default_rng(7301)
    null = np.array([sum(lookup[i, k, np.arange(20), rng.permutation(20)].sum()
                         for i in range(6) for k in range(5)) for _ in range(999)])
    align = full["alignment"]
    np.testing.assert_allclose(align["range95_per_100"], np.percentile(null/6, [2.5, 97.5]))
    assert align["mean_per_100"] == pytest.approx(null.mean()/6)
    assert align["upper_tail"] == (1 + (null >= direct[:, 0].sum()).sum())/1000


def test_strict_bounds_and_inclusive_gain():
    arms = {"Combined": {"success_per_100": {"mean": 70}}}
    diff = {"Combined - Fixed": dict(mean=5, ci95=[.1, 10]),
            "Combined - Order": dict(mean=6, ci95=[.2, 12])}
    ctrl = dict(range95_per_100=[60, 69])
    assert b.decision(arms, diff, ctrl) == "positive"
    assert b.decision(arms, diff, dict(range95_per_100=[60, 70])) == "negative"
    for key in diff:
        assert b.decision(arms, {**diff, key: dict(mean=5, ci95=[0, 7])}, ctrl) == "negative"
    diff["Combined - Fixed"]["mean"] = np.nextafter(5., 0.)
    assert b.decision(arms, diff, ctrl) == "negative"


def test_private_suppression_and_complements():
    scores, symbols, y = sample()
    full, _ = b.summarize(zip(scores, symbols, y))
    present = y.any(2)
    mask = np.zeros((6, 6, 100, 3), bool)
    for j in range(3):
        mask[:, :, :(j+1)*20, j] = True
    mask[:, 5, :, 1:] = present[:, :, None]
    mask[0, 5, 80, 1] = False  # one present miss
    mask[:, 1, :, 0] = mask[:, 1, :, 1]
    mask[0, 1, 30, 0] = False  # one extra hit between K=1 and K=2
    public = b.redact(full, mask, present)
    assert public["alignment"] is public["verdict"] is None
    assert public["budgets"]["2"]["arms"]["Combined"] is None
    assert public["budgets"]["2"]["differences_pp"]["Combined - Fixed"] is None
    assert public["budgets"]["1"]["arms"]["Fixed"] is None
    assert public["budgets"]["2"]["arms"]["Fixed"] is not None
    assert full["alignment"] and full["verdict"]
    present[1:] = True
    assert b.redact(full, mask, present) == dict(status="suppressed")
