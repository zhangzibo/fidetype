"""Generated days, SDK ledger and controls. No fitting or input files."""
from dataclasses import replace
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import outcome as m
from test_audit import CMU, both, inputs, make, matrix, setup, sources  # noqa: F401


def case(sources, per=.30):
    status = dict(status="early_stopped", epoch=21, best_per=.2, best_epoch=1, bad=20)
    metrics = [dict(epoch=i, val_per=.2 if i == 1 else per, train_loss=1, val_loss=1) for i in range(1, 22)]
    return dict(sources, status=status, metrics=metrics, cmu=CMU, runs={}, anchors={}, ledgers={},
                roster=tuple(inputs(d, 1) for d in m.analysis.DAYS))


def generate(setup, sources, count):
    args = dict(case(sources), n_s7=70, flags=(True,) * 45 + (False,) * 25, capped=count < 24)
    for name in json.loads(sources["config"])["execution_order"][:count]:
        arm, user, seed = name.split("-")
        sim, _, _ = setup(arm, user, int(seed[1:]), bad_nulls=6 if name == "FB-U1-s0" else 0)
        args["runs"][name] = tuple(sim.day(*pair, both) for pair in args["roster"])
        args["ledgers"][name] = sim.b.loop.ledger
        args["anchors"][name] = sim.b.loop.ledger.anchor()
    return args


def labels(result):
    return result["outcome"]["label"], result["amendment_2"]["outcome_amendment_2"]["label"]


def test_complete_grid_one_immutable_stream(setup, sources, monkeypatch):
    args = generate(setup, sources, 24)
    audited = {}
    audit, score = m.audit.audit_run, m.analysis._run

    def capture(days, *a, **kw):
        audited[days[0].run_name] = (days, kw["roster"])
        with pytest.raises(TypeError):
            days[0].events[-1]["action"] = "offer"
        return audit(days, *a, **kw)

    def paired(name, days, expected, *a):
        stream, roster = audited.pop(name)
        assert stream is days and all(expected[d] is c for d, (_, c) in enumerate(roster, 8))
        return score(name, days, expected, *a)

    monkeypatch.setattr(m.audit, "audit_run", capture)
    monkeypatch.setattr(m.analysis, "_run", paired)
    out = m.evaluate(**args)
    assert not audited and not out["unrun"] and labels(out) == ("B", "B")
    assert len(out["P3"]) == len(out["P5"]) == 20
    assert set(out["amendment_2"]["secondary"]) == set(args["runs"]) - set(out["P5"])
    assert out["P1"][0]["n_sessions"] == 5
    empty = out["runs"]["FB-U1-s0"]
    assert empty["p3"]["vacuous"] and empty["p2a"]["no_tickets"] and empty["no_accepted_updates"]
    assert empty["p2b"]["no_commits"] and empty["p2b_q"]["precision"] is None
    assert out["runs"]["F-U1-s1"]["p3"]["accepted"] == 16
    assert empty["binding"]["share_aci_binds"] is None
    assert empty["noticing_adjusted_bound"]["g1_over_p_notice"] is None
    assert empty["external_rule"] == {"rule": "plan"}
    for name, p in (("F-U1-s1", .9), ("F-U2-s0", .5)):
        row = out["runs"][name]
        assert row["binding"] == out["amendment_2"]["binding"][name]
        assert row["binding"]["commit_mode_items"] == row["binding"]["aci_binds_commits"] == 16
        assert row["binding"]["share_aci_binds"] == 1
        assert row["noticing_adjusted_bound"] == dict(p_notice=p, g1_over_p_notice=row["p2a"]["aci"]["certificate"] / p)
        assert row["check_unknown"]["n_items"] == 16 * 45
    for name, rule, n in (("CR-U1-s0", "card", 0), ("FBX-U1-s0", "ipw", 16)):
        ext = out["amendment_2"]["secondary"][name]["external_rule"]
        assert ext == out["runs"][name]["external_rule"] == dict(
            rule=rule, n_tested=16, n_passed=n, n_plan_test_would_pass=16, n_both_pass=n)
    payload = json.dumps(out, allow_nan=False)
    assert all(field not in payload for field in ('"events"', '"unit"', '"two"', '"top1"', '"offered"'))


