"""Opt-in P15-67 source handoff checks. Generated tensors, no fit or data."""

import math
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


def new_model():
    return SessionCRT(E.CRT(E.ModelCfg(), torch.zeros(32, 12), torch.ones(32, 12)), emgdec=E)


class Handoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Invent final counters and moments directly. No training or 30k loop.
        torch.manual_seed(0)
        model = new_model()
        for tensor in model.state_dict().values():
            tensor.add_(0.125)
        opt = make_optim(model)
        for group in opt.param_groups:
            group["lr"] = lr_at(29_999, _Schedule)
        for p in model.parameters():
            opt.state[p] = dict(step=torch.tensor(30_000.), exp_avg=torch.zeros_like(p),
                                exp_avg_sq=torch.full_like(p, 0.001))
        state, cls.inner = session_state.capture(model, opt, 30_000, lr_at=lambda k: lr_at(k, _Schedule))
        clock = dict(phase="source", source_ns=HOUR, total_ns=HOUR)
        cls.snapshot = dict(state=state, clock=clock, losses=[80.] * 29_900 + [1., 3.] * 50)
        cls.source = dict(users=108, excluded_users=8, train_users=100, train_sessions=1036,
                          train_frames=sum(range(413, 1449)), train_keys=3108)
        cls.pin = digest(["source-fit-v1", cls.inner, clock, cls.snapshot["losses"]])

    def complete(self, snapshot=None, **kw):
        options = dict(expected_sha256=self.pin, new_model=new_model, lr_at=lr_at, now_ns=lambda: 0,
                       source=self.source, config_sha256=CONFIG, admission_sha256=digest([self.source, CONFIG]))
        return gate.complete(self.snapshot if snapshot is None else snapshot, **(options | kw))

    def test_commit_then_transfer(self):
        receipt, release = self.complete()
        self.assertEqual(receipt, dict(generated_only=True, source=self.source, steps=30_000,
                                       final_train_loss=2., config_sha256=CONFIG, source_sha256=self.pin))
        pin = digest(receipt)
        for committed, expected in ((False, pin), (1, pin), (True, self.pin)):
            with self.assertRaises(ValueError):
                release(committed=committed, expected_receipt_sha256=expected)
        receipt["source"]["train_keys"] += 1
        for expected in (pin, digest(receipt)):
            with self.assertRaises(ValueError):
                release(committed=True, expected_receipt_sha256=expected)
        receipt["source"]["train_keys"] -= 1
        clock, init = release(committed=True, expected_receipt_sha256=pin)
        self.assertEqual(clock.snapshot(), self.snapshot["clock"] | dict(phase="target"))
        with self.assertRaises(ValueError):
            release(committed=True, expected_receipt_sha256=pin)

        p = dict(arm="R", budget=12, seed=64, j=1, attempt=2)
        for slot, source in ((p, self.pin), (p | dict(arm="E"), None),
                             (p | dict(arm="E0"), pin), (p | dict(attempt=3), None)):
            with self.assertRaises(ValueError):
                init(slot, source, f3=f3)

        weights = self.snapshot["state"]["model"]
        for arm in ("R", "E0", "E"):
            def work():
                return init(p | dict(arm=arm), None if arm == "R" else self.pin, f3=f3)

            with patch.object(session_target, "init_target", wraps=session_target.init_target) as call:
                target = clock.run("slot", work, phase="target")
                self.assertEqual(call.call_args.args, (arm, 64, 2))
                if arm == "R":
                    self.assertEqual(set(call.call_args.kwargs), {"f3"})
                else:
                    tensors = call.call_args.kwargs["source"]
                    self.assertEqual(set(tensors), {k[4:] for k in weights if k.startswith("crt.")})
                    self.assertEqual(len(tensors), 78)
            actual = _pins(target.state_dict())
            if arm == "R":
                fresh = actual
            copied = {"R": (), "E0": ("blocks.", "out_norm."), "E": ("blocks.", "out_norm.", "head.")}[arm]
            self.assertEqual(actual, {k: session_target._digest(weights["crt." + k])
                                      if k.startswith(copied) else v for k, v in fresh.items()})

    def test_wrong_admission(self):
        for change in (dict(users=109), dict(train_sessions=1035), dict(train_keys=False),
                       dict(train_frames=1036 * 412), dict(target={}), dict(train_keys=-1)):
            source = self.source | change
            with self.assertRaises(ValueError):
                self.complete(source=source, admission_sha256=digest([source, CONFIG]))
        with self.assertRaises(ValueError):
            self.complete(source=self.source | dict(train_keys=3109))
        with self.assertRaises(ValueError):
            self.complete(config_sha256=self.pin, admission_sha256=digest([self.source, self.pin]))

    def test_incomplete_or_skipped(self):
        history = self.snapshot["losses"]
        for losses in (history[:-1], history + [0.], [None] + history[1:], history[:-1] + [math.nan]):
            with self.assertRaises(ValueError):
                self.complete(self.snapshot | dict(losses=losses))
        with self.assertRaises(ValueError):
            self.complete(self.snapshot | dict(state=self.snapshot["state"] | dict(step=29_999)))

    def test_incorrect_pins_and_tampering(self):
        with self.assertRaises(ValueError):
            self.complete(expected_sha256=self.inner)
        with self.assertRaises(ValueError):
            self.complete(self.snapshot | dict(losses=[1.] + self.snapshot["losses"][1:]))
        state = self.snapshot["state"]
        changed = state["model"] | {"crt.head.bias": state["model"]["crt.head.bias"] + 1}
        with self.assertRaises(ValueError):
            self.complete(self.snapshot | dict(state=state | dict(model=changed)))

    def test_save_before_handoff(self):
        now = 0
        old, release = self.complete(now_ns=lambda: now)
        original = digest(old)
        now = 600 * 10**9
        with self.assertRaisesRegex(RuntimeError, "save"):
            release(committed=True, expected_receipt_sha256=original)
        snapshot, pin = release.snapshot()
        stamp = dict(phase="source", source_ns=HOUR + now, total_ns=HOUR + now)
        self.assertEqual(snapshot["clock"], stamp)
        self.assertEqual(pin, digest(["source-fit-v1", self.inner, stamp, self.snapshot["losses"]]))
        self.assertNotEqual(pin, self.pin)
        for published, expected in ((False, pin), (1, pin), (True, self.pin)):
            with self.assertRaises(ValueError):
                release.saved(expected_sha256=expected, published=published)
            with self.assertRaisesRegex(RuntimeError, "save"):
                release(committed=True, expected_receipt_sha256=original)

        # Simulate independent verification by restoring the detached snapshot.
        verified, _ = self.complete(snapshot, expected_sha256=pin)
        updated = release.saved(expected_sha256=pin, published=True)
        self.assertEqual(updated, verified)
        self.assertEqual(updated, old | dict(source_sha256=pin))
        with self.assertRaises(ValueError):
            release.saved(expected_sha256=pin, published=True)
        with self.assertRaises(ValueError):
            release(committed=True, expected_receipt_sha256=original)
        with self.assertRaises(ValueError):
            release(committed=False, expected_receipt_sha256=digest(verified))
        updated["steps"] -= 1
        with self.assertRaises(ValueError):
            release(committed=True, expected_receipt_sha256=digest(updated))
        updated["steps"] += 1

        now += 17
        clock, init = release(committed=True, expected_receipt_sha256=digest(verified))
        self.assertEqual(clock.snapshot(), dict(phase="target", source_ns=HOUR + now, total_ns=HOUR + now))
        slot = dict(arm="E0", budget=12, seed=60, j=None, attempt=0)
        with self.assertRaises(ValueError):
            init(slot, self.pin, f3=f3)
        target = clock.run("slot", lambda: init(slot, pin, f3=f3), phase="target")
        self.assertTrue(torch.equal(target.out_norm.bias, snapshot["state"]["model"]["crt.out_norm.bias"]))
        with self.assertRaises(ValueError):
            release.snapshot()

    def test_latest_save_and_cap_during_publication(self):
        now = 0
        receipt, release = self.complete(now_ns=lambda: now)
        now = 600 * 10**9
        _, stale = release.snapshot()
        now += 1
        _, latest = release.snapshot()
        with self.assertRaises(ValueError):
            release.saved(expected_sha256=stale, published=True)
        receipt["final_train_loss"] = 1.
        with self.assertRaises(ValueError):
            release.saved(expected_sha256=latest, published=True)
        receipt["final_train_loss"] = 2.
        now = 7 * HOUR
        updated = release.saved(expected_sha256=latest, published=True)
        with self.assertRaisesRegex(RuntimeError, "cap"):
            release(committed=True, expected_receipt_sha256=digest(updated))
        snapshot, _ = release.snapshot()
        self.assertEqual(snapshot["clock"], dict(phase="source", source_ns=8 * HOUR, total_ns=8 * HOUR))

    def test_cap_on_commit(self):
        clock = dict(phase="source", source_ns=8 * HOUR - 1, total_ns=8 * HOUR - 1)
        pin = digest(["source-fit-v1", self.inner, clock, self.snapshot["losses"]])
        receipt, release = self.complete(self.snapshot | dict(clock=clock), expected_sha256=pin,
                                         now_ns=iter([0, 1]).__next__)
        with self.assertRaisesRegex(RuntimeError, "cap"):
            release(committed=True, expected_receipt_sha256=digest(receipt))


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.f3_outcomes import session_state, session_target, source_gate as gate
    from tools.f3_outcomes.check_session_target import EXP, F3, _isolated, _pins
    from tools.f3_outcomes.session_clock import HOUR
    from tools.f3_outcomes.session_input import SessionCRT, make_optim
    from tools.f3_outcomes.session_step import _Schedule
    from tools.f3_outcomes.source_admission import digest
    from tools.f3_outcomes.stage_zero import _CONFIG as CONFIG

    deps = dict(torch=torch, nn=torch.nn, F=torch.nn.functional)
    folder = EXP / "2026-11-16-p11-01-emg-decoder"
    E = _isolated(folder / "emgdec.py", ("CRT", "CausalBlock", "RingEncoder", "ModelCfg", "AugCfg", "augment"),
                  N_EL=16, N_CH=32, N_BANDS=12, **deps)
    lr_at = _isolated(folder / "train.py", ("lr_at",), E=E, math=math).lr_at
    e1 = _isolated(EXP / "2026-11-19-p15-08-e1-cross-body/e1.py", ("TrunkCfg",))
    e1.BLANK = 0
    f3 = _isolated(F3 / "f3s.py", ("Net", "SessionLayers", "blank_bias", "init_target"), ED=E, e1=e1, **deps)
    f3.e1 = e1
    unittest.main(argv=["check_source_gate"])
