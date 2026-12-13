"""Generated CPU checks. Read historical function definitions without importing their runners."""

import ast
import copy
import importlib.util
import math
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bench_pageable", HERE / "bench_pageable.py")
candidate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(candidate)


def definitions(path, names, namespace):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in tree.body} == set(names)
    exec(compile(tree, str(path), "exec"), namespace)
    return SimpleNamespace(**{name: namespace[name] for name in names})


def recipe(limit):
    settings = dict(random_cut_bins=limit, white_noise_sd=0.05, offset_sd=0.01, grad_clip=0.5, micro_bins=32)
    trainer = definitions(
        HERE.parent / "2026-11-15-m4-13-long-train" / "train.py", ["collate", "micro_chunks"],
        dict(np=np, torch=torch, math=math, TC=settings, PAD_BINS=8),
    )
    trainer.TC = settings
    base = definitions(HERE / "bench.py", ["step_base"],
                       dict(M=trainer, nn=torch.nn, F=torch.nn.functional, TC=settings))
    return trainer, base.step_base


def batch():
    rng = np.random.default_rng(34)
    return [(i, rng.normal(size=(n, 512)).astype(dtype), np.array([1, 2], np.int64), i)
            for i, (n, dtype) in enumerate([(13, np.float16), (8, np.float32), (9, np.float32)])]


@pytest.mark.parametrize("cut_limit", [0, 3])
def test_collation_and_rng_match_original(cut_limit):
    trainer, _ = recipe(cut_limit)
    rows = batch()
    rows[1][1][:, 0] = 70001.25  # finite fp32 outside the historical staging dtype
    left, right = (np.random.default_rng(12) for _ in range(2))
    torch.manual_seed(17)
    expected = trainer.collate(rows, "cpu", True, left)
    state = torch.get_rng_state()
    torch.manual_seed(17)
    x, sessions, lengths, targets, host_lengths, target_lengths = candidate.collate(trainer, rows, right, "cpu")
    assert x.isfinite().all()
    assert torch.equal(lengths, host_lengths)
    for old, new in zip(expected, (x, sessions, lengths, targets, target_lengths)):
        torch.testing.assert_close(old, new, rtol=0, atol=0, check_dtype=True)
    assert left.bit_generator.state == right.bit_generator.state
    assert torch.equal(state, torch.get_rng_state())