def test_cap_prefix_and_pairing(setup, sources):
    args = generate(setup, sources, 4)
    result = m.evaluate(**args)
    assert labels(result) == ("not_determined",) * 2 and len(result["unrun"]) == 20
    assert result["rules"]["P1"] is False and result["rules"]["P5"] is None
    with pytest.raises(ValueError):
        m.evaluate(**dict(args, capped=False))
    names = list(args["runs"])
    with pytest.raises(ValueError):
        m.evaluate(**dict(args, anchors={}))
    for key in ("anchors", "ledgers", "runs"):
        swapped = args[key].copy()
        swapped[names[0]] = swapped[names[1]]
        with pytest.raises(ValueError):
            m.evaluate(**dict(args, **{key: swapped}))
    args["runs"][names[0]][0].events[-1]["w_ed"] += 1
    with pytest.raises(ValueError):
        m.evaluate(**args)


def test_missing_primary_and_invalid_evidence(setup, sources):
    args = generate(setup, sources, 1)
    assert labels(m.evaluate(**args)) == ("N", "N")
    with pytest.raises(ValueError):
        m.evaluate(**dict(args, cmu={}))
    row, checks = args["roster"][0]
    changed = replace(row, eligible=(*row.eligible[:2], row.eligible[-1][:-1]))
    for pair in ((changed, checks), (row, checks[::-1])):
        with pytest.raises(ValueError):
            m.evaluate(**dict(args, roster=(pair, *args["roster"][1:])))
    with pytest.raises(ValueError):
        m.evaluate(**dict(args, flags=(False,) * 70))
    name, = args["runs"]
    args["runs"][name] = args["runs"][name][:-1]
    with pytest.raises(ValueError):
        m.evaluate(**args)


def test_base_and_calibration_stops(sources):
    base = case(sources, .31)
    assert labels(m.evaluate(**base)) == ("N", "N")
    assert m.evaluate(**base)["rules"]["base_stop"]
    base["status"]["epoch"] -= 1
    with pytest.raises(ValueError):
        m.evaluate(**base)
    args = case(sources)
    for stop in (dict(calibration_refused=True), dict(flags=(True,) * 44 + (False,) * 26, n_s7=70),
                 dict(capped=True), dict(capped=True, status=None, metrics=None)):
        out = m.evaluate(**dict(args, **stop))
        assert labels(out) == ("N", "N") and not out["rules"]["base_stop"]
    for invalid in (dict(), dict(flags=(True,) * 69, n_s7=70), dict(config=b"{}"), dict(e2=b""),
                    dict(status=None, metrics=None, flags=(True,) * 70, n_s7=70)):
        with pytest.raises(ValueError):
            m.evaluate(**dict(args, **invalid))


@pytest.mark.parametrize("commits", [44, 45])
def test_screen_receipt_matches_independent_session(sources, commits):
    row, _ = inputs(7, 2)
    keys = m.s.items(7, row)
    flags = tuple(i < commits for i in range(len(keys)))
    receipt = m.s7.ScreenReceipt(keys, flags)
    args = dict(case(sources), capped=True)
    out = m.evaluate_with_screen(**args, s7_session=row, receipt=receipt)
    assert out == m.evaluate(**args, flags=flags, n_s7=len(keys))
    assert out["stop"] == ("S7 commit floor" if commits == 44 else "cap")
    for wrong in (keys[::-1], keys[:-1], (keys[1], *keys[1:]), m.s.items(8, row)):
        with pytest.raises(ValueError, match="S7 receipt"):
            m.evaluate_with_screen(**args, s7_session=row, receipt=replace(receipt, keys=wrong))
    with pytest.raises(ValueError, match="S7 receipt"):
        m.evaluate_with_screen(**args, s7_session=row, receipt=replace(receipt, flags=flags[:-1]))


