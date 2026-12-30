"""Opt-in generated CPU selection checks. No fit, optimizer, recordings or saved state."""
from dataclasses import asdict, replace
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def pin(obj):
    return sha256(json.dumps(obj, default=asdict, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def decoder_pin(model, mapping):
    hashes = {key: [list(t.shape), sha256(t.numpy().tobytes()).hexdigest()]
              for key, t in model.state_dict().items()}
    return pin(["ubm-decoder-v1", model.cfg, mapping, hashes])


def attest(evidence):
    return dict(evidence=evidence, expected_sha256=pin(["ubm-selected-v1", evidence]))


def generated(inv, arm, target=None, k=None):
    # Reuse the independent SDK logits publisher. For positive k, stand in
    # for a completed adaptation by perturbing only the new affine row.
    src = pair = None
    extra = {}
    if target is not None:
        src = source(inv, target, arm)
        src.model.eval()
        pair = adapt.adapt(src, inv, target=target, arm=arm, k=0)
        if k:
            with torch.no_grad():
                pair[0].subj_b[-1].add_(.25)
        prefix = inv.fit("target_train", arm, target=target, k=k)
        extra = dict(prefix_scope=prefix.scope, adapt_epochs=10 if k else 0,
                     adapt_steps=10 * ((k+15)//16), adapted_sha256=decoder_pin(*pair))
    with patch.dict(vars(ci), torch=torch, np=np, release=release, roster=roster, decoder=decoder,
                    payload=payload, fit=fit, pooled=pooled, signal=signal, study=study,
                    source=lambda *a: src, adapt=SimpleNamespace(adapt=lambda *a, **kw: pair)):
        args = ci.publish(inv, arm, target, k)
    model, mapping = args.pop("model"), args.pop("subject_map")
    if src:
        model, mapping = src.model, src.subject_map.copy()
    train = inv.fit("train", arm, target=target)
    val = inv.fit("val", arm, target=target)
    trace = (.5, .49995, .4995) + (.6,)*10
    result = fit.Result(model, mapping, src, "early_stop", 13, 13*((len(train.items)+15)//16), 2, .4995, 2)
    e = selected.Evidence(train.scope, val.scope, trace, 2, decoder_pin(model, mapping), **extra)
    return dict(args, result=result, adapted=pair, **attest(e))


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.random.default_generator.manual_seed(19)
        with patch.dict(vars(ci), roster=roster, release=release):
            cls.inv, cls.target = ci.fixture()
        raw = b"synthetic"
        with patch.object(readout, "LM_SHA256", sha256(raw).hexdigest()), \
                patch.object(readout.lm.CharNgramLM, "load", return_value=FakeLM()):
            cls.reader = readout.Readout(raw)
        cls.args = generated(cls.inv, "ubm", cls.target, 5)

    def refuse(self, args, **changes):
        with patch.object(infer, "scores", side_effect=AssertionError("premature test access")), \
                self.assertRaises(ValueError):
            selected.scores(reader=self.reader, **(args | changes))

    def test_real_scores(self):
        for args in (generated(self.inv, "raw"), generated(self.inv, "raw_timing", self.target, 0),
                     self.args, generated(self.inv, "ubm_timing", self.target, 50)):
            with self.subTest(arm=args["arm"]), patch.object(fit, "fit", side_effect=AssertionError), \
                    patch.object(adapt, "adapt", side_effect=AssertionError):
                prior = torch.get_rng_state()
                scores = selected.scores(reader=self.reader, **args)
                self.assertTrue(torch.equal(prior, torch.get_rng_state()))
                self.assertEqual(len(scores), 4 * len(args["logit_refs"]))
                self.assertTrue(all((x.arm, x.target, x.k) == (args["arm"], args["target"], args["k"])
                                    for x in scores))

    def test_validation(self):
        args = self.args
        r, e = args["result"], args["evidence"]
        for change in (dict(stop_reason="max_minutes"), dict(stop_reason="epochs_done"),
                       dict(epochs=12), dict(steps=r.steps-1), dict(lr_reductions=1),
                       dict(best=.5), dict(best_epoch=0), dict(best_epoch=True)):
            self.refuse(args, result=replace(r, **change))
        for trace in (e.typed_cer[:-1], e.typed_cer + (.6,), (.8,)*13):
            self.refuse(args, **attest(replace(e, typed_cer=trace)))
        # Matching short result and receipt still cannot claim an early stop.
        self.refuse(args, result=replace(r, epochs=12, steps=r.steps//13*12),
                    **attest(replace(e, typed_cer=e.typed_cer[:-1])))

    def test_roles_and_pins(self):
        a = self.args
        r, e = a["result"], a["evidence"]
        other = next(iter(r.subject_map))
        for change in (dict(expected_sha256="0"*64), dict(arm="ubm_timing"), dict(target=other),
                       dict(k=0), dict(k=10), dict(k=True), dict(adapted=None),
                       dict(result=replace(r, source=None)),
                       dict(result=replace(r, source=replace(r.source, val_scope=e.train_scope))),
                       dict(result=replace(r, subject_map={})), dict(adapted=(a["adapted"][0], r.subject_map))):
            self.refuse(a, **change)
        self.refuse(a, evidence=replace(e, typed_cer=e.typed_cer[:-1] + (.7,)))
        for change in (dict(train_scope=e.val_scope), dict(prefix_scope=e.train_scope),
                       dict(adapt_steps=9), dict(adapt_epochs=9), dict(adapted_sha256=e.best_sha256)):
            self.refuse(a, **attest(replace(e, **change)))

    def test_pooled_cannot_borrow_another_fit_or_adaptation(self):
        a = generated(self.inv, "raw")
        b = generated(self.inv, "raw")
        self.refuse(a, result=b["result"])
        self.refuse(a, arm="raw_timing")
        self.refuse(a, k=0)
        self.refuse(a, adapted=self.args["adapted"])
        self.refuse(a, result=replace(a["result"], source=self.args["result"].source))
        self.refuse(a, result=replace(a["result"], stop_reason="max_minutes"))

    def test_zero_extension_cannot_replace_adaptation(self):
        a = self.args
        zero = adapt.adapt(a["result"].source, self.inv, target=self.target, arm="ubm", k=0)
        self.refuse(a, adapted=zero)
        self.refuse(a, adapted=zero, evidence=replace(a["evidence"], adapted_sha256=decoder_pin(*zero)))

    def test_model_changes(self):
        for model in (self.args["result"].model, self.args["adapted"][0]):
            with patch.object(model.cfg, "lookahead_keys", 0):
                self.refuse(self.args)
            with patch.object(model.in_drop, "p", .2):
                self.refuse(self.args)
            with patch.object(model.head, "training", True):
                self.refuse(self.args)
            with torch.no_grad(), patch.object(model.head, "bias", torch.nn.Parameter(model.head.bias + .1)):
                self.refuse(self.args)

    def test_affine_and_zero_budget_even_with_matching_digest(self):
        for k in (0, 5):
            a = generated(self.inv, "raw", self.target, k)
            model, mapping = a["adapted"]
            with torch.no_grad():
                model.subj_b[0 if k else -1].add_(1.)
            e = replace(a["evidence"], adapted_sha256=decoder_pin(model, mapping))
            self.refuse(a, **attest(e))

    def test_independent_inference_receipts(self):
        a, bad = self.args, "0"*64
        for change in (dict(inputs=replace(a["inputs"], pooled=lambda item, timing: pooled(item, timing=True))),
                       dict(expected_logits=replace(a["expected_logits"], sdk=bad)),
                       dict(logit_refs=a["inputs"].features, expected_logits=a["inputs"].expected)):
            with self.assertRaises(ValueError):
                selected.scores(reader=self.reader, **(a | change))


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
    from tools.ubm_meg import adapt, check_infer as ci, decoder, fit, infer, readout, release, selected, study
    from tools.ubm_meg.test_adapt import pooled, signal, source
    from tools.ubm_meg.test_readout import FakeLM
    from tools.ubm_meg.test_release import payload, roster

    unittest.main(argv=["check_selected"])
