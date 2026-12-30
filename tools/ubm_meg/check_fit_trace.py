"""Opt-in CPU checks of private completion traces. Generated role payloads only."""
from dataclasses import fields, replace
from hashlib import sha256
import os
from pathlib import Path
import random
import sys
import unittest
from unittest.mock import Mock, patch


class Checks(unittest.TestCase):
    def setUp(self):
        self.inv, self.target, *_ = source_fold.__wrapped__()
        original = self.inv.fit

        def tiny(role, arm, *, target=None):
            # Distinct generated scope for one two-key trial per person. Keep
            # the original alias exclusion, receipt checks and SDK batching.
            full = original(role, arm, target=target)
            items = {}
            for item in full.items:
                items.setdefault(item.person, item)
            return release.Role(release._digest(["tiny", full.scope]), tuple(items.values()))

        self.enterContext(patch.object(self.inv, "fit", tiny))
        self.enterContext(patch.object(self.inv, "scoring", side_effect=AssertionError))
        self.enterContext(patch.object(torch, "save", side_effect=AssertionError))
        self.cfg = fit._recipe()
        self.enterContext(patch.object(fit, "_recipe", return_value=self.cfg))
        self.traces = []

    def args(self, target=None):
        arm = "ubm" if target is None else "ubm_timing"

        def inputs(split):
            role = self.inv.fit(split, arm, target=target)
            rows, refs = payload(role)
            refs = tuple(replace(ref, sha256=sha256(pooled(x, timing=target is not None)).hexdigest())
                         for ref, x in zip(refs, role.items, strict=True))
            return fit.Inputs(rows, refs, role.receipt(rows, refs), pooled=pooled)

        return dict(inventory=self.inv, arm=arm, target=target, train=inputs("train"), val=inputs("val"))

    def replay(self, args, result, metrics):
        trace, = self.traces
        self.assertIs(type(trace), fit.Trace)
        self.assertEqual(trace.typed_cer, tuple(metrics))
        self.assertTrue(all(type(m) is float for m in trace.typed_cer))
        self.assertEqual((trace.arm, trace.steps, trace.stop_reason),
                         (args["arm"], result.steps, result.stop_reason))
        self.assertTrue(all(type(getattr(trace, f.name)) in (tuple, str, int) for f in fields(trace)))
        with self.assertRaises(AttributeError):
            trace.best_epoch = -1
        train, val = (self.inv.fit(s, args["arm"], target=args["target"]) for s in ("train", "val"))
        self.assertEqual((trace.train_scope, trace.val_scope), (train.scope, val.scope))
        self.assertEqual(trace.best_sha256, decoder_pin(result.model, result.subject_map))
        evidence = selected.Evidence(trace.train_scope, trace.val_scope, trace.typed_cer,
                                     trace.best_epoch, trace.best_sha256)
        selected._selection(result, evidence, self.cfg, len(train.items))
        with self.assertRaises(ValueError):
            selected._selection(result, replace(evidence, typed_cer=trace.typed_cer[:-1]), self.cfg, len(train.items))

    def test_real_sdk_and_parity(self):
        args = self.args()
        self.cfg["optim"]["epochs"] = 2
        baseline = fit.fit(**args)
        evaluate, metrics = fit.sdk.evaluate, []

        def capture(*a):
            scores = evaluate(*a)
            metrics.append(scores["val_cer_typed"])
            return scores

        def observe(trace):
            self.traces.append(trace)
            random.random()
            np.random.random()
            torch.rand(1)

        before = random.getstate(), np.random.get_state(), torch.get_rng_state()
        with patch.object(fit.sdk, "evaluate", capture):
            result = fit.fit(**args, observe=observe)
        self.assertEqual(before[0], random.getstate())
        np.testing.assert_equal(before[1], np.random.get_state())
        self.assertTrue(torch.equal(before[2], torch.get_rng_state()))
        self.assertEqual((result.stop_reason, result.epochs, result.steps), ("epochs_done", 2, 4))
        self.assertEqual(replace(result, model=baseline.model), baseline)
        for name, tensor in result.model.state_dict().items():
            self.assertTrue(torch.equal(tensor, baseline.model.state_dict()[name]))
        self.replay(args, result, metrics)

    def test_early_stop_unsmoothed_winner(self):
        args = self.args(self.target)
        metrics = (.5, .49995, .4995) + (.6,) * 10
        winners = []

        def evaluate(model, val, *_):
            m = metrics[len(winners)]
            winners.append(decoder_pin(model, val.subject_map))
            return dict(n=len(val), val_cer_typed=m, val_cer_target=1-m)

        with patch.object(fit.sdk, "evaluate", evaluate):
            result = fit.fit(**args, observe=self.traces.append)
        self.assertEqual((result.stop_reason, result.best_epoch, result.lr_reductions), ("early_stop", 2, 2))
        self.assertIs(result.source.model, result.model)
        self.assertNotEqual(winners[-1], winners[2])
        self.assertEqual(self.traces[0].best_sha256, winners[2])
        self.replay(args, result, metrics)

    def test_caps_before_and_after_validation(self):
        args = self.args(self.target)
        for step in (1, 3):
            with patch.object(fit.sdk.ActiveTimer, "exceeded", side_effect=[False]*(step-1) + [True]):
                result = fit.fit(**args, observe=self.traces.append)
            self.assertEqual((result.stop_reason, result.epochs, result.steps), ("max_minutes", step//2, step))
            self.assertIsNone(result.source)
            self.assertFalse(self.traces)

    def test_interrupted_or_invalid_validation(self):
        args = self.args()
        self.cfg["optim"]["epochs"] = 2
        first = dict(n=19, val_cer_typed=.5)
        for bad in (KeyboardInterrupt(), dict(first, n=18), dict(first, val_cer_typed=float("nan"))):
            with patch.object(fit.sdk, "evaluate", side_effect=[first, bad]), \
                    self.assertRaises(KeyboardInterrupt if isinstance(bad, KeyboardInterrupt) else ValueError):
                fit.fit(**args, observe=self.traces.append)
            self.assertFalse(self.traces)

    def test_short_training_epoch(self):
        self.cfg["optim"]["epochs"] = 1
        batches = fit.sdk.BucketBatchSampler.batches

        def shortened(sampler):
            rows = batches(sampler)
            return rows[:-1] if sampler.shuffle else rows

        with patch.object(fit.sdk.BucketBatchSampler, "batches", shortened), self.assertRaises(ValueError):
            fit.fit(**self.args(), observe=self.traces.append)
        self.assertFalse(self.traces)

    def test_failed_retention(self):
        self.cfg["optim"]["epochs"] = 1
        observer = Mock(side_effect=RuntimeError("not retained"))
        with self.assertRaisesRegex(RuntimeError, "not retained"):
            fit.fit(**self.args(), observe=observer)
        observer.assert_called_once()


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import numpy as np
    import torch

    if (not __debug__ or torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.ubm_meg import fit, release, selected
    from tools.ubm_meg.check_selected import decoder_pin
    from tools.ubm_meg.test_decoder import pooled, source_fold
    from tools.ubm_meg.test_release import payload

    unittest.main(argv=["check_fit_trace"])
