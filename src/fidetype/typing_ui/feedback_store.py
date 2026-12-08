"""Local SQLite feedback store with optional authenticated encryption and expiry."""
from __future__ import annotations

import os
from pathlib import Path
import sqlite3
import stat
import time


SUFFIX = ".ftfeedback"
KEY_ENV = "FIDETYPE_FEEDBACK_KEY_FILE"
_APP_ID = 0x46544642
_CHECK = b"fidetype.typing-feedback-store/1"


def protect_feedback_paths(feedback, key_file, outputs):
    """Refuse output aliases, including hard links and SQLite sidecar names."""
    store = Path(feedback)
    protected = [store]
    if store.suffix.lower() == SUFFIX:
        protected.extend(Path(str(store) + suffix) for suffix in ("-journal", "-wal", "-shm"))
    if key_file:
        protected.append(Path(key_file))
    for output in outputs:
        if output is None:
            continue
        dest = Path(output)
        for path in protected:
            if dest.resolve() == path.resolve() or (dest.exists() and path.exists() and dest.samefile(path)):
                raise ValueError("Choose separate files for feedback, its key and other outputs.")


def sqlite_header(path):
    """Recognize a renamed database before a legacy JSON Lines append."""
    try:
        if not Path(path).is_file():
            return False
        with open(path, "rb") as source:
            return source.read(16) == b"SQLite format 3\0"
    except FileNotFoundError:
        return False


def _fernet(key_path):
    try:
        from cryptography.fernet import Fernet
    except ImportError:
        raise ValueError("Encrypted feedback requires the fidetype[sign] extra.") from None
    if not key_path:
        raise ValueError("This feedback file requires its key file.")
    try:
        return Fernet(Path(key_path).read_bytes().strip())
    except (ValueError, OSError):
        raise ValueError("Cannot read a valid Fernet key file.") from None


class FeedbackStore:
    """One private file. A transaction owns each policy change, prune and append."""

    def __init__(self, path: Path, *, create: bool, key_file=None, retention_days=None):
        if retention_days is not None and (type(retention_days) is not int or not 1 <= retention_days < 2**63):
            raise ValueError("Feedback retention must be a positive whole number of days.")
        if path.is_symlink() or (path.exists() and not stat.S_ISREG(path.stat().st_mode)):
            raise ValueError("The feedback store must be a regular file.")
        protect_feedback_paths(path, None, [key_file or os.environ.get(KEY_ENV)])
        cipher = _fernet(key_file) if key_file is not None else None
        if create:
            # sqlite3's ordinary file creation uses the process umask. Set 0600
            # explicitly when creating the file.
            flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
            try:
                if not path.exists() and cipher is None and retention_days is None:
                    raise ValueError("Choose a key file or retention period for a new .ftfeedback file.")
                os.close(os.open(path, flags, 0o600))
            except FileExistsError:
                pass
        pin = None
        if os.name == "nt":
            from fidetype.typing_ui._windows_feedback import open_regular_feedback

            pin = open_regular_feedback(path, append=False)
        try:
            self.db = sqlite3.connect(path.absolute().as_uri() + "?mode=rw", uri=True, check_same_thread=False)
        finally:
            if pin is not None:
                os.close(pin)
        try:
            self.db.execute("PRAGMA trusted_schema=OFF")
            self.db.execute("PRAGMA secure_delete=ON")
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                app_id, = self.db.execute("PRAGMA application_id").fetchone()
                if not app_id and create and not self.db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                    if cipher is None and retention_days is None:
                        raise ValueError("Choose a key file or retention period for a new feedback store.")
                    self.db.execute(f"PRAGMA application_id={_APP_ID}")
                    self.db.execute("CREATE TABLE policy (key_check BLOB, days INTEGER)")
                    check = cipher.encrypt(_CHECK) if cipher else None
                    self.db.execute("INSERT INTO policy VALUES (?,?)", (check, retention_days))
                    self.db.execute("CREATE TABLE records (created REAL NOT NULL, body BLOB NOT NULL)")
                    self.db.execute("CREATE INDEX records_by_age ON records(created)")
                elif app_id != _APP_ID:
                    raise ValueError("Unrecognized feedback store. Choose a new .ftfeedback file.")
                check, _ = self.db.execute("SELECT key_check, days FROM policy").fetchone()
                if check is not None:
                    self.cipher = cipher or _fernet(os.environ.get(KEY_ENV))
                    if self._decrypt(check) != _CHECK:
                        raise ValueError("Feedback key verification failed.")
                elif cipher:
                    raise ValueError("This file uses plaintext. Choose a new .ftfeedback file for encryption.")
                else:
                    self.cipher = None
                if retention_days is not None:
                    self.db.execute("UPDATE policy SET days=?", (retention_days,))
                self._prune()
        except BaseException:
            self.db.close()
            raise

    def _decrypt(self, data):
        from cryptography.fernet import InvalidToken
        try:
            return self.cipher.decrypt(data)
        except InvalidToken:
            raise ValueError("Cannot authenticate encrypted feedback with this key.") from None

    def _prune(self):
        days, = self.db.execute("SELECT days FROM policy").fetchone()
        if days is None:
            return None
        cutoff = time.time() - days * 86400
        self.db.execute("DELETE FROM records WHERE created < ?", (cutoff,))
        return cutoff

    def append(self, data: bytes, created: float) -> bool:
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            cutoff = self._prune()
            if cutoff is not None and created < cutoff:
                return False
            body = self.cipher.encrypt(data) if self.cipher else data
            self.db.execute("INSERT INTO records VALUES (?,?)", (created, body))
        return True

    def records(self):
        for body, in self.db.execute("SELECT body FROM records ORDER BY rowid"):
            yield self._decrypt(body) if self.cipher else body

    def close(self):
        self.db.close()
