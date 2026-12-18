"""Stage a runner's existing serializer in the destination directory.

Load by checkout path so isolated scripts and archived SDKs need no sys.path
changes. Only for replaceable files, never append logs or exclusive creates.
"""

import os
import sys
from contextlib import contextmanager
from pathlib import Path
from runpy import run_path
from tempfile import mkstemp

_atomic = Path(__file__).resolve().parents[1] / "src/fidetype/utils/atomic.py"
_replace = run_path(str(_atomic))["replace_retry"]


@contextmanager
def staged(target):
    """Keep the old file visible until serialization and close both succeed."""
    target = Path(target)
    fd, name = mkstemp(dir=target.parent, suffix=".tmp" + target.suffix)
    tmp = Path(name)
    retries = 0

    def log(_message):
        # The SDK sends one message per retry, then one on recovery. Never
        # forward filenames, exception details or other private input.
        nonlocal retries
        try:
            if not tmp.exists():
                return
            retries += 1
            print(f"[atomic] replace retry {retries}", file=sys.stderr, flush=True)
        except Exception:
            pass

    try:
        os.close(fd)
        yield tmp
        _replace(tmp, target, log=log)
    except BaseException:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise
