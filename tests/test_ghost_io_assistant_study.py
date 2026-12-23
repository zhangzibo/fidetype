"""Generated scores, visits and temporary locks only. No recordings or fit."""
from dataclasses import replace
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.ghost.io import assistant

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("study", ROOT / "tools/ghost/assistant_study.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def fixture():
    labels = np.zeros((16, 12, 20), dtype=int)
    labels[:, :, [0, 1, 2, 5, 6, 8]] = 1
    labels[:8, 0, 9] = 1
    for i in range(16):
        labels[i, :i % 6, 1] = 0
        labels[i, :i % 6, 10] = 1
    q = np.zeros_like(labels, dtype=float)
    q[:, :, [0, 1, 3, 4]] = .9
    scores = {k: q.reshape(16, 240).copy() for k in ("G", "eyeG", "generic", "K")}
    return scores, labels.reshape(16, 240)


def replay(monkeypatch, scores, labels):
    inputs = object()
    source = SimpleNamespace(split=lambda pairs, expected: (inputs, labels, object(), object()))

    def predict(module, args):
        assert module is source and args is inputs
        return scores

    monkeypatch.setattr(study, "predictions", predict)
    return study.analyse(source, None, None)


def test_only_logical_error_windows_and_equal_budgets(monkeypatch):
    scores, _ = fixture()
    scores["eyeG"][:] = .5
    actual = assistant.plan
    calls = []

    def inspect(windows, *, adaptive):
        for i, (event,) in enumerate(windows):
            assert event.state == "error" and event.abstain is False and event.sources == ("eeg",)
            assert (event.t0, event.t1, event.t_emit) == (i, i+.7, i+.8)
            assert event.provenance == {"quality": "good", "marker": "review_item", "item": str(i)}
            assert event.model == windows[0][0].model and event.calibration_id == "replay"
        calls.append((windows[0][0].model, adaptive, tuple(w[0].p for w in windows)))
        return actual(windows, adaptive=adaptive)

    monkeypatch.setattr(assistant, "plan", inspect)
    selected, shifts = study.choose(scores)
    assert len(calls) == 5 * 192
    for index, arm in enumerate(("G", "fixed", "eyeG", "generic", "K")):
        model = "G" if arm == "fixed" else arm
        assert calls[index*192:(index+1)*192] == [
            (model, arm != "fixed", tuple(row)) for row in scores[model].reshape(-1, 20)]
        assert selected[arm].shape == (16, 12, 4)
    assert (selected["fixed"] == [2, 7, 12, 17]).all()
    assert (selected["eyeG"] == [0, 1, 2, 3]).all()
    assert (shifts[-1] == [0, 2, 3, 19]).all()


@pytest.mark.parametrize("bad", [np.nan, np.inf, -.001, 1.001])
def test_invalid_probability(bad):
    scores, _ = fixture()
    scores["K"][-1, -1] = bad
    with pytest.raises(study.Invalid, match="probabilities"):
        study.choose(scores)


@pytest.mark.parametrize("change", [
    lambda rows: rows[:-1], lambda rows: rows[::-1], lambda rows: rows[:1] * 4,
    *[lambda rows, kwargs=kwargs: (replace(rows[0], **kwargs), *rows[1:])
      for kwargs in (dict(reason="scheduled"), dict(pause=True), dict(reminder=0),
                     dict(index=False), dict(index=9))],
])
def test_policy_mismatch(monkeypatch, change):
    real = assistant.plan
    monkeypatch.setattr(assistant, "plan", lambda *a, **kw: change(real(*a, **kw)))
    with pytest.raises(study.Invalid, match="policy"):
        study.select(np.ones(20), "G")


def test_fixed_rejects_an_adaptive_selection(monkeypatch):
    real = assistant.plan
    monkeypatch.setattr(assistant, "plan", lambda windows, **kw: real(windows, adaptive=True))
    with pytest.raises(study.Invalid, match="policy"):
        study.select(np.ones(20), "fixed")


def test_held_integrity_precedes_prediction(monkeypatch):
    scores, labels = fixture()
    labels[0, 0] = 0
    with pytest.raises(study.Invalid, match="held labels"):
        replay(monkeypatch, scores, labels)
    missing = 1160 - labels[1:].sum()
    labels[0] = 0
    empty = np.flatnonzero(labels[1:].ravel() == 0)
    labels[1:].ravel()[empty[:missing]] = 1
    with pytest.raises(study.Invalid, match="held classes"):
        replay(monkeypatch, scores, labels)


def test_donor_roles_only_and_eight_channels():
    def visit(start, n):
        ids = np.arange(16)[:, None] * 1000 + np.arange(start, start + n)
        return np.broadcast_to(ids[:, :, None, None], (16, n, 11, 1)), ids

    old, cal = visit(0, 320), visit(320, 80)
    test, _ = visit(160, 240)
    inputs = old, cal, object(), object(), test
    fitted, _ = fixture()

    def predict(*args):
        assert all(x is y for x, y in zip(args, inputs, strict=True))
        return fitted, None

    def generic(x, y, i):
        keep = np.arange(16) != i
        return np.concatenate(x[keep]), np.concatenate(y[keep])

    def forecast(source, x, calibration, held):
        i = held[0, 0, 0] // 1000
        assert held.shape == (240, 8, 1)
        assert np.array_equal(held, test[i, :, :8])
        assert source[0] is x
        for (signals, ids), original, n in ((source, old, 320), (calibration, cal, 80)):
            assert signals.shape == (15*n, 8, 1)
            assert np.array_equal(ids, np.delete(original[1], i, axis=0).ravel())
            assert (signals == ids[:, None, None]).all()
        return np.full(240, i / 16)

    source = SimpleNamespace(predict=predict, generic=generic, moments=lambda x, y: (x, y),
                             forecast=forecast)
    result = study.predictions(source, inputs)
    assert all(result[k] is fitted[k] for k in ("G", "eyeG", "K"))
    assert (result["generic"] == np.arange(16)[:, None] / 16).all()


def test_counts_paired_bootstrap_and_forward_controls(monkeypatch):
    scores, y = fixture()
    result = replay(monkeypatch, scores, y)
    assert (result["items"], result["errors"], result["blocks_per_arm"],
            result["requests_per_arm"]) == (3840, 1160, 192, 768)
    assert result["decision"] == "PASS" and result["withheld"] == []
    g = result["arms"]["G"]
    hits = 24 - np.arange(16) % 6
    total = hits.sum()
    assert (g["hits"], g["missed"], g["wasted"]) == (total, 1160-total, 768-total)
    assert g["precision"] == total/768 and g["recall"] == total/1160
    assert result["arms"]["fixed"]["hits"] == 192
    draws = np.random.default_rng(2501).integers(0, 16, size=(10000, 16))
    for table, counts in ((g["equal_person"], hits), (result["paired"]["G-fixed"], hits-12)):
        for key, denom in (("hits_per_block", 12), ("precision", 48), ("recall", y.sum(axis=1))):
            values = counts / denom
            assert table[key]["mean"] == pytest.approx(values.mean())
            expected = np.percentile(values[draws].mean(axis=1), [2.5, 97.5])
            np.testing.assert_allclose(table[key]["ci95"], expected)
    for arm in ("eyeG", "generic", "K"):
        assert result["paired"]["G-" + arm]["recall"] == dict(mean=0, ci95=[0, 0])
    offsets = np.random.default_rng(2502).integers(1, 20, size=(999, 16, 12))
    positions = (offsets[..., None] + [0, 1, 3, 4]) % 20
    gains = np.take_along_axis(y.reshape(1, 16, 12, 20), positions, axis=-1).sum((1, 2, 3)) - 192
    control = result["shift"]
    assert control["mean"] == pytest.approx(gains.mean()/192)
    np.testing.assert_allclose(control["central95"], np.percentile(gains/192, [2.5, 97.5]))
    assert control["exceedances"] == 0 and control["tail"] == .001
    json.dumps(result, allow_nan=False)


def test_rotated_ties_rerank_and_count_as_exceedances(monkeypatch):
    scores, y = fixture()
    scores["G"][:] = .5
    result = replay(monkeypatch, scores, y)
    assert result["shift"]["exceedances"] == 999 and result["shift"]["tail"] == 1
    assert result["decision"] == "FAIL"


@pytest.mark.parametrize("gain,low,tail,expected", [
    (.1, .001, .05, "PASS"), (.099, .001, .05, "FAIL"),
    (.1, 0, .05, "FAIL"), (.1, .001, .051, "FAIL"),
])
def test_decision(gain, low, tail, expected):
    assert study.decision(dict(mean=gain, ci95=[low, .3]), dict(tail=tail)) == expected


def test_cell_and_difference_floors():
    errors = np.full(16, 72)
    hits = np.full(16, 20)
    for n, size, ok in ((4, 4, False), (9, 1, False), (5, 2, True), (0, 0, False)):
        small = np.zeros(16, dtype=int)
        small[:n] = size
        for h, e in ((small, errors), (48-small, errors), (hits, hits+small),
                     (hits, 192+hits-small)):
            assert study.releasable(h, e, {}) is ok
        assert study.releasable(hits, errors, {"G": hits-13, "fixed": hits-small}) is (ok or n == 0)


@pytest.mark.parametrize("suppress", ["G", "fixed"])
def test_suppression_hides_dependent_results(monkeypatch, suppress):
    scores, y = fixture()
    if suppress == "G":
        scores["G"][:] = 0
        scores["G"].reshape(-1, 20)[:, [11, 13, 14, 15]] = 1
    else:
        scores["G"][:] = 0
        scores["G"].reshape(-1, 20)[:, [2, 7, 12, 17]] = 1
        scores["G"][0, 0] = 1
    result = replay(monkeypatch, scores, y)
    assert suppress in result["withheld"] and suppress not in result["arms"]
    assert "shift" not in result and "decision" not in result and "G-fixed" not in result["paired"]
    if suppress == "G":
        assert not result["paired"]


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    monkeypatch.setattr(study, "ROOT", root)
    mapping = {}
    for name in study.SOURCES:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"example\r\n")
        mapping[name] = hashlib.sha256(b"example\n").hexdigest()
    lock = root / "tools/ghost/assistant_lock.json"
    lock.write_text(json.dumps(mapping), encoding="utf8")
    return lock


