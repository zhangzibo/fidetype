"""Generated inputs only. No recording reader or study-root access."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("lags", Path(__file__).with_name("run.py"))
lags = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lags)


def test_delays_keep_prefix_cross_sequences_and_skip_unassigned():
    run = SimpleNamespace(n_trials=2, n_codes=2, flash_trial=np.array([0, 0, 1, 0, -1, 0, 1, 1]))
    x = np.arange(8)
    assert lags.shifted(run, x, 1).tolist() == [0, 0, 2, 1, 4, 3, 2, 6]
    assert lags.shifted(run, x, 2).tolist() == [0, 1, 2, 0, 4, 1, 6, 2]
    for d in [0, 6]:
        assert np.array_equal(lags.shifted(run, x, d), np.arange(8))
    assert x.tolist() == list(range(8))


def test_generated_five_folds_match_uninstrumented_demo():
    subject, = lags.demo.synthetic_subjects(n_subjects=1, n_cal=5, n_test=0, sequences=7, n_channels=3)

    def generators():
        return np.random.default_rng(0), [np.random.default_rng([0, 1, k]) for k in range(10)]

    expected = lags.demo.decode_subject(subject, 7, 5, *generators())
    actual, folds = lags.decode(subject, *generators())
    assert actual.weights_sha256 == expected.weights_sha256
    assert actual.nulls == expected.nulls
    assert lags.hypotheses(folds, 0) == expected.cal_nbest
    assert lags.hypotheses(folds, 1) == expected.nulls["lag"]
    assert lags.hypotheses(folds, 6) != expected.nulls["lag"]
    assert lags.hypotheses(folds, 1) == expected.nulls["lag"]


def test_reject_bad_roster(monkeypatch):
    with pytest.raises(ValueError, match="Train"):
        lags.collect([SimpleNamespace(test=[1], train=[1] * 5)])
    with pytest.raises(ValueError, match="Train"):
        lags.collect([SimpleNamespace(test=[], train=[1] * 4)])
    subject = SimpleNamespace(name="generated")
    d = SimpleNamespace(cal_texts=["A"] * 35, cal_nbest=[], nulls={})
    monkeypatch.setattr(lags, "decode", lambda *a: (d, []))
    with pytest.raises(ValueError, match="trial count"):
        lags.collect([subject])
    d.cal_texts.append("B")
    with pytest.raises(ValueError, match="duplicate"):
        lags.collect([subject, subject])
    with pytest.raises(ValueError, match="cohort"):
        lags.collect([subject])


def test_pinned_control_inclusive_pass_and_refusal():
    compare = lags.comparison()
    labels = ["A", "B"] * 234
    real = [[(t, -0.01), ("C", -5.0)] for t in labels]
    flat = [[("A", 0.), ("B", 0.)]] * 468
    inputs = (real, labels, np.repeat(np.arange(13), 36).tolist())
    for n in (23, 24):
        batch = real[:n] + flat[n:]
        guard, auto, flags = lags.control(compare, inputs, batch)
        assert len(auto) == 300 and sum(auto) <= 15
        assert flags == [1] * n + [0] * (468 - n)
        assert (guard is None) == (n == 24)
        if guard is not None:
            assert flags == lags.decisions(guard, batch)


def test_cluster_pairing_and_maximum():
    counts = np.zeros((13, 6), dtype=int)
    counts[0, :2] = [22, 23]
    counts[1, 2] = 24
    result = lags.panel(counts)
    assert result["count_range"] == [0, 24]
    assert result["verdict"] == "not robust across the tested delays"
    assert [r["passed"] for r in result["delays"][:3]] == [True, True, False]
    assert [r["headroom"] for r in result["delays"][:3]] == [1, 0, -1]
    draws = np.random.default_rng(0).choice(13, (10000, 13))
    a, b = (draws == 0).sum(1), (draws == 1).sum(1)
    for ci, expected in [(result["maximum_ci95"], np.maximum(23 * a, 24 * b)),
                         (result["delays"][0]["ci95"], 22 * a),
                         (result["delays"][1]["change_ci95"], a),
                         (result["delays"][2]["change_ci95"], 24 * b - 22 * a)]:
        bounds = np.quantile(expected, [0.025, 0.975])
        np.testing.assert_allclose(ci["count"], bounds)
        np.testing.assert_allclose(ci["rate"], bounds / 468)
    counts[1, 2] = 0
    assert lags.panel(counts)["verdict"] == "not robust to participant resampling"
    assert lags.panel(np.ones_like(counts))["verdict"] == "tested panel stayed within budget"


def fixture_panel(monkeypatch):
    def batch(n):
        return [1] * n + [0] * (468 - n)

    nulls = dict(zip(lags.SHUFFLES, map(batch, [10] + [15] * 8 + [19])))
    nulls.update({"lag": batch(22), "no-attention": batch(2)})
    frozen = SimpleNamespace(sheet=SimpleNamespace(commit_threshold=.84))
    calls = []

    def control(compare, inputs, supplied):
        calls.append(sum(supplied))
        guard = frozen if supplied is nulls[lags.SHUFFLES[0]] else object()
        return (guard if sum(supplied) <= 23 else None), [0] * 300, supplied

    def decisions(guard, values):
        assert guard is frozen
        return values

    monkeypatch.setattr(lags, "control", control)
    monkeypatch.setattr(lags, "decisions", decisions)
    monkeypatch.setattr(lags, "hypotheses", lambda folds, d: batch(21 + d))
    return (None, (batch(100), [], []), nulls, []), calls


def test_private_recount_and_all_delays_after_refusal(monkeypatch):
    args, calls = fixture_panel(monkeypatch)
    records = json.loads(json.dumps(lags.evaluate(*args)))
    assert calls == [10, 22, 23, 24, 25, 26, 27]
    report = lags.summarize(records)
    assert report["native_commits"] == 22 and report["count_range"] == [22, 27]
    assert report["real_commits"] == 100
    assert "trials" not in report
    records["trials"]["delay-2"][0][0] = 2
    with pytest.raises(ValueError, match="invalid"):
        lags.summarize(records)
    del records["automatic"]["delay-6"]
    with pytest.raises(ValueError, match="incomplete"):
        lags.summarize(records)


def test_failed_reproduction_never_reaches_longer_delays(monkeypatch):
    args, calls = fixture_panel(monkeypatch)
    args[2]["lag"][0] = 0
    with pytest.raises(ValueError, match="reproduction"):
        lags.evaluate(*args)
    assert calls == [10]
    args[2]["lag"][-1] = 1
    with pytest.raises(ValueError, match="hypotheses"):
        lags.evaluate(*args)
    assert calls == [10, 10]


def test_private_cli_roundtrip(monkeypatch, tmp_path, capsys):
    args, _ = fixture_panel(monkeypatch)
    root, private = tmp_path / "generated", tmp_path / "private"
    root.mkdir()
    monkeypatch.setattr(lags.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(lags.sys, "argv", ["run.py", "--study-root", str(root), "--private", str(private)])
    monkeypatch.setattr(lags, "comparison", lambda: SimpleNamespace(calibration_subjects=lambda p: []))
    monkeypatch.setattr(lags, "collect", lambda subjects: args[1:])
    lags.main()
    flags = json.loads((private / "flags.json").read_bytes())
    aggregate = json.loads((private / "aggregate.json").read_bytes())
    assert aggregate == lags.summarize(flags) == json.loads(capsys.readouterr().out)
    with pytest.raises(FileExistsError):
        lags.main()


def test_disagreement_stops_panel(monkeypatch):
    args, calls = fixture_panel(monkeypatch)
    original = lags.control

    def mismatch(*a):
        guard, auto, supplied = original(*a)
        if len(calls) == 3:
            supplied = supplied[::-1]
        return guard, auto, supplied

    monkeypatch.setattr(lags, "control", mismatch)
    with pytest.raises(ValueError, match="supplied control mismatch"):
        lags.evaluate(*args)
    assert calls == [10, 22, 23]
