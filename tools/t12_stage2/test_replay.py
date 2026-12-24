"""Generated CPU days, real SDK controllers and reviewed PhaseB, no fitting."""
import ast
from dataclasses import replace
import math
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import numpy as np
import pytest
from fidetype.trust.provenance import verify

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay as m
import optimizer as opt
from test_gate import CMU, ROW, TrustGuard, both, make, matrix


@pytest.fixture(scope="module")
def sources():
    # Only repository code and config. PhaseB checks the registered identities.
    def source(name):
        return (m.s.ROOT / m.s.E2 / name).read_bytes().replace(b"\r\n", b"\n")
    return dict(e2=source("e2.py"), config=source("config.json"))


def inputs(d=8, n=12):
    row = replace(ROW, eligible=(*ROW.eligible[:2], tuple(range(10 + n))),
                  counts=(50, 10, 10 + n))
    return row, tuple(m.gate.Check(k, 48, "unit", (2,)) for k in m.s.items(d, row))


@pytest.fixture
def setup(make, sources, monkeypatch):
    def build(arm="FB", user="U1", seed=0, **options):
        ref = make(arm, user, seed, **options)
        run = opt.ReplayOptimizer(None, arm, seed, CMU, .0001, torch=None, signal=None, record=None, stop=None)
        replay = m.Replay(run, user, ref.start, **sources)
        fits = []

        def capture(start, fit, d, mode, *args, **kwargs):
            fits.append((start, fit, mode))
            return opt.Version(object(), start.trained_on | fit.trained_on)

        monkeypatch.setattr(opt, "_fit", capture)
        return replay, ref, fits
    return build


@pytest.mark.parametrize("arm", ["F", "FB", "SH", "OR", "ST", "FBX", "CR"])
def test_full_day_and_nightly_routing(setup, arm):
    replay, _, fits = setup(arm)
    row, data = inputs()
    run = replay.b.run
    original = run.live
    seen, prefit = [], []
    a, c = {r.key for r in data[:24]}, {r.key for r in data[69:]}

    def predict(version, key):
        if key in a:
            if not fits:
                assert version is original
                prefit.append(key)
            else:
                assert arm == "CR" and key not in fits[0][1].trained_on
        if key in c:
            assert replay.b.loop.updates and all(phase != "nightly" for _, _, phase in fits)
            seen.append(version)
        return matrix(2)

    day = replay.day(row, data, predict)
    assert prefit == [r.key for r in data[:24]]
    assert [r["id"] for r in day.events] == [r.key for r in data]
    assert all(r["action"] == "offer" for r in day.events[:69])
    assert [r["shown"] for r in day.events[24:69]] == list(day.selection["shown"])
    assert all(v is run.live for v in seen[:12])
    assert verify(replay.b.loop.ledger.entries).ok
    if arm == "F":
        assert not fits and run.live is original and day.nightly_broken is None
    else:
        assert [phase for _, _, phase in fits] == ["day", "nightly"]
        held = {r["id"] for r in day.events if r.get("holdout")}
        assert fits[0][1].trained_on == {r.key for r in data[:24]} - held
        assert fits[1][1].trained_on == {r.key for r in data} - held
        assert fits[1][0] is run.live and run.night is not run.live
        assert (run.live is original) == (arm == "CR")  # a tied Card buffer refuses


def reference_c(source, ref, shadow, rows, lp):
    # Run just the frozen C loop. Supply generated inputs and intercept its
    # record callback instead of importing runner setup or writing outputs.
    runner = next(x for x in ast.parse(source).body if getattr(x, "name", "") == "Run")
    session = next(x for x in runner.body if getattr(x, "name", "") == "session")
    loop = next(x for x in session.body if isinstance(x, ast.For)
                and any(isinstance(n, ast.Name) and n.id == "lpC" for n in ast.walk(x.iter)))
    expected = []

    def record(it, phase, idx, out, fb, name, action, dec, lp, thr):
        expected.append((idx, action, out["top1"], fb.source, fb.observed_commit_loss,
                         fb.true_loss, dec.threshold, dec.reason, thr))

    ref.shadow = shadow
    env = dict(self=ref, Cc=[dict(text=r.words) for r in rows], lpC=lp, guard_out=ref.ref.guard_out,
               tap=ref.up.guard._user_decode, user=ref.user, k=5, nA=24, nB=45, live=NS(name="live"),
               rec=record, math=math, rng_user=lambda i: np.random.default_rng([ref.seed, ref.uid, 8, i]))
    exec(compile(ast.Module([loop], type_ignores=[]), "pinned-C", "exec"), env)
    return expected


@pytest.mark.parametrize("user", ["U1", "U2"])
def test_pinned_feedback_alarm_and_next_day(setup, sources, user):
    replay, ref, _ = setup("FB", user)
    row, data = inputs(n=36)
    c = {r.key: matrix(3) for r in data[69:]}
    ref.select(data[24:69], both)
    shadow = m.s7._definitions(sources["e2"], {"make_shadow"},
                               OnlineCommitRiskControl=m.OnlineCommitRiskControl).make_shadow(
                                   ref.cfg, .9, .82 if user == "U1" else .38)
    expected = reference_c(sources["e2"], ref, shadow, data[69:], list(c.values()))
    day = replay.day(row, data, lambda v, k: c[k] if k in c else matrix(2))
    actual = []
    for r in day.events[69:]:
        thr = dict(r["thr"]) if "thr" in r else None
        if thr:
            thr.pop("effective")
        actual.append((r["idx"], r["action"], r["top1"], r["source"], r["observed_loss"],
                       r["true_loss"], r["threshold"], r["reason"], thr))
        assert r["w_ed"] == r["w_n"] == r["ph_ed"] == r["ph_n"] == 1
    assert actual == expected and day.alarm_at == ref.loop.monitor.alarm_at
    assert day.alarm_at and actual[-1][-2:] == ("alarm", None)
    assert day.shadow_end == shadow.report()
    assert day.bound_end["n_observed"] == day.alarm_at
    prev = replay.b.loop.aci.threshold
    next_day = replay.day(*inputs(9), both)
    assert next_day.events[69]["thr"]["lam_aci"] == prev
    assert next_day.events[69]["thr"]["lam_q"] == day.shadow_end["threshold"]
    assert not next_day.alarm_at


