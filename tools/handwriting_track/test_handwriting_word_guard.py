"""Generated log probabilities and labels on the public split metadata only."""

from dataclasses import replace
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.handwriting_track import prepare, word_guard as g, word_lm  # noqa: E402


WORDS = {"a": 1, "b": 100}


def roster():
    entries = prepare._entries()
    sessions = tuple(dict.fromkeys(e["g"] for e in entries))
    return tuple(prepare.VerifiedTrial(**e, session_index=sessions.index(e["g"]))
                 for e in entries if e["s"] == "cal")


def frames(token="a", alternative=False):
    x = np.full((3, 98), -16., dtype=np.float32)
    x[:, word_lm.VOCAB.index(token)] = 0
    if alternative:
        x[:, word_lm.VOCAB.index("b")] = -0.2
    return x - np.logaddexp.reduce(x, axis=1)[:, None]


def test_validate_full_order_and_roles_before_access():
    rows = roster()
    last = rows[-1]
    load = Mock()
    other = next(e for e in prepare._entries() if e["s"] == "test")
    for bad in (rows[:-1], rows + rows[:1], rows[::-1], rows[:-1] + rows[:1]):
        with pytest.raises(ValueError, match="calibration"):
            g.freeze(bad, load, WORDS)
    for change in (other, dict(s="train"), dict(s="val"), dict(fp="changed"),
                   dict(g="changed"), dict(session_index=float(last.session_index)),
                   dict(h=np.str_(last.h))):
        with pytest.raises(ValueError, match="identity"):
            g.freeze(rows[:-1] + (replace(last, **change),), load, WORDS)
    with pytest.raises(ValueError, match="vocabulary size"):
        g.freeze(rows, load, WORDS)
    load.assert_not_called()


def test_bad_input_stops_before_sdk(monkeypatch):
    monkeypatch.setattr(g, "_WORD_COUNT", len(WORDS))
    rows = roster()
    x = frames()
    invalid = (x[:-3], x[:, :-1], x.astype(float), x + np.nan, x - np.inf, x - 1.,
               np.ma.array(x), np.zeros_like(x))
    with patch.object(g.trust, "calibrate") as sdk:
        for item in [(rows[1].h, x, "a"), (rows[0].h, x, " ")] + [
                (rows[0].h, bad, "a") for bad in invalid]:
            load = Mock(return_value=item)
            with pytest.raises(ValueError):
                g.freeze(rows, load, WORDS)
            assert load.call_count == 1
        sdk.assert_not_called()


def test_order_sdk_defaults_and_independent_copies(monkeypatch):
    monkeypatch.setattr(g, "_WORD_COUNT", len(WORDS))
    rows = roster()
    buf = frames()
    seen = []

    def load(h):
        seen.append(h)
        buf[:] = frames("a" if len(seen) == 1 else "b")
        return h, buf, "#>~"

    with patch.object(g.trust, "calibrate", side_effect=InterruptedError) as sdk:
        with pytest.raises(InterruptedError):
            g.freeze(rows, load, WORDS)
    assert sdk.call_count == 1 and seen == [r.h for r in rows]
    (inputs, texts), options = sdk.call_args
    assert len(inputs) == 124 and texts == ["# ."] * 124
    np.testing.assert_array_equal(inputs[0], frames())
    np.testing.assert_array_equal(inputs[-1], frames("b"))
    assert options["vocab"] == list(word_lm.VOCAB)
    assert (options["alpha"], options["delta"], options["seed"]) == (0.05, 0.10, 0)
    assert (options["input_scale"], options["frame_period"], options["blank"]) == ("log_probs", .01, 0)
    assert options["audit_text"] is False and options.get("stream_texts") is None


@pytest.mark.parametrize("correct", [True, False])
def test_real_sdk_refusal_and_vacuous_readout(monkeypatch, correct):
    monkeypatch.setattr(g, "_WORD_COUNT", len(WORDS))
    words = WORDS.copy()
    lp = frames()
    report, read = g.freeze(roster(), lambda h: (h, lp, "a" if correct else "b"), words)
    words.clear()
    assert report.split == (31, 47, 46)
    assert [(c.name, c.n, c.allowed) for c in report.controls] == [
        ("uniform", 300, 15), ("shuffled", 300, 15)]
    assert report.ltt_wrong == 0
    # All identical rows remain identical under shuffling.
    assert report.controls[1].n_commit == (300 if correct else 0)
    changed = read(frames(alternative=True))
    assert (changed.greedy, changed.top) == ("a", "b")
    blank = read(frames("<blank>"))
    assert (blank.greedy, blank.top) == ("", "")
    assert changed.committed is blank.committed is None
    if correct:
        assert report.status == "refused" and report.cause == "commit"
        assert report.feasible and np.isfinite(report.threshold) and report.ltt_commits == 46
        assert changed.action is blank.action is None
    else:
        assert report.status == "vacuous" and report.cause is None
        assert not report.feasible and report.threshold == np.inf and report.ltt_commits == 0
        assert changed.action == "offer" and blank.action == "withhold"
        assert read(frames()).top == "a"
    with pytest.raises(ValueError):
        read(lp.astype(float))


def test_missing_refusal_evidence_stops(monkeypatch):
    monkeypatch.setattr(g, "_WORD_COUNT", len(WORDS))
    for cause in ("", "commit"):
        failure = g.trust.NullControlError("synthetic", [], cause=cause)
        with patch.object(g.trust, "calibrate", side_effect=failure) as sdk:
            with pytest.raises(ValueError):
                g.freeze(roster(), lambda h: (h, frames(), "a"), WORDS)
            assert sdk.call_count == 1


def test_candidate_reporting_and_evidence_limits():
    controls = tuple(g.trust.ControlResult(name, "", 300, 15, 15)
                     for name in ("uniform", "shuffled"))
    sheet = SimpleNamespace(n_fit=31, n_policy=47, n_ltt=46, n_items=124, alpha=.05,
                            delta=.10, seed=0, controls=controls, feasible=True,
                            commit_threshold=.9, ltt_commits=0, ltt_wrong_commits=0)
    assert g._report(sheet, controls, None).status == "feasible"
    sheet.commit_threshold = np.inf
    assert g._report(sheet, controls, None).status == "vacuous"
    for change in (dict(n_fit=32), dict(ltt_wrong_commits=1), dict(commit_threshold=-np.inf),
                   dict(commit_threshold=np.nan), dict(controls=controls[::-1])):
        with pytest.raises(ValueError):
            g._report(SimpleNamespace(**(vars(sheet) | change)), controls, None)
    for change in (dict(allowed=16), dict(n=299), dict(n_commit=16)):
        bad = (replace(controls[0], **change), controls[1])
        sheet.controls = bad
        with pytest.raises(ValueError):
            g._report(sheet, bad, None)
