"""One externally supervised Toronto budget, from setup through final checks.

Before work the custodian opens one exclusive, numbered activation for the
whole study. latest() must return its independently authenticated opening_pin,
including the original monotonic start_ns (before setup). Never derive latest
from the candidate history. On restart require one Close per prior activation.
The custodian authenticates the last observed cumulative Usage and supplies
through_exit from independent monitoring through shutdown, including unsaved
work and peak memory. Both totals are cumulative since study start, excluding
downtime. Even a crash during recovery needs a new attestation. A digest alone
cannot prove completeness. Never reopen an activation or retry a failed meter.

read() gives consecutive Reading values starting at 1, with a monotonic clock
and process high-water bytes for this activation. Missing coverage must raise.
Use the same Budget.guard before and after every stage, including recovery and
scoring, and before releasing results. Pass checkpoint_due and after_save as
a pair to toronto_store.fit for BOTH roles. Supply the reviewed save cadence
in ns. The independent watchdog must enforce limits between calls. Identity,
durable custody, reconciliation, hardware monitoring and admission are external.
"""
from hashlib import sha256
import json
import re
from typing import NamedTuple


LIMIT_NS = 4 * 3600 * 10**9
LIMIT_BYTES = 2 * 1024**3


class Usage(NamedTuple):
    active_ns: int
    peak_bytes: int


class Reading(NamedTuple):
    sequence: int
    now_ns: int
    peak_bytes: int


class Close(NamedTuple):
    activation: int
    start_ns: int
    opening_sha256: str
    observed: Usage
    through_exit: Usage


def _require(ok):
    if not ok:
        raise ValueError("unverified Toronto budget evidence")


def _nat(x):
    return type(x) is int and x >= 0


def _pin(x):
    return type(x) is str and re.fullmatch("[0-9a-f]{64}", x)


def opening_pin(study_sha256, history, activation, start_ns):
    """Custodian format. The study pin binds both roles and the approved cadence."""
    fields = ("toronto-budget-v1", study_sha256, history, activation, start_ns)
    return sha256(json.dumps(fields, separators=(",", ":")).encode("ascii")).hexdigest()


def _limit(usage):
    if usage.active_ns >= LIMIT_NS or usage.peak_bytes >= LIMIT_BYTES:
        raise RuntimeError("Toronto budget exhausted")


def _history(study, history, activation, start):
    _require(_pin(study) and type(history) is tuple and _nat(start)
             and _nat(activation) and activation == len(history) + 1)
    base = Usage(0, 0)
    for i, row in enumerate(history):
        _require(type(row) is Close and _nat(row.activation) and row.activation == i + 1
                 and _nat(row.start_ns) and _pin(row.opening_sha256)
                 and row.opening_sha256 == opening_pin(study, history[:i], i + 1, row.start_ns))
        for usage in (row.observed, row.through_exit):
            _require(type(usage) is Usage and _nat(usage.active_ns) and _nat(usage.peak_bytes)
                     and usage.active_ns >= base.active_ns and usage.peak_bytes >= max(1, base.peak_bytes))
            _limit(usage)
            base = usage
    return base


class Budget:
    def __init__(self, *, study_sha256, history, activation, start_ns, latest, read, interval_ns):
        _require(callable(latest) and callable(read) and _nat(interval_ns) and interval_ns > 0)
        self._usage = _history(study_sha256, history, activation, start_ns)
        self._pin = opening_pin(study_sha256, history, activation, start_ns)
        self._latest, self._read = latest, read
        self._last = Reading(0, start_ns, 0)
        # Reopening never grants a fresh checkpoint interval.
        self._interval, self._saved = interval_ns, 0
        self._pending = False
        self._boundary = None
        self._ready = True
        self.guard()

    @property
    def usage(self):
        """Last measured totals, including any overrun. Never a restart pin."""
        return self._usage

    def _anchor(self):
        pin = self._latest()
        _require(_pin(pin) and pin == self._pin)

    def _sample(self):
        _require(self._ready)
        self._ready = False  # Any exception, gap or cap permanently closes this meter.
        try:
            self._anchor()
            r = self._read()
            self._anchor()
            last = self._last
            _require(type(r) is Reading and _nat(r.sequence) and r.sequence == last.sequence + 1
                     and _nat(r.now_ns) and r.now_ns >= last.now_ns and _nat(r.peak_bytes)
                     and r.peak_bytes >= max(1, last.peak_bytes))
            self._usage = Usage(self._usage.active_ns + (r.now_ns - last.now_ns),
                                max(self._usage.peak_bytes, r.peak_bytes))
            self._last = r
        except Exception:
            pass
        else:
            _limit(self._usage)
            self._ready = True
            return self._usage
        raise ValueError("Toronto budget monitoring failed")

    def guard(self):
        """Check both caps. An outstanding requested save blocks further work."""
        if self._pending:
            self._ready = False
        self._boundary = None
        return self._sample()

    def checkpoint_due(self, completed, cursor):
        usage = self.guard()
        if not (_nat(completed) and _nat(cursor) and (completed or cursor)):
            self._ready = False
            raise ValueError("invalid Toronto fit boundary")
        self._boundary = (completed, cursor)
        self._pending = usage.active_ns - self._saved >= self._interval
        return self._pending

    def after_save(self, completed, cursor):
        """Only from the store after durable publication, including forced final saves."""
        if not (_nat(completed) and _nat(cursor) and self._boundary == (completed, cursor)
                and (self._pending or cursor == 0)):
            self._ready = False
            raise ValueError("unexpected Toronto save acknowledgement")
        self._saved = self._sample().active_ns
        self._pending = False
        self._boundary = None
