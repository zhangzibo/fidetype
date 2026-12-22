"""Generated recording and archive tests. No private data root is consulted."""

import hashlib
import importlib.util
import io
import json
from pathlib import Path
import zipfile

import numpy as np
import pytest
from scipy.io import savemat

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("_visit_runner", HERE / "run.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
dry_cases = v.helper("_visit_generated", v.DRY / "test_dry_wet.py")


def test_pins():
    plan, info = v.provenance()
    assert info["freeze_sha256_lf"] == v.LOCK and len(plan["archives"]) == 15
    assert len(set(a["md5"] for a in plan["archives"])) == 15


def make_set(x, names, rate=250):
    buf = io.BytesIO()
    savemat(buf, dict(data=x, srate=rate, chanlocs=[dict(labels=n) for n in names]))
    return buf.getvalue()


def make_zip(number, n=61, *, skip=False):
    buf = io.BytesIO()
    names = list(v.EPOC_CHANNELS)[::-1]
    rng = np.random.default_rng(number)
    with zipfile.ZipFile(buf, "w") as z:
        for s in (1, 2):
            for j, suffix in enumerate(("easy", "diff")):
                if skip and s == 2 and j:
                    continue
                x = rng.integers(-10, 11, (14, 500, n + j), dtype=np.int8)
                x[-1, 0] = np.arange(n+j)
                x[-1, 1] = 10*s+j
                x[0, :, -1] = 3
                z.writestr(f"P{number:02}/S{s}/eeg/alldata_sbj{number:02}_sess{s}_MATB{suffix}.set",
                           make_set(x, names))
        z.writestr("unrelated.set", b"must never be decoded")
    data = buf.getvalue()
    return data, dict(bytes=len(data), md5=hashlib.md5(data).hexdigest())


def test_montage_clocks_and_finite():
    names = [*v.EPOC_CHANNELS, "extra"]
    x = np.zeros((15, 500, 60))
    x[:, 0, 0] = np.arange(15)
    selected = v.read_set(make_set(x[::-1], names[::-1]))
    assert selected.shape == (60, 14, 500)
    assert np.array_equal(selected[0, :, 0], np.arange(14))
    for blob in (make_set(x, names, 256), make_set(x[:, :-1], names), make_set(x[:, :, :-1], names),
                 make_set(x, names[:-1] + ["af3"]), make_set(x, ["unused", *names[1:]])):
        with pytest.raises(ValueError):
            v.read_set(blob)
    x[-1, 0, 0] = np.nan
    with pytest.raises(ValueError):
        v.read_set(make_set(x, names))


def test_archive_identity_and_disjoint_roles():
    data, pin = make_zip(1)
    for bad, person in [(data[:-1], 1), (data[:-1] + b"!", 1), (data, 2)]:
        with pytest.raises(ValueError):
            v.matb_roles(bad, person, pin)
    absent, receipt = make_zip(1, skip=True)
    with pytest.raises(ValueError):
        v.matb_roles(absent, 1, receipt)
    roles = v.matb_roles(data, 1, pin)
    for label, n, cuts in [(0, 61, [0, 30, 42, 51, 61]), (1, 62, [0, 31, 43, 52, 62])]:
        for i, (x, y) in enumerate(roles):
            selected = x[y == label]
            expect = np.arange(cuts[i], cuts[i+1]) if i < 4 else np.arange(n)
            assert np.array_equal(selected[:, 0, 0], expect)
            assert np.all(selected[:, 0, 1] == (10 if i < 4 else 20) + label)


def test_native_flat_veto_and_held_truth_isolation():
    data, pin = make_zip(1)
    roles = v.matb_roles(data, 1, pin)
    det = v.WorkloadDetector(v.EPOC_CHANNELS, fs=250, window=(0, 2))
    before = v.score(det, roles)
    assert det.baseline_mu is None and det.n_samples == 500
    for p, veto in before[1:]:
        assert p[-1] == .5 and veto[-1]
    weights = det.w.copy()
    for x, y in roles[-2:]:
        y[:] = 1 - y
    after = v.score(det, roles)
    np.testing.assert_array_equal(det.w, weights)
    for (p, veto), (q, ab) in zip(before, after):
        np.testing.assert_array_equal(p, q)
        np.testing.assert_array_equal(veto, ab)
    roles[2][1][:] = 1
    with pytest.raises(ValueError):
        v.score(det, roles)


def test_rank_control_and_veto(monkeypatch):
    cal = np.array([.25, .75] * 5)
    y = np.array([0, 1] * 5)
    p = np.array([.25, .75, .5, .9])
    arms = v.prediction_sets(cal, y, p)
    assert arms["conformal"][0].tolist() == [[1, 0], [0, 1], [0, 0], [0, 1]]
    assert arms["constant_half"][0].all()
    assert arms["argmax"][0][2].tolist() == [True, False]
    assert v.prediction_sets(cal[:8], y[:8], p)["conformal"][0].all()
    veto = np.array([True, False, False, False])
    monkeypatch.setattr(v, "score", lambda *args: [(cal, None), (p, veto), (p, veto)])
    truth = np.array([0, 1, 1, 0])
    counts = v.person_counts(None, [None, None, (None, y), (None, truth), (None, truth)])
    assert counts["conformal"][1, 0].tolist() == [4, 2, 1, 0, 3, 1, 1, 2, 1]
    assert counts["argmax"][0, 0, 7] == 4
    assert counts["argmax_veto"][0, 0, 7] == 3
    monkeypatch.setattr(v.cr, "predict", lambda a, b, c: np.ones((len(c), 2), bool))
    with pytest.raises(ValueError):
        v.prediction_sets(cal, y, p)


def test_paired_people_and_target():
    rows = []
    for n, hit in ((10, 8), (100, 100)):
        a = np.zeros((2, 3, 9), int)
        a[0, 0] = [n, hit-1, n-hit+1, hit-1, 0, 0, n, 0, 0]
        a[1, 0] = [n, hit, n-hit, hit, 0, 0, n, 0, 0]
        rows.append(dict(conformal=a))
    out = v.report(rows, np.zeros((5, 2), int))
    assert out["verdict"] == "observed target met"
    table = out["tables"]["conformal"]["all"]
    assert table["visit2"]["person"]["coverage"]["mean"] == .9
    assert table["visit2"]["pooled"]["coverage"] == 108/110
    assert table["visit2"]["person"]["retained_risk"]["ci95"] is None
    delta = table["visit2_minus_visit1"]["coverage"]
    draws = np.random.default_rng(621).integers(0, 2, (10000, 2))
    expected = np.quantile(np.array([.1, .01])[draws].mean(1), [.025, .975])
    np.testing.assert_allclose(delta["ci95"], expected)
    rows[0]["conformal"][1, 0, 1] -= 1
    assert v.report(rows, np.zeros((5, 2), int))["verdict"] == "below target"


@pytest.fixture
def generated(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    plan, info = v.provenance()
    config = v.dry.pins()
    root = tmp_path / "raw/g5-dry-wet"
    entries = []
    size = 0
    for person in range(8):
        key = f"N_{80+person}"
        for i, condition in enumerate(v.dry.SETUPS):
            visit = f"SE00{1+(i ^ (person>=6))}"
            for suffix in (1, 2, 4, 5, 6):
                rel = (f"bigP3BCI-data/StudyN/{key}/{visit}/Train/{condition}/"
                       f"{key}_{visit}_{condition}_Train{suffix:02}.edf")
                f = root / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                data = dry_cases.generated(len(entries), extra=condition == "Dry")
                f.write_bytes(data)
                size += len(data)
                entries.append((rel, v.dry.digest(data)))
    canonical = "".join(f"{h}  {p}\n" for p, h in sorted(entries)).encode()
    manifest = b"".join(f"{h}  {p}\n".encode() for p, h in reversed(entries))
    (root / "SHA256SUMS.txt").write_bytes(manifest)
    config.update(manifest_bytes=len(manifest), manifest_sha256=v.dry.digest(manifest),
                  inventory_sha256=v.dry.digest(canonical), edf_bytes=size)
    monkeypatch.setattr(v.dry, "pins", lambda: config)
    base = tmp_path / "raw/g6-matb-5055046"
    base.mkdir()
    for i in range(1, 16):
        blob, plan["archives"][i-1] = make_zip(i, n=60)
        (base / f"P{i:02}.zip").write_bytes(blob)
    monkeypatch.setattr(v, "provenance", lambda: (plan, info))
    return tmp_path


def test_generated_cli(generated, capsys):
    pairs = v.dry.verify_inputs(generated / "raw/g5-dry-wet")
    for i in (0, 7):
        roles = list(v.flash_roles(pairs[i]))
        n = 6 if i == 0 else 5
        assert [len(y) for _, y in roles] == [2*n, n, n, n, 5*(11-n)]
        ref = v.dry.load_epochs(pairs[i]["Dry" if i == 0 else "Wet"][2])
        np.testing.assert_array_equal(roles[1][0], ref.eeg)
    args = ["--output", "synthetic"]
    assert v.main(args) == 0
    text = capsys.readouterr().out
    assert json.loads(text) == {"p300": "complete", "workload": "complete"}
    folder = generated / "derived" / HERE.name / "synthetic"
    assert [f.name for f in folder.iterdir()] == ["aggregate.json"]
    data = json.loads((folder / "aggregate.json").read_bytes())
    assert data["private"] and data["results"]["p300"]["people"] == 8
    assert data["results"]["workload"]["people"] == 15
    for task, count in [("p300", 210), ("workload", 15*121)]:
        table = data["results"][task]["tables"]
        assert table["conformal"]["all"]["visit2"]["counts"]["events"] == count
        assert table["constant_half"]["all"]["visit2"]["zero_retained"]
        assert table["absence"]["presence"]["visit2"]["pooled"]["coverage"] == 0
    assert v.main(args) == 2 and v.main(["--output", "../escape"]) == 2


def test_partial_study_and_redaction(generated, capsys):
    (generated / "raw/g6-matb-5055046/P02.zip").write_bytes(b"bad")
    assert v.main(["--output", "bad"]) == 1
    path = generated / "derived" / HERE.name / "bad/aggregate.json"
    result = json.loads(path.read_bytes())["results"]
    assert result["p300"]["status"] == "complete"
    assert result["workload"] == {"status": "incomplete"}
    assert str(generated) not in capsys.readouterr().out
