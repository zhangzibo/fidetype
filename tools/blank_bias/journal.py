"""Private P15-69 Grid journal for one exclusive supervisor. No admission.

Use a dedicated, initially empty local directory with private permissions
outside the checkout. Hold the context across the entire Grid invocation::

    with Journal(root, controls=controls, store=env.h2, f3=f3, identity=identity, cap_ns=cap,
                 head=head, latest=latest, advance=compare_and_advance) as j:
        g = grid.Grid(env, controls=controls, f3=f3, identity=identity,
                      cap_ns=cap, head=head, read=j.read, retain=j.retain)

Supply the same independently authenticated, immutable validation-only store,
controls and F3 module as Grid. Completed receipts are rechecked against them.
head and latest() come from independent durable custody for this reservation
(None only for verified fresh state). advance(old, new) must reject a stale
old, durably retain new and return that exact digest. Never infer approval
from local bytes. Keep receipts, errors and paths private. Use one thread.

After any failure discard the instance. Uncertain publication, a failed
interval or an unmatched start requires external reconciliation, never an
automatic retry. Resume only with independently verified pause pins and
the original slot files. The supervisor owns exclusivity beyond this local
lock, timing, storage durability and all plan gates.
Use a filesystem with atomic same-directory rename and durable flush.
The canonical private JSON snapshot is bounded to 32 MiB. Its only special
value is null for an all-skipped loss-curve mean, restored as NaN.
"""
from dataclasses import replace
import json
import math
import os
from pathlib import Path
import re

from . import evidence, grid, resume
from .loader import _plain, _require


_LIMIT = 32 << 20


def _fields(obj):
    if type(obj) is evidence.Evidence:
        # Only the frozen trainer's all-skipped block mean can be NaN.
        curve = [[i, None if type(x) is float and math.isnan(x) else x]
                 for i, x in obj.result["loss_curve"]]
        return dict(vars(obj), result=dict(obj.result, loss_curve=curve))
    if type(obj) in (grid.Receipt, resume.Pins):
        return vars(obj)
    raise ValueError("unknown receipt type")


