"""Opt-in generated CPU checks. Only temporary private checkpoint files."""

import json
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch


STUDY = "b" * 64


class Checks(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.assertNotIn(ROOT, self.root.parents)
        self.pin = None
        self.now = 0
        self.clock = Clock(lambda: self.now, state=dict(source_ns=1, total_ns=1, phase="target"))
        self.archive = run.session_archive.encode((), roster=t.roster, source_sha256=t.SOURCE,
                                                  reason="interruption")

    def retain(self, pin, prior):
        if prior != self.pin:
            raise ValueError("stale external head")
        self.pin = pin
        return pin

    def store(self, **changes):
        return Store(self.root, **(dict(study_sha256=STUDY, replace_retry=replace,
                                        retain=self.retain) | changes))

    def checkpoint(self, store, k=798, previous=None, study=STUDY):
        pins = restart.Pins(study, t.SOURCE, t.report.evidence_digest(t.roster, ()))
        job = restart.Target((), t.pool, pins=pins, roster=t.roster, controls=t.controls,
                             open_slot=lambda p, src: t.resumed(p, src, k=k), f3=t.f3, clock=self.clock)
        active = restart.save_target(store.path_for(0), job, previous=previous, replace_retry=replace)
        return run.Boundary(self.archive, active.clock.copy(), active, False)

    def first(self):
        with self.store() as store:
            boundary = self.checkpoint(store)
            self.assertEqual(store.publish(boundary, None), boundary.pin(STUDY))
        return boundary

    def test_run_resumes_into_scoring(self):
        boundary = self.first()
        prior = self.pin
        with self.store() as store:
            resumed = store.resume(prior)
            self.assertEqual(resumed, boundary)

            def publish(item, expected):
                pin = store.publish(item, expected)
                self.clock.request("pause")
                return pin

            code, text, _ = run.run(
                (self.clock, Mock(side_effect=AssertionError)), study_sha256=STUDY,
                source_sha256=t.SOURCE, roster=t.roster, pools={12: t.pool}, held=t.held,
                controls=t.controls, f3=t.f3, rules=rules, path_for=store.path_for,
                replace_retry=replace, publish=publish, resume=resumed, expected_sha256=prior)
            self.assertEqual(code, 3)
            self.assertEqual(json.loads(text)["counts"]["attempts"], 1)
        with self.store() as store:
            self.assertIsNone(store.resume(self.pin).active)
        with self.store() as store:
            self.assertEqual(store.resume(prior), boundary)

    def test_unpublished_replacement_and_scratch_overwrite(self):
        first = self.first()
        with self.store() as store:
            store.resume(self.pin)
            self.checkpoint(store, k=799, previous=first.active)
            # Exit before the new boundary is published.
        with self.store() as store:
            self.assertEqual(store.resume(self.pin), first)
            store.path_for(0).write_bytes(b"overwritten")
            with self.assertRaises(ValueError):
                store.publish(first, self.pin)
        with self.store() as store:
            self.assertEqual(store.resume(self.pin), first)

    def test_failed_replace_or_ack_preserves_previous(self):
        first = self.first()
        old = self.pin
        for options, error in ((dict(replace_retry=Mock(side_effect=OSError)), OSError),
                               (dict(retain=Mock(return_value=None)), ValueError)):
            with self.store(**options) as store:
                store.resume(old)
                later = self.checkpoint(store, k=799, previous=first.active)
                with self.assertRaises(error):
                    store.publish(later, old)
            self.assertEqual(self.pin, old)
            with self.store() as store:
                self.assertEqual(store.resume(old), first)

    def test_interrupted_manifest_then_lost_ack(self):
        first = self.first()
        old = self.pin

        def interrupt(src, dst, *, log):
            if dst.name.startswith("boundary-"):
                raise KeyboardInterrupt
            replace(src, dst, log=log)

        def lost(pin, prior):
            self.retain(pin, prior)
            raise OSError("lost acknowledgment")

        with self.store(replace_retry=interrupt) as store:
            store.resume(old)
            later = self.checkpoint(store, k=799, previous=first.active)
            with self.assertRaises(KeyboardInterrupt):
                store.publish(later, old)
        self.assertEqual(self.pin, old)
        with self.store(retain=lost) as store:
            store.resume(old)
            again = self.checkpoint(store, k=799, previous=first.active)
            self.assertEqual(again, later)
            with self.assertRaises(OSError):
                store.publish(again, old)
        self.assertNotEqual(self.pin, old)
        for pin, expected in ((old, first), (self.pin, later)):
            with self.store() as store:
                self.assertEqual(store.resume(pin), expected)

    def test_clock_only_change_shares_payload(self):
        first = self.first()
        old = self.pin
        self.now = 5
        with self.store() as store:
            store.resume(old)
            later = self.checkpoint(store, previous=first.active)
            self.assertNotEqual(later.active.file_sha256, first.active.file_sha256)
            store.publish(later, old)
        self.assertEqual(len(list(self.root.glob("tensors-*"))), 1)
        for pin, expected in ((old, first), (self.pin, later)):
            with self.store() as store:
                self.assertEqual(store.resume(pin), expected)

    def test_wrong_predecessor_and_clock(self):
        first = self.first()
        old = self.pin
        with self.store() as store:
            store.resume(old)
            with self.assertRaises(ValueError):
                store.publish(first, None)
            with self.assertRaises(ValueError):
                store.publish(first._replace(active=None), old)
            later = first._replace(clock=dict(first.clock, total_ns=3))
            store.publish(later, old)
            with self.assertRaises(ValueError):
                store.publish(first, self.pin)
        with self.store() as store:
            store.resume(old)
            with self.assertRaisesRegex(ValueError, "stale external"):
                store.publish(first, old)

    def test_binding_and_active_receipt(self):
        with self.store() as store:
            first = self.checkpoint(store)
            for change in (dict(source_sha256="c" * 64), dict(roster=t.roster[::-1])):
                args = dict(roster=t.roster, source_sha256=t.SOURCE, reason="interruption")
                other = run.session_archive.encode((), **(args | change))
                with self.assertRaises(ValueError):
                    store.publish(first._replace(archive=other), None)
            for active in (first.active._replace(snapshot_sha256=STUDY),
                           first.active._replace(file_sha256=STUDY),
                           first.active._replace(clock=dict(first.clock, total_ns=2))):
                with self.assertRaises(ValueError):
                    store.publish(first._replace(active=active), None)
            self.assertIsNone(self.pin)

    def test_corruption_of_each_part(self):
        self.first()
        for kind in ("boundary", "archive", "header", "tensors"):
            path, = self.root.glob(kind + "-*")
            raw = path.read_bytes()
            path.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
            with self.store() as store, self.assertRaises(ValueError):
                store.resume(self.pin)
            path.write_bytes(raw)

    def test_untrusted_names_and_wrong_study(self):
        self.first()
        with self.store(study_sha256="d" * 64) as store:
            with self.assertRaises(ValueError):
                store.resume(self.pin)
            for n in (True, -1, "../file"):
                with self.assertRaises(ValueError):
                    store.path_for(n)
            with self.assertRaises(ValueError):
                store.resume("../file")


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    ROOT = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(ROOT))
    from tools.f3_outcomes import session_restart as restart, target_run as run
    from tools.f3_outcomes.check_session_restart import fixtures
    from tools.f3_outcomes.session_clock import Clock
    from tools.f3_outcomes.target_store import Store
    from tools.f3_outcomes.test_session_report import rules

    t = fixtures("check_target_attempt.py")
    replace = runpy.run_path(str(ROOT / "src/fidetype/utils/atomic.py"))["replace_retry"]
    unittest.main(argv=["check_target_store"])
