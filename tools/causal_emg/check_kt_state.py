"""Opt-in single-thread CPU checks. Generated inputs and initialization only."""
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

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
    from tools.causal_emg import kt_state, kt_step
    from tools.e1_c2 import kt_labels, kt_sampler, kt_session
    from tools.f3_outcomes.check_session_target import EXP, _isolated

    src = EXP / "2026-11-16-p11-01-emg-decoder/emgdec.py"
    tgt = EXP / "2026-11-19-p15-08-e1-cross-body/e1.py"
    for path, pin in (
        (src, "d02806b83ae8a80b194ba12172b1fde7f63a2937b56868f17357a9e9625e0074"),
        (tgt, "a49264d8ed4e30131d5c28eb854289b4906d10b839ab459b127ff467eca64615"),
    ):
        assert sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == pin
    deps = dict(torch=torch, nn=torch.nn, F=torch.nn.functional)
    ed = _isolated(src, ("CausalBlock",), **deps)
    e1 = _isolated(tgt, ("TrunkCfg", "XBody"), ED=ed, TEXT_DIM=384, **deps)

    class Tiny(e1.XBody):
        # Fixture only: use the flat stem with width 8 and one real causal block.
        tokens, rate_hz = kt_labels.VOCAB, 100

        def forward(self, x):
            return super().forward(x.flatten(2), normalised=True)

    def fresh():
        torch.random.default_generator.manual_seed(0)
        return Tiny(e1.TrunkCfg(d=8, dilations=(1,)), "text")

    rng = np.random.default_rng(3)
    cache = tuple(rng.normal(size=(6, 32, 12)).astype(np.float16) for _ in range(15))
    labels = (kt_labels.Labels(6, (1, 2, 3), (97, 97, 97)),) * 15
    pool = kt_session.Training(np.zeros((32, 12), np.float32), np.ones((32, 12), np.float32), cache, labels)

    # Patch only the reduced test fixture, including both sides of the restart.
    with patch.multiple(kt_sampler, BATCH=2, WINDOW=5):
        checks(fresh, kt_sampler.WindowSampler(pool), kt_state, kt_step, torch)


def checks(fresh, sampler, kt_state, kt_step, torch):
    scope = dict(role="signal", study_sha256="a"*64, roster_sha256="b"*64)
    model = fresh()
    opt = kt_step.make_optim(model)
    done = kt_step.step(model, opt, sampler, 0).step
    state, pin = kt_state.capture(model, opt, done, **scope)
    expected = dict(new_model=fresh, expected_step=done, expected_sha256=pin, **scope)

    def addresses(weights, moments):
        return {t.untyped_storage().data_ptr() for t in
                [*weights.values(), *(v for row in moments.values() for v in row.values())]}

    class Checks(unittest.TestCase):
        def test_exact_continuation(self):
            for role in ("signal", "noise"):
                identity = scope | dict(role=role)
                original = fresh()
                adam = kt_step.make_optim(original)
                self.assertEqual(kt_step.step(original, adam, sampler, 0).step, done)
                saved, retained = kt_state.capture(original, adam, done, **identity)
                self.assertEqual(pin == retained, role == "signal")
                before = torch.get_rng_state()
                other, resumed = kt_state.restore(saved, new_model=fresh, expected_step=done,
                                                  expected_sha256=retained, **identity)
                self.assertTrue(torch.equal(before, torch.get_rng_state()))
                a = addresses(original.state_dict(), adam.state)
                b = addresses(saved["model"], saved["adam"])
                c = addresses(other.state_dict(), resumed.state)
                self.assertFalse((a & b) or (b & c) or (a & c))
                self.assertTrue(all(p.grad is None for p in other.parameters()))
                update = kt_step.step(original, adam, sampler, done)
                torch.random.default_generator.manual_seed(88)
                self.assertEqual(update, kt_step.step(other, resumed, sampler, done))
                self.assertEqual(kt_state.capture(original, adam, update.step, **identity)[1],
                                 kt_state.capture(other, resumed, update.step, **identity)[1])
                torch.testing.assert_close(original.state_dict(), other.state_dict(), rtol=0, atol=0)
                torch.testing.assert_close(adam.state_dict(), resumed.state_dict(), rtol=0, atol=0)
                # Both running models have advanced. The retained boundary is unchanged.
                kt_state.restore(saved, new_model=fresh, expected_step=done,
                                 expected_sha256=retained, **identity)

        def test_terminal(self):
            # Simulated counters only. This does not represent a completed fit.
            net, optimizer = kt_state.restore(state, **expected)
            for row in optimizer.state.values():
                row["step"].fill_(30000)
            for group in optimizer.param_groups:
                group["lr"] = kt_step.lr_at(29999)
            final, retained = kt_state.capture(net, optimizer, 30000, **scope)
            pair = kt_state.restore(final, new_model=fresh, expected_step=30000,
                                    expected_sha256=retained, **scope)
            with self.assertRaises(ValueError):
                kt_step.step(*pair, sampler, 30000)

        def test_binding(self):
            for changes in (dict(role="noise"), dict(role="other"), dict(expected_step=True),
                            dict(expected_step=0), dict(expected_step=2), dict(expected_step=30001),
                            dict(study_sha256="c"*64), dict(roster_sha256="c"*64),
                            dict(expected_sha256="0"*64), dict(expected_sha256=None)):
                with self.assertRaises(ValueError):
                    kt_state.restore(state, **(expected | changes))
            with self.assertRaises(ValueError):
                kt_state.capture(model, opt, 2, **scope)

        def test_damage(self):
            for fault in ("model", "moment", "missing", "count", "counter", "alias", "order", "rate", "role"):
                s = deepcopy(state)
                row = s["adam"]["head.bias"]
                if fault == "model":
                    s["model"]["stem.weight"][0, 0] += 1
                elif fault == "moment":
                    row["exp_avg"][0] += 1
                elif fault == "missing":
                    del row["exp_avg_sq"]
                elif fault == "count":
                    s["step"] = 2
                elif fault == "counter":
                    row["step"] = row["step"].half()
                elif fault == "alias":
                    row["step"] = s["adam"]["head.weight"]["step"]
                elif fault == "order":
                    s["groups"][0]["params"].reverse()
                elif fault == "rate":
                    s["groups"][0]["lr"] = 0.
                else:
                    s["role"] = "noise"
                with self.subTest(fault=fault), self.assertRaises(ValueError):
                    kt_state.restore(s, **expected)

        def test_incompatible_destination(self):
            bad = fresh()
            bad.blocks[0].drop.p = .5
            with self.assertRaises(ValueError):
                kt_state.restore(state, **(expected | dict(new_model=lambda: bad)))
            bad = fresh()
            bad.head.bias = torch.nn.Parameter(state["model"]["head.bias"])
            with self.assertRaises(ValueError):
                kt_state.restore(state, **(expected | dict(new_model=lambda: bad)))

        def test_bad_capture(self):
            for fault in ("negative", "nan", "overlap", "step"):
                net, optimizer = kt_state.restore(state, **expected)
                row = optimizer.state[net.head.bias]
                if fault == "negative":
                    row["exp_avg_sq"].fill_(-1)
                elif fault == "nan":
                    row["exp_avg"].fill_(float("nan"))
                elif fault == "overlap":
                    row["exp_avg"] = net.head.bias.detach()
                else:
                    row["step"].zero_()
                with self.assertRaises(ValueError):
                    kt_state.capture(net, optimizer, done, **scope)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Checks)
    if not unittest.TextTestRunner().run(suite).wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    main()
