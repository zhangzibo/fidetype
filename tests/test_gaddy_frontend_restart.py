"""Exercise gpu_frontend.main in three isolated CPU processes on generated features."""

import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest


def _worker(torch_root, phase, root):
    experiment = Path(__file__).resolve().parents[1] / "experiments/2026-12-11-gaddy-emg-path"
    sys.path[:0] = [torch_root, str(experiment)]
    from torch.optim.optimizer import register_optimizer_step_post_hook
    import test_gpu_frontend as fixture

    runner = fixture.G
    runner.time = SimpleNamespace(time=lambda: 0.0, strftime=lambda _: "fixture")
    if phase == "control":
        fixture.make_world(root, n_train=6, n_dev=2)
        fixture.make_cfg(root, n_train=6, n_dev=2, mask_start_epoch=1)
    folder = root / ("control" if phase == "control" else "split")

    def observe(opt, args, kwargs):
        step = int(next(iter(opt.state.values()))["step"].item())
        with (folder / "updates").open("a", encoding="utf-8") as log:
            print(step, file=log)
        if phase == "pause" and step == 1:
            (folder / "out/pause").touch()

    with register_optimizer_step_post_hook(observe):
        return runner.main(["--dry-run", "--config", str(root / "cfg.json"),
                            "--out", str(folder / "out"), "--run", str(folder / "w"),
                            "--targets", str(root / "targets.jsonl")])


def test_gaddy_frontend_restart(tmp_path):
    torch = pytest.importorskip("torch")
    control, split = tmp_path / "control", tmp_path / "split"

    def launch(phase, expected):
        env = dict(os.environ, HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1",
                   FIDETYPE_BCI_DATA=str(tmp_path), OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                   OPENBLAS_NUM_THREADS="1", RAYON_NUM_THREADS="1")
        proc = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                               str(Path(torch.__file__).resolve().parents[1]), phase, str(tmp_path)],
                              cwd=tmp_path, env=env, timeout=90)
        assert proc.returncode == expected

    def load(folder, name="ckpt.pt"):
        return torch.load(folder / "w" / name, map_location="cpu", weights_only=True)

    def metrics(folder):
        return [json.loads(row) for row in (folder / "out/metrics.jsonl").read_text().splitlines()]

    # Six short examples fit in one batch. Each epoch advances AdamW once.
    launch("control", 0)
    launch("pause", 3)
    first = load(split)
    assert first["epoch"] == first["sched"]["last_epoch"] == 1
    assert first["opt"]["state"] and first["cuda_rng"] is None
    assert (split / "updates").read_text().splitlines() == ["1"]
    assert metrics(split) == metrics(control)[:1]
    assert not any((split / "out" / name).exists() for name in ("DONE", "summary.json", "FAILED"))
    (split / "out/pause").unlink()
    launch("resume", 0)
    assert "resumed after epoch 1" in (split / "out/run.log").read_text(encoding="utf-8")
    for folder in (control, split):
        assert (folder / "updates").read_text().splitlines() == ["1", "2", "3"]
        assert [row["epoch"] for row in metrics(folder)] == [1, 2, 3]
        summary = json.loads((folder / "out/DONE").read_text())
        assert summary == json.loads((folder / "out/summary.json").read_text())
        assert summary["epochs"] == 3 and summary["dry_run"] and not summary["capped"]
    assert metrics(split) == metrics(control)
    assert (split / "out/DONE").read_bytes() == (control / "out/DONE").read_bytes()
    final, expected = load(split), load(control)
    assert final["epoch"] == final["sched"]["last_epoch"] == 3
    assert not torch.equal(first["torch_rng"], final["torch_rng"])
    assert first["np_rng"] != final["np_rng"]
    for a, b in ((final, expected), (load(split, "best.pt"), load(control, "best.pt"))):
        for key in ("model", "opt", "torch_rng"):
            if key in b:
                torch.testing.assert_close(a.pop(key), b.pop(key), rtol=0, atol=0)
        assert a == b


if __name__ == "__main__":
    raise SystemExit(_worker(sys.argv[1], sys.argv[2], Path(sys.argv[3])))
