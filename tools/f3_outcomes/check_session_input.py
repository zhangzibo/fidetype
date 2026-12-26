"""Opt-in generated checks. Run as __main__ under masked single-thread CPU Torch.

Load the original public CRT, generic configuration and optimizer definition.
No cache, signals, trained parameters, training loop, optimizer step or files
written. This script stays outside normal pytest collection.
"""

import ast
import importlib.util
import json
import os
from pathlib import Path
import sys
import unittest


def _reference():
    root = Path(__file__).resolve().parents[2]
    folder = root / "experiments/2026-11-16-p11-01-emg-decoder"
    spec = importlib.util.spec_from_file_location("p1101_emgdec", folder / "emgdec.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    cfg = module.TrainCfg.from_json(json.loads((folder / "config.json").read_text("utf8"))["generic"])
    tree = ast.parse((folder / "train.py").read_text("utf8"))
    tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "make_optim"]
    env = dict(E=module, torch=torch)
    exec(compile(tree, "train.py", "exec"), env)
    return module, cfg, env["make_optim"]


class GeneratedChecks(unittest.TestCase):
    def test_mixed_electrode_math(self):
        layer = SessionInput().eval()
        ids = torch.tensor([1035, 0, 8, 1035])
        x = torch.arange(4*3*32*12).reshape(4, 3, 32, 12).float() / 1024
        with torch.no_grad():
            layer.weight[1035, 4, 21] = -2
            layer.weight[0, 31, 0] = 0.5
            layer.bias[8, 3] = 1
            z = x.clone()
            z[[0, 3], :, 4] -= 2 * x[[0, 3], :, 21]
            z[1, :, 31] += 0.5 * x[1, :, 0]
            z[2, :, 3] += 1
            torch.testing.assert_close(layer(x, ids), z / (1 + z.abs()))

    def test_dense_gradients_sum_repeated_indices(self):
        layer = SessionInput().eval()
        x = torch.stack([torch.full((2, 32, 12), v) for v in (1., -1., 3.)])
        layer(x, torch.tensor([8, 1035, 8])).sum().backward()
        # 24 columns per row. Softsign derivative at 1 and 3 is 1/4 and 1/16.
        for param, repeated, single in ((layer.weight, 10.5, -6.), (layer.bias, 7.5, 6.)):
            expected = torch.zeros_like(param)
            expected[8].fill_(repeated)
            expected[1035].fill_(single)
            self.assertEqual(param.grad.layout, torch.strided)
            torch.testing.assert_close(param.grad, expected, rtol=0, atol=0)

    def test_independent_masks(self):
        layer = SessionInput()
        ids = torch.tensor([1, 1])
        x = torch.ones(2, 4, 32, 12)
        torch.manual_seed(83)
        first = F.dropout(x, 0.1)
        second = F.dropout(x, 0.1)
        self.assertFalse(torch.equal(first, second))
        torch.manual_seed(83)
        torch.testing.assert_close(layer(x, ids), F.softsign(first) * second)
        torch.testing.assert_close(layer.eval()(x, ids), x / 2)

    def test_reject_invalid_routes(self):
        layer = SessionInput()
        x = torch.ones(2, 3, 32, 12)
        for ids in ([-1, 0], [0, 1036], [1], [[1], [2]], [0., 1.], [True, False]):
            with self.assertRaises(ValueError):
                layer(x, torch.tensor(ids))
        with self.assertRaises(ValueError):
            layer(x.transpose(2, 3), torch.tensor([0, 1]))

    def test_full_generic_crt(self):
        torch.manual_seed(0)
        mean = np.arange(384, dtype=np.float32).reshape(32, 12) / 200
        crt = E.CRT(cfg.model, mean, 1 + mean)
        rng = torch.get_rng_state()
        original = list(crt.parameters())
        model = SessionCRT(crt, emgdec=E)
        self.assertTrue(torch.equal(rng, torch.get_rng_state()))
        self.assertIs(model.crt, crt)
        self.assertTrue(all(a is b for a, b in zip(original, model.crt.parameters(), strict=True)))
        self.assertEqual(len(list(model.parameters())), len(original) + 2)
        self.assertTrue(torch.equal(model.session.weight, torch.eye(32).expand(1036, -1, -1)))
        self.assertTrue(torch.equal(model.session.bias, torch.zeros(1036, 32)))
        self.assertEqual(len(crt.blocks), 8)
        self.assertEqual(model._aug, cfg.aug)
        self.assertEqual((cfg.seed, cfg.steps), (0, 150000))
        x = torch.randn(3, 33, 32, 12).half()
        ids = torch.tensor([1035, 7, 7])
        with torch.no_grad():
            expected = crt.eval()(F.softsign(crt.normalise(x)), normalised=True)
            torch.testing.assert_close(model.eval()(x, ids), expected)
            model.train()
            step = 29999
            torch.manual_seed(step)
            gen = torch.Generator().manual_seed(step)
            a = E.augment(crt.normalise(x), cfg.aug, gen)
            y = F.dropout(F.softsign(F.dropout(a, 0.1)), 0.1)
            expected = crt(y, normalised=True)
            after = torch.get_rng_state()
        actual = model(x, ids, step=np.int64(step))
        self.assertEqual(actual.shape, (3, 33, 98))
        self.assertTrue(torch.equal(after, torch.get_rng_state()))
        torch.testing.assert_close(actual, expected, rtol=0, atol=0)
        actual[:, :, 1].mean().backward()
        self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters()))
        for p in model.session.parameters():
            active = p.grad.flatten(1).abs().sum(1).nonzero().flatten().tolist()
            self.assertEqual(active, [7, 1035])
        for step in (None, -1, True, 30000):
            with self.assertRaises(ValueError):
                model(x, ids, step=step)

    def test_optimizer_matches_frozen_groups_except_stacked_bias(self):
        torch.manual_seed(0)
        crt = E.CRT(cfg.model, np.zeros((32, 12)), np.ones((32, 12)))
        model = SessionCRT(crt, emgdec=E)
        opt = make_optim(model)
        base = frozen_optim(crt, cfg)
        self.assertIs(type(opt), torch.optim.AdamW)
        self.assertEqual(opt.defaults, base.defaults)
        self.assertFalse(opt.state)
        for group, original, extra in zip(opt.param_groups, base.param_groups,
                                          (model.session.weight, model.session.bias), strict=True):
            self.assertEqual(group["weight_decay"], original["weight_decay"])
            self.assertEqual(list(map(id, group["params"])), [*map(id, original["params"]), id(extra)])


if __name__ == "__main__":
    if (any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))
            or any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))):
        raise SystemExit("require masked, single-thread CPU environment")
    import numpy as np
    import torch
    from torch.nn import functional as F

    if (torch.__version__ != "2.9.1+cpu" or torch.version.cuda or torch.version.hip
            or torch.get_num_threads() != 1 or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.f3_outcomes.session_input import SessionCRT, SessionInput, make_optim

    E, cfg, frozen_optim = _reference()
    unittest.main(argv=["check_session_input"])
