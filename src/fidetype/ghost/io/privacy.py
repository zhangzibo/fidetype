"""Local derived-event vault. One writer per private directory."""
from __future__ import annotations

import base64
from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Iterator

from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # type: ignore[import-not-found]
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt  # type: ignore[import-not-found]

from fidetype.ghost.contract import SOURCE_KINDS, StateEvent
from fidetype.ghost.io.events import dumps, loads

NOTICE = "not for workplace or school emotion monitoring"
_FORMAT = b"ghost-local-v1"

if TYPE_CHECKING:
    _Signals = set[str] | frozenset[str] | list[str] | tuple[str, ...]


@dataclass(frozen=True)
class Consent:
    signals: frozenset[str] = frozenset()
    raw: frozenset[str] = frozenset()

    if TYPE_CHECKING:
        # __post_init__ normalizes these inputs to frozen sets.
        def __init__(self, signals: _Signals = ..., raw: _Signals = ...) -> None: ...

    def __post_init__(self):
        for field in ("signals", "raw"):
            value = getattr(self, field)
            if not isinstance(value, (set, frozenset, list, tuple)) or not all(
                type(item) is str for item in value
            ):
                raise ValueError(field)
            object.__setattr__(self, field, frozenset(value))
        if not self.signals.issubset(SOURCE_KINDS):
            raise ValueError("unknown signal")
        if not self.raw <= self.signals & {"eeg", "emg"}:
            raise ValueError("raw storage requires separate EEG or EMG permission")

    def require(self, *signals: str) -> None:
        if not signals or not self.signals.issuperset(signals):
            raise PermissionError("signal not enabled")


class Vault:
    """Open a single-user local archive. Supply a private, unsynced directory."""

    def __init__(self, folder: Path, password: str, consent: Consent = Consent()):
        if not isinstance(password, str) or len(password) < 12:
            raise ValueError("supply a strong passphrase of at least 12 characters")
        if str(folder).startswith(("//", "\\\\")) or "://" in str(folder):
            raise ValueError("local directory required")
        folder = Path(folder).resolve()
        if str(folder).startswith(("//", "\\\\")):
            raise ValueError("local directory required")
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._path = folder / "ghost-v1.enc"
        if self._path.is_symlink():
            raise ValueError("invalid archive path")
        self.consent = consent
        new = not self._path.exists()
        if new:
            salt = os.urandom(16)
        else:
            with self._path.open("rb") as f:
                salt = f.read(16)
                check = f.readline()
        self._salt = salt
        key = Scrypt(salt=salt, length=32, n=2**16, r=8, p=1).derive(password.encode())
        self._cipher = AESGCM(key)
        if new:
            with os.fdopen(os.open(self._path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                                   getattr(os, "O_BINARY", 0), 0o600), "wb") as f:
                f.write(salt + self._seal(_FORMAT, b"header"))
        elif self._open(check, b"header") != _FORMAT:
            raise ValueError("invalid archive")

    def _seal(self, value: bytes, purpose: bytes) -> bytes:
        nonce = os.urandom(12)
        data = nonce + self._cipher.encrypt(nonce, value, _FORMAT + purpose)
        return base64.b64encode(data) + b"\n"

    def _open(self, line: bytes, purpose: bytes) -> bytes:
        if not line.endswith(b"\n"):
            raise ValueError("incomplete vault record")
        data = base64.b64decode(line[:-1], validate=True)
        return self._cipher.decrypt(data[:12], data[12:], _FORMAT + purpose)

    def _verify(self, f) -> None:
        if f.read(16) != self._salt or self._open(f.readline(), b"header") != _FORMAT:
            raise ValueError("archive replaced")

    def _append(self, value: bytes) -> None:
        record = self._seal(value, b"record")
        with self._path.open("r+b") as f:
            self._verify(f)
            f.seek(-1, 2)
            if f.read(1) != b"\n":
                raise ValueError("incomplete vault record")
            f.seek(0, 2)
            f.write(record)

    def save(self, event: StateEvent) -> None:
        self.consent.require(*event.sources)
        self._append(b"E" + dumps(event).encode())

    def save_raw(self, signal: str, samples: list[float]) -> None:
        if signal not in self.consent.raw:
            raise PermissionError("raw storage disabled")
        if not isinstance(samples, list) or not samples or any(type(v) not in (float, int) for v in samples):
            raise ValueError("expected a numeric channel")
        self._append(b"R" + json.dumps([signal, samples], allow_nan=False).encode())

    def _records(self, tag: bytes) -> Iterator[bytes]:
        with self._path.open("rb") as f:
            self._verify(f)
            for line in f:
                data = self._open(line, b"record")
                if data.startswith(tag):
                    yield data[1:]

    def events(self) -> Iterator[StateEvent]:
        for data in self._records(b"E"):
            event = loads(data.decode())
            if self.consent.signals.issuperset(event.sources):
                yield event

    def raw_channels(self) -> Iterator[tuple[str, list[float]]]:
        for data in self._records(b"R"):
            signal, samples = json.loads(data)
            if signal in self.consent.raw:
                yield signal, samples

    def delete_all(self) -> None:
        """Close iterators before deleting. Discard this instance afterwards."""
        if self._path.exists():
            with self._path.open("rb") as f:
                self._verify(f)
            self._path.unlink()
