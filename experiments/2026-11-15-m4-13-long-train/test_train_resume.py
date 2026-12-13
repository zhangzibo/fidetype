"""Standalone M4-13 stop-file and --resume regression on generated CPU trials."""

import json
import multiprocessing
import os
from pathlib import Path
import runpy
import shutil
import sys
from unittest.mock import patch

import numpy as np
import pytest
torch = pytest.importorskip("torch")
from torch.optim.optimizer import register_optimizer_step_post_hook, register_optimizer_step_pre_hook


HERE = Path(__file__).resolve().parent


def train_child(script, run, resume, stop):
    sys.path.insert(0, str(script.parent))
    import t15

    assert t15.RUNS == run.parent
    assert t15.DERIVED == script.parent / "inputs"
    assert not torch.cuda.is_available()
    torch.set_num_threads(1)
    t15.set_threads(1)
    sys.argv = [str(script), "--which", "dedicated_0", "--run-suffix=" + run.name.removeprefix("m4-13-long0"),
                "--steps", "4", "--batch", "2"]
    if resume:
        sys.argv.append("--resume")

    def before_step(opt, args, kwargs):
        # The third gradient has been calculated, but the second update is still live.
        if opt.state and {int(v["step"]) for v in opt.state.values()} == {2}:
            torch.save({"params": [p.detach() for g in opt.param_groups for p in g["params"]],
                        "optimizer": opt.state_dict()}, run / "before-third.pt")

    def after_step(opt, args, kwargs):
        step, = {int(v["step"]) for v in opt.state.values()}
        with (run / "observed-steps.txt").open("a") as f:
            print(step, file=f)
        if stop and step == 2:
            (run / "stop").touch()

    # train.py sets four threads at import. Keep its numerical code and CLI intact.
    with (patch.object(t15, "set_threads"), patch.object(torch, "set_num_threads"),
          register_optimizer_step_pre_hook(before_step), register_optimizer_step_post_hook(after_step)):
        runpy.run_path(str(script), run_name="__main__")


def launch(script, run, *, stop=False, resume=False):
    child = multiprocessing.get_context("spawn").Process(target=train_child, args=(script, run, resume, stop))
    with patch.dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1"):
        child.start()
    child.join(60)
    if child.is_alive():
        child.kill()
        child.join()
        pytest.fail("M4-13 child timed out")
    assert child.exitcode == 0


def load(run, name):
    # Only files created by the child processes under this test's tmp_path.
    return torch.load(run / name, weights_only=False, map_location="cpu")


def steps(run):
    return list(map(int, (run / "observed-steps.txt").read_text().splitlines()))


@pytest.fixture(scope="module", params=["deterministic", "stochastic"])
def trajectories(tmp_path_factory, request):
    root = tmp_path_factory.mktemp("m413-" + request.param)
    for name in ("train.py", "t15.py"):
        shutil.copyfile(HERE / name, root / name)
    inputs = root / "inputs"
    inputs.mkdir()
    cfg = json.loads((HERE / "config.json").read_text())
    cfg.update(derived_dir=str(inputs), own_derived_dir=str(root / "m4-13"), runs_root=str(root / "runs"))
    cfg["model"].update(hidden=8, layers=2, la_proj=4)
    cfg["train"].update(eval_fraction=0.5, warmup_steps=1, log_every=1)
    if request.param == "deterministic":
        cfg["model"]["dropout"] = 0
        cfg["train"].update(input_dropout=0, white_noise_sd=0, offset_sd=0)
    (root / "config.json").write_text(json.dumps(cfg))
    (inputs / "sessions.json").write_text(json.dumps(["day0", "day1"]))
    rng = np.random.default_rng(27)
    for day in ("day0", "day1"):
        arrays = {}
        for part, n in (("train", 3), ("val_select", 1)):
            arrays[part + "_n"] = n
            arrays[part + "_known"] = np.ones(n, bool)
            for i in range(n):
                arrays[f"{part}_X{i}"] = rng.standard_normal((38 + i, 512)).astype(np.float16)
                arrays[f"{part}_ph{i}"] = np.array([2 + i, 3 + i], np.int64)
        np.savez(inputs / (day + ".npz"), **arrays)

    script = root / "train.py"
    control = root / "runs" / "m4-13-long0-control"
    resumed = root / "runs" / "m4-13-long0-resumed"
    launch(script, control)
    launch(script, resumed, stop=True)
    status = json.loads((resumed / "status.json").read_text())
    assert (status["status"], status["step"], steps(resumed)) == ("stopped", 2, [1, 2])
    paused = load(resumed, "latest.pt")
    assert paused["state"]["step"] == 2 and paused["model"]
    assert {int(v["step"]) for v in paused["opt"]["state"].values()} == {2}
    (resumed / "stop").unlink()
    launch(script, resumed, resume=True)
    return request.param, control, resumed


def test_fresh_process_restores_and_continues(trajectories):
    recipe, control, resumed = trajectories
    torch.testing.assert_close(load(resumed, "before-third.pt"), load(control, "before-third.pt"), rtol=0, atol=0)
    for run in (control, resumed):
        status = json.loads((run / "status.json").read_text())
        assert (status["status"], status["step"], steps(run)) == ("done", 4, [1, 2, 3, 4])
        assert [json.loads(line)["step"] for line in (run / "metrics.jsonl").read_text().splitlines()] == [2, 4]
        assert {int(v["step"]) for v in load(run, "latest.pt")["opt"]["state"].values()} == {4}


def test_final_checkpoint_matches_control(trajectories, request):
    recipe, control, resumed = trajectories
    full, actual = [load(run, "latest.pt") for run in (control, resumed)]
    if recipe == "stochastic":
        request.node.add_marker(pytest.mark.xfail(strict=True, raises=AssertionError,
                                reason="M4-13 checkpoints omit the Torch RNG state for noise and dropout"))
    for ck in (actual, full):
        del ck["state"]["train_sec"]  # Wall time differs between processes.
    for key in ("model", "opt"):
        torch.testing.assert_close(actual.pop(key), full.pop(key), rtol=0, atol=0)
    assert actual == full
    best, expected = [load(run, "best.pt") for run in (resumed, control)]
    torch.testing.assert_close(best.pop("model"), expected.pop("model"), rtol=0, atol=0)
    assert best == expected
