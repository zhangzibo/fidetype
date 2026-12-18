"""Fresh-process E1 adaptation recovery through run.py grid.

Generated cache, simulated tensor operations and JSON state replace numerical
training. The runner owns scheduling, checkpoint I/O, selection and completion.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace as NS
from unittest.mock import MagicMock

if __name__ != "__main__":
    import pytest


RUNNER = Path(__file__).resolve().parents[1] / "experiments/2026-11-19-p15-08-e1-cross-body"
RUNS = ("T-b3-s7", "E-b3-s7", "E-b3-s7-labelshuf")


def read(path):
    return json.loads(path.read_bytes())


def prepare(out):
    import numpy as np

    cache = out / "willett"
    cache.mkdir(parents=True)
    (out / "text").mkdir()

    def write(path, obj):
        path.write_text(json.dumps(obj), encoding="utf-8")

    write(out / "text/final.pt", {"model": {"arm": "T"}})
    write(out / "source.pt", {"model": {"arm": "E"}})
    write(out / "config.json", dict(
        trunk=dict(dilations=[1]), text_pretrain={}, e_checkpoint=str(out / "source.pt"),
        finetune=dict(steps={"3": 6}, val_every=2, warmup=2, max_frames=8),
        salt="fixture", seeds=[7], budgets_min=["3"], arms=["T", "E"],
        c2=dict(arm="E", budget="3", seed=7),
    ))
    write(cache / "meta.json", [
        dict(ok=True, session=0, trial=i, row=i, n_write=4, text=letter)
        for i, letter in enumerate("abcdef")
    ])
    write(cache / "splits.json", dict(pool=[0, 1, 2, 3], val=[4], test=[5]))
    np.savez(cache / "norm.npz", mean=np.zeros((1, 1)), std=np.ones((1, 1)))
    np.savez(cache / "sess0.npz", x=np.repeat(np.arange(6), 4)[:, None], off=np.arange(0, 25, 4))


def child(out, stop_after, skip_attempt):
    # Install stand-ins only in the child, before importing either runner module.
    torch = MagicMock(__version__="fixture")
    torch.nn.Module = object
    torch.cuda.is_available.return_value = False
    torch.no_grad.return_value = lambda fn: fn
    # One-based loss attempt within this process. Zero keeps all losses finite.
    torch.isfinite.side_effect = lambda loss: torch.isfinite.call_count != skip_attempt
    torch.from_numpy.side_effect = lambda array: NS(to=lambda device: array)
    torch.Generator.return_value.manual_seed.side_effect = lambda seed: seed

    def save(obj, path):
        assert out in path.parents
        path.write_text(json.dumps(obj), encoding="utf-8")

    def load(path, *, map_location, weights_only):
        assert out in path.parents and map_location == "cpu" and weights_only
        return read(path)

    torch.save.side_effect = save
    torch.load.side_effect = load
    sys.modules.update({"torch": torch, "torch.nn": torch.nn,
                        "torch.nn.functional": torch.nn.functional,
                        "emgdec": NS(greedy=None, levenshtein=None)})
    sys.path.insert(0, str(RUNNER))
    import run as runner

    assert Path(runner.__file__).resolve() == RUNNER / "run.py"
    e1 = runner.e1
    runner.keep_awake = lambda on: None
    runner.time = NS(time=lambda: 0, strftime=lambda fmt: "fixture")
    updates = 0

    def model_factory(*args):
        model = MagicMock()
        model.to.return_value = model
        model.normalise.side_effect = lambda x, sess: x
        state = {"history": []}
        model.state_dict.side_effect = lambda: state
        model.load_state_dict.side_effect = state.update
        return model

    def optimizer(model, wd, lr):
        opt = MagicMock()
        opt.param_groups = [{}]
        state = {"updates": 0}
        opt.state_dict.side_effect = lambda: state
        opt.load_state_dict.side_effect = state.update

        def step():
            nonlocal updates
            state["updates"] += 1
            batch, seed = model.call_args.args[0]
            targets = torch.nn.functional.ctc_loss.call_args.args[1]
            trace = [batch, targets.tolist(), seed, torch.manual_seed.call_args.args[0],
                     opt.param_groups[0]["lr"]]
            model.state_dict()["history"].append(trace)
            updates += 1
            with (out / "updates.jsonl").open("a", encoding="utf-8") as file:
                print(json.dumps([model.state_dict()["arm"], state["updates"], trace]), file=file)
            if updates == stop_after:
                (out / "stop").touch()

        opt.step.side_effect = step
        return opt

    def evaluate(ctx, model, store, indices, keep_text=False):
        # Step two must remain best even when the process restarts later.
        n = len(model.state_dict()["history"])
        assert indices in ([4], [5])
        errors = int(n != 2)
        return dict(cer=float(errors), edits=[errors], ref=[1], hyp=["x"])

    e1.XBody = model_factory
    e1.load_trunk = lambda model, source: model.state_dict().update(source)
    e1.augment_w = lambda x, lengths, cfg, gen: (x[:, 0, 0].astype(int).tolist(), gen)
    runner.make_optim = optimizer
    runner.eval_set = evaluate
    return runner.main(["grid", "--device", "cpu", "--out", str(out),
                        "--config", str(out / "config.json")])


def launch(out, stop_after=0, *, skip_attempt=0):
    proc = subprocess.run(
        [sys.executable, "-I", "-B", str(Path(__file__).resolve()), str(out),
         str(stop_after), str(skip_attempt)],
        cwd=out, timeout=60,
        env=dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1",
                 OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1"),
    )
    assert proc.returncode == (3 if stop_after else 0)


class LostSkippedCount(AssertionError):
    """Only the known counter mismatch may fail under the pinned trainer."""


if __name__ == "__main__":
    sys.exit(child(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])))
else:
    @pytest.mark.parametrize("legacy", [
        pytest.param(True, id="legacy-checkpoint-skip-after-restart"),
        pytest.param(False, id="skip-before-stop", marks=pytest.mark.xfail(
            raises=LostSkippedCount, strict=True,
            reason="F3 and P15-45 require the unchanged E1 train_run, which loses pre-stop skips")),
    ])
    def test_skipped_loss_restart(tmp_path, legacy):
        full, resumed = tmp_path / "full", tmp_path / "resumed"
        for out in (full, resumed):
            prepare(out)
        # In both cases the split run stops after three attempts. A nonfinite loss advances
        # the scheduler but does not invoke the simulated optimizer.
        launch(full, skip_attempt=4 if legacy else 1)
        launch(resumed, 3 if legacy else 2, skip_attempt=0 if legacy else 1)
        active = resumed / "runs" / RUNS[0]
        latest = active / "latest.pt"
        checkpoint = read(latest)
        assert checkpoint["step"] == 3
        assert checkpoint["opt"]["updates"] == (3 if legacy else 2)
        assert not (active / "DONE.json").exists()
        if legacy:
            # Omit the field even after a future writer starts saving it.
            assert checkpoint.pop("skipped", 0) == 0
            latest.write_text(json.dumps(checkpoint), encoding="utf-8")
        (resumed / "stop").unlink()
        launch(resumed, skip_attempt=1 if legacy else 0)
        assert not latest.exists()
        assert (resumed / "updates.jsonl").read_bytes() == (full / "updates.jsonl").read_bytes()
        assert len((full / "updates.jsonl").read_bytes().splitlines()) == 17
        for name in RUNS:
            folder = resumed / "runs" / name
            baseline = full / "runs" / name
            for file in ("best.pt", "final.pt", "metrics.jsonl", "DONE.json"):
                assert (folder / file).read_bytes() == (baseline / file).read_bytes()
            if name != RUNS[0]:
                assert read(folder / "result.json") == read(baseline / "result.json")
                assert read(folder / "result.json")["skipped"] == 0
        expected = read(full / "runs" / RUNS[0] / "result.json")
        actual = read(active / "result.json")
        assert expected["skipped"] == 1
        if not legacy and "skipped" not in checkpoint and actual == dict(expected, skipped=0):
            raise LostSkippedCount("One skipped loss before stop, zero reported on resume")
        assert actual == expected

    @pytest.mark.parametrize("index,step", [(0, 1), (1, 3), (2, 3), (2, 6)])
    def test_adaptation_restart(tmp_path, index, step):
        full, resumed = tmp_path / "full", tmp_path / "resumed"
        for out in (full, resumed):
            prepare(out)
        launch(full)
        cut = index * 6 + step
        launch(resumed, cut)
        control = (full / "updates.jsonl").read_bytes().splitlines()
        assert (resumed / "updates.jsonl").read_bytes().splitlines() == control[:cut]
        active = resumed / "runs" / RUNS[index]
        checkpoint = read(active / "latest.pt")
        assert checkpoint["step"] == checkpoint["opt"]["updates"] == step
        assert checkpoint["model"]["history"] == [json.loads(x)[2] for x in control[index * 6:cut]]
        assert checkpoint["best_step"] == (-1 if step < 2 else 2)
        assert checkpoint["best_cer"] == (float("inf") if step < 2 else 0)
        assert (active / "best.pt").exists() == (step >= 2)
        assert not any((active / f).exists() for f in ("final.pt", "result.json", "DONE.json"))
        for i, name in enumerate(RUNS):
            folder = resumed / "runs" / name
            assert folder.exists() == (i <= index)
            assert (folder / "DONE.json").exists() == (i < index)

        (resumed / "stop").unlink()
        launch(resumed)
        assert (resumed / "updates.jsonl").read_bytes() == (full / "updates.jsonl").read_bytes()
        log = (resumed / "run.log").read_text(encoding="utf-8")
        assert log.count("resume at step") == 1
        assert f"[{RUNS[index]}] resume at step {step} " in log
        assert len(control) == 18
        for i, name in enumerate(RUNS):
            folder = resumed / "runs" / name
            assert not (folder / "latest.pt").exists()
            for file in ("best.pt", "final.pt", "metrics.jsonl", "result.json",
                         "examples_local.json", "licence.json", "DONE.json"):
                assert (folder / file).read_bytes() == (full / "runs" / name / file).read_bytes()
            result = read(folder / "result.json")
            assert result["run"] == name and result["steps"] == 6
            assert result["best_val_step"] == 2 and result["best_val_cer"] == 0
            assert result["test_cer_final"] == 1 and result["test_cer_bestval"] == 0
            metrics = (folder / "metrics.jsonl").read_bytes().splitlines()
            assert [json.loads(x)["step"] for x in metrics] == [2, 4, 6]
            rows = [json.loads(x) for x in control[i * 6:(i + 1) * 6]]
            assert [row[:2] for row in rows] == [[name[0], n] for n in range(1, 7)]
            history = [row[2] for row in rows]
            assert read(folder / "final.pt")["model"]["history"] == history
            assert read(folder / "best.pt")["model"]["history"] == history[:2]
            for batch, targets, *_ in history:
                # Vocabulary starts at ASCII space with blank at index zero.
                assert len(batch) == len(targets) == 2
                assert all((target == item + 66) == (i != 2) for item, target in zip(batch, targets))
