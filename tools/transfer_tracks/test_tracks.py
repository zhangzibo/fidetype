"""Generated inputs only. No caches or experiment imports."""

import sys
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.transfer_tracks import tracks as t  # noqa: E402


IMPLANTS = (t.Key("willett", "train", 1, 0, 0), t.Key("t15", "train", 2, 0, 0))
GENERIC = t.Key("emg2qwerty", "generic_train", 3, 0, 0)
CLEAN = t.Plan(IMPLANTS, "kt", 0, ((0, 151),), ((1, 2),))
RESEARCH = t.Plan(IMPLANTS + (GENERIC,), "emg2qwerty", 0,
                  ((0, 50), (1, 50), (2, 50), (3, 25)), ((6, 1), (7, 1)))


def generated(key):
    channels = t.CHANNELS[key.dataset]
    x = np.zeros((200 if channels == 32 else 8, channels))
    label = 1 + (key.index + key.session) % 3
    x[2:6, label] = 1
    return t.Example(key, x, (label,))


class Tracks(unittest.TestCase):
    def test_roster_fails_before_access(self):
        invalid = [
            replace(CLEAN, source=IMPLANTS[:1]),
            replace(CLEAN, source=IMPLANTS + IMPLANTS),
            replace(CLEAN, source=RESEARCH.source),
            replace(CLEAN, source=(IMPLANTS[0]._replace(split="validation"), IMPLANTS[1])),
            replace(CLEAN, adapt=((0, 149),)),
            replace(CLEAN, test=((0, 3),)),
            replace(RESEARCH, source=IMPLANTS),
            replace(RESEARCH, source=IMPLANTS + (GENERIC._replace(person=0),)),
            replace(RESEARCH, source=IMPLANTS + (GENERIC._replace(split="test"),)),
            replace(RESEARCH, adapt=RESEARCH.adapt + ((4, 1),)),
            replace(RESEARCH, test=((6, 1),)),
        ]
        reader = Mock()
        for plan in invalid:
            with self.assertRaises(ValueError):
                t.benchmark(plan, reader, reader)
        reader.assert_not_called()

    def test_input_checks(self):
        key = next(t._windows(CLEAN, "personal_train"))
        e = generated(key)
        for bad in (e._replace(key=key._replace(index=1)), e._replace(frames=e.frames[:-1]),
                    e._replace(frames=e.frames[:, :16]), e._replace(frames=-e.frames),
                    e._replace(frames=e.frames + np.nan), e._replace(labels=(True,)),
                    e._replace(labels=(0,)), e._replace(labels=(1,)*101)):
            with self.assertRaises(ValueError):
                t._read(lambda _: bad, key)

    def test_derangement(self):
        items = [generated(k) for k in list(t._windows(CLEAN, "personal_train"))[:30]]
        items[1] = items[1]._replace(labels=())
        changed = t._derange(items, 1)
        self.assertEqual(Counter(e.labels for e in items), Counter(e.labels for e in changed))
        for e, c in zip(items, changed):
            self.assertIs(e.frames, c.frames)
            self.assertEqual(e.labels == c.labels, not e.labels)
        with self.assertRaises(ValueError):
            t._derange(items[:1]*10, 1)

    def test_both_sources_train_and_only_trunk_transfers(self):
        items = [generated(k) for k in IMPLANTS]
        pre = t._fit(items, 0)
        init = t._initial({"willett", "t15"}, 0)
        for name in ("willett", "t15", "kernel", "head"):
            self.assertFalse(np.array_equal(pre[name], init[name]))
        scratch = t._initial({"kt"}, 0)
        transfer = t._initial({"kt"}, 0, pre)
        for name in transfer:
            expected = pre if name in ("kernel", "bias") else scratch
            np.testing.assert_array_equal(transfer[name], expected[name])
            self.assertFalse(np.shares_memory(transfer[name], expected[name]))
        item = generated(next(t._windows(CLEAN, "personal_train")))
        tuned = t._fit([item], 0, pre)
        self.assertFalse(np.array_equal(tuned["kernel"], pre["kernel"]))
        self.assertTrue(np.isfinite(t._errors(tuned, "kt", item.frames, "a")))
        for name, value in t._fit(items, 0).items():
            np.testing.assert_array_equal(pre[name], value)

    def test_gradients_through_shared_trunk(self):
        e = generated(IMPLANTS[0])
        p = t._initial({"willett"}, 1)
        grad = t._grad(p, e)

        def loss():
            logits = t._forward(p, e.key.dataset, e.frames)[-1]
            return t.ctc_loss_grad(logits, e.labels)[0] / len(logits)

        for name, g in grad.items():
            idx = np.unravel_index(np.abs(g).argmax(), g.shape)
            original = p[name][idx]
            p[name][idx] = original + 1e-5
            plus = loss()
            p[name][idx] = original - 1e-5
            minus = loss()
            p[name][idx] = original
            self.assertAlmostEqual(g[idx], (plus-minus)/2e-5, places=7)

    def test_paired_tracks(self):
        for plan, arms in ((CLEAN, 2), (RESEARCH, 3)):
            calls, seen = [], []

            def fit(items, seed, trunk=None):
                keys = tuple(e.key for e in items)
                if keys[0].split != "personal_train":
                    return "new_user" if keys[0].dataset == "emg2qwerty" else "e1b"
                calls.append((keys, seed, trunk))
                return trunk or "scratch"

            def train(key):
                seen.append(key)
                return generated(key)

            def test(key):
                self.assertEqual(len(calls), 12*arms)
                seen.append(key)
                e = generated(key)
                return e._replace(labels=(1, 2, 3) if len(seen) % 2 else (1,))

            with patch.object(t, "_fit", fit), patch.object(t, "_errors",
                    lambda p, ds, x, ref: int(p == "scratch")):
                rows = t.benchmark(plan, train, test)
            prefix = list(t._windows(plan, "personal_train"))[:150]
            self.assertEqual(seen, list(plan.source) + prefix + list(t._windows(plan, "test")))
            self.assertEqual(len(rows), 6*arms)
            for keys, seed, trunk in calls:
                self.assertEqual(list(keys), prefix[:len(keys)])
            for row in rows:
                self.assertEqual(row["lane"], "clean" if plan is CLEAN else "research_only")
                self.assertEqual(row["confound"], t.CONFOUND)
                exposure = {"scratch": 0, "e1b": 16/50, "new_user": 4}
                self.assertEqual(row["source_seconds"], exposure[row["arm"]])
                self.assertEqual(row["reference_chars"], 4)
                self.assertEqual(row["scratch_minus_arm"], 0 if row["arm"] == "scratch" else .5)
                self.assertFalse(row["controls_pass"])
                arm = None if row["arm"] == "scratch" else row["arm"]
                expected = (tuple(prefix[:15*row["minutes"]]), row["seed"], arm)
                self.assertEqual(calls.count(expected), 2)

    def test_pair_requires_scratch_and_transfer_controls(self):
        for plan in (CLEAN, RESEARCH):
            arms = ("scratch", "e1b") if plan is CLEAN else ("scratch", "e1b", "new_user")
            models = {(s, m, a): (None, None) for s in t.SEEDS for m in t.MINUTES for a in arms}
            # Tied C1 or C2 fails, even when the measured gain is positive.
            for scratch, transfer in (((2, 2, 3), (1, 2, 2)), ((2, 3, 2), (1, 2, 2)),
                                      ((2, 3, 3), (1, 2, 1)), ((2, 3, 3), (1, 2, 2))):
                counts = []
                for _, _, arm in models:
                    counts.extend(scratch if arm == "scratch" else transfer)
                with patch.object(t, "_models", return_value=(models, dict.fromkeys(arms, 0))), \
                        patch.object(t, "_errors", side_effect=counts * 2):
                    rows = t.benchmark(plan, generated, generated)
                for row in rows:
                    if row["arm"] == "scratch":
                        self.assertIsNone(row["paired_controls_pass"])
                        self.assertEqual(row["controls_pass"], scratch == (2, 3, 3))
                    else:
                        self.assertGreater(row["scratch_minus_arm"], 0)
                        self.assertEqual(row["controls_pass"], transfer == (1, 2, 2))
                        self.assertEqual(row["paired_controls_pass"],
                                         scratch == (2, 3, 3) and transfer == (1, 2, 2))

    def test_greedy_collapses_before_blank_removal(self):
        logits = np.eye(len(t.TOKENS))[[1, 1, 0, 1, 2]]
        with patch.object(t, "_forward", return_value=(logits,)):
            self.assertEqual(t._errors({}, "kt", None, "aab"), 0)

    def test_incomplete_evaluation_does_not_produce_partial_results(self):
        models = {(0, 2, "scratch"): (None, None)}

        def missing(key):
            if key.index:
                raise LookupError
            return generated(key)

        with patch.object(t, "_models", return_value=(models, {"scratch": 0})), \
                patch.object(t, "_errors", return_value=0):
            with self.assertRaises(LookupError):
                t.benchmark(CLEAN, generated, missing)
            with self.assertRaises(ValueError):
                t.benchmark(CLEAN, generated, lambda k: generated(k)._replace(labels=()))

    def test_derangement_failure_never_reads_heldout(self):
        def constant(key):
            return generated(key)._replace(labels=(1,))
        heldout = Mock()
        with self.assertRaises(ValueError):
            t.benchmark(CLEAN, constant, heldout)
        heldout.assert_not_called()
