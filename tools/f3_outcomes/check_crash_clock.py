"""Opt-in P15-67 crash-clock checks. Tiny generated CPU checkpoints only."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch


def meter(study, parent, *stamps):
    return dict(study_sha256=study, readings=stamps,
                expected_sha256=digest(["crash-clock-v1", study, parent, stamps]))


def source_stamp(n):
    return dict(phase="source", source_ns=n, total_ns=n)


def target_stamp(n):
    return dict(phase="target", source_ns=7 * HOUR, total_ns=n)


class Source(unittest.TestCase):
    def setUp(self):
        self.c = c = src.Checks()
        self.addCleanup(c.doCleanups)
        c.setUp()
        self.path = c.path
        self.old = c.prior(29999, 7 * HOUR)
        c.path = self.path.with_name("successor")
        self.c.now = 100 * HOUR  # arbitrary new origin, including long downtime

    def recover(self, *totals, **changes):
        def retain(child, prior):
            self.assertEqual(prior, self.old.file_sha256)
            return self.c.retain(child)

        args = meter(src.STUDY, self.old.file_sha256, *map(source_stamp, totals))
        args.update(previous=self.old, new_model=src.s.new_model,
                    lr_at=src.s.lr_at, replace_retry=src.replace, retain=retain)
        return crash.source(self.path, self.c.path, **(args | changes))

    def test_two_crashes_one_final_step(self):
        final = 7 * HOUR + 30
        # The first child was written but independently confirmed unretained.
        with self.assertRaises(OSError):
            self.recover(final - 20, retain=Mock(side_effect=OSError))
        self.c.path = self.path.with_name("second")
        child = self.recover(final - 20, final, final)
        self.assertEqual(child.clock, source_stamp(final))
        self.assertNotEqual(child.snapshot_sha256, self.old.snapshot_sha256)
        a = restart.load_source(self.path, study_sha256=src.STUDY, expected=self.old)
        b = restart.load_source(self.c.path, study_sha256=src.STUDY, expected=child)
        self.assertTrue(restart._same(a["state"], b["state"]))
        self.assertEqual(a["losses"], b["losses"])
        result = self.c.drive(previous=child)
        self.assertEqual((result.reason, self.c.draws), ("ready", [29999]))
        self.assertEqual(result.handoff[0].snapshot(), dict(source_stamp(final + 7), phase="target"))
        self.assertEqual(self.old.clock, source_stamp(7 * HOUR))
        restart.load_source(self.path, study_sha256=src.STUDY, expected=self.old)

    def test_recovered_source_at_cap(self):
        child = self.recover(8 * HOUR)
        result = self.c.drive(previous=child)
        self.assertEqual((result.reason, result.checkpoint), ("cap", child))
        self.assertFalse(self.c.draws or self.c.seen or self.c.reports or result.handoff)

    def test_incomplete_or_stale_receipts(self):
        n = 7 * HOUR + 8
        stale = meter(src.STUDY, self.old.file_sha256, source_stamp(n - 1))["expected_sha256"]
        for totals, changes in [
            ((), {}), ((n,), dict(expected_sha256=None)), ((n,), dict(expected_sha256=stale)),
            ((7 * HOUR - 1,), {}), ((n, n - 1), {}), ((True,), {}),
            ((n,), dict(study_sha256=dst.STUDY)), ((n,), dict(readings=(target_stamp(n),))),
            ((n,), dict(expected_sha256=meter(src.STUDY, dst.STUDY, source_stamp(n))["expected_sha256"])),
        ]:
            with self.assertRaises(ValueError):
                self.recover(*totals, **changes)
        self.assertFalse(self.c.path.exists() or self.c.saved)
        self.c.retain = Mock(return_value=None)
        with self.assertRaisesRegex(ValueError, "unconfirmed"):
            self.recover(n)
        restart.load_source(self.path, study_sha256=src.STUDY, expected=self.old)


class Target(unittest.TestCase):
    def store(self):
        def retain(pin, prior):
            self.assertEqual(self.head, prior)
            self.head = pin
            return pin

        return Store(self.root, study_sha256=dst.STUDY, replace_retry=dst.replace, retain=retain)

    def setUp(self):
        self.c = c = dst.Checks()
        self.addCleanup(c.doCleanups)
        c.setUp()
        self.root = c.options["path_for"](0).parent
        self.head = None
        clock = Clock(lambda: 0, state=target_stamp(9 * HOUR))
        pins = restart.Pins(dst.STUDY, t.SOURCE, t.report.evidence_digest(t.roster, ()))
        job = restart.Target((), t.pool, roster=t.roster, pins=pins, clock=clock,
                             open_slot=lambda p, s: t.resumed(p, s, k=799), controls=t.controls, f3=t.f3)
        with self.store() as store:
            active = restart.save_target(store.path_for(0), job, replace_retry=dst.replace)
            data = run.session_archive.encode((), roster=t.roster, source_sha256=t.SOURCE, reason="interruption")
            self.old = run.Boundary(data, target_stamp(9 * HOUR + 4), active, False)
            self.parent = store.publish(self.old, None)

    def recover(self, store, *stamps, **changes):
        args = dict(parent_sha256=self.parent, source_sha256=t.SOURCE, roster=t.roster,
                    controls=t.controls, **meter(dst.STUDY, self.parent, *stamps))
        return crash.target(store, **(args | changes))

    def check_cap(self, remaining):
        c = self.c
        c.now = 200 * HOUR
        step = dst.target_step.target_step
        completed = []

        def tick(*args, **kw):
            self.assertEqual(kw["step"], 799)
            result = step(*args, **kw)
            completed.append(result.step)
            c.now += 7
            return result

        with self.store() as store:
            child, pin = self.recover(store, target_stamp(10 * HOUR), target_stamp(24 * HOUR - remaining))
            self.assertEqual(child.active, self.old.active)
            self.assertEqual(child.clock, target_stamp(24 * HOUR - remaining))
            c.clock = Clock(lambda: c.now, state=child.clock)
            with patch.object(dst.target_step, "target_step", side_effect=tick), \
                    patch.object(t.f3, "evaluate", side_effect=AssertionError), \
                    patch.object(run, "_fresh", side_effect=AssertionError):
                _, report = c.drive(resume=child, expected_sha256=pin, path_for=store.path_for,
                                    publish=store.publish)
            self.assertEqual(completed, [800] if remaining else [])
            self.assertEqual((report["reason"], report["counts"]["attempts"]), ("cap", 0))
        with self.store() as store:
            self.assertEqual(store.resume(self.head).clock, target_stamp(24 * HOUR))
        with self.store() as store:
            self.assertEqual(store.resume(self.parent), self.old)

    def test_total_cap_before_slot(self):
        self.check_cap(0)

    def test_total_cap_before_evaluation(self):
        self.check_cap(7)

    def test_wrong_identity_phase_source_or_boundary_clock(self):
        n = 10 * HOUR
        for stamps, changes in [
            ((target_stamp(n),), dict(source_sha256=src.STUDY)),
            ((target_stamp(n),), dict(study_sha256=src.STUDY)),
            ((target_stamp(n),), dict(expected_sha256=self.parent)),
            ((self.old.active.clock,), {}), ((source_stamp(n),), {}),
            ((dict(target_stamp(n), source_ns=0),), {}),
            ((target_stamp(n), target_stamp(n - 1)), {}),
        ]:
            with self.store() as store, self.assertRaises(ValueError):
                self.recover(store, *stamps, **changes)
            self.assertEqual(self.head, self.parent)


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import torch

    if (not __debug__ or torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.f3_outcomes import crash_clock as crash, session_restart as restart, target_run as run
    from tools.f3_outcomes.check_session_restart import fixtures
    from tools.f3_outcomes.session_clock import Clock, HOUR
    from tools.f3_outcomes.source_admission import digest
    from tools.f3_outcomes.target_store import Store

    src = fixtures("check_source_run.py")
    dst = fixtures("check_target_run.py")
    t = dst.t
    unittest.main(argv=["check_crash_clock"])
