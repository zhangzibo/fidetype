"""Opt-in single-thread CPU checks with generated tensors only.

Keep the real SessionCRT wrapper, session layers, augmentation and AdamW.
Use a small projection in place of the shared CRT to bound memory.
"""

import ast
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest


def new_model():
    class Projection(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.cfg = E.ModelCfg()
            self.register_buffer("mean", torch.zeros(1, 1, 32, 12))
            self.register_buffer("std", torch.ones(1, 1, 32, 12))
            self.head = torch.nn.Linear(384, 3)

        def normalise(self, x):
            return (x - self.mean) / self.std

        def forward(self, x, *, normalised):
            assert normalised
            return self.head(x.flatten(2))

    small = SimpleNamespace(CRT=Projection, ModelCfg=E.ModelCfg, augment=E.augment, AugCfg=E.AugCfg)
    return SessionCRT(Projection(), emgdec=small)


def update(model, opt, step):
    x = torch.linspace(-1, 1, 2 * 24 * 384).reshape(2, 24, 32, 12)
    opt.zero_grad(set_to_none=True)
    for g in opt.param_groups:
        g["lr"] = lr_at(step)
    value = model(x, torch.tensor([1035, 1]), step=step).square().mean()
    value.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
    opt.step()
    return value.item()


class StateChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.manual_seed(0)
        model = new_model()
        model.crt.mean.fill_(0.25)
        model.crt.std.fill_(1.5)
        opt = make_optim(model)
        update(model, opt, 0)
        cls.saved, cls.pin = capture(model, opt, 1, lr_at=lr_at)
        cls.value = update(model, opt, 1)
        cls.after = capture(model, opt, 2, lr_at=lr_at)[1]

    def resume(self, state, step=1, pin=None):
        return restore(state, new_model=new_model, expected_step=step,
                       expected_sha256=self.pin if pin is None else pin, lr_at=lr_at)

    def test_exact_next_update(self):
        torch.manual_seed(997)
        rng = torch.get_rng_state()
        model, opt = self.resume(self.saved)
        self.assertTrue(torch.equal(rng, torch.get_rng_state()))
        self.assertTrue(model.training)
        self.assertEqual(self.saved["groups"][0]["params"][-1], "session.weight")
        self.assertEqual(self.saved["groups"][1]["params"][-1], "session.bias")
        self.assertTrue(torch.all(model.crt.mean == 0.25) and torch.all(model.crt.std == 1.5))
        for k, p in model.named_parameters():
            self.assertNotEqual(p.data_ptr(), self.saved["model"][k].data_ptr())
            for name, t in opt.state[p].items():
                self.assertNotEqual(t.data_ptr(), self.saved["adam"][k][name].data_ptr())
        self.assertEqual(capture(model, opt, 1, lr_at=lr_at)[1], self.pin)
        torch.rand(37)
        self.assertEqual(update(model, opt, 1), self.value)
        self.assertEqual(capture(model, opt, 2, lr_at=lr_at)[1], self.after)
        self.resume(self.saved)  # neither continuation mutated the saved tensors

    def test_step_bounds_and_empty_optimizer(self):
        model = new_model()
        opt = make_optim(model)
        state, pin = capture(model, opt, 0, lr_at=lr_at)
        self.assertFalse(self.resume(state, 0, pin)[1].state)
        for step in (True, -1, 30_001, 1):
            with self.assertRaises(ValueError):
                capture(model, opt, step, lr_at=lr_at)
        for step in (False, 0, 2, 30_001):
            with self.assertRaises(ValueError):
                self.resume(self.saved, step)
        with self.assertRaises(ValueError):
            self.resume(self.saved, pin="0"*64)

    def test_terminal_step_and_schedule(self):
        # Synthetic counter boundary only. No additional optimizer updates.
        model, opt = self.resume(self.saved)
        for row in opt.state.values():
            row["step"].fill_(30_000)
        for group in opt.param_groups:
            group["lr"] = lr_at(29_999)
        state, pin = capture(model, opt, 30_000, lr_at=lr_at)
        restored = self.resume(state, 30_000, pin)[1]
        self.assertEqual(restored.param_groups[0]["lr"], lr_at(29_999))
        with self.assertRaises(ValueError):
            capture(model, opt, 30_000, lr_at=lambda k: cfg.lr_min)

    def test_reject_model_and_moment_changes(self):
        weights, adam = self.saved["model"], self.saved["adam"]
        for k in ("session.weight", "session.bias", "crt.head.bias", "crt.std", "crt.mean"):
            with self.subTest(k=k), self.assertRaisesRegex(ValueError, "digest"):
                self.resume(dict(self.saved, model={**weights, k: weights[k] + 0.5}))
        key = "crt.head.weight"
        row = adam[key]
        for changes in (dict(step=torch.tensor(2.)), dict(step=torch.tensor(1., dtype=torch.bfloat16)),
                        dict(step=torch.ones(1)), dict(exp_avg=row["exp_avg"].flatten()),
                        dict(exp_avg_sq=-torch.ones_like(row["exp_avg_sq"])), dict(extra=torch.tensor(1.)),
                        dict(exp_avg=row["exp_avg"] + 1.), dict(exp_avg_sq=row["exp_avg_sq"] + 1.)):
            with self.assertRaises(ValueError):
                self.resume(dict(self.saved, adam={**adam, key: {**row, **changes}}))
        for bad in (dict(self.saved, extra=1), dict(self.saved, step=True), dict(self.saved, adam={}),
                    dict(self.saved, model=dict(weights, extra=torch.zeros(1))),
                    dict(self.saved, model={k: v for k, v in weights.items() if k != "crt.mean"})):
            with self.assertRaises(ValueError):
                self.resume(bad)
        for t in (weights[key].half(), weights[key].flatten(), weights[key] * float("nan")):
            with self.assertRaises(ValueError):
                self.resume(dict(self.saved, model={**weights, key: t}))

    def test_reject_shared_step_counter_with_unchanged_bytes(self):
        model, opt = self.resume(self.saved)
        opt.state[model.session.bias]["step"] = opt.state[model.session.weight]["step"]
        with self.assertRaisesRegex(ValueError, "storage"):
            capture(model, opt, 1, lr_at=lr_at)
        adam = self.saved["adam"].copy()
        adam["session.bias"] = dict(adam["session.bias"], step=adam["session.weight"]["step"])
        with self.assertRaisesRegex(ValueError, "storage"):
            self.resume(dict(self.saved, adam=adam))

    def test_reject_shared_moment_storage(self):
        model, opt = self.resume(self.saved)
        bias = model.crt.head.bias
        row = opt.state[bias]
        backing = torch.ones(6)
        # Last pair wraps overlapping addresses in distinct storage objects.
        for first, second in ((bias.detach(), torch.ones(3)),
                              (model.crt.std.flatten()[:3], torch.ones(3)),
                              (backing[:3], backing[3:]),
                              (backing[:3], torch.from_numpy(backing.numpy()[1:4]))):
            row.update(exp_avg=first, exp_avg_sq=second)
            with self.assertRaisesRegex(ValueError, "storage"):
                capture(model, opt, 1, lr_at=lr_at)
        row.update(exp_avg=torch.ones(1).expand(3), exp_avg_sq=torch.ones(3))
        with self.assertRaises(ValueError):
            capture(model, opt, 1, lr_at=lr_at)

    def test_reject_optimizer_drift_before_pinning(self):
        model, opt = self.resume(self.saved)
        group = opt.param_groups[0]
        for field, bad in (("params", group["params"][::-1]), ("lr", 0.001), ("weight_decay", 0.),
                           ("betas", (0.8, 0.999)), ("amsgrad", True)):
            old, group[field] = group[field], bad
            with self.assertRaises(ValueError):
                capture(model, opt, 1, lr_at=lr_at)
            group[field] = old
        with self.assertRaises(ValueError):
            self.resume(dict(self.saved, groups=self.saved["groups"][::-1]))
        opt.state[model.session.weight]["step"].zero_()
        with self.assertRaises(ValueError):
            capture(model, opt, 1, lr_at=lr_at)
        with self.assertRaises(ValueError):
            capture(model, make_optim(new_model()), 0, lr_at=lr_at)


if __name__ == "__main__":
    if (any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))
            or any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))):
        raise SystemExit("require masked, single-thread CPU environment")
    import torch
    if (torch.__version__ != "2.9.1+cpu" or torch.version.cuda or torch.version.hip
            or torch.get_num_threads() != 1 or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    root = Path(__file__).resolve().parents[2]
    folder = root / "experiments/2026-11-16-p11-01-emg-decoder"
    sys.path[:0] = [str(root), str(folder)]
    from tools.f3_outcomes.session_input import SessionCRT, make_optim
    from tools.f3_outcomes.session_state import capture, restore
    import emgdec as E

    cfg = E.TrainCfg.from_json(json.loads((folder / "config.json").read_text("utf8"))["generic"])
    tree = ast.parse((folder / "train.py").read_text("utf8"))
    tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "lr_at"]
    env = dict(E=E, math=math)
    exec(compile(tree, "train.py", "exec"), env)

    def lr_at(k):
        return env["lr_at"](k, cfg)

    unittest.main(argv=["check_session_state"])
