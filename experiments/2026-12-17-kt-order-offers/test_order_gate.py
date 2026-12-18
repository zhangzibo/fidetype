"""Only generated n-best lists, log probabilities and final decisions."""
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np
import pytest

from fidetype.trust.dropin import ControlResult, TrustResult

api = runpy.run_path(str(Path(__file__).with_name("order_gate.py")))
recheck = runpy.run_path(str(Path(__file__).with_name("recheck.py")))["select_and_recheck"]
LM = SimpleNamespace(score_sentence=lambda t, eos: -len(t) + t.count("ab"))


def nb(text="abab", cc=(.9, .9, .1, .1)):
    return [dict(text=text, score=-1., char_confidences=list(cc)), dict(text="zzzz", score=-2.)]


def result(action):
    return TrustResult(action, "ab" if action == "commit" else None, ("ab",), .8, .1, "fixture",
                       action.upper(), api["CONFIG"], 1, {"shown": ["ab"]})


class Guard:
    def __init__(self):
        self.config_id = api["CONFIG"]
        self.sheet = SimpleNamespace(config_id=self.config_id, input_kind="nbest", seed=0,
                                     n_items=173, n_fit=43, n_policy=65, n_ltt=65,
                                     null_max_commit_rate=.05, ltt_commits=0,
                                     controls=(ControlResult("uniform", "", 300, 0, 15),
                                               ControlResult("shuffled", "", 173, 0, 8)))
        self.offer_gates = ()
        self.calls = []

    def _decide_quiet(self, x, input_scale=None):
        self.calls.append(x)
        return result("offer")


def test_order_and_final_only():
    f = api["features"]
    a = f(nb(), LM)
    assert a["direction"] > 0 and f(nb("baba"), LM)["direction"] < 0
    assert a["confidence_order"] > 0 > f(nb(cc=(.9, .1, .9, .1)), LM)["confidence_order"]
    gate = [("direction", a["direction"])]
    for action in ("commit", "withhold"):
        r = result(action)
        assert api["preview"](r, None, None, gate) is r
    r = result("offer")
    assert api["preview"](r, nb(), LM, gate) is r
    for x in (nb("baba"), [{"text": "abab", "score": 0.}]):
        blocked = api["preview"](r, x, LM, gate)
        assert (blocked.action, blocked.raw_action, blocked.text) == ("withhold", "ABSTAIN", None)
        assert not blocked.event and not blocked.choices and r.event["shown"] == ["ab"]
    with pytest.raises(ValueError):
        api["preview"](r, nb(), LM, None)


def test_only_selection_and_exact_controls():
    guard = Guard()
    order = np.random.default_rng(0).permutation(173)
    inputs, lengths = [None] * 173, [None] * 173
    for i in order[:108]:
        inputs[i], lengths[i] = nb() + [dict(text=str(i), score=-4)], int(i)

    def user(sizes, seed):
        assert sizes == order[:108].tolist() and seed == 3305
        return [nb("baba")] * 108

    report = api["select"](guard, LM, inputs, lengths, user)
    assert report["choice"][0][0] == "direction"
    assert "abab" not in json.dumps(report, allow_nan=False)
    assert len(guard.calls) == 516
    picks = np.random.default_rng(3305).integers(0, 108, 300)
    for x, i in zip(guard.calls[108:408], picks, strict=True):
        assert x == [{"text": t["text"], "score": 0.} for t in inputs[order[i]]]
    assert report["tier1"][0]["retention"]["after"] == 108
    assert [n["n"] for n in report["tier1"][0]["nulls"]] == [300, 108]
    assert guard.offer_gates == ()
    adapter = api["Candidate"](guard, LM, json.loads(json.dumps(report)))
    assert adapter._decide_quiet(nb()).action == "offer"
    assert adapter._decide_quiet(nb("baba")).action == "withhold"
    commit = result("commit")
    guard._decide_quiet = lambda x, scale: commit
    assert adapter._decide_quiet(nb("baba")) is commit
    with pytest.raises(ValueError):
        api["Candidate"](guard, LM, report | {"choice": None})


