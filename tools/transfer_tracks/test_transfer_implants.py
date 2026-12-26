"""Generated implant and EMG inputs only."""

import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.transfer_tracks import implants as i, tracks as t, windows as w  # noqa: E402
from tools.transfer_tracks.test_tracks import CLEAN, GENERIC, IMPLANTS, RESEARCH  # noqa: E402
from tools.transfer_tracks.test_transfer_windows import block, roster  # noqa: E402


W, T = IMPLANTS
WRITE = i.Trial(W, "train", 10, 100, 117, 17)
SPEAK = i.Trial(T, "train", 20, 0, 8, 8)
APPROVED = (WRITE, SPEAK)


def sentence(trial):
    if trial.key.dataset == "willett":
        x = np.zeros((trial.bins, 192), dtype=np.uint8)
        x[0:2, 0], x[2:4, 1], x[-1, 0] = 255, (2, 3), 99
        return i.Sentence(trial, x, "a#>a~")
    x = np.zeros((trial.bins, 512), dtype=np.float32)
    x[0, 511] = -2.5
    return i.Sentence(trial, x, "b>  z!")


def generated_run(plan):
    load = Mock(side_effect=[sentence(s) for s in APPROVED])
    source = i.reader(plan, APPROVED, load)
    readers = w.readers(plan, roster(plan), block, source)
    load.assert_not_called()
    rows = t.benchmark(plan, *readers)
    assert [call.args for call in load.call_args_list] == [(W, 100, 117), (T, 0, 8)]
    research = plan.target == "emg2qwerty"
    assert len(rows) == (18 if research else 12)
    assert {r["lane"] for r in rows} == ({"research_only"} if research else {"clean"})
    assert {r["source_seconds"] for r in rows if r["arm"] == "e1b"} == {16 / 50}
    assert all(np.isfinite(r["cer"]) for r in rows)
    return len(rows)


class TransferImplants(unittest.TestCase):
    def test_both_lanes(self):
        def init(items, seed, trunk=None):
            return t._initial({e.key.dataset for e in items}, seed, trunk)

        with patch.object(t, "_fit", init):
            for plan in (CLEAN, RESEARCH):
                generated_run(plan)

    def test_whole_trials_pairing_and_encoding(self):
        first, second = map(sentence, APPROVED)
        read = i.reader(CLEAN, APPROVED, Mock(side_effect=[first, second]))
        a, b = read(W), read(T)
        first.frames.fill(0)
        second.frames.fill(0)
        expected = np.zeros((8, 192))
        expected[0, 0], expected[1, 1] = 510, 5
        np.testing.assert_array_equal(a.frames, expected)
        self.assertEqual(a.labels, (1, 27, 1))
        self.assertEqual(b.labels, (2, 27, 27, 26))
        np.testing.assert_array_equal(b.frames, sentence(SPEAK).frames)
        self.assertEqual(b.frames.dtype, np.float64)

    def test_no_pair_across_sentences(self):
        other = i.Trial(W._replace(index=1), "train", 10, 117, 133, 16)
        approved = (WRITE, other, SPEAK)
        plan = replace(CLEAN, source=tuple(s.key for s in approved))
        read = i.reader(plan, approved, Mock(side_effect=map(sentence, approved)))
        self.assertEqual(read(W).frames[-1, 0], 0)
        frames = read(other.key).frames
        self.assertEqual(frames[0, 0], 510)
        self.assertEqual(frames[-1, 0], 99)
        overlap = replace(other, start=116, stop=132)
        with self.assertRaises(ValueError):
            i.reader(plan, (WRITE, overlap, SPEAK), sentence)

    def test_binding_fails_before_any_read(self):
        load = Mock()
        for role in ("val", "cal", "test", "excluded", np.str_("train")):
            with self.assertRaises(ValueError):
                i.reader(CLEAN, (WRITE, replace(SPEAK, role=role)), load)
        for bad in ((WRITE,), APPROVED[::-1], APPROVED + (WRITE,),
                    (replace(WRITE, stop=217), SPEAK), (replace(WRITE, bin_ms=20), SPEAK),
                    (WRITE, replace(SPEAK, bin_ms=10)), (WRITE, replace(SPEAK, start=False)),
                    (WRITE, replace(SPEAK, start=1, stop=9)),
                    (replace(WRITE, key=W._replace(index=False)), SPEAK),
                    (WRITE, replace(SPEAK, key=T._replace(person=3)))):
            with self.assertRaises(ValueError):
                i.reader(CLEAN, bad, load)
        for bad in (W._replace(split="test"), W._replace(split=np.str_("train")), tuple(W)):
            with self.assertRaises(ValueError):
                i.reader(replace(CLEAN, source=(bad, T)), (replace(WRITE, key=bad), SPEAK), load)
        load.assert_not_called()

    def test_request_order_and_one_pass(self):
        load = Mock(side_effect=map(sentence, APPROVED))
        read = i.reader(RESEARCH, APPROVED, load)
        for key in (T, GENERIC, tuple(W), W._replace(index=False), W._replace(split="test"),
                    W._replace(person=7), W._replace(session=2), W._replace(index=2)):
            with self.assertRaises(ValueError):
                read(key)
        load.assert_not_called()
        read(W)
        with self.assertRaises(ValueError):
            read(W)
        read(T)
        with self.assertRaises(ValueError):
            read(T)
        self.assertEqual(load.call_count, 2)

    def test_bad_callback_poisoning_and_payloads(self):
        a = sentence(WRITE)
        for bad in (replace(a, observed=replace(WRITE, role="test")),
                    replace(a, observed=replace(WRITE, start=101, stop=118)),
                    replace(a, observed=replace(WRITE, key=W._replace(index=0.))),
                    replace(a, observed=SPEAK), replace(a, transcript="~#"),
                    replace(a, transcript="aaaaa"), replace(a, transcript=b"a"),
                    replace(a, frames=a.frames[:-1]), replace(a, frames=a.frames[:, :-1]),
                    replace(a, frames=np.zeros((117, 192), np.uint8)),
                    replace(a, frames=-np.ones_like(a.frames, dtype=int)),
                    replace(a, frames=np.full(a.frames.shape, 2**63, dtype=np.uint64)),
                    replace(a, frames=np.ma.array(a.frames)), None):
            load = Mock(return_value=bad)
            read = i.reader(CLEAN, APPROVED, load)
            for key in (W, W, T):
                with self.assertRaises(ValueError):
                    read(key)
            self.assertEqual(load.call_count, 1)
        for value in (np.nan, np.inf, 1j, True):
            b = replace(sentence(SPEAK), frames=np.full((8, 512), value))
            read = i.reader(CLEAN, APPROVED, Mock(side_effect=[a, b]))
            read(W)
            with self.assertRaises(ValueError):
                read(T)
        with self.assertRaisesRegex(ValueError, "^implant read failed$"):
            i.reader(CLEAN, APPROVED, Mock(side_effect=LookupError("synthetic details")))(W)
