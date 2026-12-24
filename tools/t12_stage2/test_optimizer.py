"""CPU-only generated comparisons with the pinned E2 step and native v2 forward."""
import copy
import math
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import numpy as np
import pytest

torch = pytest.importorskip("torch")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import optimizer as o
from test_s7 import ROW, KEYS, CMU, decode, guard, stream


@pytest.fixture(scope="module")
def decoder():
    adapter, _ = o.s.sources()
    return o.s7._definitions(adapter.frozen_source(), {"GRUDecoder", "causal_kernel"},
                             nn=torch.nn, F=torch.nn.functional, torch=torch, math=math, N_OUT=41).GRUDecoder


def test_extension(decoder):
    base = decoder(7, hidden=3, patch=32).eval()
    with torch.no_grad():
        base.day_W[6].fill_(.125)
        base.day_b[6].fill_(.25)
    for tuning in (True, False):
        v = o._extend(base, torch, tuning)
        assert v.model.day_W.shape == (8 if tuning else 24, 512, 512)
        assert torch.equal(v.model.day_W[:7], base.day_W)
        if not tuning:
            assert torch.equal(v.model.day_W[7], torch.eye(512)) and not v.model.day_b[7:].any()
            o._advance(v, 8, torch)
        assert torch.equal(v.model.day_W[-1 if tuning else 8], base.day_W[6])
        assert torch.equal(v.model.day_b[-1 if tuning else 8], base.day_b[6])
        assert v.model.out.weight.data_ptr() != base.out.weight.data_ptr()


@pytest.fixture
def tiny(decoder, monkeypatch):
    # Keep the frozen patch, five GRUs, dropout and 41 logits. Use two channels
    # after the real 512-channel collation to bound the CPU cost of full fits.
    torch.manual_seed(11)
    model = decoder(24, n_in=2, hidden=3, patch=32).eval()
    model.register_forward_pre_hook(lambda _, args: (args[0][:, :, :2], args[1]))
    with torch.no_grad():
        model.day_b[6].fill_(.25)

    def extend(base, torch, tuning):
        v = o.Version(copy.deepcopy(base))
        if tuning:
            o._advance(v, 7, torch)
        return v

    monkeypatch.setattr(o, "_extend", extend)
    return model


@pytest.fixture
def env():
    calls, logs = [], []

    def signal(key):
        calls.append(key)
        return np.full((48, 512), .1, np.float16)

    return NS(kw=dict(torch=torch, signal=signal, record=logs.append, stop=lambda: False),
              calls=calls, logs=logs)


