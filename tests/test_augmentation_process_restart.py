"""Fresh interpreters exercise the original augmentation schedules and checkpoint loops.

All inputs are generated. JSON stands in for tensor serialization. No model, corpus,
alignment, selection or scientific readout runs in these checks.
"""

import importlib
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import MagicMock

if __name__ != "__main__":
    import pytest

RUNNERS = {
    "p35": "2026-11-21-p15-35-synthetic-augmentation",
    "p35b": "2026-11-21-p15-35b-synthetic-on-top",
    "p36": "2026-11-22-p15-36-budget-matched",
}


@dataclass
class Recipe:
    steps: dict
    name: str = "fixture"
    val_every: int = 2
    ckpt_minutes: int = 1
    lr: float = 1
    lr_min: float = 0
    warmup: int = 0
    clip: float = 1


class Paused(Exception):
    pass


class LostSkippedCount(AssertionError):
    """The historical loops reset skipped to zero after loading latest.pt."""


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def child(key, out, signal, skip):
    def save(data, path):
        assert out in path.resolve().parents
        path.write_text(json.dumps(data), encoding="utf-8")

    torch = MagicMock()
    torch.cuda.is_available.return_value = False
    torch.__version__ = "fixture"
    torch.load.side_effect = lambda path, **kwargs: read(path)
    torch.arange.return_value.__getitem__.return_value.__ge__.return_value = MagicMock()
    store = NS(splits={"val": []})
    r8 = NS(
        atomic_save=save, LICENCE={"R": {}}, keep_awake=lambda _: None,
        WillettStore=lambda _: store, budget_code=int,
        run_name=lambda arm, budget, seed, ls=False: f"{arm}-{budget}-{seed}-{int(ls)}",
    )
    e1 = NS(save_json=save, BLANK=0, lr_at=lambda step, *_: step + 1)
    p33 = NS(e1=e1, R8=r8, Paused=Paused, log=lambda *_: None, PAD_MULT=1,
             pad_time=lambda x, _: x, augment=lambda x, *_: x, set_train=lambda *_: None,
             n_trainable=lambda _: 0, _ectx=lambda *_: None)
    sys.modules.update({"p33": p33, "torch": torch, "torch.nn": torch.nn,
                        "torch.nn.functional": torch.nn.functional})
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "experiments" / RUNNERS[key]))
    runner = importlib.import_module(key)
    trainer = runner.B if key == "p36" else runner
    lib = runner if key == "p35" else runner.L
    runner.time = trainer.time = lib.time = NS(time=lambda: 0, strftime=lambda _: "fixture")
    runner.FORBIDDEN = [out.parent / "forbidden"]
    spec = dict(mode="on_top", align="forced", synth_frac=0.5, code=7, steps=4)
    cfg = dict(budget="30", candidates={"F-R20": spec}, control={}, search_arms=["R"],
               search_seed=0, rules={"eligible_max_val_cer": 0.8}, gpu_cap_hours=1,
               arms=["R"], seeds=[0], frr20_budgets=["3", "10"],
               frr20=dict(spec, steps={"3": 4, "10": 4}),
               sources={"reuse_runs": [], "aligners": str(out / "fake")})
    runner.make_ctx = lambda _, path, device: lib.Ctx35(
        path, cfg, NS(device=device, cache=out), Recipe({"30": 4}))
    trainer.stage_textpool = lambda _: ["fixture"]
    lib.subset_targets = lambda *_: ([0], {0: [1]})
    lib.get_library = lambda *_: NS(stats={"chars_covered": "a", "snippet_len_median": 1})
    lib.usable_texts = lambda *_: [[1]]
    runner.stage_select = lambda _: {"selected": None, "no_recipe": True}
    runner.stage_summary = lambda *_: None
    if key == "p35b":
        runner.stage_control = lambda *_: "not_run"

    def batch(ctx, store, sub, targets, library, texts, spec, rng, rec):
        items = [int(rng.integers(2**32))]
        return (items, 1) if key == "p35" else (items, 1, 0)

    if key == "p35":
        trainer.build_batch = batch
    else:
        trainer.build_batch_b = batch

    def collate(items):
        return dict.fromkeys(("x", "sess", "lengths", "targets", "target_lengths"), items)

    e1.collate = MagicMock(side_effect=collate)

    def init_model(*_):
        model, opt = MagicMock(), MagicMock()
        state, optimizer = {"trace": []}, {"updates": 0}
        model.state_dict.return_value = state
        model.load_state_dict.side_effect = state.update
        opt.state_dict.return_value = optimizer
        opt.load_state_dict.side_effect = optimizer.update
        opt.param_groups = [{}]
        p33.make_optim = lambda *_: opt

        def finite(_):
            step = opt.param_groups[0]["lr"]
            with (out / "attempts").open("a", encoding="utf-8") as log:
                print(step, file=log)
            if signal and step == 3 and list(out.rglob("DONE.json")):
                (out / signal).touch()
            return not (skip and step == 1)

        def update():
            optimizer["updates"] += 1
            state["trace"].append([
                opt.param_groups[0]["lr"], optimizer["updates"],
                torch.Generator.return_value.manual_seed.call_args.args[0],
                torch.manual_seed.call_args.args[0], e1.collate.call_args.args[0],
            ])

        torch.isfinite.side_effect = finite
        opt.step.side_effect = update
        r8.eval_set = lambda *_: {"cer": 0.25 if opt.param_groups[0]["lr"] == 2 else 0.75}
        return model

    def finish(ctx, store, rec, arm, budget, seed, ls, directory, test, model, best, skipped, sub):
        assert not test
        result = dict(val_cer_final=0.5, best=best, skipped=skipped)
        save(result, directory / "result.json")
        save(True, directory / "DONE.json")
        return result

    p33.init_model = init_model
    p33.finish_run = finish
    return runner.main(["all", "--device", "cpu", "--out", str(out)])


