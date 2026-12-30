"""Generated T12 inputs and routes. Only group and unit metadata use the SDK split."""
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from fidetype.benchmark import tracks
from fidetype.trust import dropin
from tools.t12_speed import full_track, prefix_fit


@pytest.fixture
def roster():
    entries = tracks.load_split(full_track.TRACK)["entries"]
    return tuple([e for e in entries if e["s"] == part] for part in ("cal", "test"))


def bins():
    x = np.zeros((48, 512), np.float32)
    x[:, 0] = np.arange(48)
    return x


def acoustic(group, x):
    lp = np.full((5, 41), -10, np.float32)
    ids = np.arange(2, 7) if np.all(np.diff(x[:, 0]) > 0) else np.zeros(5, int)
    lp[np.arange(5), ids] = 0
    return lp - np.log(np.exp(lp).sum(axis=1, keepdims=True))


def phonemes(h):
    return h, "abcde"


def rows(cal):
    for e in cal:
        yield e["h"], e["g"], bins(), "jade plum"


def forbidden(*args, **kwargs):
    pytest.fail("unexpected access")


def test_sdk_prefix_and_full_track(roster, monkeypatch):
    cal, test = roster
    groups = {e["h"]: e["g"] for e in cal + test}
    phones, fits, sheets = [], [], []
    original = dropin.calibrate

    def observe(frames, words, **kwargs):
        assert kwargs["groups"] == [e["g"] for e in cal]
        assert kwargs["stream_texts"] == ["abcde"] * 880
        assert kwargs["frame_period"] == .08 and kwargs["input_scale"] == "log_probs"
        assert words == ["jade plum"] * 880
        assert all(np.array_equal(lp.argmax(1), np.arange(2, 7)) for lp in frames)
        guard = original(frames, words, **kwargs)
        sheets.append(guard.sheet)
        return guard

    monkeypatch.setattr(dropin, "calibrate", observe)

    def targets(h):
        phones.append(h)
        return phonemes(h)

    def decode(lp):
        assert lp.dtype == np.float32
        if np.array_equal(lp.argmax(1), np.arange(2, 7)):
            return [("jade fig", 0.), ("mint pear", -8.)]
        return []

    def tune(subset):
        fits.append(tuple((h, g) for h, g, *_ in subset))
        for _, _, lp, text, target in subset:
            assert (text, target) == ("jade plum", "abcde")
            lp.fill(0)  # Cannot change the acoustic evidence for the guard.
        return decode

    adapter = prefix_fit.make_fit(acoustic=acoustic, phonemes=targets, fit_route=tune)

    def fit(stream):
        policy = adapter(stream)
        with pytest.raises(ValueError, match="identity"):
            policy(cal[0]["h"], cal[0]["g"], None)
        with pytest.raises(ValueError, match="identity"):
            policy(test[0]["h"], "wrong", None)
        return policy

    result = full_track.replay(cal[::-1], test[::-1], fit=fit,
                               features=lambda h: (h, groups[h], 48, bins()),
                               reference=lambda h: (h, "jade plum"))
    assert phones == [e["h"] for e in cal]
    order, a, b, c = dropin._group_split(np.random.default_rng(0).permutation(880),
                                         [e["g"] for e in cal], 0)
    assert (a, b, c) == (200, 340, 340)
    assert fits == [tuple((cal[i]["h"], cal[i]["g"]) for i in order[:a])]
    parts = [{cal[i]["g"] for i in p} for p in np.split(order, [a, a + b])]
    assert [len(p) for p in parts] == [6, 9, 9] and len(set.union(*parts)) == 24
    sheet, = sheets
    assert (sheet.alpha, sheet.delta, sheet.seed) == (.05, .1, 0)
    assert (sheet.n_fit, sheet.n_policy, sheet.n_ltt) == (a, b, c)
    assert [(t.name, t.n) for t in sheet.controls] == [("uniform", 300), ("shuffled", 300)]
    assert result["controls"]["passed"] and result["controls"]["null_commit"]["commit_rate_zeros"] == 0
    speed = result["safe_wpm_v02"]
    assert speed["status"] == "not-certified" and speed["value"] is None
    assert speed["n_prefix_commits"] == speed["committed_correct_words"] == 880
    assert speed["minutes_neural"] == pytest.approx(880 * 48 * .02 / 60)
    assert result["cer"]["value"] == pytest.approx(4 / 9)  # full top choice, not its prefix


def test_sdk_refusal_stops_before_test(roster):
    cal, test = roster
    groups = {e["h"]: e["g"] for e in cal}
    fit = prefix_fit.make_fit(acoustic=acoustic, phonemes=phonemes,
                              fit_route=lambda _: lambda lp: [("jade fig", 0.), ("mint pear", -8.)])
    with pytest.raises(dropin.NullControlError) as err:
        full_track.replay(cal, test, fit=fit, features=lambda h: (h, groups[h], 48, bins()),
                          reference=lambda h: (h, "jade plum"))
    assert any(c.name == "shuffled" and not c.passed for c in err.value.report)


@pytest.mark.parametrize("problem", ["missing", "extra", "test", "reordered", "group", "duplicate"])
def test_fit_rejects_role_drift(roster, problem):
    cal, test = roster
    if problem == "missing":
        cal.pop()
    elif problem == "extra":
        cal.append(test[0])
    elif problem == "test":
        cal[0] = test[0]
    elif problem == "reordered":
        cal.reverse()
    elif problem == "group":
        cal[0]["g"] = "changed"
    else:
        cal[1] = cal[0]
    fit = prefix_fit.make_fit(acoustic=acoustic, phonemes=phonemes, fit_route=forbidden)
    with pytest.raises(ValueError):
        fit(rows(cal))


