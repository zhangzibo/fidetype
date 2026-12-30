"""Opt-in single-thread generated CPU checks. No trainer invocation or checkpoint I/O."""
from dataclasses import replace
from hashlib import sha1
import json
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch


def main():
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise RuntimeError("CPU masks required")
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1 or not __debug__):
        raise RuntimeError("use isolated single-thread CPU Torch")

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    from tools.f3_outcomes.check_session_target import _isolated
    from tools.t15_smoothing import checkpoint as c, test_selection

    folder = root / "experiments/2026-11-15-m4-13-long-train"
    for name, blob in (("train.py", "2fd3ce2fa185f1a002154674254aefac0f614a56"),
                       ("config.json", "18cabd5b577a3b961b73bf584502f6de4091cb9f")):
        raw = (folder / name).read_bytes().replace(b"\r\n", b"\n")
        if sha1(b"blob %d\0" % len(raw) + raw).hexdigest() != blob:
            raise ValueError("unexpected M4-13 code or config")
    recipe = json.loads(raw)
    tc = recipe["train"]
    assert c._CFG.to_dict() == dict(recipe["model"], n_sessions=45)
    assert c.selection._digest(tc) == c._TRAIN and tc["fast_gru"] is False
    helpers = _isolated(folder / "train.py", {"patch_model", "fast_gru_forward"},
                        TC=tc, torch=torch, nn=torch.nn, F=torch.nn.functional, types=types)
    tiny = replace(c._CFG, n_in=2, hidden=5, layers=2, la_proj=3)
    sessions = tuple(f"generated-{i}" for i in range(tiny.n_sessions))
    evidence = test_selection.evidence.__wrapped__()
    selection_pin = evidence.digest()
    winners = c.selection.select(evidence, expected_sha256=selection_pin)
    x = torch.randn(2, 34, 2, generator=torch.Generator().manual_seed(84))
    sess, lens = torch.tensor([44, 0]), torch.tensor([18, 34])

    def fixture(i):
        point = winners[i]
        m = c.build(point.smoothing, patch_model=helpers.patch_model)
        ck = dict(model=m.state_dict(), sessions=list(sessions), model_config=tiny.to_dict(), train_config=tc,
                  which="dedicated_0", step=point.step, epoch=None, val_per={"0": point.per})
        pin = c.binding(ck, winner=point, selection_sha256=selection_pin)
        kw = dict(smoothing=point.smoothing, sessions=sessions, evidence=evidence,
                  selection_sha256=selection_pin, checkpoint_sha256=point.checkpoint_sha256, expected_sha256=pin)
        return m, ck, kw

    class Check(unittest.TestCase):
        def test_training_build_then_unpatched_decode(self):
            for i, point in enumerate(winners):
                m, ck, kw = fixture(i)
                with self.assertRaises(ValueError):
                    m(x, sess, 1, lens)
                rng = torch.get_rng_state()
                torch.manual_seed(0)
                ref = (c.build_torch_model if i == 0 else c.centered_model)(tiny)
                self.assertLess(helpers.patch_model(ref), 1e-4)
                self.assertTrue(torch.equal(rng, torch.get_rng_state()))
                torch.set_rng_state(rng)
                expected = ref(x, sess, 0, lens)
                torch.set_rng_state(rng)
                torch.testing.assert_close(m(x, sess, 0, lens), expected, rtol=0, atol=0)
                decoder = c.load(ck, **kw)
                self.assertEqual(decoder.winner, point)
                self.assertEqual(decoder.future_ms, i * 80)
                self.assertFalse(decoder._model.training)
                self.assertTrue(all(p.requires_grad for p in decoder._model.parameters()))
                expected = ref.eval()(x, sess, 0, lens).log_softmax(-1)
                got = decoder.log_probs(x, sess, lens)
                for j, row in enumerate(got):
                    self.assertEqual(row.shape, (tiny.n_steps(int(lens[j])), 41))
                    torch.testing.assert_close(torch.from_numpy(row), expected[j, :len(row)], atol=0, rtol=0)
                ck["model"]["out.bias"].fill_(12)
                got[0].fill(0)
                again = decoder.log_probs(x, sess, lens)
                torch.testing.assert_close(torch.from_numpy(again[0]), expected[0, :2], atol=0, rtol=0)

        def test_autocast_decode(self):
            for i in range(2):
                _, ck, kw = fixture(i)
                expected = c.load(ck, **kw).log_probs(x, sess, lens)
                for dtype in (torch.float16, torch.bfloat16):
                    with self.subTest(arm=i, dtype=dtype), torch.autocast("cpu", dtype=dtype):
                        actual = c.load(ck, **kw).log_probs(x, sess, lens)
                        self.assertTrue(torch.is_autocast_enabled("cpu"))
                        for row, ref in zip(actual, expected, strict=True):
                            self.assertEqual(row.dtype.name, "float32")
                            self.assertEqual(row.tobytes(), ref.tobytes())

        def test_autocast_build(self):
            for i in range(2):
                model, _, kw = fixture(i)
                expected = model(x, sess, 0, lens)
                for dtype in (torch.float16, torch.bfloat16):
                    with self.subTest(arm=i, dtype=dtype), torch.autocast("cpu", dtype=dtype):
                        built, _, actual = fixture(i)
                        self.assertEqual(actual["expected_sha256"], kw["expected_sha256"])
                        torch.testing.assert_close(built(x, sess, 0, lens), expected, rtol=0, atol=0)
                        self.assertTrue(torch.is_autocast_enabled("cpu"))

        def test_offline_support_and_padding(self):
            for i in range(2):
                _, ck, kw = fixture(i)
                dec = c.load(ck, **kw)
                zero = torch.zeros_like(x)
                base = dec.log_probs(zero, sess, lens)[0]
                for offset in (1, 4, 5):
                    edit = zero.clone()
                    edit[0, tiny.patch - 1 + offset] = 1
                    row = dec.log_probs(edit, sess, lens)[0]
                    self.assertEqual(bool((base[0] != row[0]).any()), i == 1 and offset <= 4)
                    if offset == 5:
                        self.assertTrue((base == row).all())

        def test_scope_and_recipe(self):
            _, ck, kw = fixture(1)
            for change in (dict(sessions=sessions[::-1]), dict(smoothing="causal"),
                           dict(selection_sha256="0" * 64), dict(expected_sha256="1" * 64),
                           dict(checkpoint_sha256=evidence.centered[-1].checkpoint_sha256)):
                with self.assertRaises(ValueError):
                    c.load(ck, **(kw | change))
            for change in (dict(which="other"), dict(step=115000), dict(epoch=1), dict(val_per={"0": .1}),
                           dict(opt={}), dict(sessions=list(reversed(sessions))),
                           dict(train_config=dict(tc, fast_gru=True)), dict(train_config=dict(tc, seed=1)),
                           dict(model_config=dict(tiny.to_dict(), smooth_sd=1.0))):
                bad = ck | change
                pin = c.binding(bad, winner=winners[1], selection_sha256=selection_pin)
                with self.assertRaises(ValueError):
                    c.load(bad, **(kw | dict(expected_sha256=pin)))

        def test_arm_substitution_and_kernel(self):
            for i in range(2):
                _, ck, kw = fixture(i)
                state = dict(ck["model"])
                key = ("kern", "offline_centered_kernel")[i]
                kernel = state.pop(key)
                _, other, other_kw = fixture(1 - i)
                for bad in (state, state | {key: kernel.flip(0) + .01}, other["model"],
                            state | {key: kernel.double()}, state | {key: kernel * float("nan")}):
                    with self.assertRaises(ValueError):
                        payload = ck | dict(model=bad)
                        pin = c.binding(payload, winner=winners[i], selection_sha256=selection_pin)
                        c.load(payload, **(kw | dict(expected_sha256=pin)))
                # Both seeded models have identical parameter bytes. Even swapping
                # kernel and metadata cannot make the other arm's pin authenticate.
                with self.assertRaises(ValueError):
                    c.load(other, **(other_kw | dict(expected_sha256=kw["expected_sha256"])))

        def test_bad_tensor_and_patch(self):
            _, ck, kw = fixture(0)
            bias = ck["model"]["out.bias"]
            for t in (bias + .01, bias[:1], bias.double(), bias + float("inf")):
                with self.assertRaises(ValueError):
                    c.load(ck | dict(model=dict(ck["model"], **{"out.bias": t})), **kw)
            for diff in (float("nan"), 1e-4, 0.):
                with self.assertRaises(ValueError):
                    c.build("centered", patch_model=lambda _: diff)

        def test_even_repinned_malformed_state_fails(self):
            _, ck, kw = fixture(1)
            state = dict(ck["model"])
            for bad in (state | {"extra": torch.zeros(1)}, state | {"out.bias": torch.zeros(1)},
                        {k: t for k, t in state.items() if k != "day_W"}):
                payload = ck | dict(model=bad)
                pin = c.binding(payload, winner=winners[1], selection_sha256=selection_pin)
                with self.assertRaises(ValueError):
                    c.load(payload, **(kw | dict(expected_sha256=pin)))

        def test_overflow_in_log_probs(self):
            _, ck, kw = fixture(0)
            extreme = torch.finfo(torch.float32).max
            ck["model"]["out.bias"][:2] = torch.tensor([extreme, -extreme])
            pin = c.binding(ck, winner=winners[0], selection_sha256=selection_pin)
            dec = c.load(ck, **(kw | dict(expected_sha256=pin)))
            with self.assertRaises(ValueError):
                dec.log_probs(x, sess, lens)

        def test_bad_inference(self):
            _, ck, kw = fixture(1)
            dec = c.load(ck, **kw)
            for batch in ((x.double(), sess, lens), (x * float("nan"), sess, lens),
                          (x, sess - 1, lens), (x, sess, lens + 1), (x, sess, lens - 5)):
                with self.assertRaises(ValueError):
                    dec.log_probs(*batch)

    with patch.object(c, "_CFG", tiny), torch.no_grad():
        tests = unittest.defaultTestLoader.loadTestsFromTestCase(Check)
        if not unittest.TextTestRunner().run(tests).wasSuccessful():
            raise SystemExit(1)


if __name__ == "__main__":
    main()
