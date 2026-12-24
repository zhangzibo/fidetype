"""Real P36 budgets and P35b library caches, generated inputs, no trainer."""
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS
from unittest.mock import patch

import numpy as np
import pytest


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


route = load("routing", Path(__file__).with_name("routing.py"))
P36 = route.ROOT / "experiments/2026-11-22-p15-36-budget-matched"


@pytest.fixture
def worker(tmp_path):
    # Keep the original import chain down to get_library and build_library.
    # Stub the weight loader and data interface before importing P36.
    e1 = NS(VOCAB="_ab", encode=lambda s: [1, 2], budget_subset=lambda *args: [0])
    r8 = NS(run_name=lambda a, b, s, ls=False: f"{a}-b{b}-s{s}")
    model = NS(load_state_dict=lambda state: None)
    p33 = NS(e1=e1, R8=r8, log=lambda *a: None, Paused=InterruptedError,
             init_model=lambda *args: model)
    torch = NS(nn=NS(functional=NS()), load=lambda *a, **kw: {"model": {}})
    with patch.dict(sys.modules, {"p33": p33, "torch": torch, "torch.nn": torch.nn,
                                  "torch.nn.functional": torch.nn.functional}), patch.object(sys, "path", sys.path[:]):
        for key in ("p35_lib", "p35b"):
            sys.modules.pop(key, None)
        p = load("p36", P36 / "p36.py")

    cfg = json.loads((P36 / "config.json").read_bytes())
    cfg["sources"] = {"aligners": str(tmp_path)}
    out = tmp_path / route.run_dir("R", "3", 0)
    out.mkdir()
    c33 = NS(raw={"salt": 0}, out=out, device="cpu", repo_results=None)
    ctx = p.L.Ctx35(out, cfg, c33, None)
    p.L.clock_start(ctx)
    source = tmp_path / "R-b3-s0" / "final.pt"
    source.parent.mkdir()
    source.touch()
    store = NS(meta=[dict(n_write=8, session=0)], tgt=[[1, 2]], splits={"pool": [0]},
               x=[np.arange(109, dtype=np.float32)[:, None]], mean=[0], std=[1])

    def train(bc, dataset, pool, recipe, arm, seed, ls, d, do_test, max_steps):
        assert not ls and not do_test and recipe == "F-R20" and max_steps == 1
        spec = p.B.all_specs(bc.cfg)[recipe]
        lib = p.L.get_library(bc, dataset, spec["align"], arm, seed, ls)
        assert p.L.usable_texts(pool, lib)
        d.mkdir(parents=True, exist_ok=True)
        saved = dict(candidate=spec, library=lib.stats, n_texts=len(pool))
        (d / "config.json").write_text(json.dumps(saved))
        (d / "latest.pt").touch()
        return saved

    p.B.train_b = train
    return p, ctx, store, source


def run(worker, lag, pool=("ab",)):
    p, ctx, store, _ = worker
    lp = np.full((109, 3), -50.)
    lp[:, 0] = 0
    for i, label in [(3, 1), (8 + lag, 2)]:
        lp[i, 0], lp[i, label] = -50, 0
    p.e1.sentence_log_probs = lambda *args: lp
    return route.train_one(p, ctx, store, pool, "R", "3", 0, max_steps=1)


@pytest.mark.parametrize("lag,mode", [(0, "uniform"), (1, "forced"), (98, "forced"),
                                       (99, "uniform"), (100, "uniform")])
def test_real_library_and_resume(worker, lag, mode):
    saved = run(worker, lag)
    assert saved["candidate"]["forced_lag"] == lag
    assert saved["library"]["align"] == saved["candidate"]["align"] == mode
    assert saved["library"]["lag"] == (lag if mode == "forced" else None)
    assert run(worker, lag) == saved
    assert worker[1].cfg["frr20"]["align"] == "forced"


def test_fallback_drives_eligibility_and_training(worker):
    p = worker[0]
    original = p.L.usable_texts
    with patch.object(p.L, "usable_texts", side_effect=original) as used:
        run(worker, 99)
    assert [call.args[1].stats["align"] for call in used.call_args_list] == ["uniform", "uniform"]


def test_resume_rejects_changed_lag(worker):
    run(worker, 99)
    (worker[1].out / "libraries" / "forced-R-b3-s0.npz").unlink()
    with pytest.raises(ValueError, match="saved library"):
        run(worker, 98)


def test_missing_source_does_not_train_aligner(worker):
    worker[3].unlink()
    with pytest.raises(ValueError, match="missing original"):
        run(worker, 99)


def test_stops_and_empty_pool(worker):
    p, ctx, _, _ = worker
    stop = ctx.out / "pause"
    stop.touch()
    with pytest.raises(InterruptedError):
        run(worker, 99)
    stop.unlink()
    ctx.clock_t0 -= 1e6
    with pytest.raises(p.L.CapReached):
        run(worker, 99)
    p.L.clock_start(ctx)
    with pytest.raises(ValueError, match="no usable"):
        run(worker, 99, ("z",))


def test_roster_and_isolation(worker):
    assert len({route.run_dir(*k) for k in route.RUNS}) == 12
    p, ctx, store, _ = worker
    for key in (("E", "3", 0), ("R", "100", 0), ("S", "3", True), ("R", "10", 0)):
        with pytest.raises(ValueError):
            route.train_one(p, ctx, store, [], *key)


def test_historical_routes():
    rows = json.loads((P36 / "results/summary.json").read_bytes())["frr20_runs"]
    libs = [dict(library_id=route.run_dir(r["arm"], r["budget"], r["seed"]),
                 arm=r["arm"], **r["library"]) for r in rows if r["arm"] in ("R", "S")]
    cuts = route.controls.route(dict(libraries=libs, **route.BOUNDS))
    assert {c["library_id"] for c in cuts} == {route.run_dir(*k) for k in route.RUNS}
    switched = [c for c in cuts if c["align"] == "uniform"]
    assert [c["forced_lag"] for c in switched] == [99] * 6
    ids = {c["library_id"] for c in switched}
    for arm, counts in (("R", [2, 1, 1]), ("S", [1, 1, 0])):
        assert [sum(route.run_dir(arm, b, s) in ids for s in (0, 1)) for b in route.STEPS] == counts
