"""Opt-in P15-67 CPU check of the actual source and target schedule boundary."""

from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class Handoff(unittest.TestCase):
    def setUp(self):
        # Keep the real transfer dimensions. Reduce only depth and source batch.
        cfg = src.s.E.ModelCfg(dilations=(1,))
        self.enterContext(patch.object(src.s.E, "ModelCfg", return_value=cfg))
        self.enterContext(patch.object(t.e1, "TrunkCfg", return_value=replace(t.tiny, d=cfg.d)))
        self.c = src.Checks()
        self.addCleanup(self.c.doCleanups)
        self.c.setUp()
        self.prior = self.c.prior(29_999, 7 * HOUR)
        self.pin = None

    def release(self):
        def confirm(kind, aggregate):
            verified = self.c.confirm(kind, aggregate)
            if kind == "source":
                self.c.now += 13  # charged after the final source file was saved
            return verified

        # The existing fixture calls source_run.run, including stage zero,
        # atomic checkpoint verification, confirmation and source_gate.complete.
        result = self.c.drive(previous=self.prior, confirm=confirm)
        self.assertEqual((self.c.draws, result.reason), ([29_999], "ready"))
        self.assertEqual(result.receipt, self.c.reports[-1])
        self.assertEqual(result.receipt["source_sha256"], result.checkpoint.snapshot_sha256)
        elapsed = result.checkpoint.clock["source_ns"] + 13
        self.assertEqual(elapsed, 7 * HOUR + 20)
        self.assertEqual(result.handoff[0].snapshot(), dict(phase="target", source_ns=elapsed, total_ns=elapsed))
        return result

    def retain(self, pin, previous):
        self.assertEqual(previous, self.pin)
        self.pin = pin
        return pin

    def store(self):
        return Store(self.c.path.parent, study_sha256=src.STUDY, replace_retry=src.replace, retain=self.retain)

    def transfer(self, result, arm, source):
        # Use exactly the generated admission's sessions and first 12 references.
        admission = self.c.admission
        sessions, read = admission["sessions"], admission["read_train"]
        pairs = tuple(read(x.key) for day in sessions for x in day.trials[:12])
        pool = t.prepare(sessions, 12, read, t.held["read_bins"], metadata_sha256=admission["pins"].metadata,
                         prefix_sha256=t.h.reference_digest(pairs), f3=t.f3)
        _, _, test = src.h2.data.__wrapped__()
        self.assertEqual(src.h2.digest(test), admission["receipt"].test_sha256)
        roster = tuple((k.uid, len(text)) for k, text in test.items())

        # Start R from scratch. For each transfer, seed only earlier results,
        # leaving the scheduler to construct the next model and optimizer.
        history = []
        count = ("R", "E0", "E").index(arm)
        prior = t.f3.prior_loss(pool.labels, [2 * len(x) for x in pool.bins])
        for item in dst.gen.study("tie")[:count]:
            meta = dict(item.result, prior_loss=prior, final_train_loss=0.1, trained=True, test_cer_final=1.,
                        source_sha256=None if item.result["arm"] == "R" else source)
            del meta["c1_shuffled_cer"]
            rows = tuple(row._replace(uid=uid, ref=n, edits=n) for row, (uid, n) in zip(item.trials, roster))
            history.append(dst.gen.Attempt(meta, rows))
        if history:
            data = target_run.session_archive.encode(history, roster=roster, source_sha256=source,
                                                     reason="interruption")
            initial = target_run.Boundary(data, result.handoff[0].snapshot(), None, False)
            with self.store() as store:
                store.publish(initial, None)
        with self.store() as store:
            resume = store.resume(self.pin) if history else None
            return target_run.run(result.handoff, study_sha256=src.STUDY, source_sha256=source,
                                  roster=roster, pools={12: pool}, held={}, controls=admission["controls"],
                                  f3=t.f3, rules=dst.gen.rules, path_for=store.path_for, replace_retry=src.replace,
                                  publish=store.publish, resume=resume, expected_sha256=self.pin)

    def check_transfer(self, arm):
        result = self.release()
        source = result.receipt["source_sha256"]
        state = src.restart.load_source(self.c.path, study_sha256=src.STUDY, expected=result.checkpoint)
        weights = state["state"]["model"]
        fresh = session_target.init_target("R", 60, f3=t.f3).state_dict()
        trunk = ("blocks.", "out_norm.")
        copied = {"R": (), "E0": trunk, "E": trunk + ("head.",)}[arm]
        original = target_step.target_step

        def observe(model, opt, batch, **kw):
            self.assertEqual((kw["pending"]["arm"], kw["step"], len(opt.state)), (arm, 0, 0))
            self.assertFalse(torch.equal(fresh["head.bias"], weights["crt.head.bias"]))
            for key, tensor in model.state_dict().items():
                expected = weights["crt." + key] if key.startswith(copied) else fresh[key]
                self.assertTrue(torch.equal(tensor, expected), key)
            update = original(model, opt, batch, **kw)
            self.assertEqual((update.step, update.skipped), (1, 0))
            self.c.now += 17 * HOUR  # cross total cap only with carried source time
            return update

        with patch.object(target_step, "target_step", side_effect=observe) as spy:
            _, text, _ = self.transfer(result, arm, source)
        self.assertEqual(spy.call_count, 1)
        report = json.loads(text)
        self.assertEqual((report["reason"], report["source_sha256"]), ("cap", source))
        self.assertEqual(report["counts"]["attempts"], ("R", "E0", "E").index(arm))
        with self.store() as store:
            saved = store.resume(self.pin)
        self.assertEqual(saved.active.clock, saved.clock)
        self.assertEqual(saved.clock, dict(phase="target", source_ns=7*HOUR + 20, total_ns=24*HOUR + 20))

    def test_fresh_schedule_starts_with_scratch(self):
        self.check_transfer("R")

    def test_trunk_and_fresh_head(self):
        self.check_transfer("E0")

    def test_trunk_and_transferred_head(self):
        self.check_transfer("E")

    def test_wrong_source_refused_before_transfer(self):
        result = self.release()
        with patch.object(target_step, "target_step", side_effect=AssertionError), \
                self.assertRaisesRegex(ValueError, "wrong transfer source"):
            self.transfer(result, "E0", self.prior.snapshot_sha256)

    def test_stop_before_last_update(self):
        result = self.c.drive(previous=self.prior, request=lambda: "stop")
        self.assertEqual((result.exit_code, result.receipt, result.handoff), (3, None, None))
        self.assertFalse(self.c.draws or self.c.reports)


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import torch

    if (not __debug__ or torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.f3_outcomes import session_target, target_run, target_step
    from tools.f3_outcomes.check_session_restart import fixtures
    from tools.f3_outcomes.session_clock import HOUR
    from tools.f3_outcomes.target_store import Store

    src = fixtures("check_source_run.py")
    dst = fixtures("check_target_run.py")
    t = dst.t
    unittest.main(argv=["check_schedule_handoff"])
