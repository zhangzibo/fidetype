"""Generated phase B. Real SDK proposal, control, guard swap and ledger paths."""
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import numpy as np
import pytest
from fidetype.adapters.ctc_logits import CTCVocab
from fidetype.trust.content import CommitGate
from fidetype.trust.dropin import TrustGuard, _Codec
from fidetype.trust.frozen import FrozenTrustConfig
from fidetype.trust.provenance import verify

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate as g
import optimizer as opt
from test_s7 import CMU, ROW, matrix


@pytest.fixture(scope="module")
def sources():
    return dict(e2=g.s._source("e2.py"), config=g.s._source("config.json"))


def block(d=8):
    return tuple(g.Check(k, 48, "unit", (2,)) for k in g.s.items(d, ROW)[24:69])


def offers(d=8, feedback="unit"):
    return [g.labels.Observation(k, 48, feedback, "unit", (2,)) for k in g.s.items(d, ROW)]


@pytest.fixture
def make(sources, monkeypatch):
    # Replace the numerical fit and score generation only.
    monkeypatch.setattr(opt, "_extend", lambda *a: opt.Version(object()))
    monkeypatch.setattr(opt, "_advance", lambda *a: None)
    monkeypatch.setattr(opt, "_feed", lambda *a: None)
    monkeypatch.setattr(opt, "_fit", lambda start, fit, *a, **kw:
                        opt.Version(object(), start.trained_on | fit.trained_on))
    tap = g.s7._definitions(sources["e2"], {"NBestTap"}).NBestTap
    vocab = CTCVocab(tuple(g.s7.B.SYMBOL_VOCAB), 0)
    codec = _Codec("logits", dict(name="generated", version="1", modality="intracortical"),
                   vocab, input_scale="log_probs", frame_period=.08)
    config = FrozenTrustConfig(policy={"commit_p": .9}, commit_gate=CommitGate().to_dict())

    def build(arm="FB", user="U1", seed=0, *, feedback="unit", bad_nulls=0, native=False):
        counts = {"logits": 0, "log_probs": 0}

        def quiet(self, lp, scale=None):
            action = "commit"
            if scale:
                counts[scale] += 1
                if (counts[scale] - 1) % 100 >= bad_nulls:
                    action = "offer"
            offered = self._user_decode(lp)
            return NS(choices=[offered[0]["text"]], p_top1=.99, guard_risk=0., action=action)

        if not native:
            monkeypatch.setattr(TrustGuard, "_decide_quiet", quiet)
        decode = tap(lambda lp: [{"text": "unit" if lp[0].argmax() == 2 else "two"}])
        start = TrustGuard(config, codec, decode_fn=decode)
        run = opt.ReplayOptimizer(None, arm, seed, CMU, .0001, torch=None, signal=None, record=None, stop=None)
        gate = g.PhaseB(run, user, start, **sources)
        run.begin(ROW, offers(feedback=feedback)[:24])
        return gate
    return build


def both(v, k):
    return matrix(2)


@pytest.mark.parametrize("arm", ["F", "FB", "ST", "SH", "OR"])
def test_guard_swap_and_reuse(make, arm):
    gate = make(arm, "U2", 1)
    run = gate.run
    loop = gate.loop
    expected = run.live if arm == "F" else run.challenger
    out = gate.select(block(), both)
    assert out.live is expected and out.shown == ("cp",) * 45
    assert all(r.oracle == ((2,) if arm == "OR" else None) for r in out.observations)
    rec, = out.proposals
    assert rec.accepted and rec.n_check == 45 and rec.challenger_test.passed_by == "identical top-1"
    assert rec.challenger_test.rule == ("recalibration" if arm == "F" else "decoder")
    assert gate.up.guard is not gate.start and len(gate.up.guard.audit_log) == 1
    assert not gate.start.audit_log and loop.champion_trained_on == expected.trained_on
    with pytest.raises(ValueError):
        gate.select(block(), both)
    run.finish((*out.observations, *offers()[69:]), live=out.live)
    run.begin(ROW, offers(9)[:24])
    later = gate.select(block(9), both)
    assert later.proposals[0].parent_config_id == rec.config_id
    assert gate.loop is loop and verify(loop.ledger.entries).ok


def test_worse_and_broken_recalibrate(make):
    for broken in (False, True):
        gate = make()
        run = gate.run
        if broken:
            run.challenger = opt.Version(None, run.challenger.trained_on)

        def predict(v, k):
            assert not v.broken
            return matrix(2 if v is run.live else 3)

        out = gate.select(block(), predict)
        refusal, recal = out.proposals
        assert not refusal.accepted and refusal.config_id == refusal.parent_config_id
        if broken:
            assert not refusal.controls and refusal.challenger_test is None
        else:
            assert refusal.challenger_test.worse_only == 45
        assert out.live is run.live and recal.accepted and recal.challenger_test.rule == "recalibration"
        assert gate.loop.champion_trained_on == run.live.trained_on and verify(gate.loop.ledger.entries).ok


