"""Generated range callbacks only. No recordings, checkpoints or file readers."""

import sys
import unittest
from dataclasses import replace
from itertools import islice
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg.replay import rms_frames  # noqa: E402
from tools.transfer_tracks import tracks as t, windows as w  # noqa: E402
from tools.transfer_tracks.test_tracks import CLEAN, GENERIC, IMPLANTS, RESEARCH, generated  # noqa: E402


def roster(plan):
    generic = dict.fromkeys(k[:4] for k in plan.source if k.split == "generic_train")
    sessions = [w.Session(*identity, 2000, 15999) for identity in generic]
    for split, group in (("personal_train", plan.adapt), ("test", plan.test)):
        for session, count in group:
            sessions.append(w.Session(plan.target, split, plan.person, session,
                                      2000, count * 8000 + 7999))
    return tuple(sessions)


def block(key, start, stop):
    label = (key.session + key.index) % 3
    samples = np.zeros((stop - start, 32), dtype=np.int16)
    samples[80:240, label + 1] = -1
    return w.Block(key, start, samples, ((start, "abc"[label]),))


def generated_run(plan):
    """Can also run unpatched with the full benchmark for a slower integration check."""
    calls = []

    def emg(key, start, stop):
        calls.append((key, start, stop))
        return block(key, start, stop)

    def implants(key):
        calls.append((key, None, None))
        return generated(key)

    readers = w.readers(plan, roster(plan), emg, implants)
    assert not calls
    rows = t.benchmark(plan, *readers)
    expected = list(plan.source) + list(islice(t._windows(plan, "personal_train"), 150))
    expected.extend(t._windows(plan, "test"))
    assert calls == [(k, None, None) if k.split == "train"
                     else (k, k.index * 8000, (k.index + 1) * 8000) for k in expected]
    research = plan.target == "emg2qwerty"
    assert len(rows) == (18 if research else 12)
    assert all(row["reference_chars"] == 2 and np.isfinite(row["cer"]) for row in rows)
    assert {r["lane"] for r in rows} == ({"research_only"} if research else {"clean"})
    assert {r["source_seconds"] for r in rows if r["arm"] == "new_user"} == (
        {4} if research else set())
    return len(rows)


FIRST = t.Key("kt", "personal_train", 0, 0, 0)


def bound(callback):
    train, heldout = w.readers(CLEAN, roster(CLEAN), callback, generated)
    for key in IMPLANTS:
        train(key)
    return train, heldout


