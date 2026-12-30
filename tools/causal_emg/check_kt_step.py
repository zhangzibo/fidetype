"""Opt-in single-thread CPU checks. Generated inputs and initialization only."""
import math
from hashlib import sha256
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np


def main():
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise RuntimeError("CPU masks required")
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1 or not __debug__):
        raise RuntimeError("expected isolated single-thread CPU environment")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.causal_emg import kt_step as kt
    from tools.e1_c2 import kt_labels, kt_sampler, kt_session
    from tools.f3_outcomes.check_session_target import EXP, _isolated

    src = EXP / "2026-11-16-p11-01-emg-decoder/emgdec.py"
    tgt = EXP / "2026-11-19-p15-08-e1-cross-body/e1.py"
    run = tgt.with_name("run.py")
    for path, pin in (
        (run, "f366a8b17f3d796732d7f7268e4fc9b82b08f2ff04a3d38263378fec01da93ff"),
        (src, "d02806b83ae8a80b194ba12172b1fde7f63a2937b56868f17357a9e9625e0074"),
        (tgt, "a49264d8ed4e30131d5c28eb854289b4906d10b839ab459b127ff467eca64615"),
    ):
        assert sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == pin
    deps = dict(torch=torch, nn=torch.nn, F=torch.nn.functional)
    ed = _isolated(src, ("CausalBlock",), **deps)
    e1 = _isolated(tgt, ("TrunkCfg", "XBody", "lr_at"), ED=ed, TEXT_DIM=384, math=math, **deps)
    ref = _isolated(run, ("make_optim",), torch=torch)

    class Tiny(e1.XBody):
        # Fixture only: use the flat stem with width 8 and one real causal block.
        tokens, rate_hz = kt_labels.VOCAB, 100

        def forward(self, x):
            return super().forward(x.flatten(2), normalised=True)

    def fixture(k=0, reference=False):
        torch.random.default_generator.manual_seed(0)
        model = Tiny(e1.TrunkCfg(d=8, dilations=(1,)), "text")
        opt = ref.make_optim(model, .01, .001) if reference else kt.make_optim(model)
        if k:  # Invented boundary, no warmup loop.
            for group in opt.param_groups:
                group["lr"] = e1.lr_at(k-1, 30000, .001, 1e-6, 2000)
                for p in group["params"]:
                    opt.state[p] = dict(step=torch.tensor(float(k)), exp_avg=torch.zeros_like(p),
                                        exp_avg_sq=torch.zeros_like(p))
        return model, opt

    rng = np.random.default_rng(3)
    cache = tuple(rng.normal(size=(6, 32, 12)).astype(np.float16) for _ in range(15))
    labels = (kt_labels.Labels(6, (1, 2, 3), (97, 97, 97)),) * 15
    pool = kt_session.Training(np.zeros((32, 12), np.float32), np.ones((32, 12), np.float32), cache, labels)

    class Checks(unittest.TestCase):
        def setUp(self):
            self.sampler = kt_sampler.WindowSampler(pool)

        def test_reference_update(self):
            for k in (0, 2000, 29999):
                model, opt = fixture(k)
                other, expected = fixture(k, reference=True)
                batch = self.sampler.batch_at(k)
                torch.random.default_generator.manual_seed(k)
                lp = other(torch.from_numpy(batch["x"]))
                loss = torch.nn.functional.ctc_loss(
                    lp.transpose(0, 1), torch.from_numpy(batch["targets"]), torch.tensor([5, 5]),
                    torch.from_numpy(batch["target_lengths"]), reduction="mean", zero_infinity=False)
                loss.backward()
                norm = torch.nn.utils.clip_grad_norm_(other.parameters(), 1.)
                self.assertGreater(norm.item(), 1.)
                lr = e1.lr_at(k, 30000, .001, 1e-6, 2000)
                for group in expected.param_groups:
                    group["lr"] = lr
                expected.step()
                before = torch.get_rng_state()
                update = kt.step(model, opt, self.sampler, k)
                self.assertTrue(torch.equal(torch.get_rng_state(), before))
                self.assertEqual(update, (k+1, loss.item(), lr, norm.item()))
                torch.testing.assert_close(opt.state_dict(), expected.state_dict(), rtol=0, atol=0)
                for a, b in zip(model.parameters(), other.parameters(), strict=True):
                    self.assertTrue(torch.equal(a, b) and torch.equal(a.grad, b.grad))

        def test_schedule(self):
            for k in range(30000):
                self.assertEqual(kt.lr_at(k), e1.lr_at(k, 30000, .001, 1e-6, 2000))
            for k in (-1, True, 1., 30000):
                with self.assertRaises(ValueError):
                    kt.lr_at(k)

        def test_silence(self):
            model, opt = fixture()
            b = self.sampler.batch_at(0)
            b.update(target_lengths=np.zeros(2, np.int64), targets=np.empty(0, np.int64))
            sample = Mock()
            sample.batch_at.return_value = b
            torch.random.default_generator.manual_seed(0)
            with torch.no_grad():
                blank = -model(torch.from_numpy(b["x"]))[:, :, 0].sum(1).mean()
            update = kt.step(model, opt, sample, 0)
            self.assertAlmostEqual(update.loss, blank.item(), places=5)
            sample.batch_at.assert_called_once_with(0)

        def test_mixed_silence(self):
            model, opt = fixture()
            b = self.sampler.batch_at(0)
            b.update(target_lengths=np.array([0, 3], np.int64), targets=b["targets"][:3])
            sample = Mock()
            sample.batch_at.return_value = b
            torch.random.default_generator.manual_seed(0)
            with torch.no_grad():
                lp = model(torch.from_numpy(b["x"]))
                # With three repeats in five frames there is only one legal path.
                path = lp[1, range(5), [97, 0, 97, 0, 97]]
                expected = (-lp[0, :, 0].sum() - path.sum()/3) / 2
            self.assertAlmostEqual(kt.step(model, opt, sample, 0).loss, expected.item(), places=5)

        def test_batch_rejection(self):
            model, opt = fixture()
            b = self.sampler.batch_at(0)
            for changes in (dict(step=np.int64(1)), dict(step=0), dict(x=b["x"][:1]),
                            dict(x=np.full_like(b["x"], np.nan)), dict(target_lengths=np.array([3, 2])),
                            dict(target_lengths=np.array([-1, 7])), dict(target_lengths=np.array([4, 2])),
                            dict(target_lengths=np.array([3., 3.])), dict(targets=np.zeros(6, np.int64)),
                            dict(targets=np.full(6, 98, np.int64)), dict(targets=b["targets"].reshape(2, 3))):
                sampler = Mock()
                sampler.batch_at.return_value = b | changes
                with self.assertRaises(ValueError):
                    kt.step(model, opt, sampler, 0)
                self.assertFalse(opt.state)

        def test_bad_loss_and_gradients(self):
            for v in (math.nan, math.inf, -1.):
                model, opt = fixture()
                with patch.object(torch.nn.functional, "ctc_loss", return_value=torch.tensor(v)) as loss:
                    with self.assertRaises(FloatingPointError):
                        kt.step(model, opt, self.sampler, 0)
                    self.assertIs(loss.call_args.kwargs["zero_infinity"], False)
            for v in (math.nan, 1e30):  # Bad components or overflowing total norm.
                model, opt = fixture()
                with model.head.bias.register_hook(lambda g: torch.full_like(g, v)):
                    with self.assertRaises((FloatingPointError, RuntimeError)):
                        kt.step(model, opt, self.sampler, 0)
                self.assertFalse(opt.state)

        def test_invalid_emissions_and_missed_clip(self):
            model, opt = fixture()
            with model.register_forward_hook(lambda _, args, lp: lp * math.nan):
                with self.assertRaises(FloatingPointError):
                    kt.step(model, opt, self.sampler, 0)
            model, opt = fixture()
            with patch.object(torch.nn.utils, "clip_grad_norm_", return_value=torch.tensor(2.)):
                with self.assertRaises(FloatingPointError):
                    kt.step(model, opt, self.sampler, 0)
                self.assertFalse(opt.state)

        def test_invalid_progress_before_draw(self):
            for fault in ("moment", "weight", "settings", "step", "alias"):
                model, opt = fixture(1)
                state = opt.state[model.head.bias]
                with torch.no_grad():
                    if fault == "moment":
                        state["exp_avg_sq"].fill_(math.inf)
                    elif fault == "weight":
                        model.head.weight.fill_(math.nan)
                    elif fault == "settings":
                        opt.param_groups[1]["weight_decay"] = .01
                    elif fault == "step":
                        state["step"].zero_()
                    else:
                        state["step"] = opt.state[model.head.weight]["step"]
                sampler = Mock()
                with self.assertRaises((ValueError, FloatingPointError)):
                    kt.step(model, opt, sampler, 1)
                sampler.batch_at.assert_not_called()

        def test_failed_final_update(self):
            for fault in ("moment", "weight"):
                model, opt = fixture(29999)

                def corrupt(*_):
                    with torch.no_grad():
                        t = model.head.bias if fault == "weight" else opt.state[model.head.bias]["exp_avg"]
                        t.fill_(math.nan)

                with opt.register_step_post_hook(corrupt), self.assertRaises(FloatingPointError):
                    kt.step(model, opt, self.sampler, 29999)

    with patch.multiple(kt_sampler, BATCH=2, WINDOW=5):
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(Checks)
        if not unittest.TextTestRunner().run(suite).wasSuccessful():
            raise SystemExit(1)


if __name__ == "__main__":
    main()
