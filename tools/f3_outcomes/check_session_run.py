"""Opt-in generated CPU checks. Private throwaway source and target files only."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


class Checks(unittest.TestCase):
    def setUp(self):
        c = self.c = src.Checks()
        self.addCleanup(c.doCleanups)
        c.setUp()
        self.root = c.path.parent / "targets"
        self.root.mkdir()
        self.original = self.source = c.prior(29_999, 7 * HOUR)
        self.pin = self.stop = None

        a = c.admission
        pairs = tuple(a["read_train"](x.key) for day in a["sessions"] for x in day.trials[:12])
        pool = t.prepare(a["sessions"], 12, a["read_train"], t.held["read_bins"],
                         metadata_sha256=a["pins"].metadata, prefix_sha256=t.h.reference_digest(pairs), f3=t.f3)
        _, _, test = src.h2.data.__wrapped__()
        self.args = dict(study_sha256=src.STUDY, admission=a, read_moments=c.moments, store=None,
                         new_model=c.model, lr_at=src.s.lr_at, now_ns=lambda: c.now, request=lambda: None,
                         bind_stop=lambda stop: setattr(self, "stop", stop), replace_retry=src.replace,
                         confirm=self.confirm, latest=self.latest, retain_source=self.retain_source,
                         retain_target=self.retain_target, roster=tuple((k.uid, len(v)) for k, v in test.items()),
                         pools={12: pool}, held={}, f3=t.f3, rules=dst.gen.rules)
        self.enterContext(patch.object(t.f3, "evaluate", side_effect=AssertionError))

    def latest(self, study):
        self.assertEqual(study, src.STUDY)
        return self.source, self.pin

    def retain_source(self, checkpoint):
        pin = self.c.retain(checkpoint)
        self.source = checkpoint
        return pin

    def retain_target(self, pin, prior):
        self.assertEqual(prior, self.pin)
        self.pin = pin
        return pin

    def confirm(self, kind, report):
        answer = self.c.confirm(kind, report)
        if kind == "source":
            self.c.now += 13
        return answer

    def drive(self, **changes):
        args = dict(self.args, previous=self.source, target_sha256=self.pin)
        return session.run(self.c.path, self.root, **(args | changes))

    def read(self):
        with session.target_store.Store(self.root, study_sha256=src.STUDY, replace_retry=src.replace,
                                        retain=self.retain_target) as disk:
            return disk.resume(self.pin)

    def test_scratch_pause_disk_resume_and_cap(self):
        steps = []
        original = dst.target_step.target_step

        def step(*args, **kw):
            self.assertEqual(kw["pending"]["arm"], "R")
            self.assertEqual(kw["step"], len(steps))
            self.assertLess(len(steps), 2)
            result = original(*args, **kw)
            steps.append(result.step)
            self.c.now += 3 if len(steps) == 1 else 17 * HOUR
            if len(steps) == 1:
                self.stop("pause")
            return result

        with patch.object(dst.target_step, "target_step", side_effect=step):
            first = self.drive()
            self.assertEqual((first.stage, first.exit_code, first.checkpoint), ("target", 3, self.source))
            self.assertEqual(first.receipt, self.c.reports[-1])
            report = json.loads(first.summary[0])
            self.assertEqual(report["source_sha256"], self.source.snapshot_sha256)
            self.assertNotEqual(report["source_sha256"], self.source.file_sha256)
            old = self.read()
            self.assertEqual(old.active.clock, old.clock)
            self.assertEqual(old.clock, dict(source_ns=7*HOUR+20, total_ns=7*HOUR+23, phase="target"))
            self.c.now += 80 * HOUR  # downtime
            parent = self.pin
            with patch.object(session.target_run, "_fresh", side_effect=AssertionError):
                end = self.drive()
                self.assertEqual(self.read().clock, dict(old.clock, total_ns=24*HOUR+36))
                self.assertNotEqual(self.pin, parent)
                with patch.object(session.target_run, "run", side_effect=AssertionError):
                    self.assertEqual(self.drive().summary, end.summary)
            with self.assertRaises(ValueError):
                self.drive(target_sha256=parent)
            with self.assertRaises(ValueError):
                self.drive(previous=self.original)
        self.assertEqual((self.c.draws, steps), ([29_999], [1, 2]))
        report = json.loads(end.summary[0])
        self.assertEqual((report["reason"], report["counts"]["attempts"]), ("cap", 0))

    def test_source_stop_and_cap(self):
        with patch.object(session.target_run, "run", side_effect=AssertionError):
            paused = self.drive(request=lambda: "stop")
            self.assertEqual((paused.stage, paused.exit_code, paused.summary), ("stop", 3, None))
            self.assertFalse(self.c.draws)
            original = self.c.draw

            def cross(k):
                self.c.now += HOUR
                return original(k)

            self.c.sampler.return_value.batch_at = cross
            capped = self.drive()
            self.assertEqual((capped.stage, capped.receipt, capped.summary), ("cap", None, None))
            self.assertFalse(self.c.reports or list(self.root.iterdir()))

    def test_unexpected_target_or_override(self):
        with self.assertRaises(TypeError):
            self.drive(released=(None, None))
        with self.assertRaises(TypeError):
            self.drive(source_sha256=src.STUDY)
        (self.root / "unknown").touch()
        with self.assertRaisesRegex(ValueError, "unexpected target"):
            self.drive()
        self.assertFalse(self.c.draws or self.c.seen)

    def test_stop_at_handoff_and_reverify_before_resume(self):
        with patch.object(session.target_run, "_fresh", side_effect=AssertionError):
            result = self.drive(bind_stop=lambda stop: stop("stop"))
            self.assertEqual(result.exit_code, 3)
            self.assertIsNone(self.read().active)
            with self.assertRaisesRegex(ValueError, "stale study heads"):
                self.drive(target_sha256=None)
            with patch.object(session.target_run, "run", side_effect=AssertionError):
                with self.assertRaisesRegex(ValueError, "source commitment"):
                    self.drive(confirm=lambda k, a: (src.digest(a), k == "admission"))
        self.assertEqual(self.c.draws, [29_999])

    def test_incomplete_source_cannot_resume_target(self):
        self.pin = "a" * 64
        with self.assertRaisesRegex(ValueError, "completed source"):
            self.drive()
        self.assertFalse(self.c.draws or self.c.seen)

    def refused(self, change):
        def confirm(kind, aggregate):
            ok = self.confirm(kind, aggregate)
            return change(ok) if kind == "source" else ok

        with patch.object(session.target_run, "run", side_effect=AssertionError), self.assertRaises(ValueError):
            self.drive(confirm=confirm)
        self.assertIsNone(self.stop)
        self.assertIsNone(self.pin)

    def test_uncommitted_source(self):
        self.refused(lambda ok: (ok[0], False))

    def test_stale_commitment(self):
        self.refused(lambda ok: (self.original.snapshot_sha256, True))

    def test_stale_external_checkpoint(self):
        def revert(ok):
            self.source = self.original
            return ok
        self.refused(revert)

    def test_post_confirmation_file_change(self):
        def corrupt(ok):
            with self.c.path.open("ab") as f:
                f.write(b"changed")
            return ok
        self.refused(corrupt)

    def test_target_appears_during_confirmation(self):
        def conflict(ok):
            (self.root / "unexpected").touch()
            return ok
        self.refused(conflict)


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import torch

    if (not __debug__ or torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.f3_outcomes import session_run as session
    from tools.f3_outcomes.check_session_restart import fixtures
    from tools.f3_outcomes.session_clock import HOUR

    src = fixtures("check_source_run.py")
    dst = fixtures("check_target_run.py")
    t = dst.t
    unittest.main(argv=["check_session_run"])
