"""Retry log for trust-file saves that names no path and no OS error text.

The default log of :func:`fidetype.utils.atomic.replace_retry` prints the file
name and the error message. Trust ledgers, anchors and erasure rewrites can sit
in folders whose names identify a user, so these saves log only a short note.
"""

from __future__ import annotations

import logging
from typing import Callable


def quiet_retry_log(what: str, logger: str) -> Callable[[str], None]:
    """One warning per retry on ``logger``; nothing on recovery."""
    def log(message: str) -> None:
        if ": retry " in message:
            logging.getLogger(logger).warning("Retrying %s save after file contention", what)
    return log
