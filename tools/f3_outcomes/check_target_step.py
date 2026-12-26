"""Opt-in CPU parity against the frozen target_run.step_fn and one train_loop body."""
import ast
from dataclasses import field
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def reference_code(path):
    # Isolate just the nested batch/loss function and the statements through
    # step += 1. No loop, file access, trainer startup or evaluation.
    funcs = {n.name: n for n in ast.parse(path.read_text("utf8")).body if isinstance(n, ast.FunctionDef)}
    fn, = [n for n in funcs["target_run"].body if isinstance(n, ast.FunctionDef) and n.name == "step_fn"]
    loop, = [n for n in funcs["train_loop"].body if isinstance(n, ast.While)]
    end = next(i for i, n in enumerate(loop.body) if isinstance(n, ast.AugAssign) and n.target.id == "step")
    return compile(ast.Module([fn, *loop.body[:end + 1]], []), path.name, "exec")


def slot(budget=3, j=None, attempt=0):
    return dict(arm="R", budget=budget, seed=64, j=j, attempt=attempt)


def fixture(p, k=0, skipped=0):
    model = init_target("R", p["seed"], p["attempt"], f3=f3)
    opt = f3.R8.make_optim(model, 0.01, 0.001)
    if k:
        total = cfg["target"]["steps"][str(p["budget"])]
        for g in opt.param_groups:
            g["lr"] = e1.lr_at(k - 1, total, 0.001, 1e-6, 100)
        if k > skipped:
            for v in model.parameters():
                opt.state[v] = dict(step=torch.tensor(float(k - skipped)), exp_avg=torch.zeros_like(v),
                                    exp_avg_sq=torch.full_like(v, 1e-4))
    return model, opt


def batch(p, k):
    a, j = p["attempt"], p["j"]
    key = [p["seed"], p["budget"], 0 if j is None else j + 1, 2] + ([a] if a else [])
    rng = np.random.default_rng(key + [k])
    aug, drop = int(rng.integers(2**62)), int(rng.integers(2**62))
    ids = e1.pack_batch(pool, lengths, 24000, rng)
    b = e1.collate([(frames[i], labels[i], sessions[i]) for i in ids])
    return dict(b, pending=p.copy(), step=k, mean=mean, std=std, aug_seed=aug, drop_seed=drop), key


