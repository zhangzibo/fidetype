"""In-memory KT clock binding for one clean transfer comparison."""

from collections import Counter
from dataclasses import astuple, dataclass, replace
from datetime import datetime, timedelta
from hashlib import sha256
from itertools import islice
import json
import re

import numpy as np
from fidetype.adapters import kt_semg as kt

from . import tracks as t, windows as w


_TICK = 1_000_000 // w.RATE
_HOUR = 3_600_000_000


@dataclass(frozen=True, repr=False)
class Pin:
    session: w.Session
    source_sha256: str
    clock_sha256: str


@dataclass(frozen=True, repr=False)
class Clock:
    """First and last refer to all original key events, including excluded symbols."""
    session: w.Session
    source_sha256: str
    start_local: datetime
    offset_hours: int
    first_us: int
    last_us: int
    windows: tuple[str, ...]  # Independent hashes for the admitted prefix only.


@dataclass(frozen=True, repr=False)
class Span:
    key: t.Key
    start: int
    samples: np.ndarray
    events: tuple[tuple[int, str], ...]  # Unix microseconds, character


def _pin(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def _digest(fields, data=b""):
    header = json.dumps(fields, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return sha256(header + b"\n" + data).hexdigest()


def clock_digest(clock: Clock) -> str:
    """Canonical commitment for an independent verifier holding source metadata."""
    return _digest(("kt-clock-v1", astuple(clock.session), clock.source_sha256,
                    clock.start_local.isoformat(timespec="microseconds"), clock.offset_hours,
                    clock.first_us, clock.last_us, clock.windows))


def span_digest(span: Span) -> str:
    x = span.samples
    return _digest(("kt-window-v1", span.key, span.start, x.dtype.str, x.shape, span.events),
                   x.tobytes(order="C"))


def _origin(clock, pin, count):
    if (type(clock) is not Clock or type(clock.session) is not w.Session
            or tuple(map(type, astuple(clock.session))) != (str, str, int, int, int, int)
            or clock.session != pin.session or not _pin(clock.source_sha256)
            or clock.source_sha256 != pin.source_sha256
            or type(clock.start_local) is not datetime or clock.start_local.tzinfo is not None
            or clock.start_local.fold or type(clock.offset_hours) is not int
            or type(clock.first_us) is not int or type(clock.last_us) is not int or clock.first_us < 0
            or type(clock.windows) is not tuple or len(clock.windows) != count
            or not all(map(_pin, clock.windows)) or clock_digest(clock) != pin.clock_sha256):
        raise ValueError("unverified KT clock")
    return _utc_origin(clock)


def _start_us(start_local, offset_hours):
    local = (start_local - datetime(1970, 1, 1)) // timedelta(microseconds=1)
    return local - offset_hours * _HOUR


def _utc_origin(clock):
    # Match the SDK's whole-hour search, requiring the entire event extent
    # inside the half-open recording. No floating-point epoch subtraction.
    local = _start_us(clock.start_local, 0)
    duration = clock.session.sample_count * _TICK
    offsets = [h for h in range(-12, 15)
               if local - h * _HOUR <= clock.first_us <= clock.last_us < local - h * _HOUR + duration]
    if offsets != [clock.offset_hours]:
        raise ValueError("ambiguous or inconsistent KT offset")
    return local - clock.offset_hours * _HOUR


def _sample(time, origin, previous):
    sample = (time - origin) // _TICK
    if sample <= previous:
        raise ValueError("misplaced or colliding KT events")
    return sample


def _block(span, clock, key, start, stop, origin):
    if (type(span) is not Span or w._key(span.key) != key or type(span.start) is not int
            or span.start != start or type(span.events) is not tuple
            or type(span.samples) is not np.ndarray or span.samples.dtype.kind not in "fiu"
            or span.samples.shape != (stop - start, kt.N_CHANNELS)):
        raise ValueError("unexpected KT range")
    events = []
    for pair in span.events:
        if (type(pair) is not tuple or len(pair) != 2 or type(pair[0]) is not int
                or type(pair[1]) is not str or len(pair[1]) != 1
                or not clock.first_us <= pair[0] <= clock.last_us):
            raise ValueError("invalid KT event")
        sample = _sample(pair[0], origin, events[-1][0] if events else start - 1)
        if sample >= stop:
            raise ValueError("misplaced or colliding KT events")
        events.append((sample, pair[1]))
    for time, pos in ((clock.first_us, 0), (clock.last_us, -1)):
        if start <= (time - origin) // _TICK < stop and (not events or span.events[pos][0] != time):
            raise ValueError("missing KT endpoint")
    owned = Span(key, start, span.samples.copy(), span.events)
    if span_digest(owned) != clock.windows[key.index]:
        raise ValueError("KT range digest mismatch")
    return w.Block(key, start, owned.samples, tuple(events))


def readers(plan: t.Plan, pins: tuple[Pin, ...], load_clock, load_span,
            implants: t.Reader) -> tuple[t.Reader, t.Reader]:
    """Open clocks on first use. Only windows.readers may request a range."""
    if (type(plan) is not t.Plan or plan.target != "kt" or kt.SAMPLE_RATE_HZ != w.RATE
            or type(pins) is not tuple or not callable(load_clock) or not callable(load_span)
            or any(type(p) is not Pin or not _pin(p.source_sha256) or not _pin(p.clock_sha256)
                   for p in pins)
            or len({p.source_sha256 for p in pins}) != len(pins)
            or len({p.clock_sha256 for p in pins}) != len(pins)):
        raise ValueError("expected independent clean KT pins")
    clock = origin = end = None

    def read_range(key, start, stop):
        nonlocal clock, origin, end
        if key.index == 0:
            pin = by_session[key.session]
            observed = load_clock(pin.session)
            origin = _origin(observed, pin, counts[key.session])
            clock = replace(observed)
            if end is not None and origin < end:
                raise ValueError("KT sessions overlap or run backwards")
            end = origin + pin.session.sample_count * _TICK
        span = load_span(key, start, stop, origin + start * _TICK, origin + stop * _TICK)
        return _block(span, clock, key, start, stop, origin)

    pair = w.readers(plan, tuple(p.session for p in pins), read_range, implants)
    by_session = {p.session.session: p for p in pins}
    counts = Counter(k.session for k in islice(t._windows(plan, "personal_train"), 150))
    counts.update(dict(plan.test))
    return pair