def test_rejected_challenger_only_in_learning_view(setup):
    replay, _, fits = setup("ST")
    live = replay.b.live
    day = replay.day(*inputs(), lambda v, k: matrix(2 if v is live else 3))
    assert not day.selection["proposals"][0].accepted
    assert fits[-1][0] is live
    assert all(r["w_ed"] == 0 and r["learning"]["w_ed"] == 1 for r in day.events[69:])
    assert all(x.phones == (2,) for x in fits[-1][1].examples)


def test_null_refusal_no_tickets_or_hidden_training_truth(setup):
    replay, _, fits = setup(bad_nulls=6)
    row, data = inputs()
    keys = {r.key for r in data[:24] + data[69:]}
    day = replay.day(row, data, lambda v, k: matrix(3 if k in keys else 2))
    assert all(r["action"] == "offer" and "thr" not in r for r in day.events)
    assert day.bound_end["n_observed"] == day.shadow_end["n_observed"] == 0
    assert day.bound_end["g1_over_p_notice"] is day.bound_end["observed_rate"] is None
    assert day.shadow_end["mean_loss"] is None
    assert fits[-1][1].trained_on == {r["id"] for r in day.events if r["label"]}
    assert any(r["source"] == "reject" for r in day.events)


def test_reordered_or_interrupted_day_stops(setup):
    replay, _, fits = setup()
    row, data = inputs()
    with pytest.raises(ValueError):
        replay.day(row, data[::-1], lambda *_: pytest.fail("decoded"))
    assert not fits

    def interrupt(version, key):
        if key == data[70].key:
            raise InterruptedError
        return matrix(2)

    with pytest.raises(InterruptedError):
        replay.day(row, data, interrupt)
    with pytest.raises(ValueError):
        replay.day(row, data, both)
    assert len(fits) == 1


def test_silent_commit_feedback_and_oracle_separation(setup):
    replay, _, fits = setup("FB", "U2")
    row, data = inputs()
    j = next(i for i in range(69, len(data)) if np.random.default_rng([0, 2, 8, i]).random() >= .5)
    day = replay.day(row, data, lambda v, k: matrix(3 if k == data[j].key else 2))
    error = day.events[j]
    assert error["silent"] and error["true_loss"] == 1 and error["observed_loss"] == 0
    assert error["thr"]["commit_q"] and error["thr"]["obs_q"] == 0 and error["thr"]["true_q"] == 1
    assert day.bound_end["observed_rate"] == 0 and not day.alarm_at
    assert next(x.phones for x in fits[-1][1].examples if x.key == data[j].key) == (3,)


def test_guard_and_evidence_block_both_controllers(setup, monkeypatch):
    replay, _, _ = setup()
    quiet = TrustGuard._decide_quiet

    def decision(self, lp, scale=None):
        out = quiet(self, lp, scale)
        if not scale:
            if lp[0].argmax() == 4:
                out.guard_risk = 1.
            if lp[0].argmax() == 5:
                out.action = "offer"
        return out

    monkeypatch.setattr(TrustGuard, "_decide_quiet", decision)
    row, data = inputs()
    variants = {data[69].key: 4, data[70].key: 5}
    day = replay.day(row, data, lambda v, k: matrix(variants.get(k, 2)))
    assert day.events[69]["reason"] == "gate"
    for r in day.events[69:71]:
        assert r["action"] == "offer" and r["thr"]["effective"] == -math.inf
        assert not r["thr"]["commit_q"] and r["w_ed"] == 1


def test_real_sdk_decoding(setup):
    replay, _, _ = setup(native=True)
    day = replay.day(*inputs(), both)
    assert all(r["w_ed"] == 0 and r["ph_ed"] == 0 for r in day.events)
    assert verify(replay.b.loop.ledger.entries).ok


def test_shadow_only_commit_never_supplies_a_label(setup):
    replay, _, fits = setup("FB", "U2")
    # Force distinct controller thresholds to exercise the counterfactual
    # notice draw even when the live user rejects an offer.
    replay.b.loop.aci.lam_t = 1.
    row, data = inputs(n=3)
    c = {r.key for r in data[69:]}
    day = replay.day(row, data, lambda v, k: matrix(3 if k in c else 2))
    for r in day.events[69:]:
        assert r["action"] == "offer" and r["observed_loss"] is None
        assert r["thr"]["commit_q"] and r["thr"]["true_q"] == 1
        coin = np.random.default_rng([0, 2, 8, r["idx"]]).random()
        assert r["thr"]["obs_q"] == float(coin < .5)
        assert (r["id"] in fits[-1][1].trained_on) == (coin < .1)
    assert day.bound_end["observed_rate"] == 0


@pytest.mark.parametrize("after", [1, 2])
def test_phase_stop(after, setup):
    replay, _, fits = setup()
    stops = iter([False] * (after - 1) + [True])
    replay.b.run.kw["stop"] = lambda: next(stops)
    with pytest.raises(InterruptedError):
        replay.day(*inputs(), both)
    assert len(fits) == after - 1 and not replay.ready
    assert replay.b.loop.aci.n_obs == 0
