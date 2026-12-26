"""Opt-in CPU checks with generated 2 × 16 windows and a small frozen-code CRT."""
from dataclasses import field
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


def new_model():
    cfg = E.ModelCfg(d=8, ring_c=2, dilations=(1,))
    api = SimpleNamespace(CRT=E.CRT, ModelCfg=lambda: cfg, augment=E.augment, AugCfg=E.AugCfg)
    return SessionCRT(E.CRT(cfg, np.zeros((32, 12)), np.ones((32, 12))), emgdec=api)


def draw(k):
    x = np.random.default_rng([0, k]).standard_normal((2, 16, 32, 12)).astype(np.float16)
    return dict(step=np.int64(k), x=x, session_index=np.array([1035, 0], np.int64),
                targets=np.array([1, 1, 2, 97], np.int64), target_lengths=np.array([3, 1], np.int64))


def boundary(k, elapsed=0):
    # Independent synthetic checkpoint, including artificial historical moments.
    torch.manual_seed(0)
    model = new_model()
    opt = make_optim(model)

    def rate(i):
        return lr_at(i, E.TrainCfg(steps=150000))

    if k:
        for g in opt.param_groups:
            g["lr"] = rate(k - 1)
            for p in g["params"]:
                opt.state[p] = dict(step=torch.tensor(float(k)), exp_avg=torch.zeros_like(p),
                                    exp_avg_sq=torch.full_like(p, 1e-4))
    state, inner = session_state.capture(model, opt, k, lr_at=rate)
    stamp = dict(source_ns=elapsed, total_ns=elapsed, phase="source")
    losses = [1.5] * k
    return dict(state=state, losses=losses, clock=stamp), digest(["source-fit-v1", inner, stamp, losses])


