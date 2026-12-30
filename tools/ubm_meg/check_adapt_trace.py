"""Opt-in generated U2 checks. No data, checkpoint, LM or model file access."""
from dataclasses import fields, replace
from hashlib import sha256
import os
from pathlib import Path
import random
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = inventory.__wrapped__()
        cls.who = target.__wrapped__(cls.inv)
        original = cls.inv.fit

        def tiny(role, arm, *, target=None, k=None):
            full = original(role, arm, target=target, k=k)
            if role == "target_train":
                return full
            # Keep all 18 source people, one generated two-key item each.
            items = {}
            for x in full.items:
                items.setdefault(x.person, x)
            return release.Role(release._digest(["tiny", full.scope]), tuple(items.values()))

        cls.enterClassContext(patch.object(cls.inv, "fit", tiny))
        cfg = fit._recipe()
        cfg["optim"]["epochs"] = 1
        cls.enterClassContext(patch.object(fit, "_recipe", return_value=cfg))
        cls.enterClassContext(patch.object(torch, "save", side_effect=AssertionError))
        train, val = (all_pooled(cls.inv, cls.who, split) for split in ("train", "val"))
        traces = []
        cls.result = fit.fit(cls.inv, arm="ubm", target=cls.who, train=train, val=val, observe=traces.append)
        cls.fitted, = traces

    def setUp(self):
        self.traces = []

    def run_budget(self, k, **changes):
        args = dict(target=self.who, arm="ubm", k=k, observe=self.traces.append)
        if k:
            args.update(evidence(self.inv, self.who, "ubm", k))
        with patch.object(self.inv, "scoring", side_effect=AssertionError):
            return adapt.adapt(self.result.source, self.inv, **(args | changes))

    def score(self, pair, trace):
        # Use the independent generated SDK feature/logit publisher with
        # the actual adapted pair in place of its zero-update stand-in.
        with patch.dict(vars(ci), torch=torch, np=np, decoder=decoder, payload=payload, fit=fit,
                        pooled=pooled, source=lambda *args: self.result.source,
                        adapt=SimpleNamespace(adapt=lambda *args, **kwargs: pair)):
            args = ci.publish(self.inv, "ubm", self.who, trace.k)
        del args["model"], args["subject_map"]
        raw = b"generated LM"
        with patch.object(readout, "LM_SHA256", sha256(raw).hexdigest()), \
                patch.object(readout.lm.CharNgramLM, "load", return_value=FakeLM()):
            reader = readout.Readout(raw)
        receipt = trace.evidence(self.fitted)
        scores = selected.scores(**args, reader=reader, result=self.result, adapted=pair, **attest(receipt))
        self.assertEqual(len(scores), 4 * len(args["logit_refs"]))
        with patch.object(self.inv, "scoring", side_effect=AssertionError):
            for bad in (replace(receipt, adapt_steps=1), replace(receipt, adapted_sha256=trace.source_sha256),
                        replace(receipt, prefix_scope=trace.train_scope)):
                with self.assertRaises(ValueError):
                    selected.scores(**args, reader=reader, result=self.result, adapted=pair, **attest(bad))

    def test_real_updates_and_selection(self):
        initial = decoder_pin(self.result.model, self.result.subject_map)
        self.assertEqual(initial, self.fitted.best_sha256)
        original = torch.optim.AdamW.step
        for k, expected in ((0, 0), (5, 10), (20, 20)):
            with self.subTest(k=k), patch.object(torch.optim.AdamW, "step", autospec=True,
                                                side_effect=original) as steps:
                pair = self.run_budget(k)
                trace = self.traces[-1]
                self.assertEqual((trace.k, trace.arm, trace.source_sha256), (k, "ubm", initial))
                self.assertEqual(trace.adapt_epochs, 10 if k else 0)
                self.assertEqual((steps.call_count, trace.adapt_steps), (expected, expected))
                self.assertEqual(trace.adapted_sha256, decoder_pin(*pair))
                self.assertEqual(trace.prefix_scope, self.inv.fit("target_train", "ubm", target=self.who, k=k).scope)
                self.assertEqual(initial, decoder_pin(self.result.model, self.result.subject_map))
                if k != 5:
                    self.score(pair, trace)
        self.assertEqual(len(self.traces), 3)

    def test_unchanged_default_and_rng(self):
        baseline, mapping = self.run_budget(5, observe=None)
        self.run_budget(0)

        def consume(trace):
            self.traces.append(trace)
            random.random()
            np.random.random()
            torch.rand(1)

        before = random.getstate(), np.random.get_state(), torch.get_rng_state()
        model, actual = self.run_budget(5, observe=consume)
        self.assertEqual(mapping, actual)
        for key, p in baseline.named_parameters():
            self.assertTrue(torch.equal(p, model.get_parameter(key)))
        self.assertEqual(before[0], random.getstate())
        np.testing.assert_equal(before[1], np.random.get_state())
        self.assertTrue(torch.equal(before[2], torch.get_rng_state()))

    def test_private_zero_and_mixed_traces(self):
        with patch.object(release.Role, "open", side_effect=AssertionError), \
                patch.object(adapt, "_fit", side_effect=AssertionError):
            self.run_budget(0)
        trace, = self.traces
        with self.assertRaises(AttributeError):
            trace.k = 5
        for field in fields(trace):
            value = getattr(trace, field.name)
            if field.name == "arm":
                self.assertEqual(value, "ubm")
            elif type(value) is not int:
                self.assertIs(type(value), str)
                self.assertRegex(value, "^[0-9a-f]{64}$")
        for key in ("train_scope", "val_scope", "best_sha256", "arm"):
            with self.assertRaises(ValueError):
                trace.evidence(replace(self.fitted, **{key: "0"*64}))

    def test_aborted_or_missing_updates(self):
        for effect, err in ((KeyboardInterrupt, KeyboardInterrupt), (None, ValueError)):
            with patch.object(torch.optim.AdamW, "step", side_effect=effect), self.assertRaises(err):
                self.run_budget(5)
        with patch.object(adapt.BucketBatchSampler, "batches", return_value=[[0]*5]), self.assertRaises(ValueError):
            self.run_budget(5)
        self.assertFalse(self.traces)

    def test_substituted_source_or_warm_start(self):
        extend = adapt._extend

        def changed(*args):
            model = extend(*args)
            with torch.no_grad():
                parameter = model.head.bias if which == "source" else model.subj_b[-1]
                parameter.add_(1.)
            return model

        for which in ("source", "target"):
            with patch.object(adapt, "_extend", changed), self.assertRaises(ValueError):
                self.run_budget(0)
        self.assertFalse(self.traces)

    def test_wrong_prefix_and_retention_failure(self):
        with self.assertRaises(ValueError):
            self.run_budget(5, expected=evidence(self.inv, self.who, "ubm", 10)["expected"])
        self.assertFalse(self.traces)
        callback = Mock(side_effect=RuntimeError("not retained"))
        with self.assertRaisesRegex(RuntimeError, "not retained"):
            self.run_budget(0, observe=callback)
        callback.assert_called_once()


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
    from tools.ubm_meg import adapt, check_infer as ci, decoder, fit, readout, release, selected
    from tools.ubm_meg.check_selected import attest, decoder_pin
    from tools.ubm_meg.test_adapt import evidence, inventory, pooled, target
    from tools.ubm_meg.test_fit import all_pooled
    from tools.ubm_meg.test_readout import FakeLM
    from tools.ubm_meg.test_release import payload

    unittest.main(argv=["check_adapt_trace"])
