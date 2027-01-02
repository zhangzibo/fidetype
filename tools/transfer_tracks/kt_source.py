"""Training-only KT byte streams. No discovery, test access, fitting or output."""

from bisect import bisect_left
from dataclasses import astuple, dataclass
from hashlib import sha256
import re

import numpy as np
from fidetype.adapters import kt_semg as kt

from tools.e1_c2.kt_split import _CANDIDATES
from . import kt_clock as k, tracks as t, windows as w


@dataclass(frozen=True, repr=False)
class Run:
    """Independent training clearance and original file SHA-256 values."""
    number: int
    role: str
    cleared: bool
    continuous: bool
    offset_hours: int
    csv_sha256: str
    keys_sha256: str
    start_sha256: str


def digest(runs, *, channels, reserved, cutoff_us):
    """Private, ordered verifier commitment. None means no later boundary known."""
    return k._digest(("kt-adaptation-v1", tuple(map(astuple, runs)), channels, reserved, cutoff_us))


def _authorize(runs, channels, reserved, cutoff, expected):
    if (type(runs) is not tuple or not runs or type(reserved) is not tuple
            or any(type(i) is not int or not 1 <= i <= 29 for i in reserved)
            or len(set(reserved)) != len(reserved)
            or (cutoff is not None and (type(cutoff) is not int or cutoff < 0))
            or type(channels) is not tuple or len(channels) != kt.N_CHANNELS
            or any(type(c) is not str or not c.isascii() or not c.isprintable()
                   or not c.strip() or c.strip() != c for c in channels)
            or len(set(channels)) != len(channels)
            or any(type(r) is not Run or type(r.number) is not int
                   or r.number not in _CANDIDATES or r.number in reserved
                   or type(r.role) is not str or r.role != "personal_train"
                   or r.cleared is not True or r.continuous is not True
                   or type(r.offset_hours) is not int or not -12 <= r.offset_hours <= 14
                   or not all(map(k._pin, (r.csv_sha256, r.keys_sha256, r.start_sha256)))
                   for r in runs)
            or len({r.number for r in runs}) != len(runs)
            or len({r.csv_sha256 for r in runs}) != len(runs)
            or len({r.keys_sha256 for r in runs}) != len(runs)
            or not k._pin(expected)
            or digest(runs, channels=channels, reserved=reserved, cutoff_us=cutoff) != expected):
        raise ValueError("unverified KT training roster")


def _lines(open_part, number, suffix, expected):
    """Bound individual lines. Hash exact bytes including line endings."""
    h = sha256()
    with open_part(number, suffix) as stream:
        while True:
            line = stream.readline(4097)
            if type(line) is not bytes or len(line) > 4096:
                raise ValueError
            if not line:
                break
            h.update(line)
            yield line
    if h.hexdigest() != expected:
        raise ValueError


_PRESS = re.compile(rb"([\x08\r -~]) ([0-9]+)(?:\.([0-9]{1,6}))?(?:\r?\n)?")


def _events(lines):
    for line in lines:
        if line == b"\r\n":  # Split Enter. The continuation must begin with one space.
            line = b"\r" + next(lines)
        press = _PRESS.fullmatch(line)
        if not press:
            raise ValueError
        char, seconds, fraction = press.groups(b"")
        yield int(seconds) * 1_000_000 + int(fraction.ljust(6, b"0")), char.decode("ascii")


# Check width per physical row. A short row and a long row can pass a block total.
_NUMBER = rb" *[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)? *"
_ROW = re.compile(_NUMBER + rb"(?:\t" + _NUMBER + rb"){32}(?:\r?\n)?")


def _samples(lines, channels):
    header = next(lines).removesuffix(b"\n").removesuffix(b"\r").decode("ascii")
    if tuple(header.split("\t")) != ("Time", *channels):
        raise ValueError
    batch = []
    for line in lines:
        if not _ROW.fullmatch(line):
            raise ValueError
        batch.append(line)
        if len(batch) == w.WINDOW:
            yield _matrix(batch)
            batch = []
    if batch:
        yield _matrix(batch)


