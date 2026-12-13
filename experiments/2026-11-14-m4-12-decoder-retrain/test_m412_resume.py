"""Fresh-process regression for the standalone M4-12 trainer on generated trials."""

import hashlib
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
HERE = Path(__file__).resolve().parent


def train_child(root, suffix, resume, interrupt):
    sys.path.insert(0, str(root))
    import t15
    from torch.optim.optimizer import register_optimizer_step_pre_hook
    from fidetype.utils import torch_save

    assert Path(t15.__file__).resolve() == root / "t15.py"
    assert t15.RUNS == root / "runs" and t15.DERIVED == root / "inputs"
    assert not torch.cuda.is_available()
    run = t15.RUNS / ("m4-12-shared-" + suffix)
    script = root / "train.py"
    sys.argv = [str(script), "--which", "shared", "--run-suffix=-" + suffix,
                "--steps", "4", "--eval-every", "2"]
    if resume:
        sys.argv.append("--resume")

    def record_update(opt, args, kwargs):
        counts = {int(state["step"]) for state in opt.state.values()}
        assert len(counts) <= 1
        if counts == {2}:
            torch.save({"parameters": [p.detach() for g in opt.param_groups for p in g["params"]],
                        "optimizer": opt.state_dict()}, run / "before-third.pt")
        with (run / "updates.txt").open("a") as log:
            print(counts.pop() + 1 if counts else 1, file=log)

    torch.set_num_threads(1)
    t15.set_threads(1)
    save = torch_save.save_checkpoint

    def save_and_interrupt(payload, target):
        save(payload, target)
        if target.name == "latest.pt" and payload["state"]["step"] == interrupt:
            os._exit(73)

    with (patch.object(torch, "set_num_threads"), patch.object(t15, "set_threads"),
          patch.object(torch_save, "save_checkpoint", save_and_interrupt),
          register_optimizer_step_pre_hook(record_update)):
        runpy.run_path(str(script), run_name="__main__")


def launch(root, suffix, resume=False, interrupt=None, exitcode=0):
    process = multiprocessing.get_context("spawn").Process(target=train_child, args=(root, suffix, resume, interrupt))
    with patch.dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1"):
        process.start()
    process.join(60)
    if process.is_alive():
        process.kill()
        process.join()
        pytest.fail("M4-12 runner timed out")
    assert process.exitcode == (73 if interrupt else exitcode)


def checkpoint(run, name="latest.pt"):
    # The child wrote this checkpoint under the generated fixture directory.
    return torch.load(run / name, map_location="cpu", weights_only=False)


@pytest.fixture(scope="module", params=["deterministic", "stochastic"])
def runs(request, tmp_path_factory):
    root = tmp_path_factory.mktemp("m412-" + request.param)
    for name in ("train.py", "t15.py"):
        shutil.copyfile(HERE / name, root / name)
    cfg = json.loads((HERE / "config.json").read_text())
    for key in ("archive", "extract_dir", "own_derived_dir", "cmudict"):
        cfg[key] = str(root / key)
    inputs = root / "inputs"
    inputs.mkdir()
    cfg.update(derived_dir=str(inputs), runs_root=str(root / "runs"))
    cfg["model"].update(hidden=8, layers=2, la_proj=4)
    cfg["train"].update(batch=2, warmup_steps=1, checkpoint_minutes=0, log_every=4)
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
                arrays[f"{part}_X{i}"] = rng.standard_normal((40 + i, 512)).astype(np.float16)
                arrays[f"{part}_ph{i}"] = np.array([2 + i, 3 + i], dtype=np.int64)
        np.savez(inputs / (day + ".npz"), **arrays)

    control = root / "runs/m4-12-shared-control"
    resumed = root / "runs/m4-12-shared-resumed"
    launch(root, "control")
    resumed.mkdir()
    (resumed / "stop").touch()  # The CLI honors this at the first validation.
    launch(root, "resumed")
    status = json.loads((resumed / "status.json").read_text())
    assert (status["status"], status["step"], status["epoch"], status["batch_in_epoch"]) == ("stopped", 2, 0, 2)
    paused = checkpoint(resumed)
    assert {int(v["step"]) for v in paused["opt"]["state"].values()} == {2}
    (resumed / "stop").unlink()
    legacy = root / "runs/m4-12-shared-legacy"
    shutil.copytree(resumed, legacy)
    assert set(paused.pop("torch_rng")) == {"cpu"}
    paused.pop("validation")
    paused.pop("loss_window")
    torch.save(paused, legacy / "latest.pt")
    launch(root, "resumed", resume=True)
    return control, resumed, legacy


def assert_progress(run):
    status = json.loads((run / "status.json").read_text())
    assert (status["status"], status["step"], status["epoch"], status["batch_in_epoch"]) == ("done", 4, 1, 1)
    assert (run / "updates.txt").read_text().splitlines() == ["1", "2", "3", "4"]
    assert [json.loads(line)["step"] for line in (run / "metrics.jsonl").read_text().splitlines()] == [2, 4]
    assert {int(v["step"]) for v in checkpoint(run)["opt"]["state"].values()} == {4}


