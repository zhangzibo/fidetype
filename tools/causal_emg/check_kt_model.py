"""Opt-in single-thread CPU checks. Generated inputs and initialization only."""
from dataclasses import asdict
from hashlib import sha256
import os
from pathlib import Path
import sys
import unittest


def main():
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise RuntimeError("CPU masks required")
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1 or not __debug__):
        raise RuntimeError("expected isolated single-thread CPU environment")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.causal_emg import kt_model
    from tools.e1_c2.kt_transfer import transfer
    from tools.f3_outcomes.check_session_target import EXP, _isolated, _pins

    src = EXP / "2026-11-16-p11-01-emg-decoder/emgdec.py"
    tgt = EXP / "2026-11-19-p15-08-e1-cross-body/e1.py"
    for path, pin in (
        (src, "d02806b83ae8a80b194ba12172b1fde7f63a2937b56868f17357a9e9625e0074"),
        (tgt, "a49264d8ed4e30131d5c28eb854289b4906d10b839ab459b127ff467eca64615"),
    ):
        assert sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == pin
    deps = dict(torch=torch, nn=torch.nn, F=torch.nn.functional)
    ed = _isolated(src, ("CausalBlock",), **deps)
    e1 = _isolated(tgt, ("TrunkCfg", "XBody", "trunk_state", "load_trunk"),
                   TRUNK_PREFIXES=("blocks.", "out_norm.", "head."), ED=ed, N_W=192, TEXT_DIM=64, **deps)

    def fresh():
        return kt_model.build(ed=ed, e1=e1)

    torch.random.default_generator.manual_seed(19)
    x = torch.randn(2, 17, 12, 32).transpose(2, 3)
    net = fresh().eval()

    class Checks(unittest.TestCase):
        def test_scratch(self):
            before = torch.get_rng_state()
            other = fresh()
            self.assertTrue(torch.equal(before, torch.get_rng_state()))
            self.assertTrue(other.training and all(p.requires_grad for p in other.parameters()))
            self.assertEqual(_pins(net.state_dict()), _pins(other.state_dict()))
            with torch.random.fork_rng(devices=[]):
                torch.random.default_generator.manual_seed(0)
                stem = torch.nn.Linear(384, 512)
            self.assertEqual(_pins(stem.state_dict()), _pins(net.stem.state_dict()))
            self.assertEqual([b.pad for b in net.blocks], [4, 8, 16, 32]*2)

        def test_channel_band_order_and_readout(self):
            expected = e1.XBody.forward(net, x.contiguous().view(2, 17, 384), normalised=True)
            result = net(x)
            self.assertEqual(result.shape, (2, 17, 98))
            self.assertTrue(torch.equal(result, expected))
            torch.testing.assert_close(result.logsumexp(-1), torch.zeros(2, 17), atol=1e-6, rtol=0)

        def test_prefix_and_reset(self):
            changed = x.clone()
            changed[:, 7:] *= -3
            whole = net(x)
            altered = net(changed)
            self.assertTrue(torch.equal(whole[:, :7], altered[:, :7]))
            self.assertFalse(torch.equal(whole[:, 7:], altered[:, 7:]))
            torch.testing.assert_close(net(x[:, :7]), whole[:, :7], atol=1e-6, rtol=0)
            self.assertTrue(torch.equal(net(x), whole))

        def test_receptive_field(self):
            # 121 input frames cover the full left context of the final output.
            seq = torch.randn(1, 122, 32, 12)
            altered = seq.clone()
            altered[:, 0] *= -1
            a, b = net(seq), net(altered)
            self.assertFalse(torch.equal(a[:, 0], b[:, 0]))
            self.assertTrue(torch.equal(a[:, -1], b[:, -1]))
            altered[:, 0] = seq[:, 0]
            altered[:, 61:] *= -1
            self.assertTrue(torch.equal(a[:, :61], net(altered)[:, :61]))

        def test_normalization_range(self):
            bad = fresh().eval()
            bad.stem.weight.mul_(1e19)
            ones = torch.ones(1, 2, 32, 12)
            self.assertTrue(torch.isfinite(bad.stem(ones.flatten(2))).all())
            with self.assertRaisesRegex(ValueError, "normalization range"):
                bad(ones)
            with self.assertRaisesRegex(ValueError, "normalization range"):
                bad.canonical(ones)
            for block in (net.blocks[0], net.blocks[-1]):
                with block.register_forward_hook(lambda m, args, h: h * 1e19):
                    with self.assertRaisesRegex(ValueError, "normalization range"):
                        net(x)

        def check_prefixes(self, seq, stops):
            full = net.canonical(seq)
            self.assertEqual(full.shape, (1, seq.size(1), 98))
            for n in stops:
                prefix = net.canonical(seq[:, :n])
                torch.testing.assert_close(prefix, full[:, :n], atol=1e-6, rtol=0)
                self.assertTrue(torch.equal(prefix.argmax(-1), full[:, :n].argmax(-1)))

        def test_canonical_seed_two(self):
            # Raw length-dependent arithmetic exceeded 1e-6 at prefix 2.
            seq = torch.randn(1, 17, 32, 12, generator=torch.Generator().manual_seed(2))
            self.check_prefixes(seq, range(1, 18))
            for run in x.split(1):
                self.check_prefixes(run, [7])

        def test_canonical_context_and_boundaries(self):
            seq = torch.randn(1, 165, 32, 12)
            tiles = []
            with net.register_forward_pre_hook(lambda m, args: tiles.append(args[0])):
                scores = net.canonical(seq)
            self.assertEqual(len(tiles), 6)
            for i, tile in enumerate(tiles):
                start = 32 * i
                left = max(0, start - 120)
                real = seq[:, left:start + 32]
                self.assertEqual(tile.shape, (1, start + 32 - left, 32, 12))
                self.assertTrue(torch.equal(tile[:, :real.size(1)], real))
                self.assertFalse(tile[:, real.size(1):].any())
            self.assertTrue(torch.equal(scores[:, :32], net(seq[:, :32])))
            self.check_prefixes(seq, range(1, seq.size(1) + 1))

        def test_canonical_rejects_invalid_inputs(self):
            for bad in (x, x[:1, :0], x[:1].half(), x[:1, :, :, :11], torch.full_like(x[:1], float("nan"))):
                with self.assertRaises(ValueError):
                    net.canonical(bad)
            with self.assertRaises(ValueError):
                fresh().canonical(x[:1])

        def test_transfer_shared_hidden(self):
            state = e1.trunk_state(net.state_dict())
            pins = _pins(e1.trunk_state(fresh().state_dict()))
            self.assertEqual(len(state), 68)
            self.assertEqual(sum(t.numel() for t in state.values()), 8_484_962)
            self.assertEqual(set(net.state_dict()) - state.keys(), {"stem.weight", "stem.bias"})
            hidden = net.stem(x.flatten(2))
            for seed in (0, 1):
                target = transfer(state, rate_hz=net.rate_hz, tokens=net.tokens, layout=asdict(net.cfg),
                                  pins=pins, seed=seed, mean=torch.zeros(192), std=torch.ones(192), e1=e1)
                self.assertEqual(_pins(e1.trunk_state(target.state_dict())), pins)
                self.assertEqual(target.stem.weight.shape, (512, 192))
                self.assertTrue({p.data_ptr() for p in net.parameters()}.isdisjoint(
                    p.data_ptr() for p in target.parameters()))
                # Replace only the output of the unrelated Willett stem for this comparison.
                with target.stem.register_forward_hook(lambda *_: hidden):
                    actual = target.eval()(torch.zeros(2, 17, 192))
                self.assertTrue(torch.equal(net(x), actual))

        def test_invalid_features(self):
            for bad in (None, x[0], x[:0], x[:, :0], x[:, :, :-1], x.transpose(2, 3),
                        x.half(), x.double(), x.long(), x.to_sparse()):
                with self.assertRaises(ValueError):
                    net(bad)
            for value in (float("nan"), float("inf"), -float("inf")):
                bad = x.clone()
                bad[-1, -1, -1, -1] = value
                with self.assertRaises(ValueError):
                    net(bad)

        def test_nonfinite_activations(self):
            bad = fresh().eval()
            bad.head.bias[-1] = float("inf")
            with self.assertRaises(ValueError):
                bad(x)
            with self.assertRaises(ValueError):
                net(torch.full_like(x, torch.finfo(torch.float32).max))

    with torch.no_grad():
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(Checks)
        if not unittest.TextTestRunner().run(suite).wasSuccessful():
            raise SystemExit(1)


if __name__ == "__main__":
    main()
