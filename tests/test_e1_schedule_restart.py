"""Restart the E1 follow-up schedulers across interpreters, without training.

The child runs main('all') with generated run results. The runners own the
block, stage and completion decisions. No model checkpoint is simulated.
"""
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace as NS

if __name__ != "__main__":
    import pytest


SCRIPTS = {
    "p41": "2026-11-22-p15-41-more-seeds",
    "p43": "2026-11-23-p15-43-c2-30min",
    "p45": "2026-11-23-p15-45-c2-full-data",
}


def read(path):
    return json.loads(path.read_bytes())


def name(arm, budget, seed, shuffled=False):
    return f"{arm}-b{budget}-s{seed}" + ("-labelshuf" if shuffled else "")


def child(key, out, interrupt):
    class Paused(Exception):
        pass

    def save(obj, path):
        assert out in path.parents
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj), encoding="utf-8")
        # Interrupt between saving the failing seed and marking later seeds.
        if interrupt == "fail" and path.name == "stages.json":
            if obj.get("S3", {}).get("seeds", {}).get("3", {}).get("pass") is False:
                raise Paused

    def emit(folder, arm, budget, seed, shuffled):
        run = name(arm, budget, seed, shuffled)
        if run == interrupt:
            raise Paused
        with (out / "calls").open("a", encoding="utf-8") as stream:
            print(run, file=stream)
        cer = 0.5 if not shuffled or (budget, seed) == ("3", 3) else 0.9
        row = dict(run=run, arm=arm, budget=budget, seed=seed, label_shuffle=shuffled,
                   steps=1, test_cer_final=cer)
        save(row, folder / "result.json")
        save({}, folder / "DONE.json")
        return row

    def directory(view, recipe, arm, seed, shuffled, part="search"):
        return out / part / recipe / name(arm, view.budget, seed, shuffled)

    def search(ctx, store, pool, arm, budget, seed, shuffled, max_steps):
        view = runner.P36.bctx(ctx, budget)
        path = directory(view, runner.FR, arm, seed, shuffled)
        if (path / "DONE.json").exists():
            return read(path / "result.json")
        save({}, path / "config.json")
        return emit(path, arm, budget, seed, shuffled)

    def readout(view, store, recipe, arm, seed, shuffled):
        row = read(directory(view, recipe, arm, seed, shuffled) / "result.json")
        with (out / "readouts").open("a", encoding="utf-8") as stream:
            print(row["run"], file=stream)
        dest = directory(view, recipe, arm, seed, shuffled, "test")
        save(row, dest / "result.json")
        save({}, dest / "DONE.json")
        return row

    def full(ctx, store, arm, budget, seed, shuffled, max_steps):
        folder = out / "runs" / name(arm, budget, seed, shuffled)
        return emit(folder, arm, budget, seed, shuffled)

    def noop(*args):
        pass

    # Only the child installs stand-ins. Never import the training stack.
    e1 = NS(save_json=save)
    backend = NS(run_name=name, train_run=full, Paused=Paused, log=noop,
                 keep_awake=noop, WillettStore=noop)
    lib = NS(p33=NS(Paused=Paused), e1=e1, R8=backend, log=noop, clock_start=noop,
             clock_save=noop, clock_hours=lambda ctx: 0, CapReached=type("CapReached", (Exception,), {}),
             c2_need=lambda rules, normal: max(0.75, normal + 0.1))
    sys.modules.update(
        torch=NS(cuda=NS(is_available=lambda: False), set_num_threads=noop, __version__="fixture"),
        scipy=NS(stats=None), numpy=NS(), e1=e1, run=backend,
        p36=NS(B=NS(sdir=directory, test_readout=readout, stage_textpool=noop),
               L=lib, FR="F-R20", FORBIDDEN=[], train_one=search,
               bctx=lambda ctx, budget: NS(budget=budget)),
    )
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments" / SCRIPTS[key]))
    runner = importlib.import_module(key)
    runner.HERE = out
    runner.check_out = lambda path: path == out
    runner.make_ctx = lambda cfg, path, device: NS(
        out=path, cfg=read(cfg) if isinstance(cfg, Path) else cfg, cache=None, c33=NS(cache=None))
    if key == "p41":
        # Use the real complete-seed reader without running statistical analyses.
        def collect(ctx, status):
            rows, seeds = runner.all_results(ctx)
            save(dict(status=status, seeds=seeds, runs=list(rows.values())), out / "summary.json")

        runner.stage_summary = collect
    elif key == "p43":
        summary = runner.stage_summary
        runner.stage_summary = lambda ctx, status: summary(ctx, status, None)
    return runner.main(["all", "--device", "cpu", "--out", str(out),
                        "--config", str(out / "fixture.json")])


