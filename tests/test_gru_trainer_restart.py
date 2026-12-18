"""Exercise GRU trainers' clean stops and lookahead's mid-epoch restart.

Each child calls the trainer's main with its real batch scheduler, checkpoint
publication and stop logic. JSON counters replace torch serialization and
training. This checks orchestration only. T12 restarts a partial epoch by
design, so only the lookahead runner is tested at a partial batch cursor.
"""

import importlib.util
from itertools import count
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch

if __name__ != "__main__":
    import pytest


RUNNERS = {
    "t12": "2026-11-13-confirmatory-t12/train_decoder.py",
    "t12v2": "2026-11-13-confirmatory-t12-v2/train_decoder.py",
    "lookahead": "2026-11-13-m4-01-02-lookahead/train.py",
}


def read(path):
    return json.loads(path.read_bytes())


def child(key, out, leg):
    import numpy as np

    script = Path(__file__).resolve().parents[1] / "experiments" / RUNNERS[key]
    cfg = dict(seed=5 if key == "lookahead" else 17, batch=1, max_epochs=3, warmup_steps=2, patience=5,
               lr=0.1, weight_decay=0, checkpoint_minutes=10, n_in=1,
               hidden=1, gru_layers=1, dropout=0, patch=14, stride=4,
               smooth_sd_bins=1, max_batch_bins=200, eval_lookahead_bins=[0, 5])
    items = [(0, np.zeros((n, 1)), [1]) for n in (20, 24)]
    model, opt = MagicMock(), MagicMock()
    model.to.return_value = model
    model_state = {"batches": []}
    opt_state = {"updates": 0}
    model.state_dict.side_effect = lambda: model_state
    model.load_state_dict.side_effect = model_state.update
    opt.state_dict.side_effect = lambda: opt_state
    opt.load_state_dict.side_effect = opt_state.update
    opt.param_groups = [{}]

    def step():
        opt_state["updates"] += 1
        args = model.call_args.args
        lookahead = args[2] if key == "lookahead" else None
        model_state["batches"].append([args[0], lookahead, opt.param_groups[0]["lr"]])
        with (out / "updates").open("a", encoding="utf-8") as stream:
            print(opt_state["updates"], file=stream)
        if leg == "stop" and opt_state["updates"] == 1:
            (out / "stop").touch()

    opt.step.side_effect = step
    torch = MagicMock()
    torch.nn.Module = object
    torch.cuda.is_available.return_value = False
    torch.optim.AdamW.return_value = opt
    torch.save.side_effect = lambda obj, path: path.write_text(json.dumps(obj), encoding="utf-8")
    torch.load.side_effect = lambda path, **kwargs: read(path)
    sys.modules.update({"torch": torch, "torch.nn": torch.nn,
                        "torch.nn.functional": torch.nn.functional,
                        "fidetype.utils.power": NS(set_keep_awake=lambda _: None)})
    sys.argv = [str(script)]
    if key == "lookahead":
        sys.argv += ["--which", "shared"]
        sys.modules["t15"] = NS(
            RUNS=out.parent, LA_BINS=[0, 5], set_threads=lambda _: None,
            below_normal_priority=lambda: None, sessions=lambda: ["fixture"],
            load_part=lambda part, limit: items, model_config=lambda n: NS(to_dict=dict),
            CONFIG=dict(train=cfg, runs={"shared": dict(run=out.name, lookahead_bins="sample")}),
        )
        sys.modules["fidetype.decoders.lookahead_gru"] = NS(build_torch_model=lambda cfg: model)
    elif key == "t12v2":
        # On restart the on-disk decoder config must override these defaults.
        if leg == "resume":
            cfg["max_epochs"] = 1
        sys.argv += ["--run", out.name]
    if leg == "resume":
        sys.argv.append("--resume")
    config = dict(decoder=cfg, derived_dir=str(out / "unused"),
                  runs_root=str(out.parent), run_dir=str(out))
    spec = importlib.util.spec_from_file_location("trainer", script)
    runner = importlib.util.module_from_spec(spec)
    original_read = Path.read_text

    def read_config(path, *args, **kwargs):
        if path == script.with_name("config.json"):
            return json.dumps(config)
        return original_read(path, *args, **kwargs)

    with patch.object(Path, "read_text", read_config):
        spec.loader.exec_module(runner)
    # Advance a synthetic clock only on the interrupted leg. Stop immediately
    # after the real publication helper has replaced latest.pt.
    ticks = count(step=601 if leg == "interrupt" else 0)
    runner.time = NS(time=lambda: next(ticks), strftime=lambda fmt: "fixture")
    if leg == "interrupt":
        publish = runner.save_checkpoint

        def interrupt(payload, target):
            publish(payload, target)
            if target == out / "latest.pt":
                raise SystemExit(73)

        runner.save_checkpoint = interrupt
    runner.load_parts = lambda parts: (["fixture"], {part: items for part in parts})
    runner.GRUDecoder = lambda *args: model
    runner.collate = lambda batch, *args: (batch[0][1].shape[0], 0, 1, 1, 1)
    runner.evaluate = lambda *args: {"loss": 1.0, "per": 0.5}
    runner.main()


def launch(key, out, leg):
    proc = subprocess.run(
        [sys.executable, "-I", "-B", str(Path(__file__).resolve()), key, str(out), leg],
        cwd=out.parent, timeout=60,
        env=dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1",
                 OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1"),
    )
    assert proc.returncode == (73 if leg == "interrupt" else 0)


if __name__ == "__main__":
    child(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
else:
    @pytest.mark.parametrize("key,leg", [(k, "stop") for k in RUNNERS] + [("lookahead", "interrupt")])
    def test_trainer_restart(tmp_path, key, leg):
        full, resumed = tmp_path / "full", tmp_path / "resumed"
        launch(key, full, "control")
        first_epoch = read(full / "best.pt")["model"]["batches"]
        if leg == "interrupt":
            # Skipping a completed batch must still consume its lookahead draw.
            # Equal draws would hide an RNG cursor regression on the next batch.
            assert first_epoch[0][1] != first_epoch[1][1]
        launch(key, resumed, leg)
        ck = read(resumed / "latest.pt")
        if leg == "stop":
            assert read(resumed / "status.json")["status"] == "stopped"
            assert ck["state"]["epoch"] == 1
            (resumed / "stop").unlink()
            updates = 2
        else:
            assert ck["state"]["epoch"] == 0 and ck["state"]["batch_in_epoch"] == 1
            assert not (resumed / "metrics.jsonl").exists()
            updates = 1
        assert ck["state"]["step"] == ck["opt"]["updates"] == updates
        assert ck["model"]["batches"] == first_epoch[:updates]
        launch(key, resumed, "resume")
        for name in ("best.pt", "latest.pt", "status.json", "metrics.jsonl", "updates"):
            assert (resumed / name).read_bytes() == (full / name).read_bytes(), name
        assert (resumed / "updates").read_text().splitlines() == list("123456")
        final = read(resumed / "status.json")
        assert (final["status"], final["epoch"], final["step"]) == ("done", 3, 6)
        assert (final["best_epoch"], final["bad"]) == (1, 2)