def test_unknown_truth_is_not_a_free_win(make):
    gate = make("OR")
    out = gate.select(block(), lambda v, k: matrix(3 if v is gate.run.live else 2))
    lost = sum(np.random.default_rng([0, 1, 8, j]).random() >= .3 for j in range(24, 69))
    assert out.unknown["lost_better"] == out.unknown["n_unknown"] == lost > 0
    assert out.rejected.count(["two"]) == lost
    assert sum(x.feedback is None for x in out.observations) == lost
    test = out.proposals[0].challenger_test
    assert test.better_only == 45 - lost and test.n_tie == lost and test.n_unknown == 0


@pytest.mark.parametrize("feedback,improve,passed", [(None, True, False), ("unit", False, False), ("unit", True, True)])
def test_card_uses_permanent_holdout(make, feedback, improve, passed):
    gate = make("CR", feedback=feedback)
    held = {x.key for x in gate.run.labels._pending[2]}
    seen = []

    def predict(v, k):
        if k in held:
            seen.append(k)
            return matrix(3 if improve and v is gate.run.live else 2)
        return both(v, k)

    result = gate.select(block(), predict)
    assert len(seen) == 2 * len(held) and held.isdisjoint(result.live.trained_on)
    assert result.external_rule["passed"] is passed and not result.plan_test_shadow["refused"]
    assert (result.live is gate.run.challenger) is passed
    assert len(result.proposals[-1].controls) == 2


@pytest.mark.parametrize("better", [False, True])
def test_exposure_and_ipw(make, better):
    gate = make("FBX", seed=1)
    result = gate.select(block(), lambda v, k: matrix(2 if (v is gate.run.challenger) == better else 3))
    expected = tuple("ch" if np.random.default_rng([1, 1, 8, j, 41]).random() < .5 else "cp"
                     for j in range(24, 69))
    assert result.shown == expected
    assert all((x.top1 == "unit") == ((z == "ch") == better) for x, z in zip(result.observations, expected))
    assert result.external_rule["passed"] is better and result.plan_test_shadow
    assert (result.live is gate.run.challenger) is better
    assert result.external_rule["n_challenger_shown"] == expected.count("ch")


@pytest.mark.parametrize("n", [5, 6])
def test_null_boundary_even_after_external_pass(make, n):
    gate = make("FBX", bad_nulls=n)
    result = gate.select(block(), both)
    assert result.external_rule["passed"]
    assert len(result.proposals) == (1 if n == 5 else 2)
    for rec in result.proposals:
        assert [(c.n, c.n_commit) for c in rec.controls] == [(100, n)] * 2
        assert rec.accepted == (n == 5)
        draws = result.control_draws[rec.version]
        assert [x[0] for x in draws["uniform"]] == [x[0] for x in draws["shuffled"]]
        for control in rec.controls:
            assert sum(row[2] for row in draws[control.name]) == control.n_commit
    seed = 10 + 6  # U1, FBX
    indices = np.random.default_rng(seed).integers(0, 45, size=100)
    first = result.control_draws[result.proposals[0].version]
    assert [x[0] for x in first["uniform"]] == [block()[i].key for i in indices]
    assert (result.live is gate.run.challenger) == (n == 5)
    assert gate.loop.can_commit == (n == 5) and verify(gate.loop.ledger.entries).ok


@pytest.mark.parametrize("fault", ["order", "short", "live", "challenger"])
def test_contamination_stops_before_decoding(make, fault):
    gate = make("SH")
    check = block()
    if fault == "order":
        check = check[::-1]
    elif fault == "short":
        check = check[:-1]
    else:
        contaminated = opt.Version(object(), frozenset({check[0].key}))
        setattr(gate.run, fault, contaminated)
        if fault == "live":
            gate.live = contaminated
    with pytest.raises(ValueError):
        gate.select(check, lambda *_: pytest.fail("decoded"))
    assert not gate.loop.updates


def test_real_guard_decodes_generated_matrices(make):
    gate = make(native=True)
    result = gate.select(block(), both)
    assert all(x.top1 == "unit" and x.feedback == "unit" for x in result.observations)
    assert all(len(r.controls) == 2 for r in result.proposals)
    assert verify(gate.loop.ledger.entries).ok


def test_invalid_secondary_run_and_matrix(make):
    with pytest.raises(ValueError, match="unregistered"):
        make("CR", "U2")
    gate = make()
    with pytest.raises(ValueError, match="log probabilities"):
        gate.select(block(), lambda *_: matrix(2)[:-1])
    assert not gate.loop.updates


def test_card_carries_all_prior_held_labels(make):
    gate = make("CR")
    first = gate.select(block(), both)
    gate.run.finish(first.observations + tuple(offers()[69:]), live=first.live)
    _, _, held = gate.run.begin(ROW, offers(9)[:24])
    assert {x.key[0] for x in held} == {8, 9}
    assert gate.select(block(9), both).external_rule["val_items"] == len(held)


def test_interrupted_update_cannot_be_replayed(make, monkeypatch):
    gate = make()
    def abort(*args):
        raise InterruptedError
    monkeypatch.setattr(gate.up, "_null_items", abort)
    with pytest.raises(InterruptedError):
        gate.select(block(), both)
    with pytest.raises(ValueError, match="expected day"):
        gate.select(block(), both)
    assert not gate.loop.can_commit and not gate.up.guard.audit_log
