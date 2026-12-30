"""Opt-in P19-10 generated checks. Run as __main__ with masked single-thread CPU Torch."""

from dataclasses import replace
from hashlib import sha256
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch


def fixture():
    index, blocks = roster()
    # Variable lengths, ties and right-edge clipping. Keep the SDK alias map.
    blocks = tuple(replace(b, trials=(*b.trials[:-1], replace(
        b.trials[-1], end=5000, key_abs=(2630, 2630, 4999)[i % 3:]))) for i, b in enumerate(blocks))
    inv = release.Inventory(index, blocks, expected=release.inventory_digest(index, blocks))
    people = [x.person for x in inv.scoring("raw").items]
    alias = max(sorted(set(people)), key=people.count)
    return inv, alias


def publish(inv, arm, target=None, k=None):
    """Independent direct SDK forward with generated weights, no fit or adaptation updates."""
    role = inv.scoring(arm, target=target, k=k)
    ubm, timing = arm.startswith("ubm"), arm.endswith("timing")
    if target is None:
        mapping = {p: i for i, p in enumerate(sorted({x.person for x in role.items}))}
        cfg = dict(n_channels=1536, window_samples=2, time_bins=2) if ubm else {}
        model = decoder.SentenceContextDecoder(decoder.SentenceModelConfig(
            n_subjects=19, label_smoothing=.05, **cfg)).eval()
        with torch.no_grad():
            model.subj_b.normal_()
    else:
        # Positive k here tests release identity only. Use zero-update weights throughout.
        model, mapping = adapt.adapt(source(inv, target, arm), inv, target=target, arm=arm, k=0)
        assert mapping[target] == 18
    segments, refs = payload(role)
    rows, logits = [], []
    for i, (item, seg) in enumerate(zip(role.items, segments, strict=True)):
        n = len(seg.key_abs)
        seg.key_labels, seg.typed_text = (0,) * n, "a" * n
        if ubm:
            pinned = pooled(item, timing=timing)
            x = pinned.reshape(n, 2, 1536).transpose(0, 2, 1).astype(np.float32)
        else:
            x = pinned = study.raw_windows(item, timing=timing, signal=None if timing else signal(item.block))
        refs[i] = replace(refs[i], sha256=sha256(pinned).hexdigest())
        rows.append(dict(index=i, participant=item.person, subject_id=seg.subject, subject=mapping[item.person],
                         key_time=torch.tensor([(j - seg.start) / 100 for j in seg.key_abs]),
                         key_label=torch.tensor(seg.key_labels), x=torch.from_numpy(x),
                         target_text=seg.target_text, typed_text=seg.typed_text))
    with torch.inference_mode():
        for i in range(0, len(rows), 16):
            batch = decoder.collate_sentences(rows[i:i+16])
            out = model(batch["x"], batch["key_mask"], batch["subjects"], batch["key_times"])
            for j, idx in enumerate(batch["index"]):
                n = len(segments[idx].key_abs)
                raw = b"".join(out[h][j, :n].numpy().tobytes() for h in ("key_logits", "logits"))
                logits.append(replace(refs[idx], sha256=sha256(raw).hexdigest()))
    inputs = fit.Inputs(segments[::-1], refs, role.receipt(segments, refs),
                        signal=signal if arm == "raw" else None, pooled=pooled if ubm else None)
    return dict(inventory=inv, arm=arm, target=target, k=k, model=model, subject_map=mapping,
                inputs=inputs, logit_refs=logits, expected_logits=role.receipt(segments, logits))


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.manual_seed(11)
        cls.inv, cls.target = fixture()
        raw = b"generated LM"
        with patch.object(readout, "LM_SHA256", sha256(raw).hexdigest()), \
                patch.object(readout.lm.CharNgramLM, "load", return_value=FakeLM()):
            cls.reader = readout.Readout(raw)
        cls.args = publish(cls.inv, "ubm", cls.target, 5)

    def test_sdk_both_heads(self):
        for arm, positive in zip(score.ARMS, study.BUDGETS[1:], strict=True):
            for target, k in ((None, None), (self.target, 0), (self.target, positive)):
                with self.subTest(arm=arm, k=k):
                    args = publish(self.inv, arm, target, k)
                    role = self.inv.scoring(arm, target=target, k=k)
                    seen = []

                    def observe(model, args):
                        self.assertTrue(torch.is_inference_mode_enabled() and not model.training)
                        self.assertFalse(torch.is_autocast_enabled("cpu"))
                        seen.extend(args[2].tolist())

                    with args["model"].register_forward_pre_hook(observe), torch.autocast("cpu"), \
                            patch.object(release.Role, "receipt", side_effect=AssertionError):
                        rows = infer.scores(reader=self.reader, **args)
                    self.assertEqual(seen, [args["subject_map"][x.person] for x in role.items])
                    self.assertEqual([(s.item, s.head, s.mode) for s in rows],
                                     [(x, h, m) for x in role.items for h in score.HEADS for m in score.MODES])
                    self.assertTrue(all((s.target, s.k, s.arm) == (target, k, arm) for s in rows))
                    if target:
                        self.assertEqual(set(seen), {18})
                        self.assertGreater(len({s.subject for s in args["inputs"].segments}), 1)

    def test_receipts_and_scope_before_features(self):
        a = self.args
        f = replace(a["inputs"], pooled=Mock(side_effect=AssertionError))
        bad = "0" * 64
        other = next(p for p in a["subject_map"] if p != self.target)
        val = self.inv.fit("val", a["arm"], target=self.target)
        segments, refs = payload(val)
        foreign = replace(f, segments=segments, features=refs, expected=val.receipt(segments, refs))
        for change in (dict(inputs=foreign), dict(arm="ubm_timing"), dict(k=10), dict(target=other), dict(target=None, k=None),
                       dict(subject_map={**a["subject_map"], self.target: 0}),
                       dict(inputs=replace(f, expected=replace(f.expected, manifest=bad))),
                       dict(inputs=replace(f, expected=replace(f.expected, sdk=bad))),
                       dict(inputs=replace(f, features=f.features[::-1])),
                       dict(expected_logits=replace(a["expected_logits"], sdk=bad)),
                       dict(expected_logits=f.expected, logit_refs=f.features)):
            with self.assertRaises(ValueError):
                infer.scores(reader=self.reader, **(a | dict(inputs=f) | change))
        f.pooled.assert_not_called()

    def test_changed_payload_before_forward(self):
        for arm in score.ARMS:
            a = publish(self.inv, arm, self.target, 20)
            f = a["inputs"]
            if arm.startswith("ubm"):
                f = replace(f, pooled=lambda x, timing: pooled(x, timing=not timing))
            elif arm == "raw":
                f = replace(f, signal=lambda b: -signal(b))
            else:
                f = replace(f, signal=signal)
            with patch.object(a["model"], "forward", side_effect=AssertionError), self.assertRaises(ValueError):
                infer.scores(reader=self.reader, **(a | dict(inputs=f)))

    def test_eval_only_and_frozen_recipe(self):
        a = self.args
        model = a["model"]
        with patch.object(model, "forward", side_effect=AssertionError):
            with patch.object(model.in_drop, "training", True), self.assertRaises(ValueError):
                infer.scores(reader=self.reader, **a)
            with patch.object(model.cfg, "time_bins", 10), self.assertRaises(ValueError):
                infer.scores(reader=self.reader, **a)

    def test_wrong_logits_before_decoding(self):
        a = self.args
        role = self.inv.scoring(a["arm"], target=self.target, k=5)
        refs = a["logit_refs"].copy()
        refs[-1] = replace(refs[-1], sha256="0" * 64)
        pin = role.receipt(a["inputs"].segments, refs)
        with patch.object(readout, "greedy_text", side_effect=AssertionError), self.assertRaises(ValueError):
            infer.scores(reader=self.reader, **(a | dict(logit_refs=refs, expected_logits=pin)))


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
    from tools.ubm_meg import adapt, decoder, fit, infer, readout, release, score, study
    from tools.ubm_meg.test_adapt import pooled, signal, source
    from tools.ubm_meg.test_readout import FakeLM
    from tools.ubm_meg.test_release import payload, roster

    unittest.main(argv=["check_infer"])
