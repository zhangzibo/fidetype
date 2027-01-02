"""Generated binary streams only. No filesystem inputs or benchmark fit."""

from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.transfer_tracks import kt_source as s, kt_clock as k, tracks as t, windows as w  # noqa: E402
from tools.transfer_tracks.test_tracks import CLEAN, generated  # noqa: E402


CHANNELS = tuple(f"ch{i}" for i in range(32))
HEADER = ("\t".join(("Time", *CHANNELS)) + "\r\n").encode()
ROW = b"0" + b"\t1" * 32 + b"\n"
UTC = 946684800_000000
FIRST = (HEADER + ROW * 16001,
         b"a 946684800\n\r\n 946684800.0005\r\n  946684803.999999\n"
         b"b 946684804.0\n\x08 946684805\nZ 946684808.000499\n",
         b"2000-01-01 01:00:00.000\n")
SECOND = (HEADER + ROW * 15999, b"c 946684808.000500", b"2000-01-01 00:00:08.000500")


def run(number, parts, offset=1):
    return s.Run(number, "personal_train", True, True, offset,
                 *(sha256(part).hexdigest() for part in parts))


def opener(parts):
    def read(number, suffix):
        return BytesIO(parts[number][(".csv", "_keys.txt", "_ts.txt").index(suffix)])
    return read


def check(runs, read, *, retain=False, **changes):
    args = dict(channels=CHANNELS, reserved=(18,), cutoff_us=None)
    args.update(changes)
    return s.inspect(runs, read, **args, expected_sha256=s.digest(runs, **args), retain=retain)


