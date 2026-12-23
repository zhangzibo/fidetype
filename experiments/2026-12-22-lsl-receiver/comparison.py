"""Prospective single-manifest run. Requires the separate registration in plan.md."""

from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import inspect
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE))

import coalesce
import diagnose
import historical
import replay as original
from caller import Admission, _fresh_factory, paired
from parity import Fault, compare, identity, require
from fidetype.utils.atomic import write_text_atomic


OUTPUT = "2026-12-22-lsl-receiver-coalesced"
TOTALS = ("sent_frames", "sent_markers", "sent_heartbeats", "frames", "markers", "heartbeats",
          "samples", "frame_tail", "marker_tail", "frame_tail_times", "marker_tail_times",
          "frame_after", "marker_after", "frame_after_times", "marker_after_times", "polls",
          "budget", "drains", "coalesced", "send_ms", "poll_ms", "setup_send_ms",
          "frames_first_ms", "frames_last_ms", "markers_first_ms", "markers_last_ms")
COUNTERS = ("counts", "faults", "transport", "attribution")


def binding(frames):
    h = sha256(original.fingerprint(frames).encode())
    for p in [*sorted(HERE.rglob("*.py")), HERE / "plan.md", historical.SOURCE / "config.json",
              historical.SOURCE / "results/tune.json"]:
        h.update(sha256(p.relative_to(HERE.parent).as_posix().encode()).digest())
        h.update(sha256(p.read_bytes()).digest())
    for fn in (coalesce.checked_read, coalesce.collect, coalesce.bounded, diagnose.instrument,
               diagnose.observe, paired, compare):
        h.update(sha256(inspect.getsource(fn).encode()).digest())
        h.update(sha256(fn.__code__.co_code).digest())
    return h.hexdigest()


def checksum(state):
    return sha256(json.dumps(state, sort_keys=True, allow_nan=False).encode()).hexdigest()


def save(path, state, phase):
    state["phase"] = phase
    payload = dict(state, checksum=checksum(state))
    write_text_atomic(path, json.dumps(payload, allow_nan=False) + "\n", log=None)


def load(path):
    state = original.read_json(path.read_bytes())
    seal = state.pop("checksum")
    n = state["attempted"]
    require(checksum(state) == seal and state["output"] == OUTPUT
            and type(n) is int and 0 <= n <= original.N
            and state["phase"] == ("complete" if n == original.N else "ready"), "checkpoint")
    for field in COUNTERS:
        state[field] = Counter(state[field])
    counts = state["counts"]
    require(counts.keys() <= set(original.FIELDS)
            and all(type(v) is int and 0 <= v <= n for v in counts.values())
            and all(type(v) is int and v > 0 for v in state["faults"].values())
            and "isolation" not in state["faults"]
            and (state["faults"] or all(counts[k] == n for k in original.FIELDS)), "checkpoint")
    return state


class IsolationLatch:
    """Keep a failed gate visible across comparison and cleanup exception handling."""

    def __init__(self, guard):
        self.guard = guard
        self.failed = False

    def check(self):
        require(not self.failed, "isolation")
        try:
            self.guard.check()
        except Exception:
            self.failed = True
            raise

    def refresh(self):
        require(not self.failed, "isolation")
        self.guard.refresh()


