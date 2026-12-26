"""Generated in-memory KT clocks and ranges. No dataset or device access."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from itertools import islice
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.transfer_tracks import implants, kt_clock as k, tracks as t  # noqa: E402
from tools.transfer_tracks.test_tracks import CLEAN, RESEARCH, generated  # noqa: E402
from tools.transfer_tracks.test_transfer_implants import APPROVED, sentence  # noqa: E402
from tools.transfer_tracks.test_transfer_windows import roster  # noqa: E402


START = datetime(2020, 1, 1, microsecond=123000)
ORIGINS = (1_577_851_200_123_000, 1_577_941_200_123_000)  # UTC-4 then UTC-5
FIRST = t.Key("kt", "personal_train", 0, 0, 0)
TEST = t.Key("kt", "test", 0, 1, 0)


def span(key):
    x = np.zeros((8000, 32), np.int16)
    label = key.index % 3
    x[80:240, label] = -3
    time = ORIGINS[key.session] + key.index * 4_000_000
    return k.Span(key, key.index * 8000, x, ((time, "abc"[label]),))


def fixture():
    clocks, pins = [], []
    for j, session in enumerate(roster(CLEAN)):
        n = (150, 2)[j]
        key = (FIRST, TEST)[j]
        hashes = tuple(k.span_digest(span(key._replace(index=i))) for i in range(n))
        source = sha256(bytes([j])).hexdigest()
        clock = k.Clock(session, source, START + timedelta(days=j), -4 - j,
                        ORIGINS[j], ORIGINS[j] + (n - 1) * 4_000_000, hashes)
        clocks.append(clock)
        pins.append(k.Pin(session, source, k.clock_digest(clock)))
    return tuple(clocks), tuple(pins)


def generated_run():
    clocks, pins = fixture()
    seen = []

    def load_clock(session):
        seen.append(session.split)
        return clocks[session.session]

    def load_span(key, start, stop, lo, hi):
        assert (start, stop) == (8000 * key.index, 8000 * (key.index + 1))
        assert (lo, hi) == (ORIGINS[key.session] + 500 * start, ORIGINS[key.session] + 500 * stop)
        seen.append(key)
        return span(key)

    source = implants.reader(CLEAN, APPROVED, Mock(side_effect=map(sentence, APPROVED)))
    readers = k.readers(CLEAN, pins, load_clock, load_span, source)
    assert not seen
    rows = t.benchmark(CLEAN, *readers)
    assert seen == ["personal_train", *islice(t._windows(CLEAN, "personal_train"), 150),
                    "test", *t._windows(CLEAN, "test")]
    assert len(rows) == 12 and all(r["lane"] == "clean" and r["reference_chars"] == 2 for r in rows)
    return len(rows)


class KTClock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clocks, cls.pins = fixture()

    def test_clean_benchmark(self):
        def init(items, seed, trunk=None):
            return t._initial({e.key.dataset for e in items}, seed, trunk)

        with patch.object(t, "_fit", init):
            generated_run()

    def test_exact_bins_and_no_oracle_crop(self):
        origin = ORIGINS[0]
        # Direct float subtraction rounds this exact boundary into bin 6.
        self.assertEqual(int(((origin + 3500) / 1e6 - origin / 1e6) * 2000), 6)
        offsets = (0, 3499, 3500, 4000, 3_999_999)
        events = tuple(zip((origin + d for d in offsets), "aA\b z"))
        raw = replace(span(FIRST), events=events)
        second = span(FIRST._replace(index=1))
        silent = replace(span(FIRST._replace(index=2)), events=())
        clock = self.clocks[0]
        hashes = tuple(map(k.span_digest, (raw, second, silent))) + clock.windows[3:]
        clock = replace(clock, windows=hashes)
        mapped = k._block(raw, clock, FIRST, 0, 8000, origin)
        self.assertEqual(mapped.events, ((0, "a"), (6, "A"), (7, "\b"), (8, " "), (7999, "z")))
        pins = (replace(self.pins[0], clock_sha256=k.clock_digest(clock)), self.pins[1])
        train, _ = k.readers(CLEAN, pins, lambda _: clock, Mock(side_effect=[raw, second, silent]), generated)
        for key in CLEAN.source:
            train(key)
        item = train(FIRST)
        self.assertEqual(item.labels, (1, 27, 26))
        self.assertEqual(item.frames.shape, (200, 32))
        self.assertEqual(train(second.key).labels, (2,))
        self.assertEqual(train(silent.key).labels, ())

    def test_invalid_events_even_if_pinned(self):
        clock = self.clocks[0]
        for relative in (((0, "a"), (499, "!")), ((0, "a"), (500, "b"), (500, "c")),
                         ((0, "a"), (1000, "b"), (500, "c")), ((0, "a"), (4_000_000, "b")),
                         ((-1, "a"),), ((0., "a"),), ((0, "ab"),), ()):
            events = tuple((ORIGINS[0] + delta, ch) for delta, ch in relative)
            raw = replace(span(FIRST), events=events)
            bound = replace(clock, windows=(k.span_digest(raw),))
            with self.assertRaises(ValueError):
                k._block(raw, bound, FIRST, 0, 8000, ORIGINS[0])

    def test_bad_offset_and_ambiguous_long_clock(self):
        base = self.clocks[0]
        long = replace(base.session, sample_count=2 * 3600 * 2000)
        for change in (dict(offset_hours=-5), dict(offset_hours=-4.0), dict(session=long),
                       dict(first_us=base.first_us - 1), dict(last_us=base.first_us - 1),
                       dict(last_us=base.first_us + base.session.sample_count * 500),
                       dict(start_local=START.replace(tzinfo=timezone.utc)),
                       dict(start_local=START.replace(fold=1))):
            clock = replace(base, **change)
            pin = k.Pin(clock.session, clock.source_sha256, k.clock_digest(clock))
            with self.assertRaises(ValueError):
                k._origin(clock, pin, 150)

    def test_separate_pins_and_test_release(self):
        a, b = self.pins
        clocks = Mock(side_effect=self.clocks)
        ranges = Mock(side_effect=lambda key, *_: span(key))
        for bad in ((b, a), (replace(a, source_sha256=""), b),
                    (a, replace(b, source_sha256=a.source_sha256)),
                    (replace(a, clock_sha256=b.clock_sha256), b)):
            with self.assertRaises(ValueError):
                k.readers(CLEAN, bad, clocks, ranges, generated)
        with self.assertRaises(ValueError):
            k.readers(RESEARCH, self.pins, clocks, ranges, generated)
        train, test = k.readers(CLEAN, (a, replace(b, clock_sha256="f"*64)), clocks, ranges, generated)
        with self.assertRaises(ValueError):
            test(TEST)
        clocks.assert_not_called()
        for key in CLEAN.source:
            train(key)
        for key in islice(t._windows(CLEAN, "personal_train"), 150):
            train(key)
        clocks.assert_called_once_with(a.session)
        with self.assertRaises(ValueError):
            test(TEST)
        self.assertEqual(clocks.call_count, 2)
        self.assertEqual(ranges.call_count, 150)

    def test_substitution_and_no_retry(self):
        base = self.clocks[0]
        raw = span(FIRST)
        for item in (replace(raw, samples=raw.samples + 1), replace(raw, start=False),
                     replace(raw, key=TEST), replace(raw, events=((ORIGINS[0], "z"),))):
            load = Mock(return_value=item)
            train, _ = k.readers(CLEAN, self.pins, lambda _: base, load, generated)
            for key in CLEAN.source:
                train(key)
            for _ in range(2):
                with self.assertRaisesRegex(ValueError, "^(source read failed|unexpected window or reader)$"):
                    train(FIRST)
            self.assertEqual(load.call_count, 1)

    def test_overlapping_test_clock_stops_before_samples(self):
        a, b = self.clocks
        overlapping = replace(b, start_local=a.start_local, offset_hours=a.offset_hours,
                              first_us=a.first_us, last_us=a.first_us + 4_000_000)
        pins = (self.pins[0], replace(self.pins[1], clock_sha256=k.clock_digest(overlapping)))
        ranges = Mock(side_effect=lambda key, *_: span(key))
        train, test = k.readers(CLEAN, pins, Mock(side_effect=[a, overlapping]), ranges, generated)
        for key in CLEAN.source:
            train(key)
        for key in islice(t._windows(CLEAN, "personal_train"), 150):
            train(key)
        with self.assertRaises(ValueError):
            test(TEST)
        self.assertEqual(ranges.call_count, 150)
