"""Exercise online controllers with generated inputs and the frozen sentence head."""

import json
import math
from dataclasses import replace

import numpy as np
import pytest

import fidetype.trust as ft
from fidetype.trust.guarantee_sheet import PolicySheet
from fidetype.trust.offer_gate import OfferGate
from test_trust_dropin import LEXICON, PHRASES, VOCAB, fake_logits, nbest_data, noise_nbest


@pytest.fixture(scope="module")
def saved(tmp_path_factory):
    x, truth = nbest_data(300, 0)
    rng = np.random.default_rng(1)
    guard = ft.calibrate(x, truth, null_inputs=[noise_nbest(rng) for _ in range(60)],
                         confidence="learned", decoder_name="generated-sentence")
    return guard.save(tmp_path_factory.mktemp("sentence") / "guard.json")


@pytest.mark.parametrize("method", ["aci", "window", "aci_window", "bandit"])
def test_controller_replay(saved, method):
    guard, replay = ft.load(saved), ft.load(saved)
    model = guard.commit_score.to_dict()
    kwargs = {"explore": .2, "seed": 17} if method == "bandit" else {}
    og, other = [g.online(method, **kwargs) for g in (guard, replay)]
    xs, truths = nbest_data(60, 11)
    numerical_differences = 0
    for i, (x, truth) in enumerate(zip(xs, truths)):
        offline = guard._decide_quiet(x)
        r, tk = og.decide(x)
        repeat, tk2 = other.decide(x)
        assert (r.action, r.text, tk) == (repeat.action, repeat.text, tk2)
        assert r.commit_score == offline.commit_score
        numerical_differences += int(abs(r.commit_score - r.p_top1) > 1e-6)
        assert r.action != "commit" or (offline.action == "commit" and r.commit_score >= tk.threshold)
        if math.isfinite(tk.score):
            assert tk.score == r.commit_score
        assert r.config_id == guard.config_id and guard.audit_log[-1]["online"]["score_kind"] == "learned"
        observed = None if i % 7 == 1 else truth
        assert og.feedback(tk, observed) == other.feedback(tk2, observed)
    assert numerical_differences and og.controller.pending == 0
    np.testing.assert_equal(og.report()["certificate"], other.report()["certificate"])
    sheet = og.policy_sheets()[-1]
    assert sheet.status["commit_score"] == "learned" and "frozen learned sentence" in sheet.method
    assert PolicySheet.from_dict(json.loads(json.dumps(sheet.to_dict(), allow_nan=False))) == sheet
    assert guard.commit_score.to_dict() == model


def test_inclusive_cut_and_next_float(saved):
    g = ft.load(saved)
    xs, _ = nbest_data(70, 12)
    x = next(x for x in xs if g(x).action == "commit")
    score = g(x).commit_score
    for cutoff, commit in [(score, True), (math.nextafter(score, math.inf), False)]:
        online = g.online("aci", floor=False, lam_init=cutoff)
        result, ticket = online.decide(x)
        assert ticket.score == score and ticket.commit == commit
        assert (result.action == "commit") == commit


def test_offer_gate_and_bandit_feedback(saved):
    g = ft.load(saved)
    g.set_offer_gate(OfferGate("p_top1", 2.0))
    og = g.online("bandit", lam_init=1.0, floor=False)
    xs, _ = nbest_data(40, 5)
    withheld = 0
    for x in xs:
        r, tk = og.decide(x)
        if tk.commit:
            assert r.action == "commit"
        else:
            withheld += 1
            assert not tk.shown and r.action == "withhold"
        og.feedback(tk, "generated")
    assert withheld
    with pytest.raises(ValueError, match="show probability"):
        g.online("bandit", explore=.1)


def test_blocked_content_and_infinite_certificate(saved):
    g = ft.load(saved)
    x = nbest_data(1, 91)[0][0]
    restricted = ft.TrustGuard(replace(g.config, commit_gate={"min_words": 100}), g._codec)
    og = restricted.online("aci", floor=False, lam_init=0, alpha=.05)
    r, tk = og.decide(x)
    assert r.action != "commit" and tk.score == -math.inf
    assert r.commit_score is not None and "commit blocked" in r.reason
    cs = g.commit_score.with_threshold(math.inf, {})
    cfg = replace(g.config, recipe={**g.config.recipe, "commit_score": cs.to_dict()})
    disabled = ft.TrustGuard(cfg, g._codec).online("bandit", explore=.2, seed=5, alpha=.05, delta=.1)
    r, tk = disabled.decide(x)
    assert disabled.floor == math.inf and tk.score == -math.inf and not tk.commit
    assert all(disabled.report()["audit"]["floored"])


