"""Opt-in single-thread CPU checks. Generated inputs and initialization only."""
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
    from tools.causal_emg import kt_model, kt_stream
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
    train = power(rng.normal(size=(864, 32)).astype(np.float32)).astype(np.float64)
    mean = train.mean(axis=0)
    std = np.sqrt(np.maximum((train**2).mean(axis=0) - mean**2, 1e-8))
    source = "a" * 64
    opts = dict(source_sha256=source, sample_rate_hz=2000, mean=mean.astype(np.float32),
                std=std.astype(np.float32))
    x = rng.normal(size=(64 + 164*20 + 19, 32)).astype(np.float32)
    features = (power(x).astype(np.float16).astype(np.float32) - opts["mean"]) / opts["std"]
    expected = net.canonical(torch.from_numpy(features[None]))[0].numpy()

    def replay(packets, n=64, **changes):
        return kt_stream.stream(net, packets, n_samples=n, **(opts | changes))

    class Checks(unittest.TestCase):
        def test_packets(self):
            calls = []

            def observe(_, args):
                tile = args[0]
                k = len(calls)
                start = k // 32 * 32
                left = max(0, start - 120)
                self.assertEqual(tile.shape, (1, start + 32 - left, 32, 12))
                real = features[left:k+1]
                np.testing.assert_array_equal(tile[0, :len(real)].numpy(), real)
                self.assertFalse(tile[0, len(real):].any())
                calls.append(k)

            def packets():
                for start in range(0, len(x), 37):
                    packet = x[start:start+37].copy()
                    yield source, start, packet
                    packet.fill(np.nan)
                    self.assertEqual(len(calls), max(0, (start + len(packet) - 64)//20 + 1))

            with net.register_forward_pre_hook(observe):
                result = replay(packets(), len(x))
            self.assertEqual(len(calls), 165)
            nts = result.stream
            self.assertTrue(check(nts).passes("trust-ready"))
            self.assertEqual((result.n_samples, result.discarded_samples), (len(x), 19))
            self.assertEqual((nts.source, nts.blank_id, nts.frame_period), ("generated-kt-semg", 0, .01))
            self.assertEqual(tuple(nts.vocab), net.tokens)
            self.assertNotIn(source, repr(nts.meta) + repr(result))
            np.testing.assert_array_equal(nts.frame_times, (64 + np.arange(165)*20)/2000)
            np.testing.assert_allclose(nts.log_probs, expected, rtol=0, atol=1e-6)
            ids = expected.argmax(1)
            np.testing.assert_array_equal(nts.log_probs.argmax(1), ids)
            keep = np.r_[True, ids[1:] != ids[:-1]] & (ids != 0)
            self.assertEqual(ctc_greedy_ids(nts), ids[keep].tolist())

        def test_single_packet_and_reset(self):
            for n in (64 + 32*20, 64):
                result = replay([(source, 0, x[:n])], n)
                self.assertEqual(result.discarded_samples, 0)
                count = (n - 64)//20 + 1
                np.testing.assert_allclose(result.stream.log_probs, expected[:count], atol=1e-6, rtol=0)

        def refused(self, *args, **kwargs):
            with self.assertRaisesRegex(ValueError, "^generated KT stream rejected$") as caught:
                replay(*args, **kwargs)
            self.assertIsNone(caught.exception.__context__)
            self.assertIsNone(caught.exception.__cause__)

        def test_packet_faults(self):
            for start in (31, 33, True):
                self.refused([(source, 0, x[:32]), (source, start, x[32:64])])
            for packet in (x[:63], x[:65], x[:64, :-1], x[:64].astype(np.float64), np.ma.array(x[:64])):
                self.refused([(source, 0, packet)])
            self.refused([(source, 0, x[:32]), ("b"*64, 32, x[32:64])])
            self.refused([(source, 0, x[:63])], 63)
            self.refused([(source, 0, x[:64])], 65)

        def test_no_lookahead_or_partial_release(self):
            late = x[:85].copy()
            late[-1, 0] = np.nan
            calls = []
            with net.register_forward_hook(lambda *_: calls.append(1)):
                self.refused([(source, 0, late)], 85)
            self.assertEqual(len(calls), 2)

            def broken():
                yield source, 0, x[:64]
                raise OSError(source)

            self.refused(broken())
            with patch.object(kt_stream, "check", side_effect=ValueError(source)) as validate:
                self.refused([(source, 0, x[:64])])
                self.assertEqual(validate.call_args.kwargs["level"], "trust-ready")

        def test_iterator_cannot_enable_dropout(self):
            def changed():
                net.blocks[0].drop.train()
                yield source, 0, x[:64]

            with patch.object(net.blocks[0].drop, "training", False):
                self.refused(changed())

        def test_invalid_configuration(self):
            packet = [(source, 0, x[:64])]
            for options in (dict(mean=opts["mean"].T), dict(std=opts["std"].astype(float)),
                            dict(std=np.full((32, 12), 1e-5, np.float32)), dict(sample_rate_hz=100),
                            dict(mean=np.full((32, 12), np.inf, np.float32))):
                self.refused(packet, **options)
            with patch.object(net, "training", True):
                self.refused(packet)
            with net.register_forward_hook(lambda _, args, y: torch.full_like(y, -torch.inf)):
                self.refused(packet)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Checks)
    if not unittest.TextTestRunner().run(suite).wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    main()
