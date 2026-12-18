"""Exercise both decoder CLIs across interpreter exits using generated data."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


def _worker(module, torch_path, *args):
    from contextlib import nullcontext
    from importlib import import_module

    sys.path.insert(0, torch_path)
    runner = import_module("fidetype.decoders." + module)
    runner.keep_awake = lambda: nullcontext(False)
    # Record actual batch losses separately from the runner's running means.
    model = runner.ConvCTC if module == "train" else runner.SentenceContextDecoder
    loss = model.loss
    out = Path(args[args.index("--run-dir") + 1])

    def observe(self, *a, **kwargs):
        result = loss(self, *a, **kwargs)
        if self.training:
            with (out / "batch_losses").open("a", encoding="utf-8") as stream:
                print(float(result["loss"].detach()), file=stream)
        return result

    model.loss = observe
    runner.main(list(args))


@pytest.fixture(scope="module", params=["train", "train_sentence"])
def restart(request, tmp_path_factory):
    module = request.param
    tmp_path = tmp_path_factory.mktemp(module)
    torch = pytest.importorskip("torch")
    from fidetype.decoders.synthetic import write_synthetic_cache

    cache = tmp_path / "v1"
    write_synthetic_cache(cache, n_subjects=2, blocks_per_subject=1, trials_per_block=8,
                          amplitude=3.0, seed=1)
    sentence = module == "train_sentence"
    model = dict(spatial_dim=8, conv_dim=16, conv_blocks=1, dropout=0.2)
    if sentence:
        model.update(conv_kernel=3, key_dim=16, trans_layers=1, trans_heads=2, trans_ffn=32,
                     input_dropout=0.1, lookahead_keys=0)
    else:
        model.update(model_dim=16, conformer_layers=1, conformer_heads=2, conformer_ffn=32,
                     conformer_kernel=5)
    config = tmp_path / "tiny.json"
    config.write_text(json.dumps({
        "run_name": "tiny", "runs_dir": str(tmp_path),
        "data": {"root": str(cache), "train_splits": ["train", "val", "test"],
                 "val_splits": ["val"], "batch_size": 4, "eval_batch_size": 8,
                 "augment": {} if sentence else None, "mmap_dir": str(tmp_path / "mm")},
        "model": model,
        "optim": {"epochs": 3, "warmup_steps": 2},
        "train": {"seed": 3, "device": "cpu", "torch_threads": 1, "bf16": False,
                  "log_every_steps": 1},
    }), encoding="utf-8")

    def leg(name, steps, resume=False):
        out = tmp_path / name
        env = dict(os.environ, FIDETYPE_BCI_DATA=str(tmp_path), HIP_VISIBLE_DEVICES="-1",
                   CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                   OPENBLAS_NUM_THREADS="1", RAYON_NUM_THREADS="1")
        subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), module,
                        str(Path(torch.__file__).resolve().parents[1]), "--run-dir", str(out),
                        "--max-steps", str(steps), *(["--resume"] if resume else ["--config", str(config)])],
                       check=True, cwd=tmp_path, env=env, timeout=90)
        if resume:
            log = (out / "train.log").read_text(encoding="utf-8")
            assert f"resumed from {out / 'latest.pt'} at epoch 0 step 1" in log
        saved = torch.load(out / "latest.pt", map_location="cpu", weights_only=False)
        assert saved["state"]["global_step"] == steps
        metrics = (out / "metrics.jsonl").read_text(encoding="utf-8").splitlines()
        trace = [(r["step"], r["loss"]) for r in map(json.loads, metrics) if r["type"] == "train"]
        assert [step for step, _ in trace] == list(range(1, steps + 1))
        assert len((out / "batch_losses").read_text().splitlines()) == steps
        return saved, trace

    control, trace = leg("control", 3)
    _, partial = leg("split", 1)
    assert partial == trace[:1]
    resumed, actual = leg("split", 3, resume=True)
    assert (tmp_path / "control/batch_losses").read_bytes() == (tmp_path / "split/batch_losses").read_bytes()
    return control, resumed, trace, actual


def test_decoder_cli_restart(restart):
    import numpy as np
    import torch

    control, resumed, _, _ = restart
    for key in ("model", "optimizer", "scheduler"):
        torch.testing.assert_close(resumed[key], control[key], rtol=0, atol=0)

    def state(saved):
        return {k: v for k, v in saved["state"].items() if k != "active_s"}

    assert state(resumed) == state(control)
    assert resumed["rng"]["python"] == control["rng"]["python"]
    np.testing.assert_equal(resumed["rng"]["numpy"], control["rng"]["numpy"])
    assert torch.equal(resumed["rng"]["torch"], control["rng"]["torch"])


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="Mid-epoch resume resets the running loss sum and count")
def test_decoder_running_means_survive_restart(restart):
    _, _, trace, actual = restart
    assert actual == trace


if __name__ == "__main__":
    _worker(*sys.argv[1:])