def test_pool_to_live_beam():
    frames = np.full((8, 32), -8.)
    frames[np.arange(8), np.arange(8)] = 0
    frames -= np.logaddexp.reduce(frames, axis=1)[:, None]
    runs = {name: ([nb()] * n, [4] * n, frames)
            for name, n in zip(api["RUNS"], [28, 29, 29, 29, 29, 29])}
    guard = Guard()
    api["select_from_runs"](guard, LM, runs)
    idx = np.random.default_rng(3305).integers(0, 48, 4)
    expected = api["nbest_of_frames"](frames[idx % 8], np.arange(4) * .25)
    assert guard.calls[408] == expected
    with pytest.raises(ValueError):
        api["select_from_runs"](guard, LM, runs | {"run24": runs["run14"]})


def test_tiers_and_no_choice():
    def row(a, b):
        return "offer", dict(direction=a, confidence_order=b)

    real = [row(i, i) for i in range(108)]
    # Each single must fail to reach tier two.
    batches = dict(real=real, uniform=[row(0, 0)] * 300,
                   shuffled=[row(100, 0)] * 48 + [row(0, 100)] * 48 + [row(100, 100)] * 12)
    report = api["_select"](batches)
    assert [r["gates"][0][1] for r in report["tier1"]] == [5, 5]
    assert report["choice"] == [("direction", 2), ("confidence_order", 2)]
    assert report["tier2"]["retention"]["after"] == 106
    for control in ("shuffled", "uniform"):
        bad = batches | {control: [row(100, 100)] * len(batches[control])}
        assert api["_select"](bad)["choice"] is None
    for action in ("commit", "withhold", "offer"):
        assert api["_select"](batches | {"real": [(action, {})] * 108})["choice"] is None


def test_retention_boundary_and_split():
    assert api["retention"](65, 56)["met"]
    assert not api["retention"](65, 55)["met"]
    assert not api["retention"](0, 0)["met"]
    guard = Guard()
    guard.sheet.n_ltt = 64
    with pytest.raises(ValueError):
        api["select"](guard, LM, [nb()] * 173, [4] * 173, None)
    assert not guard.calls


def test_p531_ratio_and_retention_are_separate():
    offer = ("offer", {"direction": 1})
    skip = ("withhold", {})
    batches = dict(real=[offer] * 100, uniform=[skip] * 300, shuffled=[offer] * 50 + [skip] * 50)

    def compare():
        return api["_compare"](batches, [("direction", 1)])

    assert compare()["eligible"]  # exactly half and Fisher significant
    batches["shuffled"][50] = offer
    assert not compare()["nulls_pass"]
    batches["shuffled"] = [skip] * 100
    batches["real"] = [offer] * 84 + [("offer", {})] * 16
    assert compare()["nulls_pass"] and not compare()["eligible"]


def test_missing_user_controls_and_invalid_evidence():
    with pytest.raises(ValueError, match="one user null"):
        api["select"](Guard(), LM, [nb()] * 173, [4] * 173, lambda sizes, seed: [])
    with pytest.raises(ValueError):
        api["features"](nb(cc=(.5, .2)), LM)
    with pytest.raises(ValueError):
        api["features"](nb(), SimpleNamespace(score_sentence=lambda *a, **kw: np.nan))


