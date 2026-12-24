"""Generated in-memory evidence only. The Replay fixture replaces fitting."""
from dataclasses import replace
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import numpy as np
import pytest
from fidetype.trust.adaptive import DEFAULT_EVIDENCE_GATE

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analysis as m
from replay import Day
from test_replay import both, inputs, make, matrix, setup, sources


def size(d):
    # Forty C items, twenty of them in the uneven primary window.
    return d - 17 if d >= 19 else (1 if d < 10 else 2)


def grid(sources, width=1, count=size):
    expected = {d: tuple(replace(r, words=" ".join(["unit"] * width))
                         for r in inputs(d, count(d))[1]) for d in m.DAYS}
    cfg = json.loads(sources["config"])
    runs = {}
    for name in cfg["execution_order"]:
        runs[name] = []
        for d, rows in expected.items():
            events = []
            for j, r in enumerate(rows):
                phase = "A" if j < 24 else "B" if j < 69 else "C"
                events.append(dict(id=r.key, si=d, part=r.key[1], i=r.key[2], idx=j, phase=phase,
                                   shown="cp", action="offer", top1=r.words, truth=r.words,
                                   n_bins=r.bins, w_ed=0, w_n=width, true_loss=0, observed_loss=None,
                                   silent=False, reason="update-pending", learning={"w_ed": 999},
                                   guard_action="offer", score=-math.inf, risk=0.,
                                   threshold=math.inf, alarmed=False))
            props = tuple(NS(accepted=False, version=f"{name}-S{d:02d}-{k}", session=f"S{d:02d}",
                             unsafe=False, n_check=45, gate=DEFAULT_EVIDENCE_GATE.to_dict(),
                             feasible=True, lambda_session=.05)
                          for k in ("r" if name.startswith("F-") else "cr"))
            empty = dict(lam_1=.9, n_observed=0, certificate=None, upper_clip_hits=0)
            alpha = .05 * (.82 if "-U1-" in name else .38)
            runs[name].append(Day(name, tuple(events), dict(proposals=props), None,
                                  dict(empty, lam_t=.9, holds=True, observed_rate=None),
                                  dict(empty, threshold=.9, alpha=alpha, mean_loss=None), None))
    return runs, expected


def test_real_days(setup, sources):
    runs, expected = grid(sources)
    replay, _, _ = setup("FB")
    days = [replay.day(inputs(d, size(d))[0], expected[d], both) for d in m.DAYS]
    runs["FB-U1-s0"] = days
    report = m.analyze(runs, expected, **sources)
    result = report["runs"]["FB-U1-s0"]
    assert result["n_accepted"] == 16 and result["p2b"]["commits"] == 40
    assert result["p2a"]["aci"]["certificate"] == days[-1].bound_end["certificate"]
    assert report["P2a"] and report["plan_runs_with_tickets"] == 1
    days[-1].bound_end["n_observed"] -= 1
    with pytest.raises(ValueError, match="ACI"):
        m.analyze(runs, expected, **sources)


def test_pooled_paired_ci_both_seeds_and_vacuity(sources):
    runs, expected = grid(sources)
    for seed in (0, 1):
        for arm in ("F", "SH"):
            for day in runs[f"{arm}-U1-s{seed}"][-5:]:
                day.events[69].update(top1="", w_ed=1)
        runs[f"FB-U1-s{seed}"][0].events[69].update(top1="two", w_ed=1)
    out = m.analyze(runs, expected, **sources)
    assert out["P1"] and out["live"]["P4"] and out["shadow"]["P4"]
    draws = np.random.default_rng(0).integers(0, 5, (2000, 5))
    ci = np.percentile(-5 / (draws + 2).sum(axis=1), [2.5, 97.5])
    for x in out["FB_minus_F"].values():
        assert x["delta"] == -.25 and x["wer_a"] == 0 and x["n_sessions"] == 5
        np.testing.assert_array_equal(x["ci95"], ci)
    f = out["runs"]["F-U1-s0"]
    assert f["no_accepted_updates"] and f["p2a"]["no_tickets"] and out["plan_runs_with_tickets"] == 0
    assert f["p2a"]["aci"]["observed_rate"] is f["p2b"]["precision"] is None
    assert f["p2b"]["no_commits"] and f["p2b_q"]["no_commits"] and f["p2b"]["wrong"] == 0
    assert "outcome" not in out and "P3" not in out and "P5" not in out
    for day in runs["FB-U1-s1"][-4:]:
        day.events[69].update(top1="", w_ed=1)
    out = m.analyze(runs, expected, **sources)
    assert out["FB_minus_F"][1]["ci95"][1] == 0 and not out["P1"]