def _encode(records):
    return json.dumps(records, default=_fields, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii")


def _decode(raw):
    try:
        records = []
        for row in json.loads(raw):
            r = grid.Receipt(**row)
            p = r.payload
            if r.state == "done":
                for point in p["result"]["loss_curve"]:
                    if point[1] is None:
                        point[1] = math.nan
                for key in ("steps", "validation"):
                    p[key] = tuple(map(tuple, p[key]))
                p = evidence.Evidence(**p)
            elif p is not None:
                p = resume.Pins(**p)
            records.append(replace(r, payload=p))
        _require(records and _encode(records) == raw, "noncanonical journal")
        return tuple(records)
    except (ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError):
        raise ValueError("invalid private journal") from None


def _replace(src, dst):
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        move = ctypes.WinDLL("kernel32", use_last_error=True).MoveFileExW
        move.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD)
        move.restype = wintypes.BOOL
        if not move(str(src), str(dst), 0x1 | 0x8):  # REPLACE_EXISTING | WRITE_THROUGH
            raise ctypes.WinError(ctypes.get_last_error())
    else:
        os.replace(src, dst)
        fd = os.open(dst.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _write(path, raw):
    with path.open("xb") as f:
        _require(f.write(raw) == len(raw), "short journal write")
        f.flush()
        os.fsync(f.fileno())


class Journal:
    def __init__(self, root, *, controls, store, f3, identity, cap_ns, head, latest, advance):
        resume.check_request(identity, advance, None)
        _require(callable(latest) and type(cap_ns) is int and cap_ns > 0
                 and (head is None or type(head) is str and re.fullmatch("[0-9a-f]{64}", head)),
                 "invalid journal authority")
        self._dir = Path(root)
        self._file = self._dir / "receipts.json"
        self._slots = tuple(controls.schedule("bias"))
        self._store, self._f3 = store, f3
        self._identity, self._cap = identity, cap_ns
        self._latest, self._advance, self._head = latest, advance, head
        self._ready = False
        self._lock = None

    def __enter__(self):
        root = self._dir
        _require(self._lock is None and root.is_absolute() and not root.drive.startswith("\\")
                 and ".." not in root.parts and not root.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
                 "expected exclusive private journal directory")
        for folder in (*reversed(root.parents), root):
            _plain(folder, directory=True)
        lock = root / "lock"
        if os.path.lexists(lock):
            _plain(lock)
        else:
            _require(self._head is None and not any(root.iterdir()), "expected fresh journal directory")
        self._lock = lock.open("a+b")
        try:
            self._lock.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self._lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self._raw = self._disk(self._head)
            records = _decode(self._raw) if self._raw else ()
            self._anchor(self._head)
            self._verify(records, self._head)
            _require(not records or records[-1].state in ("done", "paused"), "unresolved reservation")
            self._ready = True
            return self
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *exc):
        self._ready = False
        self._lock.close()

    def _verify(self, records, expected):
        head = prior = None
        seen = set()
        used, completed = 0, []
        for n, r in enumerate(records):
            index = len(completed)
            _require(type(r) is grid.Receipt and type(r.interval) is str and r.interval
                     and type(r.total_ns) is int and index < len(self._slots)
                     and r.run == self._slots[index]["dir"], "invalid reservation slot")
            steps = self._slots[index]["steps"]
            if n % 2 == 0:
                resume.check_request(self._identity, self.retain, r.payload)
                _require(r.state == "start" and r.interval not in seen and r.payload == prior
                         and r.elapsed_ns is r.opened_ns is None and r.total_ns == used < self._cap,
                         "invalid reservation start")
                seen.add(r.interval)
            else:
                _require(r.interval == records[n - 1].interval and type(r.elapsed_ns) is type(r.opened_ns) is int
                         and 0 <= r.opened_ns <= r.elapsed_ns and r.elapsed_ns > 0
                         and r.total_ns == used + r.elapsed_ns, "invalid reservation close")
                if r.state == "failed":
                    _require(r.payload is None and n == len(records) - 1, "failed reservation")
                else:
                    _require(used + r.opened_ns < self._cap and r.elapsed_ns > r.opened_ns,
                             "invalid reservation charge")
                    if r.state == "paused":
                        resume.check_request(self._identity, self.retain, r.payload)
                        _require(type(r.payload) is resume.Pins and (prior.step if prior else 0) < r.payload.step < steps,
                                 "invalid pause")
                        prior = r.payload
                    else:
                        _require(r.state == "done" and type(r.payload) is evidence.Evidence, "invalid evidence")
                        completed.append(r.payload)
                        prior = None
                used = r.total_ns
            head = grid._extend(head, self._cap, self._identity, r)
        _require(head == expected, "changed journal history or wrong successor")
        for slot, item in zip(self._slots, completed):
            grid._check_item(item, slot, self._store, self._f3)

    def _disk(self, head, *, pending=False):
        expected = {"lock"}
        if head is not None:
            expected.add(self._file.name)
        if pending:
            expected.add("pending")
        _require({p.name for p in self._dir.iterdir()} == expected, "unexpected or uncertain journal state")
        for name in expected:
            _plain(self._dir / name)
        lock = (self._dir / "lock").stat()
        _require(not lock.st_size and os.path.samestat(lock, os.fstat(self._lock.fileno())), "lost journal lock")
        if pending:
            with (self._dir / "pending").open("rb") as f:
                _require(f.read(65) == head.encode("ascii"), "changed journal intent")
        if head is None:
            return None
        with self._file.open("rb") as f:
            raw = f.read(_LIMIT + 1)
        _require(0 < len(raw) <= _LIMIT, "invalid journal size")
        return raw

    def _anchor(self, head):
        current = self._latest()
        _require(type(current) is type(head) and head == current, "stale journal authority")

    def read(self):
        _require(self._ready, "journal unavailable")
        self._ready = False
        self._anchor(self._head)
        _require(self._disk(self._head) == self._raw, "changed journal history")
        records = _decode(self._raw) if self._raw else ()
        self._ready = True
        return records

    def retain(self, receipt, head):
        records = self.read() + (receipt,)
        self._ready = False
        _require(type(head) is str, "wrong journal successor")
        self._verify(records, head)
        raw = _encode(records)
        _require(len(raw) <= _LIMIT, "oversized journal")
        # Leave the intent on *any* uncertainty, including a lost external ack.
        pending, temp = self._dir / "pending", self._dir / "new"
        _write(pending, head.encode("ascii"))
        _write(temp, raw)
        _replace(temp, self._file)
        _require(self._disk(head, pending=True) == raw and
                 grid._extend(self._head, self._cap, self._identity, _decode(raw)[-1]) == head,
                 "changed journal publication")
        ack = self._advance(self._head, head)
        _require(type(ack) is str and ack == head, "unconfirmed journal advance")
        self._anchor(head)
        _require(self._disk(head, pending=True) == raw, "changed journal publication")
        pending.unlink()
        self._head, self._raw = head, raw
        self._ready = True