class Tiny(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.linear = torch.nn.Linear(4, 3)

    def forward(self, x, sessions, la, lengths):
        return self.linear(torch.nn.functional.dropout(x[:, ::2, :4], p=0.1))

    def n_frames(self, lengths):
        return (lengths + 1) // 2


@pytest.mark.parametrize("asynchronous", [False, True])
def test_multichunk_updates_match_original(monkeypatch, asynchronous):
    if asynchronous:
        monkeypatch.setattr(torch.cuda, "current_stream", lambda dev: object())
        monkeypatch.setattr(torch.Tensor, "pin_memory", lambda tensor: tensor.clone())
    trainer, baseline = recipe(3)
    rows = batch()
    assert [len(chunk) for chunk in trainer.micro_chunks(rows)] == [2, 1]
    torch.manual_seed(59)
    initial = Tiny()

    def train(fn):
        model = copy.deepcopy(initial)
        opt = torch.optim.AdamW(model.parameters(), lr=0.01)
        rng = np.random.default_rng(25)
        torch.manual_seed(61)
        losses = [fn(model, opt, rows, rng, "cpu", 0, lr, nullcontext) for lr in (0.01, 0.005)]
        return model, losses, torch.get_rng_state(), rng.bit_generator.state

    base, losses, state, rng = train(baseline)
    new, observed, new_state, new_rng = train(lambda *args: candidate.step(trainer, *args, asynchronous=asynchronous))
    assert all(map(math.isfinite, observed)) and observed == losses
    assert torch.equal(state, new_state) and rng == new_rng
    for p, q in zip(base.parameters(), new.parameters()):
        assert torch.equal(p, q) and torch.equal(p.grad, q.grad)


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("saved_candidate", [False, True], ids=["fresh", "resume-before-DONE"])
@pytest.mark.parametrize("case", [
    "zero-floor", "finite-high-floor", "short-base", "short-repeat", "wrong-step-count",
    "nonfinite-base-tail", "nonfinite-repeat", "reported-nonfinite", "missing-check",
    "missing-floor", "nan-floor", "infinite-floor", "negative-floor", "inconsistent-floor",
    "finite-flag-false", "short-comparison",
])
def test_controls_and_fresh_process_dispatch(tmp_path, asynchronous, saved_candidate, case):
    import json

    cfg = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
    original_cfg = copy.deepcopy(cfg)
    normal_step = object()
    calls = []
    name, run_id = ((candidate.ASYNC_NAME, candidate.ASYNC_RUN) if asynchronous
                    else (candidate.NAME, candidate.RUN))
    checks = definitions(HERE / "bench.py", ["curve_check"], dict(np=np))
    controls = {}
    for v in cfg["variants"]:
        if v["name"] in ("A_base", "A_repeat"):
            controls[v["name"]] = dict(name=v["name"], status="done", steps=v["steps"], nonfinite=0,
                                       losses=[1.0] * v["steps"])
    base, repeat = controls["A_base"], controls["A_repeat"]
    if case == "finite-high-floor":
        repeat["losses"] = [1.125] * repeat["steps"]
    cc = checks.curve_check(base["losses"], repeat["losses"], cfg["window"], cfg["curve_check"], None, False)
    repeat["curve_check"] = cc
    if case == "finite-high-floor":
        assert cc["ok"] is False and cc["window_rel_max"] == 0.125
    elif case == "short-base":
        base["losses"].pop()
    elif case == "short-repeat":
        repeat["losses"].pop()
    elif case == "wrong-step-count":
        base["steps"] -= 1
    elif case == "nonfinite-base-tail":
        base["losses"][-1] = math.inf  # beyond the candidate and repeat comparisons
    elif case == "nonfinite-repeat":
        repeat["losses"][-1] = math.nan  # outside the final complete window
    elif case == "reported-nonfinite":
        repeat["nonfinite"] = 1
    elif case == "missing-check":
        del repeat["curve_check"]
    elif case == "missing-floor":
        del cc["window_rel_max"]
    elif case in ("nan-floor", "infinite-floor", "negative-floor", "inconsistent-floor"):
        cc["window_rel_max"] = {"nan-floor": math.nan, "infinite-floor": math.inf,
                                "negative-floor": -1.0, "inconsistent-floor": 0.5}[case]
    elif case == "finite-flag-false":
        cc["finite"] = False
    elif case == "short-comparison":
        cc["steps_compared"] -= 1

    folder = tmp_path / "variants"
    done = tmp_path / "DONE"
    summary = tmp_path / "results.json"
    env = {}
    bench = SimpleNamespace(CFG=cfg, M=object(), step_base=normal_step, Paused=RuntimeError,
                            DataStop=ValueError, curve_check=checks.curve_check,
                            parse_args=lambda argv: argv, out_dir_of=lambda argv: tmp_path)

    def dispatch(v, env, out):
        calls.append((v, bench.step_base))

    def main(argv):
        assert argv == ["--only", f"A_base,A_repeat,{name}", "--run", run_id]
        if done.exists():
            return 2
        for selected in argv[1].split(","):
            if not (folder / f"{selected}.json").is_file():
                bench.run_variant(next(v for v in cfg["variants"] if v["name"] == selected), env, None)
        summary.write_text("{}", encoding="utf-8")
        done.touch()
        return 0

    bench.main, bench.run_variant = main, dispatch
    with pytest.raises(bench.Paused, match="controls saved"):
        candidate.run(bench, asynchronous=asynchronous)
    assert [v["name"] for v, _ in calls] == ["A_base", "A_repeat"]
    folder.mkdir()
    for v, fn in calls:
        assert fn is normal_step
        (folder / (v["name"] + ".json")).write_text(json.dumps(controls[v["name"]]), encoding="utf-8")
    cached = folder / f"{name}.json"
    if saved_candidate:
        cached.write_text(json.dumps(dict(name=name, status="done", curve_check={"ok": True})), encoding="utf-8")
    if case not in ("zero-floor", "finite-high-floor"):
        with pytest.raises(bench.DataStop, match="trajectory|noise floor"):
            candidate.run(bench, asynchronous=asynchronous)
        assert [v["name"] for v, _ in calls] == ["A_base", "A_repeat"]
        assert "floor" not in env
        assert not summary.exists() and not done.exists()
        assert bench.step_base is normal_step and bench.run_variant is dispatch and cfg == original_cfg
        return
    assert candidate.run(bench, asynchronous=asynchronous) == 0
    assert summary.is_file() and done.is_file()
    if saved_candidate:
        assert [v["name"] for v, _ in calls] == ["A_base", "A_repeat"]
        # A completed run must refuse normally, before validating or changing its files.
        (folder / "A_repeat.json").write_text("{}", encoding="utf-8")
        assert candidate.run(bench, asynchronous=asynchronous) == 2
        assert done.is_file() and summary.read_text(encoding="utf-8") == "{}"
        return
    assert env["floor"] == cc["window_rel_max"]
    v, fn = calls[-1]
    assert fn.func is candidate.step and fn.args == (bench.M,)
    assert fn.keywords == {"asynchronous": asynchronous}
    assert (v["name"], v["check"], v["steps"], v["gru"]) == (name, "curve", 200, "native")
    assert bench.step_base is normal_step and bench.run_variant is dispatch and cfg == original_cfg


@pytest.mark.parametrize("failure", [None, "enqueue", "readback"])
def test_delayed_sources_survive_until_readback_or_error_drain(monkeypatch, failure):
    import weakref

    trainer, _ = recipe(3)
    model = Tiny()
    opt = torch.optim.SGD(model.parameters(), lr=0.01)
    initial = [p.detach().clone() for p in model.parameters()]
    pending, transfers, fences = [], [], []

    class Host:
        def __init__(self, tensor):
            self.value = tensor.clone()

        def to(self, dev, *, non_blocking):
            assert non_blocking is True
            # Provide CPU arithmetic immediately, but simulate a second DMA
            # reader which consumes only a weak source reference at the fence.
            pending.append((weakref.ref(self), self.value.clone()))
            transfers.append(weakref.ref(self))
            if failure == "enqueue" and len(pending) == 6:
                raise RuntimeError("enqueue")
            return self.value.clone()

    def finish(kind):
        fences.append(kind)
        for ref, expected in pending:
            assert ref() is not None and torch.equal(ref().value, expected)
        pending.clear()

    class Readback:
        def __init__(self, tensor):
            self.tensor = tensor

        def cpu(self):
            if failure == "readback":
                raise RuntimeError("readback")
            finish("loss")
            return self.tensor

    ctc_loss = torch.nn.functional.ctc_loss
    stack = torch.stack
    chunk_losses = []

    def record_loss(*args, **kwargs):
        loss = ctc_loss(*args, **kwargs)
        chunk_losses.append(loss.detach())
        return loss

    def stack_with_readback(parts, *args, **kwargs):
        tensor = stack(parts, *args, **kwargs)
        # detach() preserves storage, offset, size and stride. Only intercept
        # the ordered CTC losses; gradient clipping also stacks scalar tensors.
        if chunk_losses and len(parts) == len(chunk_losses) and all(
            part.is_set_to(loss) for part, loss in zip(parts, chunk_losses)
        ):
            return Readback(tensor)
        return tensor

    stream = SimpleNamespace(synchronize=lambda: finish("drain"))
    monkeypatch.setattr(torch.cuda, "current_stream", lambda dev: stream)
    monkeypatch.setattr(torch.Tensor, "pin_memory", lambda tensor: Host(tensor))
    monkeypatch.setattr(torch.nn.functional, "ctc_loss", record_loss)
    monkeypatch.setattr(torch, "stack", stack_with_readback)

    def train():
        return candidate.step(trainer, model, opt, batch(), np.random.default_rng(5),
                              "cpu", 0, 0.01, nullcontext, asynchronous=True)

    if failure:
        with pytest.raises(RuntimeError, match=failure):
            train()
        assert all(torch.equal(p, old) for p, old in zip(model.parameters(), initial))
    else:
        assert math.isfinite(train())
    assert fences == (["drain"] if failure else ["loss"])
    assert len(transfers) == (6 if failure == "enqueue" else 8)
    assert all(ref() is None for ref in transfers)
