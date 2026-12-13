"""Read a soak checkpoint and, optionally, check its recorded controller identity."""

import argparse
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys


def controller(pid):
    """Return the observed birth token, 'absent', or 'unknown'. Query only one PID."""
    if sys.platform == "win32":
        # A missing process and a denied StartTime read must have different outcomes.
        command = (
            "$ErrorActionPreference='Stop'; try { $p=Get-Process -Id " + str(pid) +
            "; $p.StartTime.ToUniversalTime().ToFileTimeUtc() } catch {"
            " if ($_.FullyQualifiedErrorId -like 'NoProcessFoundForGivenId,*') { 'absent' }"
            " else { 'unknown' } }"
        )
        result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                capture_output=True, text=True, timeout=8)
        token = result.stdout.strip()
        if result.returncode == 0 and token.isascii() and token.isdecimal():
            return "windows-" + token
        return "absent" if result.returncode == 0 and token == "absent" else "unknown"
    if sys.platform.startswith("linux"):
        # Signal zero checks existence only. A hidden /proc entry alone cannot prove absence.
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return "absent"
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[-1].split()
        if fields[0] in ("Z", "X"):
            return "absent"
        return f"linux-{boot}-{int(fields[19])}"
    return "unknown"


def schedule_for_checkpoint(state):
    mode, status, epoch = state["mode"], state["status"], state["epoch"]
    total = {"registered": 8640, "smoke": 6}[mode]
    if type(epoch) is not int or epoch < 1:
        raise ValueError("invalid checkpoint epoch")
    revision = state["revision"]
    if mode == "registered" and not (isinstance(revision, str) and re.fullmatch(r"[0-9a-f]{40}", revision)):
        raise ValueError("invalid registration revision")
    completed = state["completed"]
    if type(completed) is not int or not 0 <= completed <= total:
        raise ValueError("invalid pair count")
    counters = [state["source_resumes"], state["client_resumes"]]
    if completed or "lsl_resumes" in state:
        counters.append(state["lsl_resumes"])
    if any(type(count) is not int or count < 0 for count in counters):
        raise ValueError("invalid resume count")
    if status in ("running", "failed") or (status == "paused" and completed < total):
        return total
    if completed == total:
        if mode == "smoke" and status == "smoke-complete":
            return total
        if mode == "registered" and status == ("pass" if epoch == 1 else "incomplete"):
            return total
    raise ValueError("status inconsistent with mode, epoch or progress")


def inspect(root, *, pid=None, epoch=None, revision=None, birth=None, probe=controller):
    checkpoint = root / "state.json"
    snapshot = checkpoint.read_bytes()
    state = json.loads(snapshot)
    total = schedule_for_checkpoint(state)
    current = state["epoch"]
    report = {key: state.get(key) for key in (
        "mode", "revision", "epoch", "completed", "source_resumes", "client_resumes", "lsl_resumes")}
    report["checkpoint_status"] = state["status"]
    report["scheduled_pairs"] = total
    report["uninterrupted_result"] = "ineligible-resumed" if current > 1 else "not-assessed"
    observed = "unknown"
    if (pid is not None and 0 < pid <= 2**31-1 and epoch == current
            and revision == state["revision"] and revision is not None):
        try:
            actual = probe(pid)
        except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
            actual = "unknown"
        if actual == "absent":
            observed = "absent"
        elif birth and actual != "unknown":
            token_format = (r"windows-[1-9][0-9]*" if actual.startswith("windows-") else
                            r"linux-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}-[0-9]+")
            if re.fullmatch(token_format, actual) and re.fullmatch(token_format, birth):
                observed = "alive" if actual == birth else "pid-reused"
    report["controller_observation"] = observed
    report["running_checkpoint_observation"] = (
        "interrupted" if state["status"] == "running" and observed in ("absent", "pid-reused")
        else "controller-present" if state["status"] == "running" and observed == "alive"
        else "undetermined" if state["status"] == "running" else "not-running-checkpoint")
    try:
        summary = json.loads((root / f"epoch-{current}" / "summary.json").read_bytes())
        peak = summary.get("peak_mib") if isinstance(summary, dict) else None
    except (OSError, ValueError):
        peak = None
    report["epoch_peak_mib"] = peak if type(peak) in (int, float) and math.isfinite(peak) and peak > 0 else None
    if checkpoint.read_bytes() != snapshot:
        raise ValueError("checkpoint changed during inspection")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--controller-pid", type=int, dest="pid")
    parser.add_argument("--epoch", type=int)
    parser.add_argument("--revision")
    parser.add_argument("--birth", help="exact birth token recorded independently at launch")
    args = parser.parse_args(argv)
    try:
        report = inspect(**vars(args))
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        parser.exit(1, "Checkpoint unreadable, invalid or changed. Repeat the check.\n")
    print(json.dumps(report, allow_nan=False))


if __name__ == "__main__":
    main()