@pytest.mark.parametrize("mode,steps,tag", [("day", 100, 1), ("nightly", 150, 2)])
def test_exact_e2_numeric_step(tiny, env, mode, steps, tag):
    feed = o._feed(torch)
    feed.TC = feed.collate.__globals__["TC"]
    assert feed.TC["micro_bins"] == 86400
    feed.TC["micro_bins"] = 200  # force chunks of two and one
    examples = tuple(o.labels.Example((d, "train", j), 48, (d, "train", j), (2 + j,))
                     for j, d in enumerate((8 if tag == 2 else 9, 9, 9)))
    fit = o.labels.Fit(examples, ())
    before = copy.deepcopy(tiny.state_dict())
    got = o._fit(o.Version(tiny), fit, 9, mode, 1, .0003, feed=feed, **env.kw)
    assert not got.broken and not got.model.training and got.trained_on == fit.trained_on
    assert not got.model.grus[0]._forward_pre_hooks
    # The model pre-hook drops E2's two lookahead arguments. Apply only the
    # registered input dropout, then run the original synchronous optimizer.
    ref = copy.deepcopy(tiny)
    ref.grus[0].register_forward_pre_hook(lambda _, a: (torch.nn.functional.dropout(a[0], .2, True),))
    e2 = o.s7._definitions(o.s._source("e2.py"), {"_fit", "trainable", "load_version", "gru_backend"},
                            torch=torch, F=torch.nn.functional, M=feed, np=np, math=math,
                            _fit_output=NS(get=lambda: None), Version=NS, Paused=InterruptedError)
    data = [(x.key[0], env.kw["signal"](x.key), np.asarray(x.phones, np.int64)) for x in examples]
    delta = {k: v for k, v in before.items() if k.startswith(("day_", "grus.4.", "out."))}
    expected, broken, loss = e2._fit(ref, NS(delta=delta), data, 9, mode, steps, .0003, 32,
                                     (1, 9, 0, tag), "cpu", 5, None, "native", "sync")
    assert not broken and env.logs[0]["mean_loss"] == loss
    for name, p in got.model.named_parameters():
        assert torch.equal(p, expected.get(name, before[name]))
        assert torch.equal(tiny.state_dict()[name], before[name])
    for name in ("day_W", "day_b"):
        new = getattr(got.model, name)
        assert torch.equal(new[:9], before[name][:9]) and torch.equal(new[10:], before[name][10:])
        assert not torch.equal(new[9], before[name][9])
    assert torch.equal(got.model.out.weight, tiny.out.weight) == (tag == 1)
    log = env.logs[0]
    assert log["status"] == "done" and log["completed_steps"] == steps
    assert [w["steps"] for w in log["windows"]] == [25] * (steps // 25)
    assert log["s_per_step_median"] == np.median([w["s_per_step"] for w in log["windows"][1:]])


def test_s7_grid(tiny, env, guard):
    # Keep the generated check hypotheses on the guard fixture's correct branch.
    with torch.no_grad():
        tiny.out.bias[2] += 8
    fit = o.s7_fit_day(tiny, ROW, dict.fromkeys(KEYS, 48), **env.kw)
    with pytest.raises(ValueError):
        fit({KEYS[24]: (2,)}, lr=.0001, steps=100, seed=(0, 7, 0, 1))
    assert not env.calls
    _, grid = o.s7.tune(ROW, stream(), CMU, decode, fit)
    assert grid["nightly_steps"] == 150
    assert [r["lr"] for r in env.logs] == list(o.s.LR)
    assert all(r["seed"] == (0, 7, 0, 1) and r["status"] == "done" for r in env.logs)
    assert [k for k in env.calls if k in KEYS[:24]] == list(KEYS[:24]) * 2
    assert not tiny.day_b[7].any()


def events(d, active=()):
    return [o.labels.Observation(k, 48, "unit" if j in active else None, None)
            for j, k in enumerate(o.s.items(d, ROW))]


def test_independent_night_and_live(tiny, env):
    run = o.ReplayOptimizer(tiny, "FB", 1, CMU, .0001, **env.kw)
    assert torch.equal(run.live.model.day_b[8], tiny.day_b[6])
    rows = events(8, (0, 24, 69))
    champ, day, held = run.begin(ROW, rows[:24])
    assert not held and env.calls == [rows[0].key]
    assert champ.trained_on == frozenset() and day.trained_on == {rows[0].key}
    night = run.finish(rows[24:], live=champ)
    assert night.trained_on == {rows[i].key for i in (0, 24, 69)}
    assert torch.equal(run.live.model.day_b[9], tiny.day_b[6])
    assert not torch.equal(night.model.day_b[8], champ.model.day_b[8])
    rows = events(9)
    live, day, _ = run.begin(ROW, rows[:24])
    assert torch.equal(day.model.day_b[9], night.model.day_b[8])
    assert live.trained_on == frozenset() and day.trained_on == night.trained_on
    assert env.logs[-1]["status"] == "empty"
    with pytest.raises(ValueError):
        run.finish(rows[24:], live=night)


def test_frozen_arm(tiny, env):
    run = o.ReplayOptimizer(tiny, "F", 0, CMU, .0003, **env.kw)
    for d in range(8, 24):
        rows = events(d, (0, 24, 69))
        live, ch, _ = run.begin(ROW, rows[:24])
        assert ch is None and run.finish(rows[24:], live=live) is None
    assert not env.calls and not env.logs


def test_broken_night_no_retry(tiny, env, monkeypatch):
    run = o.ReplayOptimizer(tiny, "FB", 0, CMU, .0001, **env.kw)
    rows = events(8, (25,))
    live, _, _ = run.begin(ROW, rows[:24])
    monkeypatch.setattr(torch.nn.functional, "ctc_loss", lambda *a, **kw: torch.tensor(float("nan")))
    assert run.finish(rows[24:], live=live).broken
    rows = events(9, (0,))
    champ, day, _ = run.begin(ROW, rows[:24])
    assert day.broken and not champ.broken and len(env.calls) == 1
    assert [r["status"] for r in env.logs] == ["empty", "broken", "inherited_broken"]
    with pytest.raises(ValueError):
        run.finish(rows[24:], live=day)


def test_pause_keeps_live(tiny, env):
    stops = iter((False, True))
    env.kw["stop"] = lambda: next(stops)
    run = o.ReplayOptimizer(tiny, "FB", 0, CMU, .0001, **env.kw)
    with pytest.raises(InterruptedError):
        run.begin(ROW, events(8, (0,))[:24])
    assert env.logs[0]["status"] == "paused" and env.logs[0]["completed_steps"] == 25
    assert torch.equal(run.live.model.day_b[8], tiny.day_b[6])
    with pytest.raises(ValueError, match="incomplete"):
        run.finish(events(8)[24:], live=run.live)


def test_shuffled_sources_excluded_from_validation(tiny, env):
    a, b = o.s.items(8, ROW)[:2]
    example = o.labels.Example(a, 48, b, (2,))
    held = o.labels.Example(b, 48, b, (2,))
    fit = o.labels.Fit((example,), (held,))
    with pytest.raises(ValueError, match="contamination"):
        o._fit(o.Version(tiny), fit, 8, "day", 0, .0001, feed=o._feed(torch), **env.kw)
    assert not env.calls


def test_nightly_sampling_and_nonfinite_gradient(tiny, env, monkeypatch):
    # Unequal to the batch size, so E2 must consume the Torch seed draw
    # before sampling 32 distinct examples from the cumulative pool.
    keys = o.s.items(8, ROW)[:40]
    fit = o.labels.Fit(tuple(o.labels.Example(k, 48, k, (j + 1,)) for j, k in enumerate(keys)), ())
    rng = np.random.default_rng([1, 8, 0, 2])
    rng.integers(2 ** 31)
    expected = rng.choice(40, 32, replace=False) + 1
    ctc = torch.nn.functional.ctc_loss

    def poison(lp, targets, *args, **kw):
        np.testing.assert_array_equal(targets.numpy(), expected)
        lp.register_hook(lambda grad: torch.full_like(grad, float("nan")))
        return ctc(lp, targets, *args, **kw)

    monkeypatch.setattr(torch.nn.functional, "ctc_loss", poison)
    refused = o._fit(o.Version(tiny), fit, 8, "nightly", 1, .0001, feed=o._feed(torch), **env.kw)
    assert refused.broken and env.logs[0]["completed_steps"] == 0
    assert env.logs[0]["status"] == "broken" and torch.isfinite(tiny.day_W).all()
