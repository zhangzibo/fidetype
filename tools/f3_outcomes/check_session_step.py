"""Opt-in single-step checks on generated CPU tensors. No trainer or data files."""
import json
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from dataclasses import field
from unittest.mock import Mock, patch


def fixture(step=0, *, full=False):
    torch.manual_seed(0)
    cfg = generic.model if full else E.ModelCfg(d=8, ring_c=2, dilations=(1,))
    api = SimpleNamespace(CRT=E.CRT, ModelCfg=lambda: cfg, augment=E.augment, AugCfg=E.AugCfg)
    model = SessionCRT(E.CRT(cfg, np.zeros((32, 12)), np.ones((32, 12))), emgdec=api)
    opt = make_optim(model)
    if step:  # Synthetic resumed moments, without taking warm-up steps.
        for group in opt.param_groups:
            group["lr"] = lr_at(step - 1, generic)
            for p in group["params"]:
                opt.state[p] = dict(step=torch.tensor(float(step)), exp_avg=torch.zeros_like(p),
                                    exp_avg_sq=torch.zeros_like(p))
    return model, opt


def draw(k):
    # Exactly 16 frames required in row one. Cross-row repeats cost nothing.
    return dict(step=np.int64(k), x=np.ones((2, 16, 32, 12), np.float16),
                session_index=np.array([1035, 0], np.int64),
                targets=np.array([1] * 8 + [2, 2, 97], np.int64),
                target_lengths=np.array([9, 2], np.int64))