def _matrix(batch):
    rows = kt._parse_rows(b"".join(batch), kt.N_CHANNELS + 1)
    if not np.isfinite(rows).all():
        raise ValueError
    return np.ascontiguousarray(rows[:, 1:], dtype="<f4")


@dataclass(frozen=True, repr=False)
class Training:
    """Private observations. Use separately frozen pins with kt_clock.readers."""
    clocks: tuple[k.Clock, ...]
    _prefix: tuple[tuple[k.Span, ...], ...]

    @property
    def adapt(self):
        return tuple((c.session.session, c.session.sample_count // w.WINDOW) for c in self.clocks)

    @property
    def complete(self):
        return sum(n for _, n in self.adapt)

    def load_clock(self, session):
        if (type(session) is not w.Session or session.split != "personal_train"
                or type(session.session) is not int or not 0 <= session.session < len(self.clocks)):
            raise ValueError("training only")
        clock = self.clocks[session.session]
        if clock.session != session:
            raise ValueError("unexpected KT session")
        return clock

    def load_span(self, key, start, stop, lo_us, hi_us):
        if (w._key(key).split != "personal_train" or key.session >= len(self._prefix)
                or key.index >= len(self._prefix[key.session])):
            raise ValueError("no training range")
        span = self._prefix[key.session][key.index]
        origin = k._utc_origin(self.clocks[key.session])
        if (span.key != key or start != span.start or stop != start + w.WINDOW
                or (lo_us, hi_us) != (origin + start * k._TICK, origin + stop * k._TICK)):
            raise ValueError("unexpected KT range")
        return span


def _observe(run, ordinal, remaining, channels, open_part, retain, end, cutoff):
    def lines(suffix, expected):
        return _lines(open_part, run.number, suffix, expected)

    start, = lines("_ts.txt", run.start_sha256)
    local = kt.parse_start_time(start.decode("ascii"))
    origin = k._start_us(local, run.offset_hours)
    if (end is not None and origin < end) or (cutoff is not None and origin >= cutoff):
        raise ValueError
    events = tuple(_events(lines("_keys.txt", run.keys_sha256)))
    positions = []
    for time, _ in events:  # Include the tail and sessions beyond the adaptation budget.
        positions.append(k._sample(time, origin, positions[-1] if positions else -1))
    if not positions:
        raise ValueError

    count = left = 0
    hashes, spans = [], []
    for rows in _samples(lines(".csv", run.csv_sha256), channels):
        if len(rows) == w.WINDOW and len(hashes) < remaining:
            key = t.Key("kt", run.role, 0, ordinal, len(hashes))
            right = bisect_left(positions, count + w.WINDOW, left)
            span = k.Span(key, count, rows, events[left:right])
            hashes.append(k.span_digest(span))
            if retain:
                spans.append(span)
            left = right
        count += len(rows)
    if count < w.WINDOW:
        raise ValueError

    source = k._digest(("kt-files-v1", run.csv_sha256, run.keys_sha256, run.start_sha256))
    session = w.Session("kt", run.role, 0, ordinal, w.RATE, count)
    clock = k.Clock(session, source, local, run.offset_hours, events[0][0], events[-1][0], tuple(hashes))
    return clock, k._utc_origin(clock) + count * k._TICK, tuple(spans)


def inspect(runs, open_part, *, channels, reserved, cutoff_us, expected_sha256, retain=False):
    """Verify the full approved roster before returning any counts or prefix."""
    _authorize(runs, channels, reserved, cutoff_us, expected_sha256)
    if not callable(open_part) or type(retain) is not bool:
        raise ValueError("invalid KT reader")
    clocks, prefix = [], []
    end = None
    remaining = 150
    for ordinal, run in enumerate(runs):
        try:
            clock, end, spans = _observe(run, ordinal, remaining, channels, open_part,
                                         retain, end, cutoff_us)
        except Exception:
            raise ValueError("invalid KT training source") from None
        if cutoff_us is not None and end > cutoff_us:
            raise ValueError("KT training extends past the approved boundary")
        clocks.append(clock)
        remaining -= len(clock.windows)
        if retain:
            prefix.append(spans)
    return Training(tuple(clocks), tuple(prefix))