class Source(unittest.TestCase):
    def test_approval_before_any_access(self):
        read = Mock()
        r = run(20, FIRST)
        for n in (0, True, *range(14, 17), 18, 19, *range(21, 31)):
            with self.subTest(n=n), self.assertRaises(ValueError):
                check((replace(r, number=n),), read)
        for change in (dict(role="test"), dict(role="train"), dict(cleared=1),
                       dict(continuous=False), dict(offset_hours=True), dict(csv_sha256="")):
            with self.assertRaises(ValueError):
                check((replace(r, **change),), read)
        for runs in ((), (r, run(20, SECOND)), (r, replace(r, number=1)),
                     (r, replace(run(1, SECOND), role="test"))):
            with self.assertRaises(ValueError):
                check(runs, read)
        args = dict(channels=CHANNELS, reserved=(), cutoff_us=UTC + 10_000_000)
        pin = s.digest((r,), **args)
        for change in (dict(reserved=(3,)), dict(channels=CHANNELS[::-1]), dict(cutoff_us=None)):
            with self.assertRaises(ValueError):
                s.inspect((r,), read, **(args | change), expected_sha256=pin)
        with self.assertRaises(ValueError):
            s.inspect((replace(r, number=1),), read, **args, expected_sha256=pin)
        read.assert_not_called()

    def test_counts_separate_tails_and_utc_order(self):
        runs = (run(20, FIRST), run(1, SECOND, 0))
        read = opener({20: FIRST, 1: SECOND})
        observed = check(runs, read, cutoff_us=UTC + 16_000_000)
        self.assertEqual(observed.complete, 3)  # Pooling tails would give four.
        self.assertEqual(observed.adapt, ((0, 2), (1, 1)))
        self.assertEqual([c.session.sample_count for c in observed.clocks], [16001, 15999])
        self.assertFalse(observed._prefix)
        with self.assertRaises(ValueError):
            check(runs[::-1], read)
        with self.assertRaises(ValueError):
            check(runs, read, cutoff_us=UTC + 15_999_999)
        overlap = (*SECOND[:2], b"2000-01-01 00:00:08.000499")
        opened = Mock(side_effect=opener({20: FIRST, 1: overlap}))
        with self.assertRaises(ValueError):
            check((runs[0], run(1, overlap, 0)), opened)
        self.assertEqual([c.args[1] for c in opened.call_args_list if c.args[0] == 1], ["_ts.txt"])

    def test_raw_identity_and_sanitized_errors(self):
        for i, old, new in ((0, b"1\n", b"2\n"), (1, b"a ", b"d "), (2, b"\n", b"\r\n")):
            changed = list(FIRST)
            changed[i] = changed[i].replace(old, new, 1)
            with self.assertRaisesRegex(ValueError, "^invalid KT training source$"):
                check((run(1, FIRST),), opener({1: changed}))
        with self.assertRaisesRegex(ValueError, "^invalid KT training source$"):
            check((run(1, FIRST),), Mock(side_effect=OSError("private")))

    def test_repeated_first_sixteen_channel_names_are_ambiguous(self):
        repeated = CHANNELS[:16] * 2
        header = ("Time\t" + "\t".join(repeated) + "\n").encode()
        parts = (header + ROW * 8000, b"a 946684800\n", FIRST[2])
        runs = (run(1, parts),)
        read = Mock(side_effect=opener({1: parts}))
        # A matching pin on ambiguous metadata cannot authorize the source.
        with self.assertRaisesRegex(ValueError, "unverified KT training roster"):
            check(runs, read, channels=repeated)
        read.assert_not_called()
        # A unique approved order cannot repair a repeated original header.
        with self.assertRaisesRegex(ValueError, "invalid KT training source"):
            check(runs, read)
        self.assertEqual(read.call_args.args, (1, ".csv"))
        unique = (HEADER + ROW * 8000, *parts[1:])
        self.assertEqual(check((run(1, unique),), opener({1: unique})).complete, 1)

    def test_reject_even_when_original_bytes_match(self):
        short = ROW[:-3] + b"\n"
        long = ROW[:-1] + b"\t1\n"
        for csv in (HEADER + ROW * 7999, HEADER + short + long + ROW * 8000,
                    FIRST[0] + b"\n", FIRST[0] + ROW.replace(b"1", b"1e99", 1),
                    FIRST[0].replace(b"ch0\tch1", b"ch1\tch0")):
            parts = (csv, *FIRST[1:])
            with self.assertRaises(ValueError):
                check((run(1, parts),), opener({1: parts}))
        for keys in (b"", b"\r\n", b" 946684800\n", b"a 946684800.0000001\n",
                     b"z 946684800\nx 946684800.000499\n", b"a 946684801\nx 946684800",
                     FIRST[1] + b"? 946684808.000500", FIRST[1] + b"malformed"):
            parts = (FIRST[0], keys, FIRST[2])
            with self.assertRaises(ValueError):
                check((run(1, parts),), opener({1: parts}))
        with self.assertRaises(ValueError):
            check((run(1, FIRST, 0),), opener({1: FIRST}))

    def test_clock_and_span_binding_from_original_bytes(self):
        observed = check((run(1, FIRST),), opener({1: FIRST}), retain=True)
        session = w.Session("kt", "personal_train", 0, 0, 2000, 16001)
        key = t.Key("kt", "personal_train", 0, 0, 0)
        samples = np.ones((8000, 32), "<f4")
        a = k.Span(key, 0, samples, ((UTC, "a"), (UTC + 500, "\r"), (UTC + 3999999, " ")))
        b = k.Span(key._replace(index=1), 8000, samples, ((UTC + 4000000, "b"), (UTC + 5000000, "\b")))
        r = run(1, FIRST)
        source = k._digest(("kt-files-v1", r.csv_sha256, r.keys_sha256, r.start_sha256))
        clock = k.Clock(session, source, datetime(2000, 1, 1, 1), 1, UTC, UTC + 8000499,
                        (k.span_digest(a), k.span_digest(b)))
        self.assertEqual(observed.load_clock(session), clock)
        # Complete the independent synthetic plan with unopened training and test metadata.
        pins = [k.Pin(session, source, k.clock_digest(clock))]
        for i, split in ((1, "personal_train"), (2, "test")):
            other = w.Session("kt", split, 0, i, 2000, (148 if i == 1 else 1) * 8000)
            pins.append(k.Pin(other, str(i) * 64, str(i + 2) * 64))
        plan = replace(CLEAN, adapt=((0, 2), (1, 148)), test=((2, 1),))
        train, _ = k.readers(plan, tuple(pins), observed.load_clock, observed.load_span, generated)
        for item in plan.source:
            train(item)
        first = train(a.key)
        self.assertEqual(first.labels, (1, 27))
        np.testing.assert_array_equal(first.frames, np.ones((200, 32)))
        self.assertEqual(train(b.key).labels, (2,))
        with self.assertRaises(ValueError):
            observed.load_clock(pins[-1].session)
        with self.assertRaises(ValueError):
            observed.load_span(key._replace(split="test"), 0, 8000, UTC, UTC + 4000000)