if __name__ == "__main__":
    sys.exit(child(sys.argv[1], Path(sys.argv[2]), sys.argv[3]))


def prepare(key, out):
    out.mkdir()
    cfg = dict(seeds=[2, 3, 4], rules=dict(c2_min_cer=0.75, c2_min_gap=0.1))
    if key == "p41":
        cfg.update(old_seeds=[], arms=["T", "E"], budgets_min=["30"],
                   c2=dict(arm="E", budget="30"), block_start_max_hours=1)
    elif key == "p43":
        normal = {}
        for budget in ("30", "3"):
            for seed in cfg["seeds"]:
                run = name("E", budget, seed)
                folder = out / "normal" / run
                folder.mkdir(parents=True)
                normal[run] = str(folder)
                (folder / "result.json").write_text(json.dumps(dict(budget=budget, test_cer_final=0.5)))
        cfg.update(budgets_min=["30", "3"], stages=[
            dict(name="S" + b, budget=b, seeds=cfg["seeds"], stop_at_first_fail=b == "3")
            for b in ("30", "3")], sources=dict(normal_test=normal, old_normal_10min={}, old_deranged_test={}))
    else:
        cfg.update(arm="E", budget="all", steps=1, gpu_cap_hours=1, min_seeds_done_when=3,
                   sources=dict(normal_test_reused={}),
                   new_runs_in_order=[name("E", "all", s, ls) for s in cfg["seeds"] for ls in (False, True)])
    (out / "fixture.json").write_text(json.dumps(cfg), encoding="utf-8")


def launch(key, out, interrupt="none"):
    env = dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1")
    result = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), key,
                             str(out), interrupt], cwd=out, env=env, timeout=60)
    paused = interrupt != "none"
    assert result.returncode == (3 if paused else 0)
    assert not (out / "FAILED").exists()
    assert (out / "DONE").exists() == (not paused)
    assert (out / "summary.json").exists() == (not paused)


@pytest.mark.parametrize("key,interrupt", [
    ("p41", "E-b30-s3"),
    ("p43", "E-b3-s3-labelshuf"),
    ("p43", "fail"),
    ("p45", "E-ball-s3-labelshuf"),
])
def test_schedule_restart(tmp_path, key, interrupt):
    control, resumed = tmp_path / "control", tmp_path / "resumed"
    for out in (control, resumed):
        prepare(key, out)
    launch(key, control)
    launch(key, resumed, interrupt)
    if key == "p41":
        blocks = read(resumed / "blocks.json")
        assert {s: b["status"] for s, b in blocks.items()} == {"2": "done", "3": "started"}
    elif key == "p43":
        stages = read(resumed / "stages.json")
        assert stages["S30"]["status"] == "done"
        assert stages["S3"]["status"] == "started"
        seeds = stages["S3"]["seeds"]
        assert seeds["2"]["pass"] is True and "4" not in seeds
        if interrupt == "fail":
            assert seeds["3"] == {"status": "done", "pass": False}
        else:
            assert "3" not in seeds
    else:
        assert (resumed / "runs/E-ball-s3/DONE.json").exists()
        assert not (resumed / "runs" / interrupt / "DONE.json").exists()
    launch(key, resumed)
    calls = (resumed / "calls").read_text().splitlines()
    assert calls == (control / "calls").read_text().splitlines()
    assert len(calls) == len(set(calls)) == {"p41": 9, "p43": 5, "p45": 6}[key]
    expected, actual = [read(out / "summary.json") for out in (control, resumed)]
    for row in (expected, actual):
        row.pop("time", None)
        row.pop("gpu_hours", None)
    assert actual == expected
    assert actual["status"] == "done"
    if key == "p41":
        assert actual["seeds"] == [2, 3, 4]
        finished = read(resumed / "blocks.json")
        assert finished["2"] == blocks["2"]
        assert all(finished[s]["status"] == "done" for s in ("2", "3", "4"))
        # The interrupted block repeats its first readout. The completed block
        # must be skipped entirely, even if every search has a cached result.
        assert (resumed / "readouts").read_text().splitlines() == calls[:4] + calls[3:]
    elif key == "p43":
        assert (resumed / "readouts").read_text().splitlines() == calls
        assert actual["stages"]["S3"]["seeds"]["4"] == {"status": "not_needed"}
        assert actual["budget_status"]["3"] == "fail"
    else:
        assert actual["n_pass"] == actual["n_done"] == 3
        assert len(read(resumed / "gpu_clock.json")["launches"]) == 2
