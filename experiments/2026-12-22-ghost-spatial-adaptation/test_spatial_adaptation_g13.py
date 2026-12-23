"""Generated examples only. Never resolve an existing data root."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("_g13_spatial", Path(__file__).with_name("run.py"))
r = importlib.util.module_from_spec(spec)
original = sys.path.copy()
try:
    spec.loader.exec_module(r)
finally:
    sys.path[:] = original


@pytest.fixture(scope="module")
def pairs():
    rng = np.random.default_rng(547)
    result = []
    for i in range(16):
        def visit():
            y = np.tile([0, 1, 0, 0], 100)
            x = rng.normal(size=(400, 11, 45))
            x[:, 0] += .21*y[:, None]*np.sin(np.arange(45)/8)
            x[:, 1] += i/80
            return r.Visit(x, y, np.repeat(np.arange(10), 40), np.ones(400, bool))
        result.append((visit(), visit()))
    return result


EXPECTED = [1280, 320, 320, 960]


def session_archive(tmp_path, substitute=False):
    root = tmp_path / "extracted/data"
    root.mkdir(parents=True)
    archive = tmp_path / "generated.zip"
    with ZipFile(archive, "w") as z:
        z.writestr("data/generated", b"fixture")
        for i in range(16):
            for date in ("20191103", "20192502", "20190304"):
                name = f"{'ab'[i//8]}{i%8}_{date}"
                # Include both explicit directories and implicit ZIP prefixes.
                if i % 2:
                    z.writestr(f"data/{name}/", b"")
                z.writestr(f"data/{name}/run/mock.txt", b"fixture")
                if substitute and name == "a0_20191103":
                    (root / "a0_20190105").mkdir()
                else:
                    (root / name / "run").mkdir(parents=True)
                    (root / name / "run/mock.txt").write_bytes(b"fixture")
        entries = len(z.infolist())
    return dict(archive=archive.name, bytes=archive.stat().st_size,
                sha256=hashlib.sha256(archive.read_bytes()).hexdigest(), entries=entries)


def test_missing_second_visit_cannot_promote_third(tmp_path, monkeypatch):
    d = session_archive(tmp_path, substitute=True)
    monkeypatch.setattr(r, "read_visit", lambda *_: pytest.fail("read before inventory check"))
    with pytest.raises(r.Invalid, match="session inventory"):
        r.load(tmp_path, {"data": d})


def test_session_inventory_rechecked_after_loading(tmp_path, monkeypatch):
    d = session_archive(tmp_path)
    def read(folder, verify, parse, session):
        verify(folder / "run/mock.txt")
        return folder.name

    monkeypatch.setattr(r, "read_visit", read)
    loaded, check = r.load(tmp_path, {"data": d})
    assert loaded == [(f"{p}_20192502", f"{p}_20191103")
                      for p in (f"{letter}{i}" for letter in "ab" for i in range(8))]
    (tmp_path / "extracted/data/a0_20190105").mkdir()
    with pytest.raises(r.Invalid, match="session inventory"):
        check()


def test_pins_dates_and_inventory(tmp_path):
    assert r.pins()["expected_errors"] == [1571, 409, 376, 1160]
    d = session_archive(tmp_path)
    path = tmp_path / "extracted/data/generated"
    path.write_bytes(b"fixture")
    with pytest.raises(r.Invalid, match="digest"):
        r.archive_check(tmp_path, dict(d, sha256="0"*64))
    verify, check, ordered = r.archive_check(tmp_path, d)
    assert len(ordered) == 16
    assert all(a.name.endswith("2502") and b.name.endswith("1103") for a, b in ordered)
    verify(path)
    check()
    with pytest.raises(r.Invalid, match="member"):
        verify(path)
    path.write_bytes(b"different")
    with pytest.raises(r.Invalid, match="changed"):
        check()
    verify, _, _ = r.archive_check(tmp_path, d)
    with pytest.raises(r.Invalid, match="CRC"):
        verify(path)


def test_trigger_alignment_and_epoch_parity(tmp_path, monkeypatch):
    paths = []
    for j in range(10):
        d = tmp_path / str(j)
        d.mkdir()
        (d / "mock.txt").touch()
    rng = np.random.default_rng(7)
    x = rng.normal(size=(11, 40*400))
    trig = np.ones(x.shape[1], int)
    trig[16::400] = 3
    monkeypatch.setattr(r, "read_gdf", lambda path: (x, trig))
    def parse(path):
        return [(0, None, False), (60, 699, False), (-40, 700, False), (0, None, True)]*10
    v = r.read_visit(tmp_path, paths.append, parse, 1)
    assert len(paths) == 20
    np.testing.assert_array_equal(v.clean[:4], [1, 0, 1, 0])
    np.testing.assert_array_equal(v.y[:4], [0, 1, 1, 0])
    det = r.errp.ErrPDetector(reference=())
    expected = det.preprocess(x[:8, 16:374], 512, det.pick)
    np.testing.assert_allclose(v.x[0, :8], expected, atol=1e-10)
    x[:, 374:] += 40
    np.testing.assert_allclose(r.prepare(x[None, :, 16:374])[0], v.x[0])
    trig[16] = 1
    with pytest.raises(r.Invalid, match="markers"):
        r.read_visit(tmp_path, paths.append, parse, 1)
    trig[200] = 3
    with pytest.raises(r.Invalid, match="markers"):
        r.read_visit(tmp_path, paths.append, parse, 1)


def test_split_integrity_and_budgets(pairs):
    (old, cal, u, v, test), y, runs, clean = r.split(pairs, EXPECTED)
    early, new = pairs[4]
    for part, visit, window in [(old, early, slice(320)), (cal, early, slice(320, 400)),
                                (u, new, slice(40)), (v, new, slice(40, 80))]:
        np.testing.assert_array_equal(part[0][4], visit.x[window])
        np.testing.assert_array_equal(part[1][4], visit.y[window])
    np.testing.assert_array_equal(test[4], new.x[160:])
    np.testing.assert_array_equal(y[4], new.y[160:])
    np.testing.assert_array_equal(runs[4], new.run[160:])
    assert clean.all()
    with pytest.raises(r.Invalid, match="integrity"):
        r.split(pairs, [0]*4)
    bad = new.y.copy()
    bad[40:80] = 1
    with pytest.raises(r.Invalid, match="classes"):
        r.split([(early, new._replace(y=bad))]+pairs[1:], EXPECTED)


def test_filter_and_map_reference(pairs):
    (old, _, u, v, test), *_ = r.split(pairs, EXPECTED)
    x, y = old[0][0, :, :8], old[1][0]
    ux, uy = u[0][0, :, :8], u[1][0]
    cov = lambda z: np.mean([np.cov(row) for row in z], axis=0)
    n = .75*cov(x)+.25*cov(ux)
    n += 1e-6*n.trace()/8*np.eye(8)
    # Whiten the generalized eigenproblem explicitly.
    w = np.linalg.inv(np.linalg.cholesky(n))
    proj = np.zeros((8, 8))
    for k in (0, 1):
        template = .75*x[y == k].mean(0)+.25*ux[uy == k].mean(0)
        top = np.linalg.svd(w @ template, full_matrices=False)[0][:, 0]
        proj += np.outer(w.T @ top, w.T @ top)
    template = proj @ (x[y == 1].mean(0)-x[y == 0].mean(0))
    orig, update = r.moments(x, y), r.moments(ux, uy)
    np.testing.assert_allclose(template, r.spatial(orig, update), atol=1e-10)
    assert not np.allclose(template, r.spatial(orig))
    raw = lambda a: (a*template).sum((1, 2))
    mu, sd = raw(x).mean(), raw(x).std()
    ca = v[0][0, :, :8], v[1][0]
    fit = r.errp.platt_fit((raw(ca[0])-mu)/sd, ca[1])
    ref = r.errp.platt_apply((raw(test[0, :, :8])-mu)/sd, *fit)
    np.testing.assert_allclose(r.forecast(orig, x, ca, test[0, :, :8], update), ref, atol=1e-9)


def test_no_personal_source_or_test_leakage(pairs):
    inputs, *_ = r.split(pairs, EXPECTED)
    old, cal, u, v, test = inputs
    # Exercise the real prediction path with a generated evaluation suffix.
    baseline, matrix = r.predict(old, cal, u, v, test)
    np.testing.assert_array_equal(baseline["A"], matrix[np.arange(16), np.arange(16)])
    pool, labels = r.generic(old[0], old[1], 5)
    np.testing.assert_array_equal(pool, np.concatenate([z for i, z in enumerate(old[0]) if i != 5]))
    assert len(labels) == 4800
    old[0][5] *= -1
    old[1][5] = 1-old[1][5]
    cal[0][5] *= -1
    test[5, 1:] *= -1
    changed, _ = r.predict(*inputs)
    for k in ("G", "K", "L", "eyeG", "eyeL"):
        assert changed[k][5, 0] == baseline[k][5, 0]
    assert not np.allclose(changed["A"][5], baseline["A"][5])
    assert not np.allclose(changed["G"][5, 1:], baseline["G"][5, 1:])
    test[5, 1:] *= -1
    after, _ = r.predict(*inputs)
    for k in ("G", "K", "L", "eyeG", "eyeL"):
        np.testing.assert_array_equal(after[k][5], baseline[k][5])
    assert not np.allclose(after["A"][5], baseline["A"][5])
    u[0][5, :, :8] *= -1
    moved, _ = r.predict(*inputs)
    for k in ("Old", "Vonly", "eyeA", "eyeG", "eyeL"):
        np.testing.assert_array_equal(after[k], moved[k])
    for k in ("A", "G", "L"):
        assert not np.allclose(after[k][5], moved[k][5])
        np.testing.assert_array_equal(np.delete(after[k], 5, axis=0), np.delete(moved[k], 5, axis=0))


def test_alignment_reference_and_ties():
    rng = np.random.default_rng(72)
    y = np.tile([0, 1, 1, 1, 0, 0, 0, 1], (3, 1))
    runs = np.tile(np.repeat([4, 5], 4), (3, 1))
    q = {k: rng.integers(0, 4, y.shape)/4 for k in "ACGL"}
    result = r.alignment(q, y, runs, 23)
    g = np.random.default_rng(1312)
    def gain(z):
        def value(p, b):
            a = p[b == 1, None] - p[b == 0]
            return ((a > 0)+.5*(a == 0)).mean()
        return np.mean([value(a, labels)-value(c, labels) for a, c, labels in zip(q["A"], q["C"], z)])
    null = []
    for _ in range(23):
        z = np.stack([np.r_[g.permutation(row[:4]), g.permutation(row[4:])] for row in y])
        null.append(gain(z))
    assert result["A-C"]["tail"] == (1+sum(v >= gain(y) for v in null))/24
    assert result["A-C"]["null_mean"] == pytest.approx(np.mean(null))
    same = dict.fromkeys("ACGL", q["A"])
    assert r.alignment(same, y, runs, 7)["G-L"]["tail"] == 1


def test_donor_matching_and_feedback_privacy():
    y = np.tile([0, 1]*10, (16, 1))
    pred = np.broadcast_to(1-y[:, None, :], (16, 16, 20)).copy()
    pred[np.arange(16), np.arange(16)] = y
    match = r.matching(pred, y)
    assert match["null_mean"] == 0 and match["tail"] == .0001
    assert match["observed"] == 1 and match["draws"] == 9999
    assert r.matching(np.zeros_like(pred), y)["tail"] == 1
    q = dict(A=y, C=1-y, G=y, L=1-y)
    keep = np.ones_like(y, bool)
    assert r.sensitivity(q, y, keep)["G-L"]["auc_gain"] == 1
    keep[:4, :3] = False
    assert r.sensitivity(q, y, keep) is None
    keep[4, :2] = False
    assert r.sensitivity(q, y, keep)["A-C"]["brier_improvement"] == 1
    keep[4, ::2] = False
    assert r.sensitivity(q, y, keep) is None
    keep[:] = True
    keep[:5, 0] = False
    assert r.sensitivity(q, y, keep) is None


def test_joint_criteria_and_calibration():
    assert r.ece(np.array([0, 1, 0, 1]), np.array([.099, .1, .9, 1.])) == pytest.approx(1.899/4)
    arms = {k: dict(ece=.1) for k in "AG"}
    pairs = {k: dict(auc_gain=dict(mean=.01, ci95=[.00001, .02]),
                     brier_improvement=dict(mean=-.002)) for k in r.PAIRS}
    tests = {k: dict(tail=.05) for k in r.PRIMARY}
    assert r.decision(arms, pairs, tests, dict(tail=.05))["person_matching"]
    pairs["A-Vonly"]["auc_gain"]["ci95"][0] = 0
    arms["G"]["ece"] = .1001
    result = r.decision(arms, pairs, tests, dict(tail=.05))
    assert not result["A-C"]["passed"] and not result["G-L"]["passed"]


def test_cli_fresh_private_only(tmp_path, pairs, monkeypatch, capsys):
    lock = r.pins()
    lock["expected_errors"] = EXPECTED
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    monkeypatch.setattr(r, "pins", lambda: lock)
    monkeypatch.setattr(r, "load", lambda *_: (pairs, lambda: None))
    assert r.main(["--output", "generated"]) == 0
    folder = tmp_path / "derived" / r.HERE.name / "generated"
    assert [p.name for p in folder.iterdir()] == ["aggregate.json"]
    text = (folder / "aggregate.json").read_text()
    a = json.loads(text)
    assert (a["people"], a["evaluation_rows"], a["errors"]) == (16, 3840, 960)
    assert set(a["paired"]) == set(r.PAIRS)
    for name in r.PAIRS:
        left, right = name.split("-")
        expected = a["arms"][left]["auc"]["mean"] - a["arms"][right]["auc"]["mean"]
        assert a["paired"][name]["auc_gain"]["mean"] == pytest.approx(expected)
    assert a["alignment"]["A-C"]["draws"] == 999
    assert all(s not in text for s in (str(tmp_path), "trials", "weights", "person_id", "folds"))
    assert r.main(["--output", "generated"]) == 1
    assert r.main(["--output", "../other"]) == 1
    def invalid():
        raise ValueError("private sample")
    monkeypatch.setattr(r, "load", lambda *_: (pairs, invalid))
    monkeypatch.setattr(r, "analyse", lambda *_: {})
    assert r.main(["--output", "changed"]) == 1
    assert not (folder.parent / "changed/aggregate.json").exists()
    out, err = capsys.readouterr()
    assert "private sample" not in out+err and str(tmp_path) not in out+err
