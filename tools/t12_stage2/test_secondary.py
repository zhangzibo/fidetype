"""Generated event counts, simulated users and SDK ledgers. No model or device."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import pytest
from fidetype.benchmark.safe_wpm import safe_wpm
from fidetype.utils.binomial import clopper_pearson

sys.path.insert(0, str(Path(__file__).resolve().parent))
import secondary as m
from test_outcome import case, generate, inputs, make, setup, sources  # noqa: F401


def test_capped_prefix_with_sdk_ledger(setup, sources):
    args = generate(setup, sources, 2)
    primary = m.outcome.evaluate(**args)
    report = m.evaluate(**args)
    assert report["stop"] == "cap" and len(report["unrun"]) == 22
    assert {k: v for k, v in report.items() if k != "runs"} == {k: v for k, v in primary.items() if k != "runs"}
    fixed, refused = report["runs"].values()
    a, b = fixed["secondary"], refused["secondary"]
    assert a["n_accepted_recalibration"] == 16 and b["n_accepted_recalibration"] == 0
    assert a["labels_by_phase_source"] == {"A:accept": 384, "B:accept": 720, "C:kept": 16}
    assert a["all"]["ewpm"]["value"] == pytest.approx(60 / (.96 + .5 + .3))
    assert a["last_third"]["n_items"] == 5
    assert a["all"]["live"]["per"] == 0
    empty = a["last_third"]["learning_view"]
    assert empty["items"] == empty["sessions"] == 0 and empty["per"] is empty["wer"] is None
    assert refused["no_accepted_updates"] and refused["p2a"]["no_tickets"]
    assert refused["p2b"]["precision"] is None and b["refusal_reasons"] == {"null controls failed": 32}
    assert b["all"]["learning_view"]["sessions"] == 16 and b["all"]["learning_view"]["wer"] == 0
    assert b["all"]["ewpm"]["value"] == pytest.approx(60 / (.96 + 1.5))
    safe = b["all"]["safe_wpm_v0_2"]
    assert safe["safe_status"] == "vacuous" and safe["value"] == 0
    assert all(r["commits"] == r["ph_ed"] == r["wrong"] == 0 for r in refused["per_session"])
    public = json.dumps(report, allow_nan=False)
    assert all(k not in public for k in ('"truth"', '"offered"', '"unit"', '"top1"', '"label_correct"'))
    with pytest.raises(ValueError):
        m.evaluate(**dict(args, capped=False))
    with pytest.raises(ValueError):
        m.evaluate(**dict(args, anchors={}))
    event = args["runs"]["FB-U1-s0"][-1].events[-1]
    event["learning"]["w_ed"] = 1_000_000
    with pytest.raises(ValueError, match="phase C edits"):
        m.evaluate(**args)
    event["learning"]["w_ed"] = 0
    event["learning"].pop("ph_ed")
    with pytest.raises(ValueError):
        m.evaluate(**args)


def test_accepted_challenger_must_match_live(setup, sources):
    args = generate(setup, sources, 1)
    # Use the SDK with passing nulls for the second run.
    from test_audit import generate as accepted
    name = "FB-U1-s0"
    days, ledger = accepted(setup)
    args["runs"][name] = days
    args["ledgers"][name] = ledger
    args["anchors"][name] = ledger.anchor()
    run = m.evaluate(**args)["runs"][name]
    assert run["n_accepted_decoder"] == 16
    assert run["secondary"]["all"]["learning_view"]["per"] == 0
    last = days[-1].events[-1]
    last["learning"]["ph_ed"] += 1
    with pytest.raises(ValueError, match="challenger"):
        m.evaluate(**args)
    last.pop("learning")
    with pytest.raises(ValueError):
        m.evaluate(**args)


def test_stops_and_screen(sources):
    args = case(sources)
    for kwargs in (dict(calibration_refused=True), dict(capped=True, status=None, metrics=None),
                   dict(capped=True), dict(flags=[True] * 44 + [False] * 26, n_s7=70)):
        stopped = dict(args, **kwargs)
        assert m.evaluate(**stopped) == m.outcome.evaluate(**stopped)
    base = case(sources, .31)
    assert m.evaluate(**base)["stop"] == "base stop"
    row, _ = inputs(7, 1)
    receipt = m.outcome.s7.ScreenReceipt(m.s.items(7, row), (True,) * 70)
    assert m.evaluate(**args, capped=True, s7_session=row, receipt=receipt)["stop"] == "cap"
    with pytest.raises(ValueError):
        m.evaluate(**args, capped=True, s7_session=row, receipt=replace(receipt, keys=receipt.keys[::-1]))


def event(source="kept"):
    return dict(n_bins=50, truth="aa b", w_n=2, w_ed=0, ph_n=3, ph_ed=0, top1="aa b",
                guard_action="commit", score=.99, risk=0.,
                offered=["aa b", "c"], label="c", action="commit" if source in ("kept", "correction", "silent")
                else "offer", source=source, phase="C", shown="cp",
                true_loss=int(source in ("correction", "silent")), silent=source == "silent")


@pytest.mark.parametrize("source,time,words", [
    ("kept", 1.1, 2), ("correction", 1.1 + 2 + 4 * 120 / 152, 2), ("silent", 1.1, 0),
    ("accept", 2., 2), ("sloppy-accept", 1., 0), ("reject", 1., 0), ("retype", 13., 2)])
def test_gaze_cost(source, time, words):
    assert m._cost(event(source), .25) == pytest.approx((time + .25, words))


def day(rows, broken=False):
    proposals = [NS(reasons=("non-finite fit",))] if broken else []
    return NS(events=[dict(event("accept"), phase="A")] * 24 + [dict(event("reject"), phase="B")] * 45
              + rows, nightly_broken=broken, selection=dict(proposals=proposals))


def test_all_items_strict_threshold_and_pooled_denominators(sources):
    a = [event("silent")] + [event()] * 19
    b = [event("correction")] + [event("reject")] * 18
    b[0].update(ph_n=9, w_n=4, ph_ed=3, w_ed=1)
    for e in b:
        e["learning"] = dict(ph_n=e["ph_n"], w_n=e["w_n"], ph_ed=1, w_ed=1)
    run = dict(per_session=[dict(si=18), dict(si=19)], p2b=dict(items=39, silent_errors=1, observed_wrong=1),
               n_accepted=0, n_accepted_decoder=0)
    m._add([day(a, broken=True), day(b)], run, json.loads(sources["config"])["loop"])
    result = run["secondary"]
    assert result["sessions_true_rate_above_alpha"] == 1
    assert result["observed_rate"] == result["gap_true_minus_observed"] == 1/39
    assert result["silent_rate_cp95"] == clopper_pearson(1, 39, .95)
    assert result["n_broken_fits"] == 2
    assert result["all"]["live"]["per"] == 3/123
    assert result["all"]["live"]["wer"] == 1/80
    view = result["all"]["learning_view"]
    assert view["sessions"] == 1 and view["wer"] == 19/40 and view["per"] == 19/63
    assert result["last_third"]["learning_view"] == view
    assert result["last_third"]["live"]["per"] == 3/63
    assert result["last_third"]["commits"] == 1 and result["all"]["commits"] == 21
    expected = safe_wpm([True]*21 + [False]*18, [False] + [True]*19 + [False]*19,
                        [2]*20 + [4] + [2]*18, [4]*39, [1.]*39,
                        guarantee=dict(method="ltt", alpha=.05, delta=.1))
    assert result["all"]["safe_wpm_v0_2"]["value"] == expected["value"]
    assert result["all"]["safe_wpm_v0_2"]["safe_status"] == "above-alpha"


@pytest.mark.parametrize("field,bad", [
    ("ph_ed", -1), ("ph_ed", 6), ("ph_ed", True), ("ph_ed", 1.), ("ph_ed", None),
    ("w_ed", False), ("w_ed", float("nan")), ("w_ed", -1), ("w_n", 1), ("ph_n", 1)])
def test_invalid_learning_counts(field, bad):
    e = event()
    e["learning"] = dict(ph_n=3, w_n=2, ph_ed=0, w_ed=0)
    e["learning"][field] = bad
    with pytest.raises(ValueError):
        m._check(e, 5)


def test_visible_challenger_and_missing_live_counts():
    e = dict(event(), shown="ch", learning=dict(ph_n=3, w_n=2, ph_ed=5, w_ed=0), ph_ed=5)
    m._check(e, 5)
    for changed in (dict(ph_ed=1), dict(ph_ed=6, learning=dict(e["learning"], ph_ed=6)),
                    dict(learning=None), dict(learning=dict(e["learning"], extra=1))):
        with pytest.raises(ValueError):
            m._check(dict(e, **changed), 5)
    bad = deepcopy(e)
    del bad["ph_ed"]
    with pytest.raises(ValueError):
        m._check(bad, 5)


@pytest.mark.parametrize("bad", [dict(n_bins=31), dict(offered="abc"), dict(offered=["a", "a"]),
                                 dict(offered=list("abcdef")), dict(offered=[None])])
def test_malformed_timing(bad):
    with pytest.raises(ValueError):
        m._check(dict(event(), **bad), 5)


@pytest.mark.parametrize("bins,n,limit", [(32, 1, 1), (39, 1, 1), (40, 1, 2), (47, 1, 2),
                                         (48, 1, 3), (51, 1, 3), (52, 1, 3), (48, 7, 7)])
def test_challenger_edit_bound(bins, n, limit):
    e = dict(event(), n_bins=bins, top1="a", offered=["a"], w_n=n, w_ed=n-1,
             learning=dict(w_n=n, w_ed=limit, ph_n=3, ph_ed=0))
    m._check(e, 5)
    e["learning"]["w_ed"] += 1
    with pytest.raises(ValueError, match="phase C edits"):
        m._check(e, 5)


@pytest.mark.parametrize("phase", ["A", "B", "C"])
@pytest.mark.parametrize("change", [
    dict(offered=["aa b", " "]), dict(offered=["aa b", "aa\t b"]),
    dict(offered=["aa b", "c "]), dict(offered=["aa b", "aa b"]),
    dict(offered=["aa b", "b", "c", "d", "e", "f"]), dict(offered=["aa b", "a b c d"]),
    dict(offered=["c", "aa b"]), dict(top1=""), dict(guard_action="skip"),
    dict(guard_action="offer"), dict(guard_action="withhold", score=-float("inf")),
    dict(score=True), dict(score=1.01), dict(score=float("nan")), dict(risk=float("inf")), dict(risk=-.01),
])
def test_guard_evidence_in_every_phase(phase, change):
    with pytest.raises(ValueError, match="guard"):
        m._check(dict(event(), phase=phase, **change), 5)


def test_empty_choice_can_keep_tapped_candidates():
    for action in ("offer", "withhold"):
        e = dict(event("reject"), guard_action=action, score=-float("inf"), top1="")
        m._check(e, 5)
        m._check(dict(e, offered=[]), 5)
    m._check(dict(event("accept"), guard_action="offer", score=-float("inf")), 5)


def test_bad_offers_cannot_change_feedback_cost_or_labels(setup, sources):
    args = generate(setup, sources, 1)
    events = args["runs"]["F-U1-s0"][0].events
    for i, extra in ((0, "unit"), (24, "unit "), (69, "  ")):
        e = events[i]
        e["offered"] = [*e["offered"], extra]
        with pytest.raises(ValueError, match="guard candidates"):
            m.evaluate(**args)
        e["offered"].pop()
    events[24]["guard_action"] = "unknown"
    with pytest.raises(ValueError, match="guard output"):
        m.evaluate(**args)
