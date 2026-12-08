"""Private durable state, single writer and a cumulative hard deadline."""

import json
import math
import os
import sqlite3
import time
from contextlib import contextmanager

from fidetype.utils.atomic import replace_retry


def write(path, value):
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(value, fh, sort_keys=True, allow_nan=False)
        fh.flush()
        os.fsync(fh.fileno())
    replace_retry(tmp, path)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@contextmanager
def exclusive(out):
    db = sqlite3.connect(out / "run.lock", timeout=0)
    try:
        db.execute("BEGIN EXCLUSIVE")
        yield
    finally:
        db.close()


class Clock:
    def __init__(self, out, cap):
        self.path = out / "clock.json"
        self.cap = cap
        previous = read(self.path) if self.path.exists() else {"used": 0, "opened": None, "cap": cap}
        if previous["cap"] != cap or not math.isfinite(previous["used"]) or previous["used"] < 0:
            raise ValueError("invalid cumulative clock")
        self.base = previous["used"]
        now = time.time()
        if previous["opened"] is not None:
            gap = now - previous["opened"]
            if not math.isfinite(gap) or gap < 0:
                raise ValueError("clock went backwards after interruption")
            # An unclean exit has no trustworthy stop timestamp. Charge the uncertain interval.
            self.base += gap
        self.start = time.monotonic()
        write(self.path, {"used": self.base, "opened": now, "cap": cap})

    def elapsed(self):
        return self.base + time.monotonic() - self.start

    def close(self):
        write(self.path, {"used": min(self.cap, self.elapsed()), "opened": None, "cap": self.cap})