class TransferWindows(unittest.TestCase):
    def test_benchmark_access(self):
        # Keep the regular suite fast. Leave the actual feature and scoring paths in place.
        def init(items, seed, trunk=None):
            return t._initial({e.key.dataset for e in items}, seed, trunk)

        with patch.object(t, "_fit", init):
            for plan in (CLEAN, RESEARCH):
                generated_run(plan)

    def test_rms_event_edges_and_silence(self):
        x = np.zeros((8000, 32), dtype=np.int16)
        x[0, 0], x[39, 0], x[40, 0], x[-1, -1] = -3, 4, -32768, 6
        events = ((0, "a"), (1, "Backspace"), (2, "a"), (3, " "), (4, "\b"),
                  (40, "A"), (41, "!"), (7999, "z"))
        callback = Mock(side_effect=[
            w.Block(FIRST, 0, x, events),
            w.Block(FIRST._replace(index=1), 8000, x, ((8000, "b"),)),
            w.Block(FIRST._replace(index=2), 16000, x, ()),
        ])
        train, _ = bound(callback)
        e = train(FIRST)
        self.assertEqual(e.labels, (1, 1, 27, 26))
        self.assertEqual(train(FIRST._replace(index=1)).labels, (2,))
        self.assertEqual(train(FIRST._replace(index=2)).labels, ())
        np.testing.assert_array_equal(e.frames, rms_frames(x, source="kt-semg", sample_rate_hz=2000))
        x.fill(0)
        expected = np.zeros((200, 32))
        expected[0, 0], expected[1, 0], expected[-1, -1] = 5, 32768, 6
        np.testing.assert_allclose(e.frames, expected / np.sqrt(40))

    def test_reject_drift_before_access(self):
        callback = Mock()
        generic, *target = roster(RESEARCH)
        train, test = roster(CLEAN)
        for plan, sessions in (
            (CLEAN, (train,)), (CLEAN, (train, train)), (CLEAN, (test, train)),
            (CLEAN, (generic, train, test)), (RESEARCH, tuple(target)),
            (RESEARCH, (replace(generic, person=0), *target)),
            (RESEARCH, (replace(generic, sample_count=7999), *target)),
            (RESEARCH, (generic, *target, replace(target[0], session=4))),
            (replace(RESEARCH, source=IMPLANTS + (GENERIC._replace(index=2),)),
             roster(RESEARCH)),
            (replace(CLEAN, source=RESEARCH.source), (generic, train, test)),
            (replace(CLEAN, target=np.str_("kt")), (train, test)),
            (replace(CLEAN, source=(tuple(IMPLANTS[0]), IMPLANTS[1])), (train, test)),
        ):
            with self.assertRaises(ValueError):
                w.readers(plan, sessions, callback, callback)
        for change in (dict(person=False), dict(session=0.), dict(split=np.str_("personal_train")),
                       dict(dataset="emg2qwerty"), dict(rate_hz=1000), dict(rate_hz=2000.),
                       dict(sample_count=150 * 8000), dict(sample_count=152 * 8000)):
            with self.assertRaises(ValueError):
                w.readers(CLEAN, (replace(train, **change), test), callback, callback)
        callback.assert_not_called()

    def test_order_and_reader_isolation(self):
        callback = Mock(side_effect=block)
        train, test = bound(callback)
        late = next(t._windows(CLEAN, "test"))
        for read, key in ((test, late), (test, FIRST), (train, late), (train, GENERIC),
                          (train, tuple(FIRST)), (train, FIRST._replace(index=False)),
                          (train, FIRST._replace(person=0.)), (train, FIRST._replace(index=1)),
                          (train, FIRST._replace(dataset=np.str_("kt")))):
            with self.assertRaises(ValueError):
                read(key)
        callback.assert_not_called()
        for key in islice(t._windows(CLEAN, "personal_train"), 150):
            train(key)
        for key in (FIRST, FIRST._replace(index=150), late):
            with self.assertRaises(ValueError):
                train(key)
        self.assertEqual(callback.call_count, 150)
        test(late)
        test(late._replace(index=1))
        with self.assertRaises(ValueError):
            test(late._replace(index=2))
        self.assertEqual(callback.call_count, 152)

    def test_complete_generic_sessions_including_silence(self):
        second = GENERIC._replace(index=1)
        other = GENERIC._replace(person=4)
        plan = replace(RESEARCH, source=IMPLANTS + (GENERIC, second, other))
        first, *rest = roster(plan)
        sessions = (replace(first, sample_count=23999), *rest)
        callback = Mock(side_effect=lambda *args: replace(block(*args), events=()))
        for keys in ((second, other), (GENERIC, other), (second, GENERIC, other),
                     (GENERIC, GENERIC._replace(index=2), other), (GENERIC, other, second)):
            with self.assertRaises(ValueError):
                w.readers(replace(plan, source=IMPLANTS + keys), sessions, callback, callback)
        with self.assertRaises(ValueError):
            w.readers(plan, (replace(first, sample_count=24000), *rest), callback, callback)
        callback.assert_not_called()
        train, _ = w.readers(plan, sessions, callback, generated)
        for k in IMPLANTS:
            train(k)
        with self.assertRaises(ValueError):
            train(second)
        for k in (GENERIC, second, other):
            example = train(k)
            self.assertEqual(example.key, k)
            self.assertEqual(example.labels, ())
        self.assertEqual([c.args for c in callback.call_args_list],
                         [(GENERIC, 0, 8000), (second, 8000, 16000), (other, 0, 8000)])

    def test_bad_blocks_and_events(self):
        good = block(FIRST, 0, 8000)
        x = good.samples
        for changes in (dict(start=False), dict(start=1), dict(key=GENERIC),
                        dict(key=FIRST._replace(session=False)), dict(key=tuple(FIRST))):
            with self.assertRaises(ValueError):
                bound(Mock(return_value=replace(good, **changes)))[0](FIRST)
        for invalid in (x[:-1], x[:, :31], x.T, x.astype(bool), x + np.nan, x + np.inf,
                        np.ma.masked_array(x, mask=True)):
            with self.assertRaises(ValueError):
                bound(Mock(return_value=replace(good, samples=invalid)))[0](FIRST)
        for events in (((-1, "x"),), ((8000, "x"),), ((0., "x"),), ((False, "x"),),
                       ((1, "a"), (1, "b")), ((1, "!"), (0, "x")), ((0, ""),),
                       ((0, 1),), ((0, np.str_("a")),), ((0,),), None):
            with self.assertRaises(ValueError):
                bound(Mock(return_value=replace(good, events=events)))[0](FIRST)

    def test_callback_failures(self):
        key = IMPLANTS[0]
        wrong = generated(key._replace(index=False))
        train, _ = w.readers(CLEAN, roster(CLEAN), block, lambda _: wrong)
        with self.assertRaises(ValueError):
            train(key)
        callback = Mock(side_effect=LookupError("synthetic details"))
        train, _ = bound(callback)
        with self.assertRaisesRegex(ValueError, "^source read failed$"):
            train(FIRST)
        with self.assertRaises(ValueError):
            train(FIRST)
        self.assertEqual(callback.call_count, 1)
