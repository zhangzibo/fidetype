"""Account-local storage and browser admission for a selected trust profile."""

from __future__ import annotations

import html
import json
import os
import re
import secrets
import stat
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from fidetype.trust.personal import UserProfile


def account_directory() -> Path:
    """Ask the OS for the process account's home, independent of CLI and HTTP input."""
    if os.name == "nt":
        import ctypes

        folder = ctypes.create_unicode_buffer(260)
        # CSIDL_LOCAL_APPDATA for the current process token.
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x001C, None, 0, folder) != 0:
            raise OSError("cannot locate account-local application data")
        return Path(folder.value)
    import pwd

    return Path(pwd.getpwuid(os.geteuid()).pw_dir)


def _private_dir(path: Path) -> Path:
    path.mkdir(mode=0o700, exist_ok=True)
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode) or getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("profile storage must be an account-local directory")
    if os.name != "nt" and (st.st_uid != os.geteuid() or st.st_mode & 0o077):
        raise ValueError("profile storage must be private to this account (mode 0700)")
    return path


@dataclass
class ProfilePage:
    profile: UserProfile
    source: Path
    directory: Path
    run: Path
    route: str

    @property
    def label(self) -> str:
        return self.source.stem

    def data_file(self, area: str, name: str) -> str:
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", name) or name.endswith(".")
                or re.fullmatch(r"CON|PRN|AUX|NUL|(?:COM|LPT)[1-9]", name.partition(".")[0], re.I)):
            raise ValueError("profile data files need a single filename with letters, digits, dots, dashes or underscores")
        path = _private_dir(self.directory / area) / name
        try:
            st = path.lstat()
        except FileNotFoundError:
            return str(path)
        if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or path.samefile(self.source)
                or getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("profile data files must be regular files without links")
        return str(path)

    def guard_file(self) -> str:
        if not self.profile.guard:
            raise ValueError("this profile has no guard for stream or live decoding")
        path = self.run / "guard.json"
        path.write_text(json.dumps(self.profile.guard, allow_nan=False), encoding="utf-8")
        return str(path)

    def open_file(self, url: str) -> str:
        # Pass only a local filename to the browser/terminal. The admission URL is
        # readable by the OS account and expires when this server stops.
        path = self.run / "open.html"
        target = html.escape(url, quote=True)
        path.write_text(f'<!doctype html><meta charset="utf-8"><meta name="referrer" content="no-referrer">'
                        f'<meta http-equiv="refresh" content="0;url={target}">'
                        f'<title>Open typing page</title><a href="{target}">Open typing page</a>', encoding="utf-8")
        return path.as_uri()


@contextmanager
def select_profile(path: str):
    profile = UserProfile.load(path)
    if not isinstance(profile.user_hash, str) or not re.fullmatch(r"u:[0-9a-f]{32}", profile.user_hash):
        raise ValueError("invalid trust profile identifier")
    root = _private_dir(account_directory() / ".fidetype-typing")
    directory = _private_dir(root / profile.user_hash[2:])
    _private_dir(directory / "streams")
    _private_dir(directory / "feedback")
    with tempfile.TemporaryDirectory(prefix="session-", dir=directory) as scratch:
        yield ProfilePage(profile, Path(path).absolute(), directory, Path(scratch), "/" + secrets.token_urlsafe(32))
