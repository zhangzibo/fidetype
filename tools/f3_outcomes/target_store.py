"""P15-67 generated target handoff. One fresh Store context per invocation.

Supply an existing exclusive private directory. Pass path_for and publish to
target_run.run. On restart first call resume with the independently retained
pin, then pass both the returned Boundary and that pin to run. Only retain
may advance the external head, atomically against the supplied predecessor.
Discard the context on any error. Unacknowledged objects are never selected
by discovery. Reconciliation and retention policy belong to the caller.

The runner validates the schedule, source, clock and model on use. This store
binds the exact archive and active file to the boundary. Only scratch copies
are writable by the runner. Windows rename durability depends on the volume.
"""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile, TemporaryDirectory

from . import session_restart as restart, session_store, target_run
from .session_recovery import _encode
from .session_report import evidence_digest


def _binding(boundary, pin, study):
    target_run._verify(boundary, pin, study)
    try:
        doc = json.loads(boundary.archive)
        source = doc["source_sha256"]
        roster = tuple(map(tuple, doc["roster"]))
        history, reason = target_run._history(boundary, pin, study, source, roster, boundary.clock)
        if reason is None and (boundary.active or boundary.failed):
            raise ValueError
        return restart.Pins(study, source, doc["evidence_sha256"]), roster, history
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        raise ValueError("invalid boundary evidence") from None


class Store:
    def __init__(self, root, *, study_sha256, replace_retry, retain):
        restart._check(study_sha256)
        self.root = Path(root).resolve(strict=True)
        self.study = study_sha256
        self.replace = replace_retry
        self.retain = retain
        self._prior = None

    def __enter__(self):
        self._tmp = TemporaryDirectory(dir=self.root)
        self._work = Path(self._tmp.name)
        return self

    def __exit__(self, *exc):
        self._tmp.cleanup()

    def path_for(self, n):
        if type(n) is not int or not 0 <= n <= 540:
            raise ValueError("invalid attempt count")
        return self._work / str(n)

    def _path(self, kind, pin):
        restart._check(pin)
        path = self.root / (kind + "-" + pin)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError("invalid checkpoint object")
        return path

    def _put(self, kind, key, parts):
        h = sha256()
        for part in parts:
            h.update(part)
        path = self._path(kind, h.hexdigest() if key is None else key)
        if not path.exists():
            tmp = NamedTemporaryFile(dir=self.root, delete=False)
            name = Path(tmp.name)
            try:
                with tmp:
                    for part in parts:
                        tmp.write(part)
                    tmp.flush()
                    os.fsync(tmp.fileno())
                    tmp.seek(0)
                    session_store._verify(tmp, h.hexdigest())
                self.replace(name, path, log=None)
            finally:
                name.unlink(missing_ok=True)
        with path.open("rb") as file:
            session_store._verify(file, h.hexdigest())
        return h.hexdigest()

    def _active(self, path, receipt, pins):
        # Same state, different clock: only the small header changes.
        identity = restart._target(pins)
        snap = restart._load(path, receipt, identity)
        record = dict(identity=identity, snapshot=snap, pin=receipt.snapshot_sha256)
        magic, size, meta, *blocks = session_store._encode(record)
        header = magic + size + meta
        whole = sha256(header)
        for block in blocks:
            whole.update(block)
        if whole.hexdigest() != receipt.file_sha256:
            raise ValueError("noncanonical active checkpoint")
        body_pin = self._put("tensors", None, blocks)
        self._put("header", receipt.file_sha256, (body_pin.encode("ascii"), header))

    def publish(self, boundary, previous_sha256):
        if previous_sha256 is not None:
            restart._check(previous_sha256)
        if type(boundary) is not target_run.Boundary or previous_sha256 != (self._prior and self._prior[0]):
            raise ValueError("wrong predecessor")
        pin = boundary.pin(self.study)
        pins, roster, history = _binding(boundary, pin, self.study)
        n = len(history)
        if self._prior:
            _, old, count, prior = self._prior
            if (pins.source != old.source or n not in (count, count + 1)
                    or evidence_digest(roster, history[:count]) != old.evidence
                    or boundary.clock["source_ns"] != prior.clock["source_ns"]
                    or boundary.clock["total_ns"] < prior.clock["total_ns"]
                    or prior.failed and (not boundary.failed or n != count)):
                raise ValueError("rewound or forked target boundary")
            if n == count and prior.active and not boundary.failed:
                if (not boundary.active
                        or boundary.active.clock["total_ns"] < prior.active.clock["total_ns"]):
                    raise ValueError("missing or stale active receipt")
        if boundary.active:
            self._active(self.path_for(n), boundary.active, pins)
        self._put("archive", boundary.archive_sha256, (boundary.archive,))
        manifest = _encode(["target-run-v1", self.study, boundary.archive_sha256,
                            boundary.clock, boundary.active, boundary.failed])
        if sha256(manifest).hexdigest() != pin:
            raise ValueError("boundary changed")
        self._put("boundary", pin, (manifest,))
        if os.name == "posix":
            fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        ack = self.retain(pin, previous_sha256)
        if type(ack) is not str or ack != pin:
            raise ValueError("boundary retention failed")
        self._prior = pin, pins, n, deepcopy(boundary)
        return pin

    def resume(self, expected_sha256):
        if self._prior is not None:
            raise ValueError("resume requires a fresh context")
        raw = self._path("boundary", expected_sha256).read_bytes()
        if sha256(raw).hexdigest() != expected_sha256:
            raise ValueError("corrupt target boundary")
        version, study, archive_pin, stamp, active, failed = json.loads(raw)
        if version != "target-run-v1" or study != self.study:
            raise ValueError("wrong study or format")
        archive = self._path("archive", archive_pin).read_bytes()
        receipt = None if active is None else restart.Receipt(*active)
        boundary = target_run.Boundary(archive, stamp, receipt, failed)
        pins, _, history = _binding(boundary, expected_sha256, self.study)
        n = len(history)
        if receipt:
            header = self._path("header", receipt.file_sha256).read_bytes()
            body_pin = header[:64].decode("ascii")
            body = self._path("tensors", body_pin)
            work = self.path_for(n)
            with work.open("xb") as out, body.open("rb") as src:
                out.write(header[64:])
                shutil.copyfileobj(src, out)
                src.seek(0)
                session_store._verify(src, body_pin)
            restart._load(work, receipt, restart._target(pins))
        self._prior = expected_sha256, pins, n, deepcopy(boundary)
        return boundary
