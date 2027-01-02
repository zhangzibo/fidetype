"""Recover the registered P13-24 runner in memory from local Git objects only."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
RUNNER = "experiments/2026-12-16-es-rank/run.py"
REGISTRATION = "b953087428b924ce872b0181b5cf7be58f32c837"
LAUNCH = "b4bbb45586e4952d8e0f8f88d6de966f873945a9"
BLOB = "086dc00a8ff9a7391110e65a8fa0a41eff7cce61"
# Measured from the registered Git blob. The private inventory is a separate gate.
SHA256 = "c752e811e6502a47642f34e09ec7c0288dc82442276c6dcfc66395677bbfb205"


def _git(*args):
    # Ignore inherited repository overrides and trace destinations. Never fetch
    # missing objects, follow replacement refs or apply checkout filters.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    return subprocess.check_output(
        ["git", "--no-replace-objects", "--no-lazy-fetch", "--no-optional-locks", *args],
        cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def recover() -> bytes:
    """Return exact source bytes or fail before releasing any source."""
    entry = f"100644 blob {BLOB}\t{RUNNER}\0".encode("ascii")
    for commit in (REGISTRATION, LAUNCH):
        if _git("ls-tree", "-z", commit, "--", RUNNER) != entry:
            raise ValueError("runner tree entry differs from registration")
    raw = _git("cat-file", "blob", BLOB)
    if sha256(raw).hexdigest() != SHA256:
        raise ValueError("runner bytes differ from registration")
    return raw


def main():
    if len(sys.argv) != 1:
        print("Usage: recover_runner.py", file=sys.stderr)
        return 2
    try:
        raw = recover()
    except (OSError, subprocess.CalledProcessError):
        print("Local Git evidence unavailable.", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(json.dumps(dict(git_match=True, blob=BLOB, bytes=len(raw),
                          sha256=sha256(raw).hexdigest(), inventory_checked=False)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
