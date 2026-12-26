"""Private P15-69 accounting, with no allocation, launcher or execution permission.

An exclusive supervisor supplies authenticated modules, inputs, fixed cap and
the independently retained latest head (None only for a verified fresh grid).
read() returns the complete private tuple of Receipts. retain(receipt, head)
must durably append and anchor the head against rollback before returning.
Never derive the trusted head from the candidate history.

advance covers one externally admitted interval of a reservation. Supply a
unique interval ID and elapsed_ns() since its start, including setup and
interruption time. Intervals must cover all reserved time without overlap.
The supervisor owns timing, including any tail outside these calls, durable
storage and hard stops. F3 can only stop cooperatively at its existing polls.
Each start anchors the previous total before reading the clock. Only the
close records both samples. Even a first-read failure leaves an unmatched
start and blocks the grid pending external accounting. Only summary() is aggregate.
"""
from copy import copy
from dataclasses import dataclass
from hashlib import sha256
import json

from . import capture, evidence, resume
from .loader import _require


@dataclass(frozen=True, repr=False)
class Receipt:
    interval: str
    run: str
    state: str
    elapsed_ns: int | None
    total_ns: int
    payload: resume.Pins | evidence.Evidence | None
    opened_ns: int | None = None


def _extend(head, cap, identity, record):
    # Private digest only. F3 represents an entirely skipped loss block by NaN.
    data = json.dumps([head, cap, identity, record], default=vars, sort_keys=True,
                      separators=(",", ":")).encode()
    return sha256(data).hexdigest()


def _check_item(item, slot, store, f3):
    _require(type(item) is evidence.Evidence and item.run == slot["dir"]
             and type(item.result) is dict and set(item.result) == set(evidence._FIELDS) | evidence._PRIVATE,
             "unexpected slot evidence")
    expected = {k: v for k, v in slot.items() if k not in ("dir", "bias_on")}
    expected.update(run=item.run, attempt=0, label_deranged=False, init_seed=slot["seed"],
                    n_train=3 * slot["budget"], blank_bias=9.6 if slot["bias_on"] else None)
    _require(all(type(item.result[k]) is type(v) and item.result[k] == v for k, v in expected.items()),
             "mismatched slot result")
    pool = [i for d in slot["sessions"] for i in store.by_date[d][:slot["budget"]]]
    held = [i for d in slot["sessions"] for i in store.by_date[d][-10:]]
    prior = f3.prior_loss([store.tgt[i] for i in pool], [store.length[i] for i in pool])
    evidence._window(item, slot["steps"], prior)
    evidence._cer(item, held, store)