class Checks(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.multiple(sampling, BATCH=2, WINDOW=16))
        self.sampler = Mock()
        self.sampler.batch_at.side_effect = draw

    def test_real_sampler_crt_ctc_and_clipped_adamw(self):
        layers = {f"s{i:04}": (i, 1) for i in range(1036)}
        meta = {s: dict(session=s, n_frames=29, n_keys=2) for s in layers}
        store = SimpleNamespace(meta=meta, vocab=sampling.VOCAB,
                                feat=lambda s: np.ones((29, 32, 12), np.float16),
                                lab=lambda s: dict(key_frame=np.array([7, 14], np.int64),
                                                   key_tok=np.array([2, 2], np.int16)))
        sampler = sampling.SessionSampler(store, layers)
        model, opt = fixture(full=True)
        b = sampler.batch_at(0)
        with torch.no_grad():
            lp = model(torch.from_numpy(b["x"]), torch.from_numpy(b["session_index"]), step=0)
            expected = F.ctc_loss(lp.transpose(0, 1), torch.tensor([2, 2, 2, 2]),
                                  (16, 16), (2, 2), blank=0, reduction="mean", zero_infinity=True)
        result = source_step(model.eval(), opt, sampler, 0, lr_at=lr_at)
        self.assertEqual((result.step, result.loss, result.lr), (1, expected.item(), 5e-7))
        self.assertGreater(result.grad_norm, 1)
        self.assertLessEqual(torch.nn.utils.get_total_norm([p.grad for p in model.parameters()]), 1.00001)
        self.assertTrue(all(opt.state[p]["step"].item() == 1 for p in model.parameters()))
        self.assertTrue(any(p is model.session.bias for p in opt.param_groups[1]["params"]))
        self.assertEqual([g["weight_decay"] for g in opt.param_groups], [0.01, 0.0])

    def test_warmup_and_last_resume(self):
        self.assertEqual((generic.steps, generic.warmup), (150000, 2000))
        for k in (1999, 2000, 29999):
            with self.subTest(k=k):
                model, opt = fixture(k)
                result = source_step(model, opt, self.sampler, k, lr_at=lr_at)
                self.sampler.batch_at.assert_called_with(k)
                self.assertEqual((result.step, result.lr), (k + 1, lr_at(k, generic)))
                self.assertTrue(all(g["lr"] == result.lr for g in opt.param_groups))
                self.assertTrue(all(v["step"].item() == k + 1 for v in opt.state.values()))
        self.sampler.reset_mock()
        with self.assertRaisesRegex(ValueError, "registered source index"):
            source_step(model, opt, self.sampler, result.step, lr_at=lr_at)
        self.sampler.batch_at.assert_not_called()

    def test_empty_windows_keep_the_blank_loss(self):
        model, opt = fixture()
        b = draw(0)
        b.update(targets=np.empty(0, np.int64), target_lengths=np.zeros(2, np.int64))
        self.sampler.batch_at.side_effect = None
        self.sampler.batch_at.return_value = b
        with torch.no_grad():
            lp = model(torch.from_numpy(b["x"]), torch.from_numpy(b["session_index"]), step=0)
        result = source_step(model, opt, self.sampler, 0, lr_at=lr_at)
        self.assertAlmostEqual(result.loss, -lp[:, :, 0].sum(1).mean().item(), delta=2e-5)

    def test_refuse_progress_or_group_drift_before_sampling(self):
        model, opt = fixture(3)
        for bad in (-1, True, 3.0, 0, 2, 4):
            with self.assertRaises(ValueError):
                source_step(model, opt, self.sampler, bad, lr_at=lr_at)
        with self.assertRaises(ValueError):
            source_step(model, make_optim(model), self.sampler, 3, lr_at=lr_at)
        for changes in (dict(weight_decay=0.01), dict(lr=1e-3), dict(betas=(0.8, 0.999)),
                        dict(params=list(reversed(opt.param_groups[1]["params"])))):
            with patch.dict(opt.param_groups[1], changes), self.assertRaises(ValueError):
                source_step(model, opt, self.sampler, 3, lr_at=lr_at)
        opt.state[model.session.bias]["step"].fill_(2)
        with self.assertRaises(ValueError):
            source_step(model, opt, self.sampler, 3, lr_at=lr_at)
        opt.state[model.session.bias]["step"].fill_(3)
        opt.state[model.session.bias]["exp_avg_sq"].fill_(-1)
        with self.assertRaises(FloatingPointError):
            source_step(model, opt, self.sampler, 3, lr_at=lr_at)
        self.sampler.batch_at.assert_not_called()

    def test_refuse_malformed_draws_before_forward(self):
        model, opt = fixture()
        self.sampler.batch_at.side_effect = None
        for key, value in (("step", np.int64(1)), ("targets", [1] * 9 + [2, 3]),
                           ("targets", [0] * 11), ("targets", [98] * 11),
                           ("target_lengths", [9, 1]), ("target_lengths", [-1, 12]),
                           ("session_index", [-1, 2]), ("session_index", [1, 1036]),
                           ("x", np.full((2, 16, 32, 12), np.nan, np.float16)),
                           ("x", np.ones((2, 15, 32, 12), np.float16))):
            b = draw(0)
            b[key] = np.array(value, np.int64) if isinstance(value, list) else value
            self.sampler.batch_at.return_value = b
            with patch.object(model, "forward", side_effect=AssertionError), self.assertRaises(ValueError):
                source_step(model, opt, self.sampler, 0, lr_at=lr_at)
        self.assertFalse(opt.state)

    def test_nonfinite_stops(self):
        model, opt = fixture()
        with patch.object(F, "ctc_loss", return_value=torch.tensor(math.inf)), self.assertRaises(FloatingPointError):
            source_step(model, opt, self.sampler, 0, lr_at=lr_at)
        self.assertFalse(opt.state)
        model, opt = fixture()
        with model.session.bias.register_hook(lambda g: g * math.nan), self.assertRaises(RuntimeError):
            source_step(model, opt, self.sampler, 0, lr_at=lr_at)
        self.assertFalse(opt.state)
        model, opt = fixture()
        with torch.no_grad():
            model.session.weight[1].fill_(math.inf)
        with self.assertRaises(FloatingPointError):
            source_step(model, opt, self.sampler, 0, lr_at=lr_at)

    def test_detect_skipped_counter_only_and_corrupt_updates(self):
        model, opt = fixture(2)
        with patch.object(opt, "step"), self.assertRaisesRegex(ValueError, "progress"):
            source_step(model, opt, self.sampler, 2, lr_at=lr_at)

        model, opt = fixture(2)

        def counter_only():
            for s in opt.state.values():
                s["step"].add_(1)

        with patch.object(opt, "step", counter_only), self.assertRaisesRegex(RuntimeError, "changed"):
            source_step(model, opt, self.sampler, 2, lr_at=lr_at)
        model, opt = fixture()

        def corrupt(*args):
            with torch.no_grad():
                model.session.bias.fill_(math.nan)

        with opt.register_step_post_hook(corrupt), self.assertRaises(FloatingPointError):
            source_step(model, opt, self.sampler, 0, lr_at=lr_at)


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
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    from tools.f3_outcomes import session_sampler as sampling
    from tools.f3_outcomes.check_session_target import _isolated
    from tools.f3_outcomes.session_input import SessionCRT, make_optim
    from tools.f3_outcomes.session_step import source_step

    folder = root / "experiments/2026-11-16-p11-01-emg-decoder"
    E = _isolated(folder / "emgdec.py", ("CRT", "CausalBlock", "RingEncoder", "ModelCfg",
                                        "AugCfg", "augment", "TrainCfg"), field=field,
                  N_EL=16, N_CH=32, N_BANDS=12, torch=torch, nn=torch.nn, F=F)
    generic = E.TrainCfg.from_json(json.loads((folder / "config.json").read_text("utf8"))["generic"])
    lr_at = _isolated(folder / "train.py", ("lr_at",), E=E, math=math).lr_at
    unittest.main(argv=["check_session_step"])
