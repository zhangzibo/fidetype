"""Synthetic calibration phases only. No fitted guard, recordings or test split."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
import pytest

from . import calibration as c
from .test_gate import OFFER, _burst, _guard


def _baseline():
    g = _guard()
    g.input_kind = "nbest"
    g.sheet = SimpleNamespace(
        config_id=c.gate.CONFIG, n_items=173, n_fit=43, n_policy=65, n_ltt=65, seed=0, ltt_commits=0,
        input_kind="nbest", null_max_commit_rate=0.05,
        controls=(c.dropin.ControlResult("shuffled", "", 173, 0, 8), c.dropin.ControlResult("uniform", "", 300, 0, 15)))
    return g


def test_one_paired_path_and_distinct_equal_score_lists(monkeypatch):
    g = _baseline()
    phase = [_burst(20)[:4], _burst(21), _burst(22)[:12]]
    seen = []
    paired = c.gate.paired_decision

    def observe(guard, frames):
        assert guard is g
        seen.append(frames.copy())
        return paired(guard, frames)

    monkeypatch.setattr(c.gate, "paired_decision", observe)
    report = c.replay(g, phase, (3, 300, 3, 300))
    assert len(seen) == 306
    for actual, expected in zip(seen[:3], phase, strict=True):
        np.testing.assert_array_equal(actual, expected)
    picks = np.random.default_rng(3305).integers(3, size=300)
    for flat, i in zip(seen[3:303], picks, strict=True):
        np.testing.assert_array_equal(flat, np.full_like(phase[i], -np.log(32)))
    pool = np.concatenate(phase)
    rng = np.random.default_rng(3305)
    for shuffled, x in zip(seen[303:], phase, strict=True):
        np.testing.assert_array_equal(shuffled, pool[rng.integers(0, len(pool), size=len(x))])
    assert report["real"]["unsupported"] == report["real"]["by_frames"]["1-5"]["n"] == 1
    assert report["uniform_frames"]["unsupported"] == report["uniform_frames"]["vetoed"] == 300
    assert [item["n"] for item in report["null_checks"]] == [300, 3]
    assert report["legacy_equal_score_ungated_only"] == dict(n=300, original_offers=300, original_commits=0)
    calls = g._decide_quiet.call_args_list
    assert len(calls) == 606
    for call, i in zip(calls[306:], picks, strict=True):
        assert call.args[0] == [{"text": item["text"], "score": 0.0} for item in calls[i].args[0]]


@pytest.mark.parametrize("before,after,threshold,met", [
    (0, 0, 0, False), (20, 17, 17, True), (65, 55, 56, False), (65, 56, 56, True),
    (108, 91, 92, False), (108, 92, 92, True), (103, 87, 88, False), (103, 88, 88, True),
])
def test_integer_retention(before, after, threshold, met):
    assert c._retention(before, after) == dict(before=before, after=after, required=threshold, met=met)


@pytest.mark.parametrize("n,m,kept,null,meets", [
    (108, 100, 85, 42, True),   # above the allowance but Fisher and the half-rate rule hold
    (108, 100, 85, 43, False),  # denominator must include eight original withholds
    (10, 2, 2, 1, False),       # exactly half, above allowance and insufficient Fisher evidence
])
def test_all_bursts_for_null_rates_only_original_offers_for_retention(monkeypatch, n, m, kept, null, meets):
    withheld = replace(OFFER, action="withhold", raw_action="ABSTAIN", choices=(), event={})
    veto = (OFFER, withheld)
    items = iter([(OFFER, OFFER)] * kept + [veto] * (m - kept) + [(withheld, withheld)] * (n - m)
                 + [veto] * 300 + [(OFFER, OFFER)] * null + [veto] * (n - null))
    monkeypatch.setattr(c.gate, "paired_decision", lambda *_: next(items))
    r = c.replay(_baseline(), [_burst()[:2]] * n, (m, 300, n, 300))
    assert r["real"]["original_withheld"] == n - m
    assert r["real"]["withheld"] == n - kept
    assert r["retention"]["before"] == m and r["retention"]["met"]
    assert [item["allowed_without_test"] for item in r["null_checks"]] == [15, n // 20]
    assert r["nulls_met"] is meets


def test_refuse_empty_malformed_or_missing_frames_before_guard():
    for phase in ([], [None], [_burst(), np.zeros((3, 32))], [_burst()[:, :31]], [np.full((1, 32), np.nan)]):
        g = _baseline()
        with pytest.raises(ValueError):
            c.replay(g, phase, [1, 300, 1, 300])
        g._decide_quiet.assert_not_called()


def test_no_commit_substitution_withhold_edits_or_new_commits(monkeypatch):
    commit = replace(OFFER, action="commit", raw_action="COMMIT", text="ab", choices=("ab",))
    withheld = replace(OFFER, action="withhold", raw_action="ABSTAIN", choices=(), event={})
    for pair in ((commit, commit), (commit, replace(commit, text="other")), (OFFER, commit),
                 (withheld, OFFER), (withheld, replace(withheld, reason="changed")), (OFFER, replace(OFFER))):
        monkeypatch.setattr(c.gate, "paired_decision", lambda *_, result=pair: result)
        with pytest.raises(ValueError):
            c.replay(_baseline(), [_burst()], [1, 300, 1, 300])


def test_sheet_or_baseline_drift_refused():
    g = _baseline()
    g.sheet.n_fit = 44
    with pytest.raises(ValueError, match="baseline"):
        c.replay(g, [_burst()], [1, 300, 1, 300])
    g._decide_quiet.assert_not_called()
    with pytest.raises(ValueError, match="baseline"):
        c.replay(_baseline(), [_burst()[:2]], [1, 300, 0, 300])


@pytest.mark.parametrize("position", [1, 301, 302])
def test_unexpected_commit_in_any_control_refuses_replay(position):
    g = _baseline()
    commit = replace(OFFER, action="commit", raw_action="COMMIT", text="ab", choices=("ab",))
    g._decide_quiet.side_effect = [OFFER] * position + [commit] + [OFFER] * 300
    with pytest.raises(ValueError, match="commit|list control"):
        c.replay(g, [_burst()[:2]], [1, 300, 1, 300])


@pytest.fixture
def work():
    with TemporaryDirectory() as folder:
        yield Path(folder)


def _files(tmp_path: Path, monkeypatch):
    file = tmp_path / "private-sentinel.jsonl"
    header = dict(schema=c.SCHEMA, columns=list(c.KEY_VOCAB), bursts=1)
    file.write_text(json.dumps(header) + "\n" + json.dumps(_burst()[:5].tolist()), encoding="utf-8")
    guard = tmp_path / "generated-guard"
    guard.write_bytes(b"generated")
    monkeypatch.setattr(c, "GUARD_SHA256", sha256(guard.read_bytes()).hexdigest())
    monkeypatch.setattr(c.dropin, "load", lambda path, *, offer_gate: _baseline() if offer_gate is False else None)
    return file, guard, ["--calibration", str(file), "--sha256", sha256(file.read_bytes()).hexdigest(),
                         "--guard", str(guard), "--expected-offers", "1", "300", "1", "300"]


def test_cli_demo_and_pinned_synthetic_phase(work, monkeypatch, capsys):
    assert c.main(["--demo"]) == 0
    demo = json.loads(capsys.readouterr().out)
    assert "generated" in demo["scope"] and demo["retention"] == dict(before=4, after=3, required=4, met=False)
    _, _, args = _files(work, monkeypatch)
    assert c.main(args) == 0
    text = capsys.readouterr().out
    assert "private-sentinel" not in text and "choices" not in text
    report = json.loads(text)
    assert report["scope"] == "calibration only" and report["real"]["unsupported"] == 1
    assert not report["retention"]["met"] and "passed" not in report


@pytest.mark.parametrize("case", ["empty", "wrong-count", "vocab", "scope", "boolean", "digest", "guard", "extra", "sdk"])
def test_cli_invalid_input_is_private_and_has_no_partial_result(work, monkeypatch, capsys, case):
    file, guard, args = _files(work, monkeypatch)
    header, matrix = map(json.loads, file.read_text(encoding="utf-8").splitlines())
    if case == "wrong-count":
        header["bursts"] = 2
    elif case == "vocab":
        header["columns"].reverse()
    elif case == "scope":
        header["schema"] = "holdout"
    elif case == "boolean":
        matrix[0][0] = True
    elif case == "guard":
        guard.write_bytes(b"drift")
    elif case == "extra":
        args.extend(["--demo", "private-sentinel"])
    elif case == "sdk":
        g = _baseline()
        g._decide_quiet.side_effect = RuntimeError("private-sentinel")
        monkeypatch.setattr(c.dropin, "load", lambda *a, **kw: g)
    file.write_text("" if case == "empty" else json.dumps(header) + "\n" + json.dumps(matrix), encoding="utf-8")
    args[3] = "0" * 64 if case == "digest" else sha256(file.read_bytes()).hexdigest()
    assert c.main(args) == 2
    out = capsys.readouterr()
    assert not out.out and out.err == "KT calibration replay refused. No result.\n"
