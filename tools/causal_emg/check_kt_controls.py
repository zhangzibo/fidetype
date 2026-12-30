"""Opt-in single-thread CPU checks. Generated inputs and initialization only."""
from dataclasses import replace
from hashlib import sha256
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np


def main():
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise RuntimeError("CPU masks required")
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1 or not __debug__):
        raise RuntimeError("expected isolated single-thread CPU environment")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from fidetype.conformance import check
    from fidetype.eval.metrics import ctc_greedy_ids
    from fidetype.benchmark.timing_only import noise_samples
    from tools.causal_emg import kt_controls as c, kt_model, kt_stream
    from tools.f3_outcomes.check_session_target import EXP, _isolated

    src = EXP / "2026-11-16-p11-01-emg-decoder/emgdec.py"
    tgt = EXP / "2026-11-19-p15-08-e1-cross-body/e1.py"
    prep = src.with_name("prep.py")
    for path, pin in (
        (prep, "00713f783671f91af804670e489e85f6e7e7fb18c1c8afb7554b5e539225dd4e"),
        (src, "d02806b83ae8a80b194ba12172b1fde7f63a2937b56868f17357a9e9625e0074"),
        (tgt, "a49264d8ed4e30131d5c28eb854289b4906d10b839ab459b127ff467eca64615"),
    ):
        assert sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == pin
    deps = dict(torch=torch, nn=torch.nn, F=torch.nn.functional)
    ed = _isolated(src, ("CausalBlock",), **deps)
    e1 = _isolated(tgt, ("TrunkCfg",))
    net = kt_model.build(ed=ed, e1=e1).eval()

    # Run only the pinned pure batch transforms, independently of StreamingPower.
    params = dict(np=np, WIN=64, HOP=20, N_CH=32, N_BANDS=12, LOG_EPS=1e-6,
                  BAND_EDGES=(1, 2, 3, 4, 5, 6, 8, 10, 13, 16, 20, 25, 33))
    bands = _isolated(prep, ("band_matrix",), **params).band_matrix()
    power = _isolated(prep, ("frames_from_block", "n_frames"), **params,
                      _HANN=np.hanning(64).astype(np.float32), _BANDS=bands).frames_from_block
    rng = np.random.default_rng(2)

    def fit(model, train):
        frames = power(train).astype(np.float64)
        mean = frames.mean(axis=0)
        std = np.sqrt(np.maximum((frames**2).mean(axis=0) - mean**2, 1e-8))
        return c.Fit(model, mean.astype(np.float32), std.astype(np.float32))

    signal = fit(net, rng.normal(0, 3, (864, 32)).astype(np.float32))
    noise = fit(kt_model.build(ed=ed, e1=e1).eval(), noise_samples(0, 0, 864, 32, seed=0))
    with torch.no_grad():
        noise.decoder.head.bias[1] += 2  # Distinguish two untrained seed-0 models.
    x = rng.normal(size=(64 + 34 * 20 + 13, 32)).astype(np.float32)
    pin = sha256(x).hexdigest()
    tiny = x[:64]
    tiny_pin = sha256(tiny).hexdigest()

    class Checks(unittest.TestCase):
        def test_four_against_pinned_batch(self):
            before = x.copy()
            with patch.object(c, "noise_samples", wraps=noise_samples) as generator:
                results = c.four(signal, noise, x, samples_sha256=pin)
                generator.assert_called_once_with(15, 0, len(x), 32, seed=0)
            self.assertEqual(c.ARMS, ("signal", "noise", "zero", "shuffled"))
            original = power(before)
            shuffled = original[np.random.default_rng(1).permutation(35)]
            frames = (original, power(noise_samples(15, 0, len(x), 32, seed=0)),
                      power(np.zeros_like(x)), shuffled)
            for arm, result, raw in zip(c.ARMS, results, frames, strict=True):
                self.assertEqual((result.n_samples, result.discarded_samples), (len(x), 13))
                nts = result.stream
                self.assertTrue(check(nts).passes("trust-ready"))
                self.assertEqual(nts.meta["kt.arm"], arm)
                online = arm != "shuffled"
                self.assertIs(nts.meta["decoder.causal"], online)
                self.assertEqual(nts.latency, 0. if online else None)
                self.assertEqual("decoder.lookahead_s" in nts.meta, online)
                self.assertNotIn(pin, repr(nts.meta) + repr(result))
                np.testing.assert_array_equal(nts.frame_times, (64 + np.arange(35)*20)/2000)
                role = noise if arm == "noise" else signal
                features = (raw.astype(np.float16).astype(np.float32) - role.mean) / role.std
                reference = role.decoder.canonical(torch.from_numpy(features[None]))[0].numpy()
                np.testing.assert_allclose(nts.log_probs, reference, rtol=0, atol=1e-6)
                np.testing.assert_array_equal(nts.log_probs.argmax(1), reference.argmax(1))
                self.assertEqual(ctc_greedy_ids(nts), ctc_greedy_ids(replace(nts, log_probs=reference)))
            np.testing.assert_array_equal(x, before)
            self.assertFalse(np.shares_memory(results[0].stream.frame_times, results[3].stream.frame_times))

        def reject(self, other=noise, rows=tiny, digest=tiny_pin):
            with self.assertRaisesRegex(ValueError, "^generated KT controls rejected$") as caught:
                c.four(signal, other, rows, samples_sha256=digest)
            self.assertIsNone(caught.exception.__cause__)
            self.assertIsNone(caught.exception.__context__)

        def test_source_and_fit_faults(self):
            changed = x.copy()
            changed[-1, 0] += 1
            self.reject(rows=changed, digest=pin)
            changed[-1, 0] = np.nan
            self.reject(rows=changed, digest=sha256(changed).hexdigest())
            self.reject(rows=np.ma.array(tiny))
            self.reject(rows=tiny[:-1], digest=sha256(tiny[:-1]).hexdigest())
            self.reject(replace(noise, decoder=net))
            self.reject(replace(noise, mean=signal.mean))
            self.reject(replace(noise, std=np.zeros_like(noise.std)))
            with patch.object(noise.decoder, "training", True):
                self.reject()

        def test_shifted_parameter_overlap(self):
            shared = np.zeros(99, np.float32)
            left = torch.nn.Parameter(torch.from_numpy(shared[:-1]))
            right = torch.nn.Parameter(torch.from_numpy(shared[1:]))
            self.assertNotEqual(left.untyped_storage().data_ptr(), right.untyped_storage().data_ptr())
            with (patch.object(net.head, "bias", left), patch.object(noise.decoder.head, "bias", right),
                  patch.object(c, "_online") as replay):
                self.reject()
                replay.assert_not_called()

        def test_cross_role_parameter_moment_overlap(self):
            for decoder, opposite in ((net, noise), (noise.decoder, signal)):
                for moment in (opposite.mean, opposite.std):
                    bias = torch.nn.Parameter(torch.from_numpy(moment.reshape(-1)[1:99]))
                    with patch.object(decoder.head, "bias", bias), patch.object(c, "_online") as replay:
                        self.reject()
                        replay.assert_not_called()

        def test_late_faults_withhold_all(self):
            with patch.object(c, "noise_samples", return_value=tiny[:-1]):
                self.reject()
            with patch.object(c, "check", side_effect=[None, None, None, ValueError(pin)]) as validator:
                self.reject()
                self.assertEqual(validator.call_count, 4)
            packet = kt_stream.stream

            def short(*args, **kwargs):
                return replace(packet(*args, **kwargs), discarded_samples=1)

            with patch.object(kt_stream, "stream", short):
                self.reject()

        def test_numerical_disagreement(self):
            packet = kt_stream.stream

            def shifted(*args, **kwargs):
                result = packet(*args, **kwargs)
                result.stream.log_probs[0, 0] += 2e-6
                return result

            with patch.object(kt_stream, "stream", shifted):
                self.reject()

        def test_argmax_disagreement_inside_tolerance(self):
            packet = kt_stream.stream
            flat = np.full((1, 98), -np.log(98), dtype=np.float32)

            def near_tie(*args, **kwargs):
                result = packet(*args, **kwargs)
                scores = result.stream.log_probs
                scores[:] = flat
                scores[0, 1] = np.nextafter(scores[0, 1], np.float32(0))
                return result

            with patch.object(kt_stream, "stream", near_tie), patch.object(c, "_canonical", return_value=flat):
                self.reject()

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Checks)
    if not unittest.TextTestRunner().run(suite).wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    main()