def test_sdk_order_drift_even_if_split_digest_matches(roster, monkeypatch):
    split = tracks.load_split(full_track.TRACK)
    split["entries"].reverse()
    assert not tracks.check_split(split)
    monkeypatch.setattr(tracks, "load_split", lambda _: split)
    with pytest.raises(ValueError, match="order"):
        prefix_fit.make_fit(acoustic=forbidden, phonemes=forbidden, fit_route=forbidden)


@pytest.mark.parametrize("bad", ["id", "empty", "unknown", "spaces"])
def test_invalid_phoneme_evidence(roster, bad):
    cal, test = roster
    targets = {"id": (test[0]["h"], "a"), "empty": (cal[0]["h"], ""),
               "unknown": (cal[0]["h"], "!"), "spaces": (cal[0]["h"], " a ")}
    fit = prefix_fit.make_fit(acoustic=forbidden, phonemes=lambda _: targets[bad], fit_route=forbidden)
    with pytest.raises(ValueError):
        fit(rows(cal))


@pytest.mark.parametrize("bad", ["width", "period", "scale", "nan", "masked"])
def test_bad_frames(roster, bad):
    lp = acoustic(None, bins())
    if bad == "width":
        lp = lp[:, :-1]
    elif bad == "period":
        lp = lp.repeat(4, axis=0)
    elif bad == "scale":
        lp = np.exp(lp)
    elif bad == "nan":
        lp[-1, -1] = np.nan
    else:
        lp = np.ma.array(lp)
    fit = prefix_fit.make_fit(acoustic=lambda g, x: lp, phonemes=phonemes, fit_route=forbidden)
    with pytest.raises(ValueError, match="log probabilities"):
        fit(rows(roster[0]))


def test_no_builtin_decoder_fallback(roster, monkeypatch):
    monkeypatch.setattr(dropin, "calibrate", forbidden)
    fit = prefix_fit.make_fit(acoustic=acoustic, phonemes=phonemes, fit_route=lambda _: None)
    with pytest.raises(ValueError, match="route"):
        fit(rows(roster[0]))


def test_guard_actions_preserve_decoder_top_choice(roster):
    key = roster[1][0]["h"]
    options = ("jade fig", "mint pear")
    result = SimpleNamespace(commit_unit="prefix", choices=options)
    guard = SimpleNamespace(_last_nb=None)

    def decide(lp):
        guard._last_nb = SimpleNamespace(candidates=[SimpleNamespace(text=t) for t in options])
        return result

    guard.decide = decide
    for action, expected in (("offer", "offer"), ("withhold", "abstain"), ("commit", "commit")):
        result.action = action
        result.text, result.complete = options[0], True
        row = prefix_fit._row(key, guard, None)
        assert row["action"] == expected and row["nbest"][0]["text"] == options[0]
        if action == "commit":
            assert row["complete"] and row["commit_events"] == [options[0]]
        else:
            assert "commit_events" not in row
    result.text = "jade"
    with pytest.raises(ValueError, match="inconsistent"):
        prefix_fit._row(key, guard, None)
    guard.decide = lambda lp: result
    with pytest.raises(ValueError, match="fresh"):
        prefix_fit._row(key, guard, None)


@pytest.mark.parametrize("options", [
    {}, {"frozen_route": forbidden, "fit_route": forbidden},
    {"frozen_route": False}, {"fit_route": "invalid"},
])
def test_exactly_one_callable_route(options):
    with pytest.raises(ValueError, match="exactly one"):
        prefix_fit.make_fit(acoustic=forbidden, phonemes=forbidden, **options)


@pytest.mark.parametrize("text", ["jade-fig", "Jade fig", "jade fig!", " jade fig", "jade  fig"])
def test_no_candidate_can_change_under_t12_normalization(text):
    for output in (text, [text], ("mint", (text, -5.)), ["mint", {"text": text}]):
        with pytest.raises(ValueError, match="canonical"):
            prefix_fit._candidates(output)


def test_only_explicit_candidate_forms():
    assert prefix_fit._candidates("it's jade")[0]["text"] == "it's jade"
    assert prefix_fit._candidates([]) == []
    for output in ({"text": "jade"}, iter(["jade"]), [SimpleNamespace(text="jade")]):
        with pytest.raises(ValueError):
            prefix_fit._candidates(output)


def test_calibration_rejects_case_before_scoring(roster):
    fit = prefix_fit.make_fit(acoustic=acoustic, phonemes=phonemes,
                              fit_route=lambda _: lambda lp: ["jade", ("Jade", -1.)])
    with pytest.raises(ValueError, match="canonical"):
        fit(rows(roster[0]))


def test_frozen_route_only_gets_frames_and_rejects_hyphenated_prefix(roster):
    cal, test = roster

    def frozen(lp):
        assert type(lp) is np.ndarray and lp.dtype == np.float32 and lp.shape == (5, 41)
        ids = lp.argmax(1)
        if not ids.any():
            return [{"text": "jade-plum fig", "score": 0.}]
        if np.array_equal(ids, np.arange(2, 7)):
            return [{"text": "jade fig", "score": 0.}, {"text": "mint pear", "score": -8.}]
        return []

    fit = prefix_fit.make_fit(acoustic=acoustic, phonemes=phonemes, frozen_route=frozen)
    policy = fit(rows(cal))
    key, group = test[0]["h"], test[0]["g"]
    row = policy(key, group, bins())
    assert row["nbest"][0]["text"] == "jade fig"
    assert row["commit_events"] == ["jade"] and row["complete"] is False
    with pytest.raises(ValueError, match="canonical"):
        policy(key, group, np.zeros_like(bins()))
