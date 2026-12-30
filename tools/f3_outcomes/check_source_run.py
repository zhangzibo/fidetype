"""Opt-in CPU checks with generated admission and near-terminal source state."""

import math
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


STUDY = "c" * 64


def inputs():
    source = src.source.__wrapped__()
    index, splits, producer, descriptors = source
    sessions, train, test = h2.data.__wrapped__()
    pins = h2.pins(sessions, train)
    receipt = stage.Receipt(pins, h2.digest(test), (0, 0, 1))
    return dict(index=index, splits=splits, producer=producer, descriptors=descriptors,
                sessions=sessions, read_train=lambda k: (k, train[k]), controls=h2.controls,
                pins=pins, receipt=receipt, receipt_sha256=stage.receipt_digest(receipt),
                **src.pins(source))


class Checks(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory(prefix="p1567-run-"))).resolve()
        self.assertNotIn(HERE.parents[1], root.parents)
        self.path = root / "source"
        self.enterContext(patch.multiple(s.sampling, BATCH=2, WINDOW=16))
        self.now = 0
        self.saved, self.draws, self.reports = [], [], []
        self.admission = inputs()
        self.admitted = stage.report(**self.admission)
        self.layers = h2.controls.session_layers(self.admission["index"], self.admission["splits"])
        self.seen = []
        self.sampler = self.enterContext(patch.object(s.sampling, "SessionSampler",
                                                     return_value=SimpleNamespace(batch_at=self.draw)))

    def moments(self, key):
        self.seen.append(key)
        n = self.layers[key][1] + 412
        return run.session_moments.Moments(key, n, np.zeros((32, 12)), np.full((32, 12), float(n)))

    def model(self, mean, std):
        self.assertTrue((mean == 0).all() and (std == 1).all())
        return s.new_model()

    def draw(self, k):
        self.draws.append(k)
        if len(self.draws) > 4:
            self.fail("unexpected long fit")
        self.now += s.SAVE_NS if k == 29997 else 7
        return s.draw(k)

    def prior(self, k, elapsed=0):
        state, pin = s.boundary(k, elapsed)
        fit = s.restore(state, expected_sha256=pin, new_model=s.new_model, sampler=None,
                        lr_at=s.lr_at, now_ns=lambda: 0)
        return restart.save_source(self.path, fit, study_sha256=STUDY, replace_retry=replace)

    def retain(self, receipt):
        restart.load_source(self.path, study_sha256=STUDY, expected=receipt)
        self.saved.append(receipt)
        return receipt.file_sha256

    def confirm(self, kind, aggregate):
        if kind == "admission":
            return digest(self.admitted), True
        self.assertEqual(kind, "source")
        latest = self.saved[-1]
        snapshot = restart.load_source(self.path, study_sha256=STUDY, expected=latest)
        expected = dict(generated_only=True, source=self.admitted["source"], steps=30_000,
                        config_sha256=stage._CONFIG, source_sha256=latest.snapshot_sha256,
                        final_train_loss=math.fsum(snapshot["losses"][-100:]) / 100)
        self.assertEqual(aggregate, expected)
        self.reports.append(aggregate)
        return digest(expected), True

    def drive(self, **changes):
        args = dict(admission=self.admission, study_sha256=STUDY, confirm=self.confirm,
                    read_moments=self.moments, store=None, new_model=self.model, lr_at=s.lr_at,
                    now_ns=lambda: self.now, request=lambda: None, replace_retry=replace, retain=self.retain)
        return run.run(self.path, **(args | changes))

    def test_admission_before_any_source_access(self):
        for response in ((digest(self.admitted), False), (digest(self.admitted), 1), (STUDY, True)):
            with self.assertRaises(ValueError):
                self.drive(confirm=Mock(return_value=response))
        self.admission["receipt_sha256"] = STUDY
        with self.assertRaises(ValueError):
            self.drive()
        self.assertEqual(self.seen, [])
        self.sampler.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_fresh_stop_and_stale_restart(self):
        result = self.drive(request=lambda: "stop" if self.draws else None)
        self.assertEqual((result.reason, result.exit_code, result.handoff), ("stop", 3, None))
        self.assertEqual(self.draws, [0])
        self.assertEqual(self.seen, list(self.layers))
        self.sampler.assert_called_once_with(None, self.layers)
        for previous in (None, result.checkpoint._replace(file_sha256=STUDY)):
            with self.assertRaises(ValueError):
                self.drive(previous=previous)
        self.assertEqual(self.draws, [0])

    def test_periodic_pause_resume_and_renewed_commit(self):
        first = self.prior(29997)
        paused = self.drive(previous=first, request=lambda: "pause" if len(self.draws) == 2 else None)
        self.assertEqual((paused.reason, paused.exit_code, paused.handoff), ("pause", 3, None))
        self.assertEqual([p.clock["total_ns"] for p in self.saved], [s.SAVE_NS, s.SAVE_NS + 7])
        self.assertFalse(self.reports)
        self.now += 20 * s.HOUR  # inactive interval

        def confirm(kind, aggregate):
            response = self.confirm(kind, aggregate)
            if kind == "source" and len(self.reports) == 1:
                self.now += s.SAVE_NS
            return response

        result = self.drive(previous=paused.checkpoint, confirm=confirm)
        self.assertEqual(self.draws, [29997, 29998, 29999])
        self.assertEqual(result.reason, "ready")
        self.assertEqual(len(self.reports), 2)
        self.assertNotEqual(*[r["source_sha256"] for r in self.reports])
        self.assertEqual(result.receipt, self.reports[-1])
        clock, initialize = result.handoff
        self.assertEqual(clock.snapshot(), dict(result.checkpoint.clock, phase="target"))
        self.assertEqual(result.checkpoint.clock["source_ns"], 2 * s.SAVE_NS + 14)
        # Uninterrupted tiny reference uses the same three frozen step seeds.
        state, pin = s.boundary(29997)
        ref = s.restore(state, expected_sha256=pin, new_model=s.new_model, sampler=SimpleNamespace(batch_at=s.draw),
                        lr_at=s.lr_at, now_ns=iter([0] + [0] * 6 + [2 * s.SAVE_NS + 14]).__next__)
        for _ in range(3):
            ref.step()
        self.assertEqual(result.checkpoint.snapshot_sha256, ref.snapshot()[1])
        p = dict(arm="E", budget=12, seed=60, j=None, attempt=0)
        with self.assertRaises(ValueError):
            initialize(p, self.reports[0]["source_sha256"], f3=None)
        f3 = SimpleNamespace(e1=SimpleNamespace(TrunkCfg=dict), init_target=lambda env, arm, seed, n: (arm, seed, n))
        self.assertEqual(clock.run("slot", lambda: initialize(dict(p, arm="R"), None, f3=f3),
                                   phase="target"), ("R", 60, 5))

    def test_failed_periodic_publication_stops(self):
        with self.assertRaises(ValueError):
            self.drive(previous=self.prior(29997), retain=lambda receipt: STUDY)
        self.assertEqual(self.draws, [29997])
        self.assertFalse(self.reports)

    def test_cap_and_capped_resume(self):
        result = self.drive(previous=self.prior(29998, 8 * s.HOUR - 7))
        self.assertEqual(result.reason, "cap")
        self.assertIsNone(result.handoff)
        self.assertEqual(self.drive(previous=result.checkpoint), result)
        self.assertEqual(self.draws, [29998])
        self.assertFalse(self.reports)

    def test_error_never_saves_or_hands_off(self):
        prior = self.prior(29999)
        with patch.object(torch.nn.functional, "ctc_loss", return_value=torch.tensor(float("nan"))):
            with self.assertRaises(FloatingPointError):
                self.drive(previous=prior)
        self.assertEqual((self.saved, self.reports), ([], []))
        restart.load_source(self.path, study_sha256=STUDY, expected=prior)

    def test_stop_during_commit_reloads_terminal_without_another_step(self):
        stopped = self.drive(previous=self.prior(29999),
                             request=lambda: "stop" if self.reports else None)
        self.assertEqual((stopped.exit_code, stopped.handoff), (3, None))
        result = self.drive(previous=stopped.checkpoint)
        self.assertEqual(result.reason, "ready")
        self.assertEqual(self.draws, [29999])
        self.assertEqual(result.receipt["source_sha256"], stopped.checkpoint.snapshot_sha256)

    def test_publication_time_charged_at_handoff(self):
        def retain(receipt):
            self.now += 3
            return self.retain(receipt)

        result = self.drive(previous=self.prior(29999, 8 * s.HOUR - 10), retain=retain)
        self.assertEqual((result.reason, result.handoff), ("cap", None))
        self.assertEqual(result.checkpoint.clock["source_ns"], 8 * s.HOUR)

    def test_stale_source_confirmation_after_save(self):
        def confirm(kind, aggregate):
            answer = self.confirm(kind, aggregate)
            if kind == "source":
                self.now += s.SAVE_NS
                if len(self.reports) > 1:
                    return digest(self.reports[0]), True
            return answer

        with self.assertRaisesRegex(ValueError, "source commitment"):
            self.drive(previous=self.prior(29999), confirm=confirm)
        self.assertEqual(len(self.reports), 2)
        self.assertEqual(self.draws, [29999])


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import numpy as np
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    HERE = Path(__file__).resolve().parent
    sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
    from tools.f3_outcomes import source_run as run, session_restart as restart, stage_zero as stage
    from tools.f3_outcomes import test_h2_admission as h2, test_source_admission as src
    from tools.f3_outcomes.check_session_restart import fixtures
    from tools.f3_outcomes.source_admission import digest

    s = fixtures("check_source_fit.py")
    replace = runpy.run_path(str(HERE.parents[1] / "src/fidetype/utils/atomic.py"))["replace_retry"]
    unittest.main(argv=["check_source_run"])