def test_lock_inventory_and_lf(checkout):
    assert len(study.pins()) == 64
    mapping = json.loads(checkout.read_bytes())
    key = next(iter(mapping))
    for bad in ("{}", json.dumps({**mapping, "extra": "x"}),
                json.dumps(mapping)[:-1] + f', "{key}": "{mapping[key]}"}}'):
        checkout.write_text(bad, encoding="utf8")
        with pytest.raises(study.Invalid):
            study.pins()


@pytest.mark.parametrize("tag", ["..", "bad/name", "C:bad", "tag.", "con", "com1", "A", "a"*49])
def test_output_confinement(tag, tmp_path, checkout):
    with pytest.raises(study.Invalid):
        study.destination(tmp_path, tag)


def test_reject_output_in_checkout(checkout):
    with pytest.raises(study.Invalid):
        study.destination(study.ROOT, "valid")


@pytest.mark.parametrize("change", [
    "none", "input", "source", "lock", "upstream", "output", "mask", "before_import",
])
def test_publication_rechecks(change, tmp_path, checkout, monkeypatch, capsys):
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        monkeypatch.setenv(key, "1")
    for key in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        monkeypatch.setenv(key, "-1")
    if change == "mask":
        monkeypatch.setenv("MKL_NUM_THREADS", "2")
    if change == "before_import":
        (study.ROOT / study.UPSTREAM / "run.py").write_bytes(b"changed")
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    out = tmp_path / "derived/ghost-assistant/generated"
    calls = []

    def pins():
        calls.append("pins")
        return dict(data=dict(source="fixture", license="fixture", sha256="0"*64),
                    expected_errors=[1160], revision=len(calls) if change == "upstream" else 1)

    def recheck():
        calls.append("recheck")
        if change == "input":
            raise ValueError("sensitive detail")
        if change == "source":
            (study.ROOT / study.UPSTREAM / "run.py").write_bytes(b"changed")
        if change == "lock":
            checkout.write_bytes(checkout.read_bytes() + b" ")
        if change == "output":
            (out / "unexpected").touch()

    def load(raw, spec):
        assert raw == tmp_path / "raw/iwane2023" and spec["revision"] == 1
        calls.append("load")
        return [], recheck

    def upstream():
        calls.append("import")
        return SimpleNamespace(pins=pins, load=load)

    monkeypatch.setattr(study, "upstream", upstream)
    monkeypatch.setattr(study, "analyse", lambda *args: dict(withheld=[]))
    status = study.main(["--output", "generated"])
    assert "sensitive detail" not in capsys.readouterr().out
    path = out / "aggregate.json"
    if change == "none":
        assert status == 0 and calls == ["import", "pins", "load", "recheck", "pins"]
        assert list(out.iterdir()) == [path]
        assert json.loads(path.read_bytes())["provenance"]["lock_sha256_lf"] == study.pins()
        assert study.main(["--output", "generated"]) == 1 and calls.count("load") == 1
    else:
        assert status == 1 and not path.exists()
        if change in ("mask", "before_import"):
            assert not calls and not out.exists()
