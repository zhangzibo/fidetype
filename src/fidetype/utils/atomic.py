"""Atomic file saves that survive a short-lived reader on Windows.

On Windows, ``os.replace(tmp, target)`` fails with ``PermissionError``
("Access is denied", WinError 5) or WinError 32 while another process has
``target`` open. The other process can be an editor, a search indexer, an
antivirus scan or a log viewer. A long training run must not crash for this
reason. The helpers here retry the rename with a short back-off and log each
retry. All other errors are raised at once.

Use::

    from fidetype.utils.atomic import replace_retry, write_text_atomic

    tmp = path.with_name(path.name + ".tmp")
    torch.save(state, tmp)
    replace_retry(tmp, path, log=print)

    write_text_atomic(path, json.dumps(obj))

Standard library only. On other systems the rename does not fail for this
reason, so the retry loop never runs there.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Callable

#: Windows error codes that mean "another process holds the file".
RETRY_WINERRORS = (5, 32, 33)  # access denied, sharing violation, lock violation
DEFAULT_TIMEOUT_S = 60.0
FIRST_DELAY_S = 0.05
MAX_DELAY_S = 2.0


def _is_held_error(exc: OSError) -> bool:
    if isinstance(exc, PermissionError):
        return True
    return getattr(exc, "winerror", None) in RETRY_WINERRORS


def _default_log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def replace_retry(src: str | os.PathLike, dst: str | os.PathLike, *, timeout_s: float = DEFAULT_TIMEOUT_S,
                  first_delay_s: float = FIRST_DELAY_S, max_delay_s: float = MAX_DELAY_S,
                  log: Callable[[str], None] | None = _default_log) -> int:
    """``os.replace(src, dst)``; retry while another process holds a file open.

    The delay starts at ``first_delay_s`` and doubles up to ``max_delay_s``.
    After ``timeout_s`` seconds the last error is raised. ``log`` gets one line
    per retry (``None`` = no log). Returns the number of retries.
    """
    t0 = time.monotonic()
    delay = first_delay_s
    retries = 0
    while True:
        try:
            os.replace(src, dst)
            if retries and log is not None:
                log(f"[atomic] replace {dst}: ok after {retries} retries ({time.monotonic() - t0:.2f} s)")
            return retries
        except OSError as exc:
            if not _is_held_error(exc) or time.monotonic() - t0 >= timeout_s:
                raise
            retries += 1
            if log is not None:
                log(f"[atomic] replace {dst}: retry {retries} in {delay:.2f} s ({type(exc).__name__}: {exc})")
            time.sleep(delay)
            delay = min(max_delay_s, delay * 2)


def _tmp_for(path: Path) -> Path:
    return path.with_name(f"{path.name}.{os.getpid()}.tmp")


def write_bytes_atomic(path: str | os.PathLike, data: bytes, **kw) -> int:
    """Write ``data`` to a temp file next to ``path``, then :func:`replace_retry` it into place."""
    path = Path(path)
    tmp = _tmp_for(path)
    tmp.write_bytes(data)
    try:
        return replace_retry(tmp, path, **kw)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def write_text_atomic(path: str | os.PathLike, text: str, encoding: str = "utf-8", **kw) -> int:
    """Text version of :func:`write_bytes_atomic`."""
    return write_bytes_atomic(path, text.encode(encoding), **kw)
