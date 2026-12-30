"""Opt-in, masked single-thread CPU checks. Random tensors only, no trainer."""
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
    from tools.f3_outcomes.check_session_target import EXP, _isolated, _pins
    from tools.e1_c2.kt_transfer import transfer

    src = EXP / "2026-11-16-p11-01-emg-decoder/emgdec.py"
    tgt = EXP / "2026-11-19-p15-08-e1-cross-body/e1.py"
    for path, pin in (
        (src, "d02806b83ae8a80b194ba12172b1fde7f63a2937b56868f17357a9e9625e0074"),
        (tgt, "a49264d8ed4e30131d5c28eb854289b4906d10b839ab459b127ff467eca64615"),
    ):
        assert sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == pin
    deps = dict(torch=torch, nn=torch.nn, F=torch.nn.functional)
    ed = _isolated(src, ("CausalBlock", "ModelCfg", "CRT", "RingEncoder"),
                   N_EL=16, N_CH=32, N_BANDS=12, **deps)
    e1 = _isolated(tgt, ("TrunkCfg", "XBody", "trunk_state", "load_trunk"),
                   TRUNK_PREFIXES=("blocks.", "out_norm.", "head."), ED=ed, N_W=192, TEXT_DIM=64, **deps)

    # Random P11-01 donor for its shared layers only. Never call the ring encoders.
    torch.random.default_generator.manual_seed(73)
    donor = ed.CRT(ed.ModelCfg(), torch.full((32, 12), 91.), torch.full((32, 12), 8.)).eval()
    state = e1.trunk_state(donor.state_dict())
    for t in state.values():
        if t.ndim == 1:  # Distinguish even constant LayerNorm initializers.
            t.add_(.01 * torch.randn_like(t))
    pins = _pins(state)
    tokens = ("<blank>", *map(chr, range(32, 127)), "\u232b", "\u23ce")
    layout = {k: getattr(donor.cfg, k) for k in asdict(e1.TrunkCfg())}
    args = dict(e1=e1, rate_hz=100, tokens=tokens, layout=layout, seed=0, pins=pins,
                mean=torch.randn(192), std=torch.rand(192) + .1)
    args["std"][0] = .1

    def hidden(model, x):
        for block in model.blocks:
            x = block(x)
        return torch.log_softmax(model.head(model.out_norm(x)), -1)

    class Checks(unittest.TestCase):
        def refuse(self, candidate=state, **changes):
            with self.assertRaisesRegex(ValueError, "^incompatible generated K transfer$"):
                transfer(candidate, **(args | changes))

        def test_both_seeds(self):
            self.assertEqual(len(state), 68)
            self.assertEqual(sum(t.numel() for t in state.values()), 8_484_962)
            x = torch.randn(1, 123, 512)
            with torch.no_grad():
                reference = hidden(donor, x)
            for seed in (0, 1):
                torch.random.default_generator.manual_seed(seed)
                scratch = e1.XBody(e1.TrunkCfg(), "willett", 10)
                before = torch.get_rng_state()
                target = transfer(state, **(args | dict(seed=seed)))
                self.assertTrue(torch.equal(before, torch.get_rng_state()))
                self.assertTrue(target.training and all(t.requires_grad and t.grad is None
                                                        for t in target.parameters()))
                self.assertEqual(_pins(target.stem.state_dict()), _pins(scratch.stem.state_dict()))
                self.assertEqual(target.stem.weight.shape, (512, 192))
                self.assertEqual(_pins(e1.trunk_state(target.state_dict())), pins)
                self.assertEqual([b.pad for b in target.blocks], [4, 8, 16, 32]*2)
                self.assertTrue(torch.equal(target.mean, args["mean"].expand(10, 192)))
                self.assertTrue(torch.equal(target.std, args["std"].expand(10, 192)))
                others = [*donor.state_dict().values(), *scratch.state_dict().values(), args["mean"], args["std"]]
                ptrs = {t.data_ptr() for t in target.state_dict().values()}
                self.assertTrue(ptrs.isdisjoint(t.data_ptr() for t in others))
                with torch.no_grad():
                    self.assertTrue(torch.equal(hidden(target.eval(), x), reference))
                    target.head.bias.zero_()
                    target.mean.zero_()
                self.assertEqual(_pins(state), pins)
                self.assertTrue(args["mean"].any())

        def test_metadata(self):
            for bad in (50, True, 100., 2000):
                self.refuse(rate_hz=bad)
            for bad in (False, 1., 2):
                self.refuse(seed=bad)
            for bad in (tokens[:-1], tokens[::-1], tokens[:-2] + tokens[-2:][::-1],
                        tokens[:-1] + (tokens[-2],), list(tokens)):
                self.refuse(tokens=bad)
            for changes in (dict(d=256), dict(kernel=3), dict(dilations=(1,)*8),
                            dict(dilations=(True, *layout["dilations"][1:])),
                            dict(ff_mult=2.), dict(dropout=0.), dict(vocab=28),
                            dict(conv_impl="shift"), dict(extra=0)):
                self.refuse(layout=layout | changes)

        def test_independent_pins_and_exact_keys(self):
            self.refuse(pins=None)
            self.refuse(pins=pins | {"head.weight": "0"*64})
            self.refuse(state | {"head.weight": state["head.weight"].roll(1, 0)})
            self.refuse(dict(reversed(state.items())))
            for key in ("mean", "std", "left.proj.weight", "optimizer"):
                bad = state | {key: torch.ones(1)}
                self.refuse(bad, pins=_pins(bad))
            bad = dict(state)
            del bad["out_norm.bias"]
            self.refuse(bad, pins=_pins(bad))

        def test_invalid_arrays_even_with_matching_bytes(self):
            for name, value in (
                ("head.bias", torch.zeros(28)),
                ("head.weight", torch.randn(512, 98).T),
                ("head.bias", torch.ones(98).double()),
                ("out_norm.bias", state["blocks.0.norm.bias"]),
                ("blocks.7.dw.weight", torch.zeros(512, 5)),
                ("blocks.0.ff.0.bias", torch.full((1024,), float("inf"))),
                ("head.bias", torch.full((98,), float("nan"))),
            ):
                bad = state | {name: value}
                self.refuse(bad, pins=_pins({k: t.contiguous() for k, t in bad.items()}))
            self.refuse(state | {"head.bias": state["head.bias"].clone().requires_grad_()})
            self.refuse(state | {"head.weight": state["head.weight"].to_sparse()})

        def test_stats_and_isolation(self):
            for changes in (dict(mean=torch.zeros(10, 192)), dict(std=torch.zeros(192)),
                            dict(mean=torch.full((192,), float("nan"))),
                            dict(std=torch.full((192,), float("inf")))):
                self.refuse(**changes)
            self.refuse(mean=state["head.weight"][0, :192])
            with torch.inference_mode():
                self.refuse()

    result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    main()