def test_strict_sh_boundary(sources):
    runs, expected = grid(sources, width=10)
    runs["F-U1-s1"][-1].events[69].update(top1=" ".join(["unit"] * 9), w_ed=1)
    out = m.analyze(runs, expected, **sources)
    assert out["SH_minus_F"][1]["delta"] == -.005
    assert not out["live"]["P4"] and not out["shadow"]["P4"]


def tickets(day, alpha, third=.9455):
    live, shadow = (m.OnlineCommitRiskControl(method="aci", alpha=a, eta=.05, lam_init=.9)
                    for a in (.05, alpha))
    p = day.selection["proposals"][-1]
    p.accepted, p.active_version = True, p.version
    for e, score, loss in zip(day.events[69:], (.99, .99, third, .1, .1, .1), (1, 0, 0, 0, 0, 0), strict=True):
        a, q = live.step(score, loss), shadow.step(score, loss)
        e.update(action="commit" if a.commit else "offer", top1="two", w_ed=1,
                 reason="commit" if a.commit else "below-threshold",
                 score=score, guard_action="commit", threshold=max(p.lambda_session, a.threshold),
                 source=("correction" if loss else "silent") if a.commit else "reject",
                 true_loss=int(a.commit), silent=a.commit and not loss, observed_loss=loss if a.commit else None,
                 thr=dict(effective=score, lam_session=p.lambda_session, lam_aci=a.threshold, lam_q=q.threshold,
                          commit_q=q.commit, true_q=int(q.commit), obs_q=loss))
    day.bound_end.update(lam_t=live.threshold, n_observed=6, observed_rate=1 / 6,
                         certificate=live.report()["certificate"])
    day.shadow_end.update(shadow.report())


def test_ticket_offers_silent_and_shadow_control(sources):
    runs, expected = grid(sources)
    for name in ("ST-U1-s0", "ST-U2-s1", "CR-U1-s1"):
        day = runs[name][-1]
        tickets(day, day.shadow_end["alpha"])
    out = m.analyze(runs, expected, **sources)
    assert len(out["live"]["P2b_by_run"]) == 10 and out["plan_runs_with_tickets"] == 2
    assert out["P2a"] and not out["live"]["P2b"] and not out["live"]["P4"]
    assert out["shadow"]["P2b"] and out["shadow"]["P4"]
    st = out["runs"]["ST-U1-s0"]
    assert st["p2a"]["aci"]["observed_rate"] == 1 / 6
    assert st["p2b"]["wrong"] == 3 and st["p2b"]["silent_errors"] == 2
    assert st["p2b"]["rate"] == 3 / 40 and st["p2b"]["cp95"] == m.clopper_pearson(3, 40)
    assert st["p2b_q"]["rate"] == .05 and st["p2b_q"]["silent_errors"] == 1
    runs["ST-U1-s0"][-1].events[70]["thr"]["obs_q"] = 1
    with pytest.raises(ValueError, match="ticket"):
        m.analyze(runs, expected, **sources)


@pytest.mark.parametrize("fault", ["grid", "days", "duplicate", "common_drop", "reference", "pin", "roster",
                                   "missing_proposals", "missing_ticket", "learning", "counts"])
def test_reject_unpaired_even_before_window(sources, fault):
    runs, expected = grid(sources)
    days = runs["F-U1-s0"]
    if fault == "grid":
        runs.pop("ST-U2-s0")
    elif fault == "days":
        days[0] = days[1]
    elif fault == "duplicate":
        days[2].events[70].update(days[2].events[69], idx=70)
    elif fault == "common_drop":
        for seq in runs.values():
            seq[2] = replace(seq[2], events=seq[2].events[:-1])
    elif fault == "reference":
        days[0].events[69].update(truth="two", top1="two")
    elif fault == "missing_proposals":
        days[0].selection["proposals"] = ()
    elif fault == "missing_ticket":
        days[0].events[69]["reason"] = "gate"
    elif fault == "learning":
        days[0].events[69]["shown"] = "ch"
    elif fault == "counts":
        days[0].events[69]["w_ed"] = 1
    elif fault == "pin":
        sources = dict(sources, e2=sources["e2"] + b" ")
    else:
        expected[10] = (*expected[10][:-1], expected[10][-2])
    with pytest.raises(ValueError):
        m.analyze(runs, expected, **sources)