@pytest.mark.parametrize("retained,null_offers,passed", [(56, 0, True), (55, 0, False), (65, 173, False)])
def test_independent_sdk_recheck(retained, null_offers, passed):
    guard = Guard()
    rng = np.random.default_rng(0)
    order = rng.permutation(173)
    inputs = [nb() + [dict(text=str(i), score=-4)] for i in range(173)]
    for i in order[108 + retained:]:
        inputs[i] = nb("baba") + inputs[i][-1:]
    lengths = list(range(173))
    draws = []
    nulls = [nb()] * null_offers + [nb("baba")] * (173 - null_offers)

    def sampler(sizes, seed):
        draws.append((sizes, seed, len(guard.calls)))
        return [nb("baba")] * 108 if seed == 3305 else nulls

    report = recheck(guard, LM, inputs, lengths, sampler)
    assert draws == [(order[:108].tolist(), 3305, 0), (lengths, 0, 516)]
    assert report["selection"]["choice"] == [("direction", api["features"](nb(), LM)["direction"])]
    assert report["passed"] is passed
    assert report["checks"] == dict(nulls=not null_offers, commits=True, retention=retained >= 56)
    assert report["retention"] == dict(before=65, after=retained, required=56, met=retained >= 56)
    assert report["before"]["real"]["n_offer"] == 65 and not report["before"]["passed"]
    assert {c["name"]: c["n_offer"] for c in report["after"]["controls"]} == {
        "uniform": 0, "shuffled": null_offers}
    # Audit the actual SDK call sequence for both arms, including sheet RNG advancement.
    uniform_ids = rng.integers(0, 173, 300).tolist()
    assert len(guard.calls) == 516 + 2 * 538
    for offset in (516, 516 + 538):
        assert guard.calls[offset:offset+65] == [inputs[i] for i in order[108:]]
        assert [int(x[-1]["text"]) for x in guard.calls[offset+65:offset+365]] == uniform_ids
        assert guard.calls[offset+365:offset+538] == nulls
    assert guard.offer_gates == () and "abab" not in json.dumps(report, allow_nan=False)


@pytest.mark.parametrize("commit_at", [None, 1, 109, 409], ids=["clean", "real", "uniform", "shuffled"])
def test_no_choice_excludes_evaluation(commit_at):
    guard = Guard()
    original = guard._decide_quiet

    def decide(x, input_scale=None):
        assert x is not None  # LTT rows are never available to selection.
        decision = original(x, input_scale)
        return result("commit") if len(guard.calls) == commit_at else decision

    guard._decide_quiet = decide
    rows = [None] * 173
    for i in np.random.default_rng(0).permutation(173)[:108]:
        rows[i] = nb()

    def sampler(sizes, seed):
        assert seed == 3305
        return [nb()] * len(sizes)

    if commit_at is None:
        report = recheck(guard, LM, rows, [4] * 173, sampler)
        assert not report["passed"] and report["selection"]["choice"] is None
        assert "after" not in report
    else:
        with pytest.raises(ValueError, match="unexpected selection commits"):
            recheck(guard, LM, rows, [4] * 173, sampler)
    assert len(guard.calls) == 516


@pytest.mark.parametrize("offset", [0, 65, 365])
def test_new_commit_fails_even_when_offer_checks_pass(offset):
    guard = Guard()
    original = guard._decide_quiet

    def changed(x, input_scale=None):
        decision = original(x, input_scale)
        return result("commit") if len(guard.calls) == 516 + 538 + offset + 1 else decision

    guard._decide_quiet = changed
    report = recheck(guard, LM, [nb()] * 173, [4] * 173, lambda sizes, seed: [nb("baba")] * len(sizes))
    assert report["checks"] == dict(nulls=True, commits=False, retention=True)
    assert not report["passed"]


def test_refuse_invalid_sheet_nulls_and_baseline():
    guard = Guard()
    args = (guard, LM, [nb()] * 173, [4] * 173)
    guard.sheet.ltt_commits = 1
    with pytest.raises(ValueError, match="sheet"):
        recheck(*args, None)
    assert not guard.calls
    guard.sheet.ltt_commits = 0
    with pytest.raises(ValueError, match="one P5-31"):
        recheck(*args, lambda sizes, seed: [nb("baba")] * 108)
    assert len(guard.calls) == 516
    guard.calls.clear()
    original = guard._decide_quiet

    def drift(x, input_scale=None):
        decision = original(x, input_scale)
        return result("withhold") if len(guard.calls) == 517 else decision

    guard._decide_quiet = drift
    with pytest.raises(ValueError, match="ungated"):
        recheck(*args, lambda sizes, seed: [nb("baba")] * len(sizes))
    assert len(guard.calls) == 516 + 538
