"""Complete generated Replay.day streams, SDK controls and in-memory ledgers only."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import sys

import pytest
from fidetype.trust.provenance import ProvenanceLedger, verify

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit
from test_replay import CMU, both, inputs, make, matrix, opt, setup, sources  # noqa: F401


@pytest.fixture
def evidence(sources):
    return dict(sources, cmu=CMU, roster=tuple(inputs(d, n=1) for d in range(8, 24)))


def generate(build, arm="FB", user="U1", seed=0, bad=5):
    replay, _, _ = build(arm, user, seed, bad_nulls=bad)
    days = tuple(replay.day(*inputs(d, n=1), both) for d in range(8, 24))
    return days, replay.b.loop.ledger


@pytest.fixture
def run(setup):
    return generate(setup)


@pytest.mark.parametrize("arm,user,seed,bad,n,accepted,tested", [
    ("F", "U2", 1, 5, 16, 16, 16),
    ("CR", "U1", 1, 0, 32, 16, 16),  # external refusals do not draw controls
    ("FBX", "U1", 0, 5, 16, 16, 16),
    ("FB", "U1", 0, 6, 32, 0, 32),  # challenger and recalibration both refused
])
def test_registered_paths(setup, evidence, arm, user, seed, bad, n, accepted, tested):
    days, ledger = generate(setup, arm, user, seed, bad)
    out = audit.audit_run(days, ledger, expected_anchor=ledger.anchor(), **evidence)
    assert out["p5"] == dict(ledger_verify_ok=True, every_proposal_decided=True,
                             config_changes_on_accept_only=True, proposals=n, decisions=n,
                             accepted=accepted, rejected=n - accepted)
    p3 = out["p3"]
    assert p3["tested"] == tested and p3["pass"] and p3["vacuous"] is (accepted == 0)
    assert p3["accepted"] == p3["controls_passed"] == accepted
    assert p3["accepted_pairs"] == accepted * 100
    assert p3["both_committed"] == p3["uniform_commits"] == p3["shuffled_commits"] == accepted * bad


def test_draw_keys_flags_scores_and_evidence(run, evidence):
    days, ledger = run
    day = days[-1]
    rec, = day.selection["proposals"]
    draws = day.selection["control_draws"][rec.version]
    original = draws["uniform"]
    key, args, flag = original[0]
    score, text, ok, risk = args
    other = next(r[0] for r in original if r[0] != key)
    assert flag and score >= rec.lambda_session
    for changed in [(other, args, flag), (key, args, False),
                    (key, (float("-inf"), text, ok, risk), flag),
                    (key, (score, text, ok, 1.), flag), (key, (score, None, False, risk), flag)]:
        draws["uniform"] = (changed, *original[1:])
        with pytest.raises(ValueError):
            audit.audit_run(days, ledger, expected_anchor=ledger.anchor(), **evidence)
    # Even identical mispairing on both sides must fail the registered RNG check.
    draws["uniform"] = draws["shuffled"] = ((other, args, flag), *original[1:])
    with pytest.raises(ValueError):
        audit.audit_run(days, ledger, expected_anchor=ledger.anchor(), **evidence)


def test_no_sampling_or_count_shortcuts(run, evidence):
    days, ledger = run
    rec, = days[0].selection["proposals"]
    draws = days[0].selection["control_draws"][rec.version]
    original = draws["uniform"]
    # Each altered flag now agrees with its input. The aggregate still disagrees.
    key, _, _ = original[5]
    draws["uniform"] = (*original[:5], (key, *original[0][1:]), *original[6:])
    for changed in (draws["uniform"], original[:-1], ()):
        draws["uniform"] = changed
        with pytest.raises(ValueError):
            audit.audit_run(days, ledger, expected_anchor=ledger.anchor(), **evidence)


def test_anchor_and_complete_run(run, evidence):
    days, ledger = run
    pin = ledger.anchor()
    for anchor in (None, dict(pin, seq=0), dict(pin, ledger_id="different"), dict(pin, hash="0" * 64)):
        with pytest.raises(ValueError):
            audit.audit_run(days, ledger.entries, expected_anchor=anchor, **evidence)
    for changed in (days[:-1], days[::-1], days[:1] * 16, (replace(days[0], events=days[0].events[:69]), *days[1:])):
        with pytest.raises(ValueError):
            audit.audit_run(changed, ledger.entries, expected_anchor=pin, **evidence)
    for entries in (ledger.entries[:-1], ledger.entries[:-2]):
        cut = dict(pin, seq=entries[-1]["seq"], hash=entries[-1]["hash"])
        assert verify(entries, expected_head=cut).ok
        with pytest.raises(ValueError):
            audit.audit_run(days, entries, expected_anchor=cut, **evidence)


def test_record_must_match_ledger(run, evidence):
    days, ledger = run
    rec, = days[0].selection["proposals"]
    for change in (dict(config_id="other"), dict(parent_config_id="other"), dict(accepted=False),
                   dict(champion_before="other"), dict(index=2), dict(n_check=44), dict(lambda_session=.1)):
        days[0].selection["proposals"] = (replace(rec, **change),)
        with pytest.raises(ValueError):
            audit.audit_run(days, ledger, expected_anchor=ledger.anchor(), **evidence)


def test_valid_ledger_cannot_substitute_proposal_or_guard(run, evidence):
    days, ledger = run
    decisions = [ledger.entries[i]["body"]["details"]["hooks"]["trust_guard"] for i in (2, 4)]
    assert decisions[0]["guard_config_after"] == decisions[1]["guard_config_after"]
    assert decisions[0]["commit_p"] == decisions[1]["commit_p"] < .99
    for seq, field, value in [(1, "version", "other"), (2, "n_check", 44),
                              (4, "guard_config_before", "other"), (4, "commit_p", .99),
                              (1, "n_trained_on", 45), (1, "trained_on_sha256", "a" * 64),
                              (31, "trained_on_sha256", ledger.entries[1]["body"]["details"]["trained_on_sha256"])]:
        other = ProvenanceLedger()
        for entry in ledger.entries[1:]:
            b = deepcopy(entry["body"])
            if entry["seq"] == seq:
                target = b["details"]
                if field in ("guard_config_before", "commit_p"):
                    target = target["hooks"]["trust_guard"]
                target[field] = value
            b.pop("proposal_hash", None)
            other.record_update(**b)
        assert verify(other.entries).ok
        with pytest.raises(ValueError):
            audit.audit_run(days, other, expected_anchor=other.anchor(), **evidence)


def test_rejected_proposals_still_need_draws(setup, evidence):
    days, ledger = generate(setup, bad=6)
    day = days[-1]
    del day.selection["control_draws"][day.selection["proposals"][0].version]
    with pytest.raises(ValueError):
        audit.audit_run(days, ledger, expected_anchor=ledger.anchor(), **evidence)


def test_unmodified_sdk_evidence():
    from fidetype.trust import adaptive, bandit_risk, content, dropin, provenance, risk_control, update_hooks

    for module in (adaptive, bandit_risk, content, dropin, provenance, risk_control, update_hooks):
        raw = Path(module.__file__).read_bytes().replace(b"\r\n", b"\n")
        assert raw == audit.s7._blob(f"src/fidetype/trust/{Path(module.__file__).name}")


def test_session_threshold_risk_and_gate_not_aci():
    # Equal to the block threshold commits despite a higher ACI threshold.
    import numpy as np
    from types import SimpleNamespace as NS

    loop = audit.GuardedUpdateLoop(lam_init=.99)
    loop.lambda_session = .8
    rows = [dict(id=i, n_bins=48) for i in range(45)]
    keys = np.random.default_rng(0).integers(0, 45, size=100)
    draws, counts = {}, []
    for kind, start in (("uniform", 0), ("shuffled", 2)):
        items = []
        for i, key in enumerate(keys):
            yes = start <= i < start + 5
            args = (.8, "unit", True, .5) if yes else (
                (.79, "unit", True, .5), (.99, "unit", True, 1.), (.99, None, False, .1))[i % 3]
            items.append((int(key), args, yes))
        draws[kind] = items
        counts.append(NS(name=kind, n=100, allowed=5, n_commit=5))
    rec = NS(controls=counts)
    assert audit._controls(loop, rec, draws, rows, np.random.default_rng(0)) == (5, 5, 3)
    loop.lambda_session = float("inf")
    with pytest.raises(ValueError):
        audit._controls(loop, rec, draws, rows, np.random.default_rng(0))


def test_worse_challenger_and_valid_recalibration(setup, evidence):
    replay, _, _ = setup("ST")
    days = []
    for d in range(8, 24):
        live = replay.b.live
        days.append(replay.day(*inputs(d, n=1), lambda v, key: matrix(2 if v is live else 3)))
    ledger = replay.b.loop.ledger
    result = audit.audit_run(days, ledger, expected_anchor=ledger.anchor(), **evidence)
    assert result["p3"]["tested"] == 32
    assert result["p5"]["accepted"] == result["p5"]["rejected"] == 16


@pytest.mark.parametrize("arm", ["FBX", "CR"])
def test_external_evidence_required_even_for_refusal(setup, evidence, arm):
    days, ledger = generate(setup, arm)
    day = days[0]
    rule = day.selection["external_rule"]
    assert rule["passed"] is (arm == "FBX")
    changes = [dict(external_rule=None, per_check=None), dict(plan_test_shadow=None),
               dict(per_check={"champion": 0.}), dict(external_rule=dict(rule, passed=not rule["passed"]))]
    if arm == "CR":
        changes.extend(dict(external_rule=dict(rule, **x)) for x in (
            dict(champion_per=1.), dict(why="held-out PER improves"), dict(n_ph=0), dict(val_items=999)))
    else:
        changes.extend(dict(external_rule=dict(rule, **x)) for x in (
            dict(upper_worse=1.), dict(n_diff=1), dict(n_challenger_shown=45), dict(better_seen=1)))
    for change in changes:
        altered = replace(day, selection=dict(day.selection, **change))
        with pytest.raises(ValueError):
            audit.audit_run((altered, *days[1:]), ledger, expected_anchor=ledger.anchor(), **evidence)


@pytest.mark.parametrize("arm,better", [("FBX", False), ("FBX", True), ("CR", True)])
def test_external_with_different_outputs(setup, evidence, arm, better):
    replay, _, _ = setup(arm)
    days = []
    for row, checks in evidence["roster"]:
        live = replay.b.live
        days.append(replay.day(row, checks, lambda v, k: matrix(2 if (v is not live) == better else 3)))
    ledger = replay.b.loop.ledger
    assert days[0].selection["external_rule"]["passed"] is better
    result = audit.audit_run(days, ledger, expected_anchor=ledger.anchor(), **evidence)
    refused = sum(not day.selection["external_rule"]["passed"] for day in days)
    assert result["p5"]["proposals"] == 16 + refused
    assert result["p3"]["tested"] == 16


def test_card_without_eligible_labels(setup, evidence):
    replay, _, _ = setup("CR")
    replay.b.run.labels.cmu = {}
    days = tuple(replay.day(*pair, both) for pair in evidence["roster"])
    ledger = replay.b.loop.ledger
    assert all(d.selection["external_rule"]["why"] == "empty validation buffer" for d in days)
    result = audit.audit_run(days, ledger, expected_anchor=ledger.anchor(), **dict(evidence, cmu={}))
    assert result["p5"]["proposals"] == 32 and result["p3"]["tested"] == 16


def test_history_bound_to_roster_and_label_lookup(run, evidence):
    days, ledger = run
    for override in (dict(cmu={}), dict(roster=evidence["roster"][::-1])):
        with pytest.raises(ValueError):
            audit.audit_run(days, ledger, expected_anchor=ledger.anchor(), **dict(evidence, **override))
    days[0].events[0]["label"] = None
    with pytest.raises(ValueError):
        audit.audit_run(days, ledger, expected_anchor=ledger.anchor(), **evidence)


def test_broken_night_forbids_next_acceptance(run, evidence):
    days, ledger = run
    assert days[1].selection["proposals"][0].accepted
    for flag in (True, None, 0):
        altered = (replace(days[0], nightly_broken=flag), *days[1:])
        with pytest.raises(ValueError):
            audit.audit_run(altered, ledger, expected_anchor=ledger.anchor(), **evidence)


def test_inherited_broken_rejects_then_recovers(setup, evidence, monkeypatch):
    replay, _, _ = setup("FBX")

    def fit(start, examples, d, mode, *args, **kwargs):
        failed = start.broken or (d == 8 and mode == "nightly")
        return opt.Version(None if failed else object(), start.trained_on | examples.trained_on)

    monkeypatch.setattr(opt, "_fit", fit)
    days = tuple(replay.day(*pair, both) for pair in evidence["roster"])
    ledger = replay.b.loop.ledger
    refusal, recalibration = days[1].selection["proposals"]
    assert days[0].nightly_broken and refusal.reasons == ("non-finite fit",) and recalibration.accepted
    result = audit.audit_run(days, ledger, expected_anchor=ledger.anchor(), **evidence)
    assert result["p5"]["proposals"] == 17 and result["p3"]["tested"] == 16
