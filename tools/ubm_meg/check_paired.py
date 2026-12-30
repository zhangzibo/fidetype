"""Opt-in generated CPU checks. Real selection/readout on individual roles, simulated full grid."""
from collections import defaultdict
from dataclasses import replace
from hashlib import sha256
from itertools import product
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


def manifest(batches):
    return cs.pin(["ubm-paired-v1", {b.scope: paired.receipt(b) for b in batches}])


def simulate(inv, arm, target, k, rows):
    role = inv.scoring(arm, target=target, k=k)
    train = inv.fit("train", arm, target=target).scope
    val = inv.fit("val", arm, target=target).scope
    extra = ()
    if k is not None:
        extra = (inv.fit("target_train", arm, target=target, k=k).scope,
                 10 if k else 0, 10 * ((k + 15) // 16), cs.pin(["extended", role.scope]))
    history = (.5, .49995, .4995) + (.6,) * 10
    evidence = selected.Evidence(train, val, history, 2, cs.pin(["best", train]), *extra)
    origins = tuple((cs.pin([x.ordinal, x.trial]), cs.pin([arm, x.ordinal, x.trial])) for x in role.items)
    features, logits = (release.Receipt(cs.pin([role.scope, i]), cs.pin([role.scope, i, origins]))
                        for i in range(2))
    order = {(r.item.ordinal, r.head, r.mode): r for r in rows}
    ordered = tuple(order[x.ordinal, h, m] for x, h, m in product(role.items, score.HEADS, score.MODES))
    return paired.Batch(role.scope, evidence, features, logits, origins, ordered)


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        index, blocks = roster()
        cls.inv = release.Inventory(index, blocks, expected=release.inventory_digest(index, blocks))
        u1, u2, rows = example.__wrapped__()
        cls.direct = score.summarize(u1, u2, rows)
        grouped = defaultdict(list)
        for r in rows:
            grouped[r.arm, r.target, r.k].append(r)
        cls.grid = tuple(simulate(cls.inv, *key, group) for key, group in grouped.items())
        cls.pin = manifest(cls.grid)

    def test_full_grid(self):
        self.assertEqual((len(self.grid), sum(len(b.rows) for b in self.grid)), (384, 7680))
        result = paired.summarize(self.inv, reversed(self.grid), expected_sha256=self.pin)
        self.assertEqual(result, self.direct)
        self.assertEqual(tuple(result["u2"]), (0, 5, 10, 20, 50))
        self.assertEqual(result["u1"]["sentence"]["beam"]["ubm_minus_raw"]["mean"], -9 / 32)

    def test_capture_through_sdk(self):
        # Real selected.scores for one pooled arm and all five alias-fold
        # budgets. Replay the same generated source seed at each fresh start.
        who = max(self.inv._u2, key=lambda p: len(self.inv._u2[p].test))
        raw = b"synthetic"
        with patch.object(readout, "LM_SHA256", sha256(raw).hexdigest()), \
                patch.object(readout.lm.CharNgramLM, "load", return_value=FakeLM()):
            reader = readout.Readout(raw)
        actual = {}
        with patch.dict(vars(cs), torch=torch, np=np, ci=ci, selected=selected, adapt=adapt,
                        release=release, fit=fit, decoder=decoder, study=study, payload=payload,
                        roster=roster, pooled=pooled, signal=signal, source=source):
            for k in (None, *study.BUDGETS):
                torch.random.default_generator.manual_seed(19)
                args = cs.generated(self.inv, "raw", None if k is None else who, k)
                batch = paired.capture(reader=reader, **args)
                actual[batch.scope] = batch
                self.assertEqual(batch.evidence, args["evidence"])
                self.assertEqual((batch.features, batch.logits), (args["inputs"].expected, args["expected_logits"]))
                if k is None:
                    self.assertEqual(batch.rows, selected.scores(reader=reader, **args))
                    origins = batch.origins  # generated roster has one test trial per block
                if k == 5:
                    for change in (dict(expected_sha256="0"*64), dict(expected_logits=batch.features)):
                        with self.assertRaises(ValueError):
                            paired.capture(reader=reader, **(args | change))
                del args

        # Give the simulated remainder matching test and raw feature origins.
        grid = []
        for b in self.grid:
            if b.scope not in actual:
                refs = tuple(origins[r.item.ordinal] if r.arm == "raw" else (origins[r.item.ordinal][0], f)
                             for r, (_, f) in zip(b.rows[::4], b.origins, strict=True))
                b = replace(b, origins=refs)
            grid.append(actual.get(b.scope, b))
        self.assertEqual(len(actual), 6)
        self.assertEqual(paired.summarize(self.inv, grid, expected_sha256=manifest(grid)),
                         score.summarize(self.inv._u1, tuple(self.inv._u2.values()), (r for b in grid for r in b.rows)))

    def refuse(self, grid, *, repin=False):
        pin = manifest(grid) if repin else self.pin
        with patch.object(score, "summarize", side_effect=AssertionError), self.assertRaises(ValueError):
            paired.summarize(self.inv, grid, expected_sha256=pin)

    def test_omissions_duplicates_and_wrong_order(self):
        first, *rest = self.grid
        for grid in (rest, self.grid[:-1], [first, first, *rest],
                     [replace(first, rows=first.rows[:-1]), *rest],
                     [replace(first, rows=first.rows[::-1]), *rest]):
            self.refuse(grid, repin=True)

    def test_independent_pin(self):
        b, *rest = self.grid
        for change in (dict(features=rest[0].features), dict(logits=rest[0].logits),
                       dict(evidence=replace(b.evidence, best_sha256="1"*64)),
                       dict(rows=(replace(b.rows[0], cer=2.), *b.rows[1:]))):
            self.refuse([replace(b, **change), *rest])

    def test_same_winner_is_insufficient(self):
        b = next(x for x in self.grid if x.rows[0].k == 50)
        rest = [x for x in self.grid if x is not b]
        e = b.evidence
        for change in (dict(typed_cer=(.7, *e.typed_cer[1:])), dict(best_epoch=1),
                       dict(best_sha256="2"*64), dict(train_scope=e.val_scope),
                       dict(val_scope=e.train_scope), dict(prefix_scope=None), dict(adapt_steps=0)):
            self.refuse([replace(b, evidence=replace(e, **change)), *rest], repin=True)

    def test_mixed_releases_and_scope(self):
        pooled = self.grid[0]
        zero = next(b for b in self.grid if b.rows[0].k == 0)
        rest = [b for b in self.grid if b is not zero]
        seg, feat = zero.origins[0]
        for origin in (("0"*64, feat), (seg, "0"*64)):
            self.refuse([replace(zero, origins=(origin, *zero.origins[1:])), *rest], repin=True)
        for change in (dict(k=False), dict(target=None), dict(arm="ubm_timing"), dict(cer=True)):
            row = replace(zero.rows[0], **change)
            self.refuse([replace(zero, rows=(row, *zero.rows[1:])), *rest], repin=True)
        self.refuse([replace(zero, evidence=pooled.evidence), *rest], repin=True)
        self.refuse([replace(pooled, evidence=zero.evidence), *self.grid[1:]], repin=True)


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
    from tools.ubm_meg import (adapt, check_infer as ci, check_selected as cs, decoder, fit,
                               paired, readout, release, score, selected, study)
    from tools.ubm_meg.test_adapt import pooled, signal, source
    from tools.ubm_meg.test_readout import FakeLM
    from tools.ubm_meg.test_release import payload, roster
    from tools.ubm_meg.test_score import example

    unittest.main(argv=["check_paired"])
