"""Opt-in generated scheduling and tiny CPU restart checks. No real inputs."""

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
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.assertFalse(root.is_relative_to(ROOT))
        self.now = 0
        self.clock = Clock(lambda: self.now, state=dict(source_ns=1, total_ns=1, phase="target"))
        self.last = self.pin = None
        self.counts = []
        self.options = dict(study_sha256=STUDY, source_sha256=t.SOURCE, roster=t.roster,
                            pools={12: t.pool}, held=t.held, controls=t.controls, f3=t.f3, rules=gen.rules,
                            path_for=lambda n: root / str(n), replace_retry=replace, publish=self.publish)

    def publish(self, boundary, prior):
        self.assertEqual(self.pin, prior)
        self.last, self.pin = boundary, boundary.pin(STUDY)
        self.counts.append(len(json.loads(boundary.archive)["attempts"]))
        return self.pin

    def drive(self, initialize=None, **kw):
        args = dict(self.options, resume=self.last, expected_sha256=self.pin)
        code, text, md = run.run((self.clock, initialize), **(args | kw))
        self.output = text, md
        report = json.loads(text)
        self.assertTrue(report["generated_only"])
        self.assertIn("Synthetic", md)
        if report["status"] == "incomplete":
            self.assertTrue({"primary", "coverage", "d_core", "d_all"}.isdisjoint(report))
        return code, report

    def test_full_generated_table(self):
        attempts = gen.study()
        commits = self.counts

        class Double:
            # Only slot mechanics are doubled. Replay and aggregate rules are real.
            def __init__(self, history, pool, *, clock, pins, roster, controls, **kw):
                n = len(history)
                assert commits == list(range(1, n + 1))
                assert pins.evidence == t.report.evidence_digest(roster, history)
                self.attempt = clock.run("slot", lambda: attempts[n], phase="target")
                assert pool == self.attempt.result["budget"]
                self.progress = {"step": self.attempt.result["steps"]}
                rows = tuple(a.result for a in (*history, self.attempt))
                self.replay = run.prefix(rows, controls=controls, source_sha256=pins.source)

            def finish(self, **kw):
                return self.attempt

        args = dict(controls=gen.controls, roster=gen.ROSTER, pools={b: b for b in gen.controls.STEPS})
        with patch.object(run.restart, "Target", Double):
            _, report = self.drive(**args)
        self.assertEqual(report["status"], "complete")
        self.assertEqual(report["counts"], dict(attempts=123, normals=45, first_draws=45, extras=30,
                                                retries=3, flagged=1, c1_applicable=30))
        self.assertEqual(self.counts, list(range(1, 124)))
        self.assertEqual(self.last.archive, run.session_archive.encode(
            attempts, roster=gen.ROSTER, source_sha256=gen.SOURCE))

    def test_released_initializer_periodic_save_and_cap(self):
        # Synthetic final source counters. Only the fresh R slot is opened.
        snap, pin = s.boundary(30_000)
        counts = dict(users=108, excluded_users=8, train_users=100, train_sessions=1036,
                      train_frames=1036*420, train_keys=3108)
        receipt, gate = source_gate.complete(
            snap, expected_sha256=pin, source=counts, config_sha256=_CONFIG,
            admission_sha256=s.digest([counts, _CONFIG]), new_model=s.new_model,
            lr_at=s.lr_at, now_ns=lambda: self.now)
        self.clock, init = gate(committed=True, expected_receipt_sha256=s.digest(receipt))
        self.options.update(source_sha256=pin)
        original = target_step.target_step

        def tick(*args, **kw):
            update = original(*args, **kw)
            self.now = SAVE_NS if update.step == 1 else 24 * HOUR
            return update

        with patch.object(target_step, "target_step", side_effect=tick) as steps:
            code, result = self.drive(init)
        self.assertIsNone(code)
        self.assertEqual((result["reason"], result["counts"]["attempts"]), ("cap", 0))
        self.assertEqual((steps.call_count, self.counts), (2, [0, 0]))
        self.assertEqual(self.last.active.clock["total_ns"], 24 * HOUR)
        self.assertEqual(self.drive()[1], result)
        self.assertEqual(self.counts, [0, 0])
        self.clock = Clock(lambda: 0, state=dict(self.last.clock, total_ns=1))
        with self.assertRaisesRegex(ValueError, "rewind"):
            self.drive()

    def test_cap_between_normal_and_c1_has_no_attempt_credit(self):
        evaluate = t.f3.evaluate

        def cross(*args, **kwargs):
            self.now = 24 * HOUR
            return evaluate(*args, **kwargs)

        with patch.object(run, "_fresh", side_effect=lambda _, p, src, *a: t.resumed(p, src)), \
                patch.object(t.f3, "evaluate", side_effect=cross) as scoring:
            _, result = self.drive()
        self.assertEqual(scoring.call_count, 1)
        self.assertIsNotNone(self.last.active)
        self.assertEqual((self.counts, result["reason"], result["counts"]["unfinished"]), ([0], "cap", 90))
        self.assertNotIn("nonfinite evaluation", "".join(self.output).lower())

    def test_retry_pause_restart_then_extra_draws(self):
        opened = []

        def near_end(init, p, source, controls, f3):
            opened.append((p["arm"], p["j"], p["attempt"]))
            fail = opened[-1] == ("R", 0, 0)
            model, opt, state = t.resumed(p, source, k=798, failed=fail)
            if p["attempt"]:
                opt.register_step_post_hook(lambda *args: self.clock.request("pause"))
            if p["j"] == 2:
                # Stop at the last scoring boundary, crediting that entire draw.
                self.options["held"]["read_test"] = stop
            return model, opt, state

        def stop(key):
            self.clock.request("stop")
            return t.held["read_test"](key)

        self.options["held"] = t.held.copy()
        with patch.object(run, "_fresh", side_effect=near_end):
            code, result = self.drive()
            self.assertEqual((code, self.counts), (3, [1, 2, 3, 4, 4]))
            self.assertEqual(result["counts"]["first_draws"], 0)
            self.now += 50 * HOUR
            self.clock = Clock(lambda: self.now, state=self.last.clock)
            code, result = self.drive()
        self.assertEqual(code, 3)
        self.assertEqual(opened, [("R", None, 0), ("E0", None, 0), ("E", None, 0),
                                  ("R", 0, 0), ("R", 0, 1), ("R", 1, 0), ("R", 2, 0)])
        self.assertEqual(self.counts, [1, 2, 3, 4, 4, 5, 6, 7])
        self.assertEqual(result["counts"]["extras"], 2)
        self.assertEqual(result["counts"]["retries"], 1)
        self.assertIsNone(self.last.active)

    def test_unacknowledged_attempt_and_stale_prefix(self):
        def lost(record, previous):
            self.publish(record, previous)
            raise OSError("uncertain publication")

        with patch.object(run, "_fresh", side_effect=lambda _, p, src, *a: t.resumed(p, src)) as fresh:
            with self.assertRaises(OSError):
                self.drive(publish=lost)
            self.assertEqual(self.counts, [1])
            for bad in (dict(expected_sha256="0"*64), dict(study_sha256="0"*64),
                        dict(source_sha256="0"*64), dict(resume=self.last._replace(failed=True))):
                with self.assertRaises(ValueError):
                    self.drive(**bad)
            self.assertEqual(fresh.call_count, 1)
            self.clock.request("pause")
            self.drive()
            self.clock = Clock(lambda: 0, state=self.last.clock)
            with self.assertRaises(ValueError):
                self.drive(publish=lambda *_: None)
            self.assertEqual(fresh.call_args.args[1]["arm"], "E0")
            self.assertEqual(fresh.call_count, 2)

    def test_pause_during_publication_preserves_later_stamp(self):
        def pause(record, previous):
            ack = self.publish(record, previous)
            if previous is None:
                self.now += 12
                self.clock.request("pause")
            return ack

        with patch.object(run, "_fresh", side_effect=lambda _, p, src, *a: t.resumed(p, src)) as fresh:
            code, result = self.drive(publish=pause)
        self.assertEqual((code, self.last.clock["total_ns"], self.counts), (3, 13, [1, 1]))
        self.assertEqual((fresh.call_count, result["counts"]["attempts"]), (1, 1))
        self.assertNotIn("nonfinite evaluation", "".join(self.output).lower())

    def test_nonfinite_evaluation_never_advances(self):
        with patch.object(run, "_fresh", side_effect=lambda _, p, src, *a: t.resumed(p, src)), \
                patch.object(t.f3, "evaluate", return_value={"cer": float("nan")}):
            _, report = self.drive()
        self.assertTrue(self.last.failed)
        self.assertEqual((report["status"], self.counts), ("incomplete", [0]))
        self.check_failure(report, "interruption")
        self.assertEqual(self.drive(Mock(side_effect=AssertionError))[1], report)
        self.assertEqual(self.counts, [0])

    def check_failure(self, report, reason):
        failure = "nonfinite evaluation"
        self.assertEqual(report["reasons"], [reason, failure])
        self.assertIn(failure, self.output[1].lower())
        self.assertIn(f"incomplete ({reason})", self.output[1])
        for name, cell in report["cells"].items():
            self.assertIn(reason, cell["reasons"])
            self.assertEqual(failure in cell["reasons"], name in ("E0_12", "E_12"))
        self.assertTrue({"pending", "roster", "attempts", "trials"}.isdisjoint(report))
        args = dict(expected_sha256=self.pin, study_sha256=STUDY, source_sha256=t.SOURCE,
                    controls=t.controls, rules=gen.rules)
        self.assertEqual(run.render(self.last, **args), self.output)
        for bad in (False, "private message", 1):
            with self.assertRaises(ValueError):
                run.render(self.last._replace(failed=bad), **args)

    def test_nonfinite_c1_and_simultaneous_cap_replay(self):
        evaluate = t.f3.evaluate

        def score(*args, **kwargs):
            if c1 and kwargs["shuffle_seed"] is None:
                return evaluate(*args, **kwargs)
            if cap:
                self.now += 24 * HOUR
            return {"cer": float("nan"), "detail": "private message"}

        for c1, cap in ((True, False), (False, True), (True, True)):
            with self.subTest(c1=c1, cap=cap):
                self.last = self.pin = None
                self.counts.clear()
                self.clock = Clock(lambda: self.now, state=dict(source_ns=1, total_ns=1, phase="target"))
                with patch.object(run, "_fresh", side_effect=lambda _, p, src, *a: t.resumed(p, src)), \
                        patch.object(t.f3, "evaluate", side_effect=score) as scoring:
                    _, report = self.drive()
                self.assertEqual(scoring.call_count, 2 if c1 else 1)
                self.check_failure(report, "cap" if cap else "interruption")
                first = self.output
                self.assertNotIn("private message", "".join(first))
                self.clock = Clock(lambda: self.now, state=self.last.clock)
                self.drive(Mock(side_effect=AssertionError))
                self.assertEqual(self.output, first)
                self.assertEqual(self.counts, [0])


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import torch

    if (not __debug__ or torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    ROOT = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(ROOT))
    from tools.f3_outcomes import source_gate, target_run as run, target_step, test_session_report as gen
    from tools.f3_outcomes.check_session_restart import fixtures
    from tools.f3_outcomes.session_clock import Clock, HOUR, SAVE_NS
    from tools.f3_outcomes.stage_zero import _CONFIG

    s = fixtures("check_source_fit.py")
    t = fixtures("check_target_attempt.py")
    t.e1.BLANK = 0
    t.f3.init_target = t._isolated(t.F3 / "f3s.py", ("blank_bias", "init_target"), torch=torch,
                                  Net=t.f3.Net, e1=t.e1).init_target
    replace = runpy.run_path(str(ROOT / "src/fidetype/utils/atomic.py"))["replace_retry"]
    unittest.main(argv=["check_target_run"])