def test_pinned_precedence_and_shadow_substitution(sources):
    # Table inputs only. Generate exact threshold cases without editing ledgers.
    def summary(name):
        arm = name.split("-")[0]
        edits = {"F": (2, 1, 1, 1, 1), "FB": (1, 1, 0, 0, 0)}.get(arm, (2, 1, 1, 1, 1))
        return dict(per_session=[dict(si=d, items=4, w_n=40, w_ed=n) for d, n in enumerate(edits, 19)],
                    p2a=dict(holds=True), p2b=dict(rate=.05), p2b_q=dict(rate=.05), p3={"pass": True},
                    p5=dict(ledger_verify_ok=True, every_proposal_decided=True, config_changes_on_accept_only=True))

    runs = {n: summary(n) for n in json.loads(sources["config"])["execution_order"]}

    def table(stop=None):
        return m._table(sources["e2"], json.loads(sources["config"]), runs, stop)

    runs["CR-U1-s0"]["p2a"]["holds"] = False
    complete = table()
    assert labels(complete) == ("A", "A") and complete["amendment_2"]["secondary_code_fault"]
    runs["OR-U2-s0"]["p3"]["pass"] = False
    assert labels(table()) == ("C", "C")
    runs["FB-U1-s1"]["per_session"][0]["w_ed"] = 2
    assert labels(table()) == ("no pre-registered label",) * 2
    runs["FB-U1-s1"] = summary("FB-U1-s1")
    runs["OR-U2-s0"]["p3"]["pass"] = True
    runs["FB-U1-s1"]["p2b"]["rate"] = .06
    assert labels(table()) == ("C", "A")
    runs["ST-U1-s0"]["p2b_q"]["rate"] = .06
    assert labels(table()) == ("C", "D")
    runs["SH-U1-s0"]["per_session"][0]["w_ed"] = 1
    assert labels(table()) == ("D", "D")
    runs["F-U2-s1"]["p5"]["every_proposal_decided"] = False
    assert labels(table()) == ("X", "X")
    assert labels(table("base stop")) == ("N", "N")


def test_unknown_split_from_replay_and_no_arbitrary_fields(setup, sources):
    args = generate(setup, sources, 1)
    sim, _, _ = setup("FB")
    name = "FB-U1-s0"
    days = []
    for row, checks in args["roster"]:
        block = {r.key for r in checks[24:69]}
        days.append(sim.day(row, checks, lambda v, k: matrix(3 if v is sim.b.live and k in block else 2)))
    args["runs"][name] = days
    args["ledgers"][name] = sim.b.loop.ledger
    args["anchors"][name] = sim.b.loop.ledger.anchor()
    out = m.evaluate(**args)
    result = out["runs"][name]
    n = sum(not e["truth_known"] for day in days for e in day.events[24:69])
    assert n > 0 and result["check_unknown"] == dict(
        n_items=720, n_unknown=n, champion_wrong=n, champion_right=0,
        hidden_worse=0, lost_better=n, unknown_challenger_shown=0)
    for day, session in zip(days, result["per_session"], strict=True):
        assert session["check_unknown"] == day.selection["unknown"]
    assert '"two"' not in json.dumps(out)
    for key, value in (("free_form", "sentinel"), ("n_items", "sentinel"), ("hidden_worse", 1)):
        original = days[0].selection["unknown"]
        days[0].selection["unknown"] = dict(original, **{key: value})
        with pytest.raises(ValueError, match="unknown split"):
            m.evaluate(**args)
        days[0].selection["unknown"] = original


@pytest.mark.parametrize("arm", ["FB", "FBX"])
@pytest.mark.parametrize("winner", ["cp", "ch"])
def test_known_outcome_uses_only_disagreement(setup, sources, arm, winner):
    sim, _, _ = setup(arm)
    row, checks = inputs(8, 1)
    first = checks[24].key

    def predict(v, k):
        side = "cp" if v is sim.b.run.live else "ch"
        return matrix(2 if k == first and side == winner else 3)

    day = sim.day(row, checks, predict)
    sel = day.selection
    assert day.events[24]["truth_known"]
    if arm == "FBX":
        assert sel["external_rule"]["n_diff"] == 1
    else:
        assert sel["proposals"][0].challenger_test.n_identical == 44
    ref = m.s7._definitions(sources["e2"], {"unknown_split"})
    split = m._unknown(m._snapshot(day), ref)
    assert split["n_unknown"] > split["unknown_challenger_shown"]
    assert split["lost_better"] == split["hidden_worse"] == 0
    sel["unknown"]["lost_better"] = 1
    with pytest.raises(ValueError, match="inconsistent unknown split"):
        m._unknown(m._snapshot(day), ref)