def test_exact_pooled_boundaries_despite_rounded_wer_subtraction(sources):
    runs, expected = grid(sources, width=10)
    for seed in (0, 1):
        for arm, counts in (("F", [2, 1, 1, 1, 1]), ("FB", [1, 1, 0, 0, 0]), ("SH", [1] * 5)):
            for day, edits in zip(runs[f"{arm}-U1-s{seed}"][-5:], counts, strict=True):
                day.events[69].update(top1=" ".join(["unit"] * (10 - edits)), w_ed=edits)
    result = m.analyze(runs, expected, **sources)
    assert result["P1"] and not result["live"]["P4"] and not result["shadow"]["P4"]
    for seed in (0, 1):
        fb, sh = result["FB_minus_F"][seed], result["SH_minus_F"][seed]
        assert fb["wer_a"] - fb["wer_b"] > fb["delta"] == -.02 and fb["ci95"][1] < 0
        assert sh["wer_a"] - sh["wer_b"] > sh["delta"] == -.005 and not sh["pass"]


def test_silent_error_cannot_be_relabelled_as_offer(sources):
    runs, expected = grid(sources)
    day = runs["ST-U1-s0"][-1]
    tickets(day, day.shadow_end["alpha"], third=.99)
    out = m.analyze(runs, expected, **sources)
    for reading in ("live", "shadow"):
        assert not out[reading]["P2b"] and not out[reading]["P4"]
    # Both observed losses remain zero. Neither ACI summary detects this.
    event = day.events[70]
    event.update(action="offer", reason="below-threshold", source="reject",
                 true_loss=0, observed_loss=None, silent=False)
    event["thr"].update(effective=.1, commit_q=False, true_q=0)
    with pytest.raises(ValueError, match="live decision"):
        m.analyze(runs, expected, **sources)


@pytest.mark.parametrize("change", ["guard", "risk", "session", "threshold", "score", "reason", "alarm"])
def test_rederive_ticket_from_guard_and_proposal(sources, change):
    runs, expected = grid(sources)
    day = runs["F-U1-s0"][-1]
    tickets(day, day.shadow_end["alpha"])
    e = day.events[69]
    if change == "guard":
        e["guard_action"] = "offer"
    elif change == "risk":
        e["risk"] = 1.
    elif change == "session":
        day.selection["proposals"][-1].lambda_session = 1.
    elif change == "threshold":
        e["threshold"] = .8
    elif change == "score":
        e["thr"]["effective"] = .98
    elif change == "reason":
        e["reason"] = "gate"
    else:
        e["alarmed"] = True
    with pytest.raises(ValueError):
        m.analyze(runs, expected, **sources)


def test_ticketed_offers_from_evidence_session_floor_and_guard(sources):
    runs, expected = grid(sources)
    day = runs["F-U1-s0"][-1]
    tickets(day, day.shadow_end["alpha"])
    gate, floor, guard = day.events[-3:]
    gate.update(score=.99, risk=1., reason="gate")
    floor["score"] = .04
    guard.update(guard_action="offer", score=-math.inf)
    for e in (gate, floor, guard):
        e["thr"]["effective"] = -math.inf
    result = m.analyze(runs, expected, **sources)["runs"]["F-U1-s0"]
    assert result["p2a"]["aci"]["n_observed"] == 6
    assert result["p2b"]["commits"] == 3 and result["p2b_q"]["commits"] == 2
    floor["thr"]["lam_session"] = .01
    with pytest.raises(ValueError, match="ticket"):
        m.analyze(runs, expected, **sources)


def test_real_alarm_and_next_session_reset(setup, sources):
    def count(d):
        return 36 if d == 8 else size(d)

    runs, expected = grid(sources, count=count)
    replay, _, _ = setup("FB")
    keys = {r.key for r in expected[8][69:]}
    days = [replay.day(inputs(d, count(d))[0], expected[d], lambda v, k: matrix(3 if k in keys else 2))
            for d in m.DAYS]
    runs["FB-U1-s0"] = days
    assert days[0].alarm_at and days[0].events[-1]["reason"] == "alarm"
    assert "thr" in days[1].events[69]
    m.analyze(runs, expected, **sources)
    days[0] = replace(days[0], alarm_at=None)
    with pytest.raises(ValueError, match="session alarm"):
        m.analyze(runs, expected, **sources)
