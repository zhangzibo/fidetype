"""Read-only P13-24 attempt 002 diagnosis. Never admit a run or inspect trial files."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
HANDOFF = ROOT / "docs/archive/handoff-2026-12-08-to-2026-12-19.md"
RUNNER = "experiments/2026-12-16-es-rank/run.py"
MONITOR = "38913ad1618e09e37e2487ae5a0b695f065461454c1db816a3cfcb27c4f6bdda"


def require(ok):
    if not ok:
        raise ValueError("inconsistent attempt metadata")


def runner_status(raw, expected):
    require(isinstance(expected, str) and re.fullmatch("[0-9a-f]{64}", expected))
    if sha256(raw).hexdigest() == expected:
        return "exact"
    if sha256(raw.replace(b"\r\n", b"\n")).hexdigest() == expected:
        return "crlf-drift"
    return "other-drift"


def roster(value):
    match = re.fullmatch(r"\(([1-9]\d*), \(([1-9]\d*(?:, [1-9]\d*)*),?\)\)", value)
    require(match)
    ids = frozenset(map(int, match[2].split(", ")))
    require(all(pid <= 0xFFFFFFFF for pid in ids))
    require(len(ids) == int(match[1]) == match[2].count(", ") + 1)
    return ids


def check_stop(log, worker):
    # Accept only the observed stage sequence. An earlier terminal event
    # invalidates the diagnosis even if the last two lines look correct.
    events = [line.partition(" ")[2] for line in log.splitlines()]
    require(len(events) >= 6 and events[-2:] == [
        "owned job termination confirmed", "INCOMPLETE SystemExit None"])
    require(events[-3].startswith("cleanup members "))
    owned = roster(events[-3].removeprefix("cleanup members "))
    require(len(owned) == 3 and worker in owned)

    stream = iter(events[:-3])
    amount = r"[0-9]+(?:\.[0-9]+)?"
    for name in ("admission", "stage S"):
        match = re.fullmatch(rf"{name} free/required \(({amount}), ({amount})\)", next(stream, ""))
        require(match and float(match[1]) >= float(match[2]) > 0)
    match = re.fullmatch(r"owned launcher ([1-9][0-9]*)", next(stream, ""))
    require(match)
    launcher = int(match[1])
    require(launcher in owned and launcher != worker)
    event = next(stream, "")
    while event.startswith("members "):
        require({launcher} <= roster(event.removeprefix("members ")) <= owned)
        event = next(stream, "")
    prefix = f"verified worker {worker} "
    require(event.startswith(prefix) and roster(event[len(prefix):]) == owned)

    # The monitor briefly sampled extra helpers after worker verification.
    active = False
    for event in stream:
        if not active and event.startswith("members "):
            require(owned <= roster(event.removeprefix("members ")))
            continue
        match = re.fullmatch(rf"active {amount} required {amount} peak {amount} members (.+)", event)
        require(match and roster(match[1]) == owned)
        active = True
    require(active)


def inspect_attempt(bundle, runner):
    attempt = bundle / "002"
    stage = attempt / "S"
    claim = json.loads((attempt / "claim.json").read_bytes())
    raw = (bundle / "pins.json").read_bytes()
    require(claim["attempt"] == "002" and claim["pins"] == sha256(raw).hexdigest())
    pins = json.loads(raw)
    require(pins["wrapper"]["monitor.py"] == MONITOR)
    for name in ("monitor.py", "worker.py", "verify.py"):
        require(sha256((bundle / name).read_bytes()).hexdigest() == pins["wrapper"][name])
    require({p.name for p in attempt.iterdir()} == {"claim.json", "S"})
    require(not any((stage / k).exists() for k in (
        "failure.json", "checking", "returned.tmp", "returned", "ACK", "exit.json", "receipt.json")))
    worker = json.loads((stage / "worker.pid").read_bytes())
    admitted = json.loads((stage / "GO").read_bytes())
    require(type(worker) is int and 0 < worker <= 0xFFFFFFFF and type(admitted) is int and admitted == worker)
    log, = bundle.glob("monitor-002-*.log")
    require(log.with_suffix(".err").stat().st_size == 0)
    check_stop(log.read_text(encoding="utf-8"), worker)
    return dict(attempt="002", stage="S", termination="confirmed", cause="unresolved SystemExit",
                resource_stop_logged=False, worker_failure_record=False,
                runner_bytes=runner_status(runner.read_bytes(), pins["source"][RUNNER]),
                runner_modified_after_log=runner.stat().st_mtime_ns > log.stat().st_mtime_ns)


def main():
    try:
        require(len(sys.argv) == 1)
        # R-100 names the reviewed supervisor. Do not search other TEMP jobs.
        name, = set(re.findall(r"\$r=Join-Path \$env:TEMP '(p1324-supervisor\d+-[0-9a-f]{8})'",
                               HANDOFF.read_text(encoding="utf-8")))
        result = inspect_attempt(Path(os.environ["TEMP"]) / name, ROOT / RUNNER)
    except Exception:
        print("Attempt 002 metadata unavailable or inconsistent.", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["runner_bytes"] == "exact" else 1


if __name__ == "__main__":
    raise SystemExit(main())
