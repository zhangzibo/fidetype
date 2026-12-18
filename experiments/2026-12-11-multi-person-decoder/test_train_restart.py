"""One generated L cell through MPD's dry entry, with a process boundary at pause."""

import importlib.util
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest


HERE = Path(__file__).resolve().parent
UNIT = "L-6-s1"
STEPS = 5
PAUSE = 2


def child(out, phase, torch_root):
    sys.path.insert(0, torch_root)
    import torch

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    # M4-13 requests four threads on import. Keep its actual collate and
    # patch_model functions, without changing priority or the CPU budget.
    sys.path.insert(0, str(HERE.parent / "2026-11-15-m4-13-long-train"))
    import t15

    with patch.object(t15, "set_threads"), patch.object(t15, "below_normal_priority"), \
            patch.object(torch, "set_num_threads"):
        tiny = runpy.run_path(str(HERE / "test_mpd.py"))
    mpd = tiny["mpd"]
    assert torch.get_num_threads() == 1
    mpd.time = SimpleNamespace(time=lambda: 0., strftime=lambda fmt: "generated")
    mpd.CFG["out"] = str(out / "unused")
    mpd.hash_checks = lambda dry: {}
    mpd.input_checks = lambda ctx: []
    stop_requested = mpd.Ctx.stop_requested
    observed = []

    def context(out, dev, log, dry, clock):
        assert dry and dev == "cpu"
        ctx = tiny["fake_ctx"](out, PAUSE if phase == "pause" else None)
        ctx.stop_requested = lambda: stop_requested(ctx)
        ctx.ck_min = 999  # Only the pause request should write latest.pt.
        pause_hook = ctx.stop_hook

        def observe(folder, step):
            observed.append(step)
            if pause_hook:
                pause_hook(folder, step)

        ctx.stop_hook = observe
        ctx.dry, ctx.clock, ctx.log, ctx.results = dry, clock, log, out / "results"
        ctx.ks, ctx.n_calib, ctx.steps = [6], 1, dict(L=STEPS, J=1, O=1)
        ctx.R = {**ctx.R, "L": {**ctx.R["L"], "batch": 4}}
        ctx.draws = lambda: {"k": {"1": {"6": [[0, "train", i] for i in range(6)]}}}
        samples = tiny["items"](7, 0)
        ctx.t12 = SimpleNamespace(
            names=["generated"], n=[dict(train=6, val=1, pool=0)],
            X=lambda s, part, i: samples[i if part == "train" else 6][1],
            ph=lambda s, part, i: samples[i][2], key=lambda *args: "generated",
        )
        base = tiny["base_sd"]()
        ctx.base = lambda: (tiny["TINY"], base)
        return ctx

    mpd.Ctx = context
    if phase != "resume":
        # Cached synthetic prerequisites keep timing, pilot and other cells out.
        ones = dict(L=1, J=1, O=1)
        mpd.save_json(dict(ones, OFULL=1), out / "timing.json")
        mpd.save_json(dict(chosen_m=ones, s_per_step=ones, decode_s_per_item=0), out / "pilot.json")
        mpd.save_json({"kept": [UNIT]}, out / "budget.json")
    rc = mpd.main(["dry", "--out", str(out), "--device", "cpu"])
    folder = out / "models" / UNIT

    def load(path):
        return torch.load(path, map_location="cpu", weights_only=True)

    if phase == "pause":
        assert rc == 3 and observed == [1, 2]
        assert (out / "pause").exists()
        assert not any(p.exists() for p in (folder / "final.pt", folder / "done.json", out / "DONE"))
        ck = load(folder / "latest.pt")
        assert ck["state"]["step"] == ck["state"]["n"] == PAUSE
        assert any(v["step"].item() == PAUSE and v["exp_avg"].count_nonzero().item()
                   for v in ck["opt"]["state"].values())
    else:
        assert rc == 0 and (out / "DONE").exists() and (folder / "done.json").exists()
        assert observed == list(range(PAUSE + 1 if phase == "resume" else 1, STEPS + 1))
        if phase == "resume":
            ref = load(out.parent / "control" / "models" / UNIT / "final.pt")
            got = load(folder / "final.pt")
            assert got["model"].keys() == ref["model"].keys()
            assert all(torch.equal(value, ref["model"][k]) for k, value in got["model"].items())
            assert got["stats"]["mean_loss"] == ref["stats"]["mean_loss"] > 0
            assert got["state"]["n"] == got["state"]["step"] == STEPS
            assert json.loads((folder / "done.json").read_bytes())["mean_loss"] == got["stats"]["mean_loss"]
    return rc


def test_fresh_process_l_restart(tmp_path):
    spec = importlib.util.find_spec("torch")
    if spec is None:
        pytest.skip("requires CPU torch")
    torch_root = Path(spec.origin).resolve().parents[1]
    env = dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               RAYON_NUM_THREADS="1", FIDETYPE_BCI_DATA=str(tmp_path / "generated"))

    def launch(folder, phase, expected):
        proc = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                               str(folder), phase, str(torch_root)], cwd=tmp_path,
                              env=env, capture_output=True, text=True, timeout=90)
        assert proc.returncode == expected, proc.stdout + proc.stderr

    interrupted = tmp_path / "interrupted"
    launch(tmp_path / "control", "control", 0)
    launch(interrupted, "pause", 3)
    (interrupted / "pause").unlink()
    launch(interrupted, "resume", 0)


if __name__ == "__main__":
    sys.exit(child(Path(sys.argv[1]), sys.argv[2], sys.argv[3]))