def transport(events, network, guard, row):
    row["stage"] = "setup"
    try:
        wrapped, inlets = diagnose.instrument(coalesce.bounded(network, row), guard, row, False)
        start = diagnose.time.monotonic()
        rx = paired(events, wrapped)
    except Exception as exc:
        # instrument enters "send" only after every setup gate succeeds.
        # An unverified pair is terminal even if cleanup masks the cause.
        if row["stage"] == "setup" or (isinstance(exc, Fault) and exc.args in (("isolation",), ("binding",))):
            guard.failed = True
        raise
    try:
        row["setup_send_ms"] = diagnose.ms(start)
        require(rx.polls == 32 + (len(events) - 2) // 1024 and rx.timeout == .010, "poll_budget")
        diagnose.observe(rx, inlets, row)
        return rx
    except BaseException:
        rx.source.close()
        raise


def record(state, report, row):
    state["attempted"] += 1
    state["counts"].update(report.get("counts", {}))
    state["faults"].update(report["faults"])
    totals = state["transport"]
    why = state["attribution"]
    for key in TOTALS:
        if row.get(key) is not None:
            totals[key] += row[key]
            if not report["pass"]:
                why["failed_" + key] += row[key]
    for role in ("frame", "marker"):
        if row.get(role + "_tail") is not None:
            totals[role + "_tail_checks"] += 1
            if not report["pass"]:
                why["failed_" + role + "_tail_checks"] += 1
    if report["pass"]:
        return

    # Reasons can overlap. Do not hide a count failure if cleanup also failed.
    stage = "comparison" if report.get("counts", {}).get("completed") else row.get("stage", "before_transport")
    why[stage] += 1
    if "frames" not in row:
        return
    if row.get("exhausted") is False:
        why["incomplete"] += 1
    for role in ("frame", "marker"):
        delta = row[role + "s"] - row["sent_" + role + "s"]
        if delta:
            why[role + ("_short" if delta < 0 else "_extra")] += 1
        for suffix in ("_tail", "_after"):
            if row.get(role + suffix) or row.get(role + suffix + "_times"):
                why[role + suffix] += 1
    if row["heartbeats"]:
        why["heartbeat"] += 1
    if row["polls"] != row["budget"]:
        why["partial_budget"] += 1


def summary(state):
    require(state["phase"] == "complete" and state["attempted"] == original.N, "checkpoint")
    n, t = original.N, state["transport"]
    passed = (not state["faults"] and not state["attribution"]
              and all(state["counts"][k] == n for k in original.FIELDS)
              and t["sent_frames"] == t["frames"] > 0
              and t["sent_markers"] == t["markers"] == n
              and t["samples"] == t["frames"] + n and t["polls"] == t["budget"]
              and t["frame_tail_checks"] == t["marker_tail_checks"] == n
              and not any(t[k] for k in ("heartbeats", "sent_heartbeats", "frame_tail", "marker_tail",
                                         "frame_tail_times", "marker_tail_times")))
    return {"scope": "lsl_frames", "output": OUTPUT, "trials": n, "pass": passed,
            **{k: dict(state[k]) for k in COUNTERS}}


def execute(root, out, resume):
    path = out / "checkpoint.json"
    if resume:
        state = load(path)
    else:
        with path.open("x"):
            pass
        state = dict(output=OUTPUT, attempted=0, **{k: Counter() for k in COUNTERS})
    stage = "inventory"
    try:
        keys, frames, check = original.inventory(root / "derived/m4-06-real-replay")
        config = original.FrozenTrustConfig.load(original.CONFIG)
        require(config.config_id == original.CONFIG_ID, stage)
        bt, options = historical.historical()
        stage = "isolation"
        guard = IsolationLatch(original.Isolation())
        with ExitStack() as stack:
            network = stack.enter_context(original.local_lsl(guard))
            stage = "source_binding"
            digest = binding(frames)
            if resume:
                require(state["binding"] == digest, stage)
            state["binding"] = digest
            stage = "inputs"
            streams = list(historical.streams(bt, root))
            require(len(keys) == len(frames) == len(streams) == original.N
                    and tuple(identity(s.meta) for s in streams) == tuple(keys)
                    and original.manifest_digest(keys) == original.MANIFEST, stage)
            base = historical.resources(bt, root, options)
            admission = Admission(original.MANIFEST, original.CONFIG_ID, historical.DECODER, True, True)
            fresh = _fresh_factory(lambda: historical.fresh(base), admission)
            for index in range(state["attempted"], original.N):
                if (out / "pause").exists():
                    break
                if index % 8 == 0:
                    stage = "isolation"
                    save(path, state, "checking")
                    guard.refresh()
                stage = "inputs"
                events = original.dense(frames[index].read_bytes(), streams[index])
                row = {}
                stage = "attempt"
                save(path, state, "active")
                report = compare([keys[index]], [streams[index]], [events], config, fresh,
                                 lambda ev: transport(ev, network, guard, row), check_batch=check)
                if guard.failed:
                    # Replace only the generic fallback. Retain specific faults
                    # such as cleanup alongside the terminal isolation failure.
                    report["faults"].pop("transport", None)
                record(state, report, row)
                stage = "isolation"
                save(path, state, "checking")
                guard.check()
                stage = "comparison"
                require(config.config_id == original.CONFIG_ID and report.get("trials") == 1, stage)
                if state["attempted"] < original.N:
                    save(path, state, "ready")
                if state["attempted"] % 8 == 0:
                    diagnose.emit({"attempted": state["attempted"], "faults": sum(state["faults"].values())})
            stage = "isolation"
            save(path, state, "checking")
            guard.check()
            stack.close()
            stage = "source_binding"
            require(binding(frames) == digest, stage)
    except Exception:
        state["faults"][stage] += 1
        save(path, state, "blocked")
        raise
    if state["attempted"] < original.N:
        save(path, state, "ready")
        return None
    save(path, state, "complete")
    return summary(state)


def main(args):
    try:
        require(args in (["--run"], ["--resume"]) and
                all(os.getenv(k) == v for k, v in original.CPU.items()), "admission")
        root = Path(original.data_directory()).resolve()
        out = root / "derived" / OUTPUT
        require(not root.as_posix().startswith("//") and not root.is_relative_to(HERE.parents[1])
                and out.resolve() == out and not (out / "summary.json").exists(), "output")
        out.mkdir(parents=True, exist_ok=True)
        # Process lock releases automatically on exit, including an abrupt stop.
        with (out / "run.lock").open("a+b") as lock:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:  # In-memory tests only. Native admission requires Windows.
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            require(not (out / "summary.json").exists(), "output")
            result = execute(root, out, args == ["--resume"])
            if result is None:
                diagnose.emit({"paused": True})
                return 3
            write_text_atomic(out / "summary.json", json.dumps(result) + "\n", log=None)
            diagnose.emit(result)
            return 0 if result["pass"] else 1
    except Exception:
        diagnose.emit({"pass": False, "stopped": True})
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
