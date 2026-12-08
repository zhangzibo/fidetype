"""Exercise the public fixed-policy bounds on generated n-best lists and frames."""
import math

import numpy as np
import pytest

import fidetype.trust as ft
from fidetype.trust.guarantee_sheet import policy_sheets
from test_trust_dropin import nbest_data, noise_nbest
from test_trust_halluc_bound import H, HAZARD, SEP, VOCAB, MockLLM, char_label_fn, data, make_decode


def binomial_tail(k, n, p):
    return sum(math.comb(n, j) * p**j * (1-p)**(n-j) for j in range(k+1))


def heldout(guard):
    sheet = guard.sheet
    return np.random.default_rng(sheet.seed).permutation(sheet.n_items)[sheet.n_fit + sheet.n_policy:]


def test_precision_counts_and_split_isolation(tmp_path):
    xs, truths = nbest_data(300, 0)
    rng = np.random.default_rng(77)
    kw = dict(confidence="learned", null_inputs=[noise_nbest(rng) for _ in range(30)],
              null_trials=20, target_precision=.75)
    guard = ft.calibrate(xs, truths, **kw)
    sheet = guard.sheet
    info = sheet.precision
    assert info["score"] == "learned" and info["feasible"]
    assert guard.commit_score.threshold == sheet.commit_threshold >= sheet.lambda_hat
    assert float(guard.config.policy["commit_p"]) == math.inf
    idx = heldout(guard)
    commits = wrong = 0
    distinct = False
    restored = ft.load(guard.save(tmp_path / "precision.json"))
    for i, row in zip(idx, guard.precision_items["test"], strict=True):
        result = guard.decide(xs[i])
        assert result.action == restored.decide(xs[i]).action
        assert row.p_top1 == result.commit_score  # the grid's historical column holds the active score
        distinct |= row.p_top1 != result.p_top1
        if result.action == "commit":
            commits += 1
            wrong += not guard.is_right(result, truths[i])
    assert distinct and commits > 0 and wrong > 0
    assert info["test_counts"] == dict(n=len(idx), commits=commits, wrong=wrong)
    assert info["test_pvalue"] == pytest.approx(binomial_tail(wrong, commits, .25), abs=1e-15)
    assert "learned sentence score" in policy_sheets(guard)[-1].method
    assert "independent errors" in " ".join(policy_sheets(guard)[-1].assumptions)
    assert "Adaptive selection" in " ".join(guard.online().policy_sheets()[-1].not_guaranteed)

    changed = list(truths)
    for i in idx:
        changed[i] = "other generated phrase"
    rejected = ft.calibrate(xs, changed, **kw)
    assert rejected.precision_items["order"] == guard.precision_items["order"]
    original, revised = guard.commit_score.to_dict(), rejected.commit_score.to_dict()
    for key in original.keys() - {"threshold", "certification"}:
        assert original[key] == revised[key]
    assert not rejected.sheet.precision["feasible"] and rejected.commit_score.threshold == math.inf
    assert all(rejected.decide(xs[i]).action != "commit" for i in idx)


def test_joint_counts_grounding_and_roundtrip(tmp_path):
    xs, truths = data(240, 11)
    decode = make_decode()
    grounding = H.CommitGrounding(char_label_fn, word_sep_id=SEP, name="generated")
    guard = ft.calibrate(
        xs, truths, confidence="learned", alpha=.2, delta=.1, target_precision=.75, precision_delta=.05,
        vocab=VOCAB, blank="_", decode_fn=decode, null_trials=8, grounding=grounding,
        llm=MockLLM(HAZARD.values()), halluc_alpha=.08, fluent_threshold=-5.,
        halluc_grid={"commit_p": [k/20 for k in range(21)], "tau_commit": [.05], "tau_word": [1.]},
    )
    info = guard.sheet.halluc
    assert info["feasible"] and info["score"] == guard.sheet.precision["score"] == "learned"
    assert info["delta_h"] == guard.sheet.precision["delta_p"] == .05
    assert "independent sampling unit" in " ".join(guard.policy_sheets()[-1].assumptions)
    assert guard.sheet.precision["joint_with"] == "halluc"
    assert guard.halluc_gate is not None
    assert all(c.passed for c in guard.sheet.controls)
    assert info["controls_final"] == [c.to_dict() for c in guard.sheet.controls]
    path = guard.save(tmp_path / "joint.json")
    with pytest.raises(ValueError, match="grounding"):
        ft.load(path, decode_fn=decode)
    restored = ft.load(path, decode_fn=decode, grounding=grounding)
    assert restored.config_id == guard.config_id
    idx = heldout(guard)
    commits = wrong = fluent_wrong = wc_loss = vetoes = 0
    online = guard.online(floor=False, lam_init=0)
    for i, row in zip(idx, guard.halluc_items["test"], strict=True):
        decision = guard.decide(xs[i])
        replay = restored.decide(xs[i])
        assert (replay.raw_action, replay.choices, replay.commit_score) == (
            decision.raw_action, decision.choices, row.p_top1)
        if decision.action == "commit":
            commits += 1
            incorrect = not guard.is_right(decision, truths[i])
            wrong += incorrect
            fluent_wrong += incorrect and decision.text in HAZARD.values()
            wc_loss += incorrect or row.fallback_wrong
        else:
            wc_loss += decision.raw_action == "OFFER_WORDS" and decision.choices[0] != truths[i]
        if "not grounded" in decision.reason:
            vetoes += 1
            adaptive, ticket = online.decide(xs[i])
            assert not ticket.commit and ticket.score == -math.inf
            assert adaptive.action != "commit" and "not grounded" in adaptive.reason
            online.feedback(ticket, truths[i])
    assert vetoes > 0 and commits > 0
    assert info["test_counts"] == dict(n=len(idx), commits=commits, right=commits-wrong,
                                       wc_loss=wc_loss, h_loss=fluent_wrong)
    assert info["test_pvalues"] == pytest.approx([
        binomial_tail(wc_loss, len(idx), .2), binomial_tail(fluent_wrong, len(idx), .08),
        binomial_tail(wrong, commits, .25)], abs=1e-15)


@pytest.mark.parametrize("axis,value", [("tau_commit", -math.inf), ("tau_word", math.nan)])
def test_invalid_grounding_grid_refused(axis, value):
    xs, truths = data(20, 11)
    with pytest.raises(ValueError, match=f"halluc_grid {axis}"):
        ft.calibrate(xs, truths, confidence="learned", vocab=VOCAB, blank="_", decode_fn=make_decode(),
                     grounding=H.CommitGrounding(char_label_fn), halluc_grid={axis: [value]})


def test_final_joint_check_refuses_a_count_mismatch(monkeypatch):
    xs, truths = nbest_data(200, 0)
    rng = np.random.default_rng(77)
    joint_ltt = H.joint_ltt

    def inconsistent_counts(*args, **kwargs):
        result = joint_ltt(*args, **kwargs)
        assert result.selected is not None
        result.test_counts["h_loss"] += 1
        return result

    monkeypatch.setattr(H, "joint_ltt", inconsistent_counts)
    with pytest.raises(ValueError, match="deployed joint policy counts"):
        ft.calibrate(xs, truths, confidence="learned", alpha=.2, halluc_alpha=.2,
                     llm=MockLLM([]), fluent_threshold=-5., null_trials=10,
                     null_inputs=[noise_nbest(rng) for _ in range(20)])
