"""Append-only private checkpoints for one generated Toronto fit.

Provide an existing, dedicated local directory outside the checkout, private
permissions and a single exclusive writer. Supply the independently retained
head and latest() for this run and role (None only for a verified fresh fit).
advance(old, new) must atomically reject stale old, durably retain new and
return new. Never derive the expected head from the directory.

Each generation has the unchanged fit_state bytes and a separate confirmation
written only after external acknowledgement. Any orphan, conflict or failure
requires external reconciliation. Never auto-retry. The caller owns storage
and filesystem guarantees, head custody, timing including lost work, admission
and stop decisions. No recording, event or identifier is stored here.
"""
from hashlib import sha256
import os
from pathlib import Path
import re
import stat

from . import fit_state, model, toronto_eval as ev, toronto_fit


def _require(ok):
    if not ok:
        raise ValueError("invalid Toronto checkpoint history")


def _pin(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value)


def _directory(root):
    _require(root.is_absolute() and not root.drive.startswith("\\") and ".." not in root.parts)
    for folder in (*reversed(root.parents), root):
        info = folder.lstat()
        _require(stat.S_ISDIR(info.st_mode) and not _reparse(info))
    _require(not root.resolve().is_relative_to(Path(__file__).resolve().parents[2]))


def _reparse(info):
    return getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT


def _read(path, size):
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and not _reparse(info) and info.st_nlink == 1
             and info.st_size == size)
    with path.open("rb") as f:
        _require(os.path.samestat(info, os.fstat(f.fileno())))
        raw = f.read(size + 1)
    _require(len(raw) == size)
    return raw


def _write(path, raw):
    # On Windows flush the directory change with a non-replacing move.
    src = path.with_name(path.name + ".writing") if os.name == "nt" else path
    with src.open("xb") as f:
        _require(f.write(raw) == len(raw))
        f.flush()
        os.fsync(f.fileno())
    if os.name == "nt":
        import ctypes
        move = ctypes.WinDLL("kernel32", use_last_error=True).MoveFileExW
        move.argtypes = ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32
        _require(move(str(src), str(path), 8))  # WRITE_THROUGH only
    else:
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


# 16 channels, four groups of float64 arrays in the fit_state wire format.
_SIZE = fit_state._HEADER.size + 4 * 8 * (48 * 32 + 32 + 32 * 28 + 28)


def _authority(callback, *args):
    # A custody failure is never a clean supervisor interruption.
    try:
        return callback(*args)
    except Exception:
        pass
    raise ValueError("unconfirmed checkpoint authority")


class _Store:
    def __init__(self, root, role, identity, pins, steps, seed, head, latest, advance):
        _require(type(role) is str and role in ("signal", "clock") and _pin(identity)
                 and type(steps) is int and steps > 0 and type(seed) is int and seed >= 0
                 and (head is None or _pin(head)) and callable(latest) and callable(advance))
        toronto_fit._verify(pins)
        self.root = Path(root)
        self.steps, self.count = steps, len(pins.entries)
        self.scope = ("toronto-store-v1", identity, role, pins.expected_sha256, steps, seed)
        self.head, self.latest, self.advance = head, latest, advance

    def _anchor(self, expected):
        actual = _authority(self.latest)
        _require(type(actual) is type(expected) and actual == expected)

    def _next(self, i, prior, previous, payload):
        binding, done, cursor, frames = fit_state._HEADER.unpack_from(payload)
        if previous is not None:
            tag, step, seen, _ = fit_state._HEADER.unpack_from(previous)
            _require(tag == binding and (step, seen) < (done, cursor))
        _require((done or cursor) and cursor <= self.count
                 and (done < self.steps or (done == self.steps and not cursor))
                 and (frames >= cursor if cursor else frames == 0))
        fields = (self.scope, i, prior, (done, cursor), sha256(payload).hexdigest())
        return sha256(ev._encoded(fields)).hexdigest()

    def _history(self, head, pending=False):
        """Check the entire contiguous chain, including any in-flight last write."""
        _directory(self.root)
        names = {p.name for p in self.root.iterdir()}
        _require(len(names) % 2 == int(pending))
        number = (len(names) + 1) // 2
        prior = payload = None
        for i in range(1, number + 1):
            name = f"{i:06d}"
            names.remove(name + ".bin")
            raw = _read(self.root / (name + ".bin"), _SIZE)
            prior = self._next(i, prior, payload, raw)
            payload = raw
            if not pending or i != number:
                names.remove(name + ".ack")
                _require(_read(self.root / (name + ".ack"), 32) == bytes.fromhex(prior))
        _require(not names and prior == head)
        return number, payload

    def resume(self, *, terminal=False):
        self._anchor(self.head)
        _, payload = self._history(self.head)
        if terminal:
            _require(payload is not None and fit_state._HEADER.unpack_from(payload)[1:3] == (self.steps, 0))
        if payload is None:
            return {}
        return dict(resume=payload, expected_sha256=sha256(payload).hexdigest())

    def checkpoint(self, done, cursor, payload, digest):
        # Only the bound toronto_fit callback supplies these bytes. fit_state
        # validates the tensors on capture and again against fresh inputs on restore.
        _require(type(payload) is bytes and len(payload) == _SIZE and _pin(digest)
                 and sha256(payload).hexdigest() == digest and type(done) is type(cursor) is int
                 and fit_state._HEADER.unpack_from(payload)[1:3] == (done, cursor))
        self._anchor(self.head)
        number, previous = self._history(self.head)
        i = number + 1
        new = self._next(i, self.head, previous, payload)
        _write(self.root / f"{i:06d}.bin", payload)
        self._history(new, pending=True)
        ack = _authority(self.advance, self.head, new)
        _require(type(ack) is str and ack == new)
        self._anchor(new)
        self._history(new, pending=True)
        _write(self.root / f"{i:06d}.ack", bytes.fromhex(new))
        self._anchor(new)
        self._history(new)
        self.head = new


def fit(pins, read_recording, read_events, *, root, role, identity_sha256, head, latest,
        advance, checkpoint_due, steps=20, seed=0, after_save=None):
    """Pass readers through to toronto_fit, never to the store. Use sparse
    checkpoint_due(done, cursor) for intermediate saves. Always retain the
    final update before returning. after_save(done, cursor) may raise
    model.FitInterrupted after publication, including on the final update.
    """
    try:
        _require(callable(checkpoint_due) and (after_save is None or callable(after_save)))
        store = _Store(root, role, identity_sha256, pins, steps, seed, head, latest, advance)

        def due(done, cursor):
            wanted = checkpoint_due(done, cursor)
            _require(type(wanted) is bool)
            return wanted or done == steps

        def save(done, cursor, payload, digest):
            store.checkpoint(done, cursor, payload, digest)
            if after_save is not None:
                after_save(done, cursor)

        options = store.resume()
        result = toronto_fit.fit(pins, read_recording, read_events, role=role, steps=steps,
                                 seed=seed, identity_sha256=identity_sha256, checkpoint=save,
                                 checkpoint_due=due, **options)
        store.resume(terminal=True)
        return result
    except model.FitInterrupted:
        failure = model.FitInterrupted("fit interrupted")
    except Exception:
        failure = ValueError("Toronto checkpoint operation rejected")
    raise failure