@pytest.mark.parametrize("hidden", [0, 1])
def test_fbx_cannot_swap_lost_and_hidden_disagreements(setup, sources, hidden):
    sim, _, _ = setup("FBX")
    row, checks = inputs(8, 1)
    # A single disagreement on an unknown item, with either side exposed.
    key = checks[27 if hidden else 26].key

    def predict(v, k):
        right = (v is sim.b.run.live) == bool(hidden)
        return matrix(2 if k == key and right else 3)

    day = sim.day(row, checks, predict)
    sel = day.selection
    assert sel["external_rule"]["n_diff"] == 1
    assert sel["plan_test_shadow"]["n_unknown"] == hidden
    ref = m.s7._definitions(sources["e2"], {"unknown_split"})
    split = m._unknown(m._snapshot(day), ref)
    assert split["hidden_worse"] == hidden and split["lost_better"] == 1 - hidden
    assert 0 < split["unknown_challenger_shown"] < split["n_unknown"]
    sel["unknown"].update(hidden_worse=1 - hidden, lost_better=hidden,
                          champion_right=1 - hidden, champion_wrong=split["n_unknown"] - (1 - hidden))
    with pytest.raises(ValueError, match="inconsistent unknown split"):
        m._unknown(m._snapshot(day), ref)


@pytest.mark.parametrize("arm", ["FB", "FBX", "CR"])
def test_empty_champion_can_leave_a_lost_improvement_unresolved(setup, sources, monkeypatch, arm):
    sim, _, _ = setup(arm)
    row, checks = inputs(8, 1)
    guard = type(sim.b.up.guard)
    decide = guard._decide_quiet

    def empty(self, lp, *args, **kwargs):
        result = decide(self, lp, *args, **kwargs)
        if lp[0].argmax() == 3:
            result.choices = []
            result.action = "offer"
        return result

    monkeypatch.setattr(guard, "_decide_quiet", empty)
    key = checks[26].key
    day = sim.day(row, checks, lambda v, k: matrix(3 if k == key and v is sim.b.run.live else 2))
    assert not day.events[26]["top1"] and not day.events[26]["truth_known"]
    ref = m.s7._definitions(sources["e2"], {"unknown_split"})
    split = m._unknown(m._snapshot(day), ref)
    assert split["lost_better"] == split["n_unknown"] == 1


def test_fbx_unknown_worse_is_not_a_known_disagreement(setup, sources):
    sim, _, _ = setup("FBX")
    row, checks = inputs(8, 1)
    # One known improvement, one lost improvement and one hidden regression.
    cp_right = {checks[27].key}
    ch_right = {checks[25].key, checks[26].key}

    def predict(v, k):
        right = cp_right if v is sim.b.run.live else ch_right
        return matrix(2 if k in right else 3)

    day = sim.day(row, checks, predict)
    sel = day.selection
    assert sel["external_rule"]["n_diff"] == 3
    shadow = sel["plan_test_shadow"]
    assert shadow["better"] == shadow["worse"] == shadow["n_unknown"] == 1
    ref = m.s7._definitions(sources["e2"], {"unknown_split"})
    split = m._unknown(m._snapshot(day), ref)
    assert split["lost_better"] == split["hidden_worse"] == 1
    sel["unknown"]["lost_better"] = 2
    with pytest.raises(ValueError, match="inconsistent unknown split"):
        m._unknown(m._snapshot(day), ref)


def test_strict_binding_includes_ticketed_offers_only(setup, sources):
    args = generate(setup, sources, 1)
    days = args["runs"]["F-U1-s0"]
    # Directly exercise the reporting reducer, after the endpoint and
    # ledger checks in evaluate have their own coverage above.
    days[0].events[-1]["action"] = "offer"
    t = days[1].events[-1]["thr"]
    t["lam_session"] = t["lam_aci"]
    days[2].events[-1].pop("thr")
    days[2].events[-1]["action"] = "offer"
    ref = m.s7._definitions(sources["e2"], {"unknown_split", "add_counts"})
    run = dict(per_session=[{} for _ in days], p2b=dict(commits=14), p2a=dict(aci=dict(certificate=.09)))
    m._descriptive(tuple(map(m._snapshot, days)), run, ref, json.loads(sources["config"]))
    b = run["binding"]
    assert b["commit_mode_items"] == 15 and b["aci_binds_items"] == 14
    assert b["commits"] == 14 and b["aci_binds_commits"] == 13 and b["share_aci_binds"] == 14 / 15
    assert run["noticing_adjusted_bound"]["g1_over_p_notice"] == pytest.approx(.1)
