"""Try one local hold. No tools, arguments or approvals come from the command line."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
import time

from fidetype.ghost.contract import StateEvent
from fidetype.ghost.io.firewall import Firewall, WINDOW
from fidetype.ghost.io.operator_prompt import terminal_confirm


def trial(confirm=None, *, clock=time.monotonic, wait=time.sleep):
    calls = []

    def generated(key, start):
        wait(WINDOW + .01)
        return StateEvent("error", .20, False, "none", ("eeg",), start, start + WINDOW,
                          clock(), "generated", "0",
                          {"call_id": key, "marker": "ai_action", "quality": "good"})

    gate = Firewall({"draft": ("undoable", calls.append)},
                    lambda name, arg: (name, arg) == ("draft", "sample"),
                    generated, clock=clock, confirm=confirm)
    result = gate.call("draft", "sample")
    if result.decision != "confirm" or calls != (["sample"] if result.confirmed else []):
        raise RuntimeError("unexpected demonstration outcome")
    return result.confirmed


def interactive_child():
    if sys.platform != "win32" or any(s is None or s.isatty()
                                     for s in (sys.stdin, sys.stdout, sys.stderr)):
        return 2
    import ctypes

    kernel = ctypes.windll.kernel32
    kernel.FreeConsole()
    if not kernel.AllocConsole():
        return 2
    return 0 if trial(terminal_confirm) else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--interactive", action="store_true", help="open a separate Windows console")
    mode.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.child:
        return interactive_child()
    print("Generated preview: draft(sample), undoable. Only an in-memory list can change.", flush=True)
    if not args.interactive:
        trial()
        print("Held. No operator connected. Zero invocations.")
        return 0
    if sys.platform != "win32":
        print("Requires a private Windows Console Host window.")
        return 2
    # On Windows even the NUL device can report isatty(). Use three private
    # pipes with no user input. The child reads approval only from CONIN$.
    try:
        status = subprocess.run(
            [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--child"],
            creationflags=subprocess.DETACHED_PROCESS, input=b"", capture_output=True,
            timeout=40, check=False,
        ).returncode
    except (OSError, subprocess.TimeoutExpired):
        status = 2
    print({0: "Approved. One simulated draft.", 1: "Held. No approval."}.get(
        status, "Could not complete the demonstration."))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