def test_resume_matches_uninterrupted(runs):
    control, resumed, _ = runs
    for run in (control, resumed):
        assert_progress(run)
    torch.testing.assert_close(checkpoint(resumed, "before-third.pt"), checkpoint(control, "before-third.pt"),
                               rtol=0, atol=0)
    actual, expected = (checkpoint(run) for run in (resumed, control))
    for ck in (actual, expected):
        del ck["state"]["train_sec"]
        record, _ = ck.pop("validation")
        for key in ("eval_sec", "train_hours"):
            del record[key]
        ck["record"] = record
    for key in ("model", "opt", "torch_rng"):
        torch.testing.assert_close(actual.pop(key), expected.pop(key), rtol=0, atol=0)
    assert actual == expected


def test_old_checkpoint_resumes(runs):
    control, _, legacy = runs
    history = legacy / "metrics.jsonl"
    prefix = history.read_bytes()
    with history.open("ab") as stream:
        stream.write(b'{"step":4}\n')
    launch(legacy.parents[1], "legacy", resume=True, exitcode=1)
    assert checkpoint(legacy)["state"]["step"] == 2
    assert history.read_bytes() == prefix + b'{"step":4}\n'
    history.write_bytes(prefix)
    launch(legacy.parents[1], "legacy", resume=True)
    assert_progress(legacy)
    torch.testing.assert_close(checkpoint(legacy, "before-third.pt"), checkpoint(control, "before-third.pt"),
                               rtol=0, atol=0)


def test_interrupted_validation_publication(runs):
    control, _, _ = runs
    root = control.parents[1]
    run = root / "runs/m4-12-shared-interrupted"
    launch(root, "interrupted", interrupt=2)
    assert checkpoint(run)["state"]["step"] == 2
    assert not (run / "best.pt").exists()
    (run / "metrics.jsonl").write_bytes(b'{"step":')  # Simulate an incomplete row.
    (run / "stop").touch()
    launch(root, "interrupted", resume=True)
    assert checkpoint(run, "best.pt")["step"] == 2
    history = run / "metrics.jsonl"
    prefix = history.read_bytes()
    assert json.loads(prefix)["step"] == 2
    (run / "stop").unlink()
    launch(root, "interrupted", resume=True, interrupt=4)
    assert history.read_bytes() == prefix
    with history.open("ab") as stream:
        stream.write(b'{"step": 4')
    launch(root, "interrupted", resume=True)
    assert history.read_bytes().startswith(prefix)
    assert_progress(run)
    for name in ("latest.pt", "best.pt"):
        torch.testing.assert_close(checkpoint(run, name)["model"], checkpoint(control, name)["model"], rtol=0, atol=0)


def test_stale_checkpoint_preserves_history_and_best(runs):
    control, _, _ = runs
    root = control.parents[1]
    run = root / "runs/m4-12-shared-stale"
    launch(root, "stale", interrupt=2)
    paused = checkpoint(run)
    assert paused["state"]["best_step"] == 2
    record, offset = paused["validation"]
    assert offset == 0
    row = (json.dumps(record) + os.linesep).encode()
    history = run / "metrics.jsonl"
    best = run / "best.pt"
    best.write_bytes(b"later best")
    for conflict in (b'{"step": 9', row + b'{"step": 4}\n'):
        history.write_bytes(conflict)
        launch(root, "stale", resume=True, exitcode=1)
        assert history.read_bytes() == conflict
        assert best.read_bytes() == b"later best"
    shutil.copyfile(control / "latest.pt", run / "latest.pt")
    assert checkpoint(run)["validation"][1] > 0
    history.unlink()
    launch(root, "stale", resume=True, exitcode=1)
    assert not history.exists()
    assert best.read_bytes() == b"later best"


def test_periodic_resume_preserves_loss_and_rejects_newer_history(runs):
    control, _, _ = runs
    root = control.parents[1]
    run = root / "runs/m4-12-shared-periodic"
    launch(root, "periodic", interrupt=1)
    first = (run / "latest.pt").read_bytes()
    paused = checkpoint(run)
    assert paused["validation"] is None
    assert paused["loss_window"][1] == 1
    launch(root, "periodic", resume=True)
    assert_progress(run)

    def logged_loss(directory):
        lines = (directory / "train.log").read_text().splitlines()
        records = [json.loads(line.split(" ", 2)[2]) for line in lines if '"train_loss":' in line]
        return [(record["step"], record["train_loss"]) for record in records]

    expected = logged_loss(control)
    assert len(expected) == 1 and expected[0][0] == 4
    assert logged_loss(run) == expected
    assert checkpoint(run)["loss_window"] == (0.0, 0)

    def file_hashes():
        return {p.name: hashlib.sha256(p.read_bytes()).digest() for p in run.iterdir()}

    (run / "latest.pt").write_bytes(first)
    before = file_hashes()
    launch(root, "periodic", resume=True, exitcode=1)
    assert file_hashes() == before