def test_new_config_cannot_continue_old_certificate(saved):
    g = ft.load(saved)
    config_id = g.config_id
    og = g.online("aci")
    x, truth = nbest_data(1, 11)
    _, old_ticket = og.decide(x[0])
    g.config = replace(g.config, name="new frozen configuration")
    with pytest.raises(ValueError, match="new online controller"):
        og.decide(x[0])
    with pytest.raises(ValueError, match="new online controller"):
        og.policy_sheets()
    og.feedback(old_ticket, truth[0])
    assert og.report()["base_config_id"] == config_id and og.controller.pending == 0


@pytest.fixture(scope="module")
def posterior(tmp_path_factory):
    xs, labels = nbest_data(300, 0)
    rng = np.random.default_rng(1)
    g = ft.calibrate(xs, labels, null_inputs=[noise_nbest(rng) for _ in range(60)], null_trials=60)
    return g.save(tmp_path_factory.mktemp("posterior") / "guard.json")


@pytest.mark.parametrize("method", ["aci", "bandit"])
@pytest.mark.parametrize("old_kind,new_kind", [
    ("learned", "learned"), ("learned", "posterior"), ("posterior", "learned"), ("posterior", "posterior")])
def test_foreign_delayed_ticket_keeps_both_histories_intact(saved, posterior, method, old_kind, new_kind):
    files = {"learned": saved, "posterior": posterior}
    a, b = [ft.load(files[k]).online(method, lam_init=0, floor=False) for k in (old_kind, new_kind)]
    xs, truths = nbest_data(4, 22)
    _, first = a.decide(xs[0])
    _, second = b.decide(xs[1])
    assert first.id == second.id
    with pytest.raises(KeyError, match="issued by this online controller"):
        b.feedback(first, truths[0])
    assert a.controller.pending == b.controller.pending == 1
    a.feedback(first, truths[0])
    b.feedback(second, truths[1])
    assert a.controller.pending == b.controller.pending == 0


def test_fitted_zero_offer_cap_cannot_issue_exploration_tickets():
    xs, _ = nbest_data(200, 0)
    rng = np.random.default_rng(6)
    truth = [row[0][0] if rng.random() >= .01 else "other generated phrase" for row in xs]
    g = ft.calibrate(xs, truth, confidence="learned", null_trials=20,
                     null_inputs=[noise_nbest(rng) for _ in range(30)])
    assert g.config.policy["offer_max_k"] == 0
    with pytest.raises(ValueError, match="offer_max_k"):
        g.online("bandit", explore=1., floor=False, lam_init=1.1)
    _, ticket = g.online("bandit", floor=False, lam_init=1.1).decide(xs[0])
    assert not ticket.explore


@pytest.mark.parametrize("method", ["window", "aci_window"])
@pytest.mark.parametrize("veto", [False, True])
def test_commits_retain_counterfactual_word_offer_loss(saved, method, veto):
    original = ft.load(saved)
    cfg = original.config.with_policy(offer_words=True, offer_max_k=0, offer_words_min_conf=0)
    g = ft.TrustGuard(cfg, original._codec, original.sheet,
                      offer_gate=OfferGate("p_top1", 2.) if veto else None)
    online = g.online(method, floor=False)
    online.controller.fit([.5] * 100, [0.] * 100)
    xs, _ = nbest_data(30, 91)
    for x in xs:
        events, _ = g._codec.events(x)
        if g._run_layer(g._layer, events).decision.action.value != "OFFER_WORDS":
            continue
        result, ticket = online.decide(x)
        if ticket.commit:
            assert result.action == "commit" and ticket.fallback_offer_words == (not veto)
            online.feedback(ticket, "generated mismatch")
            assert online.controller.hist_f[-1] == float(not veto)
            break
        online.feedback(ticket, None)
    else:
        pytest.fail("generated roster must exercise a commit with a native word-offer fallback")


def test_learned_logits_and_invalid_clock():
    rng = np.random.default_rng(3)
    truth = [str(rng.choice(PHRASES)) for _ in range(200)]
    g = ft.calibrate([fake_logits(t, rng) for t in truth], truth, vocab=VOCAB, blank="_",
                     lexicon=LEXICON, null_trials=40, confidence="learned")
    x = fake_logits("good morning", rng)
    offline = g(x)
    og = g.online()
    r, tk = og.decide(x, frame_times=np.arange(len(x)) * .02)
    assert r.commit_score == offline.commit_score
    og.feedback(tk, "good morning")
    state = og.report()
    rejected, tk = og.decide(x, frame_times=[0.] * len(x))
    assert rejected.action == "withhold" and tk is None and og.report() == state