class Checks(unittest.TestCase):
    def parity(self, p, k, skipped):
        b, key = batch(p, k)
        ref, ropt = fixture(p, k, skipped)
        model, opt = fixture(p, k, skipped)
        t = cfg["target"]
        h2 = SimpleNamespace(length=lengths, frames=frames.__getitem__)
        env = SimpleNamespace(device="cpu", h2=h2, max_frames=lambda: t["max_frames"])
        ns = dict(env=env, torch=torch, F=F, np=np, e1=e1, model=ref, opt=ropt, step=k,
                  pool=pool, tgt=labels, sess_of=sessions, mean_t=torch.from_numpy(mean),
                  std_t=torch.from_numpy(std), normalise=f3.normalise, aug=f3.aug_cfg(cfg),
                  total=t["steps"][str(p["budget"])], lr=0.001, warmup=t["warmup"],
                  clip=t["clip"], lr_min=t["lr_min"], rng_key=key,
                  skipped=skipped, losses=[], recent=[], window=100)
        exec(reference, ns)
        after = torch.get_rng_state()
        out = target_step(model.eval(), opt, b, pending=p, step=k, skipped=skipped, f3=f3)
        self.assertEqual(tuple(out), (ns["step"], ns["skipped"], ns["lv"], ropt.param_groups[0]["lr"]))
        self.assertTrue(torch.equal(after, torch.get_rng_state()))
        self.assertTrue(any(v is model.adapters["h2"].b for v in opt.param_groups[0]["params"]))
        for x, y in zip(model.parameters(), ref.parameters(), strict=True):
            self.assertTrue(torch.equal(x, y) and torch.equal(x.grad, y.grad))
            for name in ("step", "exp_avg", "exp_avg_sq"):
                self.assertTrue(torch.equal(opt.state[x][name], ropt.state[y][name]))
        self.assertLessEqual(torch.nn.utils.get_total_norm([v.grad for v in model.parameters()]), 1.00001)

    def test_first_normal(self):
        self.parity(slot(), 0, 0)

    def test_deranged_retry_warmup(self):
        self.parity(slot(12, 0, 1), 99, 2)

    def test_final_retry_with_skips(self):
        self.parity(slot(24, 2, 2), 1099, 3)

    def test_skips_preserve_adam_and_advance_schedule(self):
        p = slot()
        model, opt = fixture(p, 1)
        before = [v.detach().clone() for v in model.parameters()]
        for k, loss in enumerate((None, torch.tensor(math.nan), torch.tensor(math.inf)), 1):
            b, _ = batch(p, k)
            with patch.object(F, "ctc_loss", return_value=loss):
                out = target_step(model, opt, b, pending=p, step=k, skipped=k - 1, f3=f3)
            self.assertEqual(tuple(out), (k + 1, k, None, e1.lr_at(k, 500, 0.001, 1e-6, 100)))
        for old, v in zip(before, model.parameters()):
            self.assertTrue(torch.equal(old, v) and v.grad is None and opt.state[v]["step"] == 1)

    def test_bounds_and_attempt_binding(self):
        model, opt = fixture(slot())
        for budget, end in ((3, 500), (12, 800), (24, 1100)):
            p = slot(budget)
            b, _ = batch(p, end)
            with self.assertRaisesRegex(ValueError, "attempt"):
                target_step(model, opt, b, pending=p, step=end, skipped=end, f3=f3)
        p = slot(3, 1, 2)
        b, _ = batch(p, 0)
        for change in (dict(arm="E"), dict(attempt=1), dict(attempt=True), dict(j=True), dict(seed=65)):
            with self.assertRaises(ValueError):
                target_step(model, opt, b, pending=dict(p, **change), step=0, skipped=0, f3=f3)
        for key in ("aug_seed", "drop_seed", "step"):
            with self.assertRaises(ValueError):
                target_step(model, opt, dict(b, **{key: b[key] + 1}), pending=p, step=0, skipped=0, f3=f3)

    def test_malformed_batch_and_optimizer(self):
        p = slot()
        model, opt = fixture(p)
        b, _ = batch(p, 0)
        for change in (dict(sess=np.array([5, 0])), dict(lengths=np.array([1, 4])),
                       dict(std=std * 0), dict(mean=mean * math.nan), dict(x=b["x"].astype(np.float64)),
                       dict(targets=np.zeros_like(b["targets"])), dict(target_lengths=np.array([1, -1])),
                       dict(targets=np.ones(42, np.int64), target_lengths=np.array([21, 21]))):
            with self.assertRaises(ValueError):
                target_step(model, opt, dict(b, **change), pending=p, step=0, skipped=0, f3=f3)
        opt.param_groups[0]["weight_decay"] = 0.0
        with self.assertRaises(ValueError):
            target_step(model, opt, b, pending=p, step=0, skipped=0, f3=f3)
        self.assertFalse(opt.state)


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import numpy as np
    import torch
    from torch.nn import functional as F

    if (torch.__version__ != "2.9.1+cpu" or torch.version.cuda or torch.version.hip
            or torch.get_num_threads() != 1 or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.f3_outcomes.check_session_target import _isolated, EXP, F3
    from tools.f3_outcomes.session_target import init_target
    from tools.f3_outcomes.target_step import target_step

    e = EXP / "2026-11-19-p15-08-e1-cross-body"
    deps = dict(torch=torch, nn=torch.nn, F=F, np=np, math=math)
    ed = _isolated(EXP / "2026-11-16-p11-01-emg-decoder/emgdec.py", ("CausalBlock",), **deps)
    e1 = _isolated(e / "e1.py", ("augment_w", "pack_batch", "collate", "TrunkCfg", "FTCfg", "lr_at"),
                   field=field, **deps)
    e1.BLANK = 0
    tiny = e1.TrunkCfg(d=8, dilations=(1,))
    e1.TrunkCfg = lambda: tiny
    f3 = _isolated(F3 / "f3s.py", ("SessionLayers", "Net", "init_target", "blank_bias", "normalise", "aug_cfg"),
                   ED=ed, e1=e1, **deps)
    f3.e1 = e1
    f3.R8 = _isolated(e / "run.py", ("make_optim",), torch=torch)
    reference = reference_code(F3 / "f3s.py")
    cfg = json.loads((F3 / "config.json").read_text("utf8"))
    pool = [0, 1]
    sessions = [4, 1]
    lengths = [32, 24]
    labels = [np.array([1, 1, 9]), np.array([97, 2])]
    rng = np.random.default_rng(18)
    frames = [rng.integers(0, 9, (n // 2, 192), np.uint8).repeat(2, 0) for n in lengths]
    mean = rng.uniform(0, 4, (5, 192)).astype(np.float32)
    std = rng.uniform(0.1, 2, (5, 192)).astype(np.float32)
    unittest.main(argv=["check_target_step"])
