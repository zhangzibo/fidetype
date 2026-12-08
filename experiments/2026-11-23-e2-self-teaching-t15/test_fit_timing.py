"""Replay fit profiling on the generated CPU model, including the two commit-guard runners."""
import importlib
import json
import sys
from types import SimpleNamespace

import pytest
import torch

from test_e2 import HERE, MC, _data, _tiny, e2


def records(out, run):
    return [json.loads(p.read_bytes()) for p in sorted((out / "fit-timing" / run).glob("*.json"))]


def test_complete_fit_windows_and_numerical_parity(tmp_path, monkeypatch):
    model, _, v = _tiny()
    args = (model, v, _data(1), 1, "nightly", 52, 0.001, 1, (2, 1, 0, 2), "cpu", MC["layers"])
    expected, broken, loss = e2.fit(*args)
    assert not broken
    ticks = iter([10., 110., 135., 145.])
    monkeypatch.setattr(e2, "_fit_clock", lambda dev: next(ticks))
    with e2.record_fit_timings(tmp_path, "generated"):
        actual, broken, measured_loss = e2.fit(*args)
    assert not broken and measured_loss == loss and actual.keys() == expected.keys()
    assert all(torch.equal(actual[k], expected[k]) for k in expected)
    rec, = records(tmp_path, "generated")
    assert rec["status"] == "done" and rec["window_steps"] == 25
    assert rec["completed_steps"] == rec["timed_steps"] == rec["requested_steps"] == 52
    assert rec["windows"] == [{"end_step": n, "steps": k, "s_per_step": rate}
                              for n, k, rate in [(25, 25, 4.), (50, 25, 1.), (52, 2, 5.)]]
    assert rec["s_per_step_median"] == 3.0 and rec["mode"] == "nightly"


def test_backend_retry_and_broken_fit_have_separate_records(tmp_path, monkeypatch):
    model, _, v = _tiny()
    data = _data(1)
    speed = e2.Speed("hybrid", "sync")
    enter = e2.gru_backend.__enter__

    def unavailable(backend):
        if backend.backend == "hybrid":
            raise RuntimeError("generated backend failure")
        return enter(backend)

    monkeypatch.setattr(e2.gru_backend, "__enter__", unavailable)
    with e2.record_fit_timings(tmp_path, "run"):
        args = (model, v, data, 1, "day", 2, 0.001, 1, (3,), "cpu", MC["layers"])
        assert not e2.fit(*args, speed=speed)[1]
        data[0][1][:] = float("nan")
        assert e2.fit(*args, speed=speed)[1]
    by_status = {r["status"]: r for r in records(tmp_path, "run")}
    assert set(by_status) == {"error", "done", "broken"}
    assert by_status["error"]["gru_backend"] == "hybrid" and by_status["done"]["gru_backend"] == "native"
    for status in ("error", "broken"):
        rec = by_status[status]
        assert rec["windows"] == [] and rec["completed_steps"] == 0 and rec["s_per_step_median"] is None
    rec = by_status["done"]
    assert rec["windows"][0]["steps"] == 2 and rec["windows"][0]["s_per_step"] == rec["s_per_step_median"] > 0


@pytest.mark.parametrize("module,folder,runner", [
    ("e2", HERE.name, "Run"),
    ("cg", "2026-11-29-commit-guard-safety", "CGRun"),
    ("cg2", "2026-12-04-commit-guard-v2", "Run2"),
])
def test_replay_day_fit_persists_at_pause(tmp_path, monkeypatch, module, folder, runner):
    monkeypatch.syspath_prepend(str(HERE.parent / folder))
    mod = importlib.import_module(module)
    cfg = mod.merged_config() if module != "e2" else dict(e2.CONFIG)
    cfg["loop"] = dict(cfg["loop"], n_phase_a=0, n_check=1)
    model, _, v = _tiny()
    si, x, ph = _data(1)[0]
    # Supply generated labels and a live version in place of the historical guard and checkpoint.
    ctx = SimpleNamespace(cfg=cfg, model=model, dev="cpu", layers=MC["layers"], cmu={}, tap=None,
                          out=tmp_path, batch=1, speed=e2.Speed(), log=lambda msg: None,
                          store=SimpleNamespace(items=lambda d: [{}, {}], X=lambda row: x),
                          lps=lambda version, items: [], fit_fn=e2.fit)
    if module != "e2":
        ctx.fit = mod.Ctx.fit.__get__(ctx)
    settings = dict(update1_steps=26, lr=0.001)
    args = ("FB", "U1", 2, settings, [e2.SessionSpec(si)], tmp_path / "run")
    cls = getattr(mod, runner)
    run = cls(ctx, *args) if module == "cg2" else cls(ctx, "FB-U1-s2", *args)
    run.done, run.live, run.nightly = [], v, None
    monkeypatch.setattr(run, "fresh", lambda: None)
    monkeypatch.setattr(e2, "label_set", lambda *args: [dict(si=si, ph=ph, correct=True)])
    ticks = iter([10., 85.])

    def clock(dev):
        t = next(ticks)
        if t == 85.:
            (tmp_path / "pause").touch()
        return t

    monkeypatch.setattr(e2, "_fit_clock", clock)
    with pytest.raises(e2.Paused):
        run.run()
    rec, = records(tmp_path, run.name)
    assert rec["status"] == "paused" and rec["requested_steps"] == 26
    assert rec["timed_steps"] == rec["completed_steps"] == 25
    assert rec["windows"] == [{"end_step": 25, "steps": 25, "s_per_step": 3.0}]
    assert rec["s_per_step_median"] == 3.0 and rec["seed"] == [2, si, 0, 1]
    assert (rec["mode"], rec["gru_backend"], rec["feed"], rec["device"]) == ("day", "native", "sync", "cpu")