if __name__ == "__main__":
    raise SystemExit(child(sys.argv[1], Path(sys.argv[2]), sys.argv[3], sys.argv[4] == "skip"))

@pytest.mark.parametrize("key", RUNNERS)
@pytest.mark.parametrize("skip", [
    pytest.param(False, id="pause"),
    pytest.param(True, id="stop-after-skipped-loss", marks=pytest.mark.xfail(
        raises=LostSkippedCount, strict=True, reason="latest.pt omits the skipped-loss count")),
])
def test_process_restart(tmp_path, key, skip):
    def launch(path, signal=""):
        env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                   MKL_NUM_THREADS="1", HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1")
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(Path(__file__).resolve()), key,
             str(path), signal, "skip" if skip else "finite"],
            cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60,
        )
        assert result.returncode == (3 if signal else 0), result.stdout + result.stderr

    control, resumed = tmp_path / "control", tmp_path / "resumed"
    signal = "stop" if skip else "pause"
    launch(control)
    launch(resumed, signal)
    first, second = ("R-3-0-0", "R-10-0-0") if key == "p36" else ("R-30-0-0", "R-30-0-1")
    search = resumed / "search" / "F-R20"
    pending = search / second
    assert (search / first / "DONE.json").is_file()
    assert not (resumed / "DONE").exists()
    assert not any((pending / name).exists() for name in ("DONE.json", "result.json", "final.pt"))
    checkpoint = read(pending / "latest.pt")
    assert checkpoint["step"] == 3 and checkpoint["best_step"] == 2
    assert checkpoint["opt"]["updates"] == 3 - skip
    prefix = checkpoint["model"]["trace"]
    assert [row[0] for row in prefix] == ([2, 3] if skip else [1, 2, 3])
    assert read(pending / "best.pt")["step"] == 2
    with (pending / "metrics.jsonl").open("a", encoding="utf-8") as metrics:
        print(json.dumps({"step": 4, "val_cer": -1}), file=metrics)
    (resumed / signal).unlink()
    launch(resumed)
    assert (resumed / "attempts").read_text().splitlines() == ["1", "2", "3", "4"] * 2
    assert (resumed / "DONE").read_text() == (control / "DONE").read_text() == "fixture no_recipe"
    for name in (first, second):
        path = search / name
        baseline = control / path.relative_to(resumed)
        for file in ("latest.pt", "best.pt", "final.pt", "metrics.jsonl", "DONE.json"):
            assert (path / file).read_bytes() == (baseline / file).read_bytes()
        assert read(path / "latest.pt")["opt"]["updates"] == 4 - skip
        final = read(path / "final.pt")
        assert final["step"] == 4
        trace = final["model"]["trace"]
        assert [row[1] for row in trace] == list(range(1, 5 - skip))
        for index in (2, 3):
            assert len({row[index] for row in trace}) == len(trace)
        if name == second:
            assert trace[:-1] == prefix
        assert read(path / "best.pt")["step"] == 2
        assert [json.loads(row)["step"] for row in (path / "metrics.jsonl").read_text().splitlines()] == [2, 4]
        expected = read(baseline / "result.json")
        assert expected == {"best": {"cer": 0.25, "step": 2}, "skipped": int(skip), "val_cer_final": 0.5}
        actual = read(path / "result.json")
        if skip and name == second and actual == dict(expected, skipped=0):
            raise LostSkippedCount("One skipped loss before stop, zero reported on resume")
        assert actual == expected
