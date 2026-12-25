"""Generated sessions, reduced v2 tensors and fit doubles in private scratch space."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS

import pytest
from fidetype.trust import provenance

torch = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import recovery as m
from test_gate import CTCVocab, CommitGate, FrozenTrustConfig, TrustGuard, _Codec
from test_optimizer import decoder, tiny
from test_replay import CMU, both, inputs, matrix, opt, sources


@pytest.fixture
def tmp_path():
    with TemporaryDirectory() as scratch:
        yield Path(scratch)


@pytest.fixture
def build(tiny, sources, monkeypatch):
    tap = opt.s7._definitions(sources["e2"], {"NBestTap"}).NBestTap
    codec = _Codec("logits", dict(name="generated", version="1", modality="intracortical"),
                   CTCVocab(tuple(opt.s7.B.SYMBOL_VOCAB), 0), input_scale="log_probs", frame_period=.08)
    cfg = FrozenTrustConfig(policy={"commit_p": .9}, commit_gate=CommitGate().to_dict())

    def quiet(self, lp, scale=None):
        text = self._user_decode(lp)[0]["text"]
        return NS(choices=[text], p_top1=.99, guard_risk=0., action="offer" if scale else "commit")

    def fit(start, fit, d, mode, *args, **kwargs):
        model = deepcopy(start.model)
        if model is not None:
            with torch.no_grad():
                model.day_b[d].add_(1 if mode == "day" else 10)
                model.out.bias.add_(.125)
            model.out.bias.requires_grad_(mode == "nightly")
        return opt.Version(model, start.trained_on | fit.trained_on)

    monkeypatch.setattr(TrustGuard, "_decide_quiet", quiet)
    monkeypatch.setattr(opt, "_fit", fit)

    def factory(arm="FB"):
        pins = m.Pins(f"{arm}-U1-s0", .0001, "1"*64, "2"*64, "3"*64)

        def fresh():
            decode = tap(lambda lp: [{"text": "unit" if lp[0].argmax() == 2 else "two"}])
            guard = TrustGuard(cfg, codec, decode_fn=decode)
            run = opt.ReplayOptimizer(tiny, arm, 0, CMU, pins.lr, torch=torch,
                                      signal=lambda key: None, record=[].append, stop=lambda: False)
            r = m.replay.Replay(run, "U1", guard, **sources)
            r.b.loop.ledger.clock = lambda: "2026-01-01T00:00:00Z"
            return r

        return m.Sessions(fresh(), pins), fresh

    return factory


def checkpoint(run, directory):
    return dict(digest=run.save(directory), pins=run.pins, anchor=run.replay.b.loop.ledger.anchor())


@pytest.mark.parametrize("arm", ["CR", "FB", "SH", "OR"])
def test_reject_buffer_drift_before_publication(build, tmp_path, arm):
    run, fresh = build(arm)
    run.day(*inputs(), both)
    saved = checkpoint(run, tmp_path)
    history = run.replay.b.run.labels
    held = history._held
    run.day(*inputs(9), both)
    if arm == "CR":
        assert held and history._held[:len(held)] == held
        history._held = history._held[len(held):]
    elif arm == "SH":
        # A nightly permutation cannot replace the original cumulative pool.
        shuffled = m.labels._shuffle(history._pool, [history.seed, 9, 0, 32])
        assert len(shuffled) == len(history._pool) and shuffled != history._pool
        history._pool = shuffled
    else:
        first, *rest = history._pool
        history._pool = (replace(first, phones=(3,)), *rest)
    with pytest.raises(ValueError, match="label buffers"):
        run.save(tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == [saved["digest"]]
    assert m.restore(tmp_path, fresh=fresh, **saved).replay.b.run.labels._held == held


@pytest.mark.parametrize("version,value", [("live", float("nan")), ("night", float("inf"))])
def test_reject_nonfinite_before_publication(build, tmp_path, version, value):
    run, _ = build()
    run.day(*inputs(), both)
    with torch.no_grad():
        getattr(run.replay.b.run, version).model.out.bias[0] = value
    with pytest.raises(ValueError, match="invalid recovery tensor"):
        run.save(tmp_path)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("arm", ["F", "FB", "FBX", "ST", "OR", "SH", "CR"])
def test_next_day(build, tmp_path, monkeypatch, arm):
    run, fresh = build(arm)
    row, checks = inputs(n=36)
    wrong = {x.key for x in checks[69:]}
    run.day(row, checks, lambda v, k: matrix(3 if k in wrong else 2))
    saved = checkpoint(run, tmp_path)
    rng = torch.get_rng_state()
    torch.rand(8)
    resumed = m.restore(tmp_path, fresh=fresh, **saved)
    assert torch.equal(torch.get_rng_state(), rng)
    a, b = run.replay.b, resumed.replay.b
    assert resumed.days == run.days and b.up.outcomes == a.up.outcomes
    assert b.up.guard.audit_log == a.up.guard.audit_log and b.up.guard._user_decode is b.start._user_decode
    assert b.start._user_decode is not a.start._user_decode
    assert b.start._user_decode.n_calls == a.start._user_decode.n_calls
    for key in ("signal", "record", "stop"):
        assert a.run.kw[key] is not b.run.kw[key]
    assert b.up.loop is b.loop and b.loop.listeners == [b.up._on_update]
    assert b.loop.monitor == a.loop.monitor and b.loop.aci == a.loop.aci
    assert b.up.rng.bit_generator.state == a.up.rng.bit_generator.state
    assert b.run.labels._held == a.run.labels._held and b.run.labels._pool == a.run.labels._pool
    if arm == "CR":
        assert b.run.labels._held

    # Only the generated comparison fixes the SDK's fresh per-entry salt.
    with monkeypatch.context() as patch:
        patch.setattr(provenance, "os", NS(urandom=lambda n: bytes(n)))
        assert run.day(*inputs(9), both) == resumed.day(*inputs(9), both)
    assert a.loop.ledger.entries == b.loop.ledger.entries
    assert provenance.verify(b.loop.ledger.entries, expected_head=a.loop.ledger.anchor()).ok
    for x, y in zip((a.live, a.run.night), (b.live, b.run.night)):
        if x is not None:
            assert x.trained_on == y.trained_on
            for p, q in zip(x.model.parameters(), y.model.parameters(), strict=True):
                assert p.data_ptr() != q.data_ptr() and torch.equal(p, q) and p.requires_grad == q.requires_grad


def test_authenticate_before_factory(build, tmp_path):
    run, fresh = build()
    run.day(*inputs(), both)
    saved = checkpoint(run, tmp_path)

    def forbidden():
        pytest.fail("unexpected factory")

    for field, value in dict(name="F-U1-s0", lr=.0003, grid="f"*64, assets="e"*64, base="d"*64).items():
        with pytest.raises(ValueError):
            m.restore(tmp_path, fresh=forbidden, **dict(saved, pins=replace(run.pins, **{field: value})))
    with pytest.raises(ValueError):
        m.restore(tmp_path, fresh=forbidden, **dict(saved, anchor=dict(saved["anchor"], hash="0"*64)))

    def changed():
        r = fresh()
        with torch.no_grad():
            r.b.live.model.day_b[0].add_(1)
        return r

    with pytest.raises(ValueError, match="inputs changed"):
        m.restore(tmp_path, fresh=changed, **saved)
    (tmp_path / saved["digest"]).write_bytes(b"truncated")
    with pytest.raises(ValueError, match="checkpoint mismatch"):
        m.restore(tmp_path, fresh=forbidden, **saved)


def test_interrupt_and_partial_write(build, tmp_path, monkeypatch):
    run, fresh = build()
    with pytest.raises(ValueError):
        run.save(tmp_path)
    run.day(*inputs(), both)
    saved = checkpoint(run, tmp_path)
    run.replay.b.run.kw["stop"] = lambda: True
    with pytest.raises(InterruptedError):
        run.day(*inputs(9), both)
    with pytest.raises(ValueError):
        run.save(tmp_path)

    def partial(f, **arrays):
        f.write(b"short")
        raise OSError("interrupted write")

    resumed = m.restore(tmp_path, fresh=fresh, **saved)
    resumed.day(*inputs(9), both)
    with monkeypatch.context() as patch:
        patch.setattr(m.np, "savez", partial)
        with pytest.raises(OSError, match="interrupted write"):
            resumed.save(tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == [saved["digest"]]
    assert m.restore(tmp_path, fresh=fresh, **saved).day(*inputs(9), both) == resumed.days[-1]
    resumed.days[0].events[-1].clear()
    with pytest.raises(ValueError, match="incomplete session"):
        resumed.save(tmp_path)


def test_broken_night_and_raised_guard(build, tmp_path, monkeypatch):
    run, fresh = build()
    fit = opt._fit

    def broken(start, data, d, mode, *args, **kwargs):
        if mode == "nightly":
            return opt.Version(None, start.trained_on | data.trained_on)
        return fit(start, data, d, mode, *args, **kwargs)

    row, checks = inputs()
    with monkeypatch.context() as patch:
        patch.setattr(opt, "_fit", broken)
        run.day(row, checks, lambda v, k: matrix(3 if k == checks[24].key else 2))
    b = run.replay.b
    assert b.up.guard.config_id != b.start.config_id
    resumed = m.restore(tmp_path, fresh=fresh, **checkpoint(run, tmp_path))
    restored = resumed.replay.b
    assert restored.up.guard.config_id == b.up.guard.config_id
    assert restored.run.night.broken and restored.run.night.trained_on == b.run.night.trained_on
    assert resumed.day(*inputs(9), both) == run.day(*inputs(9), both)


def test_completed_history_audits_after_restart(build, sources, tmp_path):
    run, fresh = build("CR")
    roster = tuple(inputs(d, n=1) for d in range(8, 24))
    for d, (row, checks) in enumerate(roster, 8):
        run.day(row, checks, both)
        if d in (11, 23):
            saved = checkpoint(run, tmp_path)
            run = m.restore(tmp_path, fresh=fresh, **saved)
    assert run.replay.b.run.phase == "done"
    with pytest.raises(ValueError):
        run.day(*inputs(24), both)
    report = m.audit.audit_run(run.days, run.replay.b.loop.ledger, expected_anchor=saved["anchor"],
                               cmu=CMU, roster=roster, **sources)
    assert report["p5"]["ledger_verify_ok"] and report["p5"]["decisions"] == 32
