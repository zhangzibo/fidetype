"""Opt-in masked, single-thread checks. Generated windows and a tiny frozen Net."""
from copy import deepcopy
from dataclasses import field, replace
import math
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


def progress(p, losses=()):
    b, j = p["budget"], p["j"]
    draw = list(range(5*b)) if j is None else controls.assignment(b, p["seed"], j)
    return dict(pending=p.copy(), draw=draw, step=len(losses), losses=list(losses))


def advance(model, opt, pr):
    p, k = pr["pending"], pr["step"]
    batch, _ = generated.batch(p, k)
    result = target_step(model, opt, batch, pending=p, step=k, skipped=pr["losses"].count(None), f3=f3)
    pr["losses"].append(result.loss)
    pr["step"] = result.step
    return result


def resume(state, pin, p, factory=None):
    return restore(state, expected_sha256=pin, pending=p, new_model=factory or (lambda: build(p)),
                   f3=f3, controls=controls)


def save(model, opt, pr):
    return capture(model, opt, pr, f3=f3, controls=controls)


class Checks(unittest.TestCase):
    def test_retry_resume_and_detachment(self):
        p = generated.slot(12, 2, 2)
        pr, model = progress(p), build(p)
        opt = f3.R8.make_optim(model, 0.01, 0.001)
        self.assertIsNotNone(advance(model, opt, pr).loss)
        with patch.object(torch.nn.functional, "ctc_loss", return_value=None):
            self.assertIsNone(advance(model, opt, pr).loss)
        saved, pin = save(model, opt, pr)
        expected = advance(model, opt, pr)
        rng = torch.get_rng_state()
        self.assertEqual(saved["progress"]["step"], 2)
        self.assertEqual(len(saved["progress"]["losses"]), 2)
        other, other_opt, copy = resume(saved, pin, p)
        self.assertTrue(torch.equal(rng, torch.get_rng_state()))
        self.assertEqual(save(other, other_opt, copy)[1], pin)
        torch.rand(17)
        self.assertEqual(advance(other, other_opt, copy), expected)
        self.assertTrue(torch.equal(rng, torch.get_rng_state()))
        self.assertEqual(save(model, opt, pr)[1], save(other, other_opt, copy)[1])
        for x, y in zip(model.parameters(), other.parameters(), strict=True):
            self.assertTrue(torch.equal(x, y) and torch.equal(x.grad, y.grad))
            for key in ("exp_avg", "exp_avg_sq", "step"):
                self.assertTrue(torch.equal(opt.state[x][key], other_opt.state[y][key]))
        copy["draw"].reverse()
        resume(saved, pin, p)

    def test_empty_adam_even_after_skips(self):
        p = generated.slot()
        model, pr = build(p), progress(p)
        opt = f3.R8.make_optim(model, 0.01, 0.001)
        model, opt, pr = resume(*save(model, opt, pr), p)
        with patch.object(torch.nn.functional, "ctc_loss", return_value=torch.tensor(math.nan)):
            self.assertEqual(advance(model, opt, pr).skipped, 1)
        other, other_opt, copy = resume(*save(model, opt, pr), p)
        self.assertFalse(other_opt.state)
        self.assertEqual(other_opt.param_groups[0]["lr"], e1.lr_at(0, 500, .001, 1e-6, 100))
        self.assertEqual(advance(model, opt, pr), advance(other, other_opt, copy))
        self.assertEqual(save(model, opt, pr)[1], save(other, other_opt, copy)[1])

    def test_final_boundary_and_slot(self):
        p = generated.slot(24, 1, 1)
        model = build(p)
        opt = f3.R8.make_optim(model, 0.01, 0.001)
        for g in opt.param_groups:
            g["lr"] = e1.lr_at(1099, 1100, .001, 1e-6, 100)
        pr = progress(p, [None]*1100)
        state, pin = save(model, opt, pr)
        self.assertEqual(resume(state, pin, p)[2], pr)
        for field, value in (("attempt", True), ("attempt", 0), ("arm", "E0"), ("budget", 3),
                             ("seed", 60), ("j", 2)):
            with self.assertRaises(ValueError):
                resume(state, pin, dict(p, **{field: value}))
        for bad in (dict(pr, step=True), dict(pr, step=1099), progress(p, [None]*1101),
                    dict(pr, draw=list(range(120))), dict(pr, extra=True)):
            with self.assertRaises(ValueError):
                save(model, opt, bad)

    def test_tampering(self):
        p = generated.slot()
        model = build(p)
        opt = f3.R8.make_optim(model, 0.01, 0.001)
        pr = progress(p)
        advance(model, opt, pr)
        state, pin = save(model, opt, pr)
        with self.assertRaises(ValueError):
            resume(state, "0"*64, p)
        for mutate in (lambda s: s["model"]["head.bias"].add_(1),
                       lambda s: s["adam"]["head.bias"]["exp_avg"].add_(1),
                       lambda s: s["adam"]["head.bias"].update(step=torch.tensor(1., dtype=torch.bfloat16)),
                       lambda s: s["adam"]["head.bias"].update(step=s["adam"]["head.weight"]["step"]),
                       lambda s: s["groups"][0]["params"].reverse(),
                       lambda s: s["groups"][1].update(weight_decay=0.01),
                       lambda s: s["progress"]["losses"].__setitem__(0, 0.25),
                       lambda s: s["model"].pop("head.bias")):
            bad = deepcopy(state)
            mutate(bad)
            with self.assertRaises(ValueError):
                resume(bad, pin, p)

    def test_bad_capture(self):
        p = generated.slot()
        model = build(p)
        opt = f3.R8.make_optim(model, 0.01, 0.001)
        pr = progress(p)
        advance(model, opt, pr)
        for loss in (None, True, -1., math.inf, math.nan):
            with self.assertRaises(ValueError):
                save(model, opt, progress(p, [loss]))
        a, b = opt.state[model.head.weight], opt.state[model.head.bias]
        with patch.dict(b, step=a["step"]), self.assertRaisesRegex(ValueError, "storage"):
            save(model, opt, pr)
        with patch.dict(b, exp_avg=model.head.bias.detach()), self.assertRaisesRegex(ValueError, "storage"):
            save(model, opt, pr)
        with patch.dict(opt.param_groups[0], lr=0.001), self.assertRaises(ValueError):
            save(model, opt, pr)

    def test_wrong_forward_settings(self):
        p = generated.slot()
        model = build(p)
        state, pin = save(model, f3.R8.make_optim(model, 0.01, 0.001), progress(p))
        bad = build(p)
        bad.adapters["h2"].drop.p = 0.
        with self.assertRaises(ValueError):
            resume(state, pin, p, lambda: bad)
        bad = build(p)
        bad.blocks[0].dw.dilation = (2,)
        with self.assertRaisesRegex(ValueError, "digest"):
            resume(state, pin, p, lambda: bad)

    def test_forward_drift_before_capture_or_restore(self):
        p = generated.slot()
        model = build(p)
        state, pin = save(model, f3.R8.make_optim(model, 0.01, 0.001), progress(p))
        block = model.blocks[0]
        for layer, name, value in ((block.ff[1], "approximate", "tanh"),
                                   (model.adapters["h2"], "drop", torch.nn.Identity()),
                                   (block.dw, "stride", (2,)),
                                   (block.dw, "padding", (1,)),
                                   (block.dw, "groups", 1),
                                   (block.ff, "1", torch.nn.ReLU()),
                                   (block, "drop", torch.nn.Identity())):
            with self.subTest(setting=name), patch.object(layer, name, value):
                with self.assertRaises(ValueError):
                    resume(state, pin, p, lambda: model)
                with self.assertRaises(ValueError):
                    save(model, f3.R8.make_optim(model, 0.01, 0.001), progress(p))

    def test_alternate_injected_trunk(self):
        p = generated.slot()
        with patch.object(e1, "TrunkCfg", return_value=replace(tiny, d=16, dilations=(1, 2))):
            model = build(p)
            state, pin = save(model, f3.R8.make_optim(model, 0.01, 0.001), progress(p))
            other, opt, pr = resume(state, pin, p)
            self.assertEqual(save(other, opt, pr)[1], pin)

    def test_incompatible_destination(self):
        p = generated.slot()
        model = build(p)
        state, pin = save(model, f3.R8.make_optim(model, 0.01, 0.001), progress(p))
        for bad in (build(p).requires_grad_(False), build(p).double()):
            with self.assertRaises(ValueError):
                resume(state, pin, p, lambda: bad)
        bad = build(p)
        bad.head.bias = torch.nn.Parameter(state["model"]["head.bias"])
        with self.assertRaisesRegex(ValueError, "storage"):
            resume(state, pin, p, lambda: bad)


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
    from tools.f3_outcomes.check_session_target import _isolated, EXP, F3
    from tools.f3_outcomes.session_target import init_target
    from tools.f3_outcomes.target_state import capture, restore
    from tools.f3_outcomes.target_step import target_step

    e = EXP / "2026-11-19-p15-08-e1-cross-body"
    deps = dict(torch=torch, nn=torch.nn, F=torch.nn.functional, np=np, math=math)
    ed = _isolated(EXP / "2026-11-16-p11-01-emg-decoder/emgdec.py", ("CausalBlock",), **deps)
    e1 = _isolated(e / "e1.py", ("augment_w", "pack_batch", "collate", "TrunkCfg", "FTCfg", "lr_at"),
                   field=field, **deps)
    e1.BLANK = 0
    tiny = e1.TrunkCfg(d=8, dilations=(1,))
    e1.TrunkCfg = lambda: tiny
    f3 = _isolated(F3 / "f3s.py", ("SessionLayers", "Net", "init_target", "blank_bias", "normalise"),
                   ED=ed, e1=e1, **deps)
    f3.e1 = e1
    f3.R8 = _isolated(e / "run.py", ("make_optim",), torch=torch)
    controls = _isolated(EXP / "2026-12-17-training-controls/controls.py", ("assignment",), np=np)
    frames = [np.random.default_rng(42).integers(0, 5, (16, 192), np.uint8).repeat(2, 0)]
    generated = _isolated(Path(__file__).with_name("check_target_step.py"), ("slot", "batch"),
                          np=np, e1=e1, pool=[0], lengths=[32], frames=frames, labels=[np.array([2, 1])],
                          sessions=[1], mean=np.zeros((5, 192), np.float32), std=np.ones((5, 192), np.float32))

    def build(p):
        return init_target(p["arm"], p["seed"], p["attempt"], f3=f3)

    unittest.main(argv=["check_target_state"])