class Checks(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.multiple(sampling, BATCH=2, WINDOW=16))
        self.now = 0
        self.sampler = Mock()
        self.sampler.batch_at.side_effect = draw
        self.args = dict(new_model=new_model, sampler=self.sampler, lr_at=lr_at, now_ns=lambda: self.now)

    def resume(self, state, pin):
        return restore(state, expected_sha256=pin, **self.args)

    def test_initial_and_first_update(self):
        fit = SourceFit(**self.args)
        initial, pin = fit.snapshot()
        self.assertEqual(pin, boundary(0)[1])
        update = fit.step()
        self.assertEqual((update.step, update.lr), (1, 5e-7))
        self.assertEqual(fit.losses, [update.loss])
        fit.losses.clear()
        self.assertEqual(initial["losses"], [])
        self.assertEqual(fit.losses, [update.loss])
        other = self.resume(initial, pin)
        self.assertEqual(other.step(), update)
        self.assertEqual(fit.snapshot()[1], other.snapshot()[1])

    def test_pause_within_penultimate_update_and_exact_final_resume(self):
        start, pin = boundary(29998, 90)
        straight = self.resume(start, pin)
        paused = self.resume(start, pin)
        self.now = 7
        first = straight.step()
        with paused.opt.register_step_post_hook(lambda *args: paused.clock.request("pause")):
            self.assertEqual(paused.step(), first)
        self.assertEqual(paused.clock.exit_code, 3)
        with self.assertRaisesRegex(RuntimeError, "pause"):
            paused.step()
        saved, latest = paused.snapshot()
        self.assertEqual(saved["state"]["step"], 29999)
        self.assertEqual(saved["clock"]["source_ns"], 97)
        self.assertEqual(straight.snapshot()[1], latest)
        self.now += 3
        final = straight.step()
        expected = straight.snapshot()[1]
        self.now += 50 * HOUR
        torch.rand(3)
        other = self.resume(saved, latest)
        self.assertEqual(other.clock.snapshot(), saved["clock"])
        self.now += 3
        self.assertEqual(other.step(), final)
        self.assertEqual(other.losses, straight.losses)
        result, end = other.snapshot()
        self.assertEqual(result["state"]["step"], 30000)
        self.assertEqual(end, expected)
        self.sampler.batch_at.reset_mock()
        for fit in (other, self.resume(result, end)):
            with self.assertRaises(ValueError):
                fit.step()
        self.sampler.batch_at.assert_not_called()

    def test_periodic_save_requires_acknowledgment_and_stop_is_terminal(self):
        fit = SourceFit(**self.args)
        self.now = SAVE_NS
        with self.assertRaisesRegex(RuntimeError, "save"):
            fit.step()
        saved, _ = fit.snapshot()
        with self.assertRaisesRegex(RuntimeError, "save"):
            fit.step()
        self.sampler.batch_at.assert_not_called()
        fit.clock.saved(saved["clock"])
        fit.step()
        fit.clock.request("stop")
        with self.assertRaisesRegex(RuntimeError, "stop"):
            fit.step()
        self.assertEqual(fit.clock.exit_code, 3)
        self.assertEqual(fit.snapshot()[0]["state"]["step"], 1)

    def test_cap_at_admission_and_crossing_survive_resume(self):
        start, pin = boundary(0, 8 * HOUR - 1)
        blocked = self.resume(start, pin)
        self.now += 1
        with self.assertRaisesRegex(RuntimeError, "cap"):
            blocked.step()
        self.sampler.batch_at.assert_not_called()
        fit = self.resume(start, pin)

        def cross(k):
            self.now += 3
            return draw(k)

        self.sampler.batch_at.side_effect = cross
        self.assertEqual(fit.step().step, 1)
        saved, latest = fit.snapshot()
        self.assertEqual(saved["clock"]["total_ns"], 8 * HOUR + 2)
        for closed in (fit, self.resume(saved, latest)):
            with self.assertRaisesRegex(RuntimeError, "cap"):
                closed.step()
        self.sampler.batch_at.assert_called_once_with(0)

    def test_failed_in_place_update_cannot_be_saved_or_retried(self):
        fit = SourceFit(**self.args)
        with fit.opt.register_step_post_hook(Mock(side_effect=ArithmeticError)), self.assertRaises(ArithmeticError):
            fit.step()
        self.assertEqual(fit.opt.state[fit.model.session.bias]["step"].item(), 1)
        self.assertFalse(fit.losses)
        self.assertEqual(fit.clock.signal, "error")
        for action in (fit.snapshot, fit.step):
            with self.assertRaises(RuntimeError):
                action()

    def test_failed_checkpoint_verification_stops_work(self):
        fit = SourceFit(**self.args)
        fit.model.crt.std.zero_()
        with self.assertRaises(ValueError):
            fit.snapshot()
        fit.model.crt.std.fill_(1)
        for action in (fit.step, fit.snapshot):
            with self.assertRaises(RuntimeError):
                action()
        self.sampler.batch_at.assert_not_called()

    def test_tamper_and_invalid_history(self):
        saved, pin = boundary(1, 10)
        for change in (dict(losses=[]), dict(losses=[True]), dict(losses=[math.inf]),
                       dict(losses=[-1.]), dict(losses=[1.6]), dict(extra=0),
                       dict(clock=dict(saved["clock"], phase="target")),
                       dict(clock=dict(source_ns=9, total_ns=9, phase="source")),
                       dict(state=dict(saved["state"], step=0))):
            with self.assertRaises(ValueError):
                self.resume(saved | change, pin)
        with self.assertRaises(ValueError):
            self.resume(saved, "0" * 64)
        saved["state"]["adam"]["session.bias"]["exp_avg"].add_(1)
        with self.assertRaises(ValueError):
            self.resume(saved, pin)
        self.sampler.batch_at.assert_not_called()


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import numpy as np
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.version.cuda or torch.version.hip
            or torch.get_num_threads() != 1 or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.f3_outcomes import session_sampler as sampling, session_state
    from tools.f3_outcomes.check_session_target import _isolated, EXP
    from tools.f3_outcomes.session_clock import HOUR, SAVE_NS
    from tools.f3_outcomes.session_input import SessionCRT, make_optim
    from tools.f3_outcomes.source_admission import digest
    from tools.f3_outcomes.source_fit import SourceFit, restore

    folder = EXP / "2026-11-16-p11-01-emg-decoder"
    E = _isolated(folder / "emgdec.py", ("CRT", "CausalBlock", "RingEncoder", "ModelCfg",
                                        "AugCfg", "augment", "TrainCfg"), field=field,
                  N_EL=16, N_CH=32, N_BANDS=12, torch=torch, nn=torch.nn, F=torch.nn.functional)
    lr_at = _isolated(folder / "train.py", ("lr_at",), E=E, math=math).lr_at
    unittest.main(argv=["check_source_fit"])