class Grid:
    def __init__(self, env, *, controls, f3, identity, cap_ns, read, retain, head):
        _require(type(cap_ns) is int and cap_ns > 0, "explicit reservation cap required")
        resume.check_request(identity, retain, None)
        _require(head is None or type(head) is str, "invalid trusted head")
        self._cap, self._identity = cap_ns, identity
        self._env, self._controls, self._f3 = env, controls, f3
        self._read, self._retain, self._head = read, retain, head
        self._slots = tuple(controls.schedule("bias"))
        _require(len(self._slots) == len({s["dir"] for s in self._slots}) == 60, "invalid grid")

    def _verified(self):
        records = self._read()
        _require(type(records) is tuple, "missing reservation history")
        head = None
        for r in records:
            _require(type(r) is Receipt and type(r.payload) in (type(None), resume.Pins, evidence.Evidence),
                     "invalid receipt")
            head = _extend(head, self._cap, self._identity, r)
        _require(head == self._head, "changed reservation history")
        return records

    def _closed(self):
        records = self._verified()
        _require(len(records) % 2 == 0, "unresolved reservation")
        used, done, prior, seen = 0, [], None, set()
        for start, end in zip(records[::2], records[1::2]):
            _require(len(done) < 60 and start.run == end.run == self._slots[len(done)]["dir"]
                     and start.interval == end.interval and start.interval not in seen
                     and start.state == "start" and start.payload == prior, "wrong reservation order")
            seen.add(start.interval)
            _require(start.elapsed_ns is start.opened_ns is None and start.total_ns == used
                     and all(type(v) is int for v in (start.total_ns, end.opened_ns, end.elapsed_ns, end.total_ns))
                     and 0 <= end.opened_ns <= end.elapsed_ns and end.elapsed_ns > 0
                     and used + end.opened_ns < self._cap
                     and end.total_ns == used + end.elapsed_ns, "inconsistent reservation charges")
            _require(end.elapsed_ns > end.opened_ns or end.state == "failed", "missing reservation charge")
            used = end.total_ns
            if end.state == "done" and type(end.payload) is evidence.Evidence:
                # JSON pins values but cannot distinguish lists from tuples.
                item = end.payload
                _require(item.run == end.run and type(item.result) is dict
                         and type(item.result["sessions"]) is list and type(item.result["loss_curve"]) is list
                         and all(type(row) is list for row in item.result["loss_curve"])
                         and all(type(rows) is tuple and all(type(row) is tuple for row in rows)
                                 for rows in (item.steps, item.validation)), "wrong completed slot")
                done.append(end.payload)
                prior = None
            else:
                _require(end.state == "paused" and type(end.payload) is resume.Pins, "unresolved reservation")
                prior = end.payload
        return used, done, prior, seen

    def _append(self, record):
        head = _extend(self._head, self._cap, self._identity, record)
        self._retain(record, head)
        self._head = head
        self._verified()

    def advance(self, interval, elapsed_ns, *, resume_from=None):
        """Capture exactly one scheduled slot or explicitly continue its last pause."""
        base, done, expected, seen = self._closed()
        resume.check_request(self._identity, self._retain, resume_from)
        _require(resume_from == expected, "wrong pause receipt")
        _require(len(done) < 60, "grid already complete")
        _require(type(interval) is str and interval and interval not in seen, "missing or reused reservation interval")
        _require(base < self._cap, "reservation cap exhausted")
        slot = self._slots[len(done)]
        elapsed = 0

        def sample():
            nonlocal elapsed
            now = elapsed_ns()
            _require(type(now) is int and now >= elapsed, "invalid reservation clock")
            elapsed = now
            return base + now

        # The first read can itself fail. Never close an unsampled interval as free.
        self._append(Receipt(interval, slot["dir"], "start", None, base, resume_from))
        sample()
        opened = elapsed
        state, payload, pauses = "failed", None, []
        try:
            _require(base + elapsed < self._cap, "reservation cap exhausted")
            env = copy(self._env)
            env.stop_requested = lambda: sample() >= self._cap or self._env.stop_requested()
            item = capture.capture(env, slot, controls=self._controls, f3=self._f3,
                                   identity=self._identity, publish=pauses.append, resume_from=resume_from)
            _require(not pauses, "conflicting pause and completion")
            _check_item(item, slot, env.h2, self._f3)
            state, payload = "done", item
        except self._f3.R8.Paused:
            if len(pauses) == 1 and type(pauses[0]) is resume.Pins:
                pins = pauses[0]
                resume.check_request(self._identity, self._retain, pins)
                _require((resume_from.step if resume_from else 0) < pins.step < slot["steps"],
                         "invalid pause progress")
                state, payload = "paused", pins
            raise
        finally:
            total = sample()
            _require(elapsed > 0 and (state == "failed" or elapsed > opened), "missing reservation charge")
            self._append(Receipt(interval, slot["dir"], state, elapsed, total, payload, opened))
        _require(base + elapsed <= self._cap, "reservation cap exceeded")

    def summary(self):
        used, done, _, _ = self._closed()
        _require(len(done) == 60, "incomplete bias grid")
        _require(used <= self._cap, "reservation cap exceeded")
        return evidence.project(tuple(done), self._env.h2, controls=self._controls, f3=self._f3)[2]
