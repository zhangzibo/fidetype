"""Build an unapproved queue job, or serve that exact job inside its Windows supervisor."""
import argparse
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "tools/amd_measure"
STATE = Path.home() / "bci-data/derived/gpu-queue"
QUEUE = "tools/gpu_queue/queue.json"
SUPERVISOR = "tools/gpu_queue/gpu_queue.py"
SMOKE = "p2-18-30dec26a"  # Verified gfx1101 fallback, b224c9a5.
LIMIT = 55 * 60
TINY_ID = "amd-tiny-v1"
TINY_LIMIT = 300
KINDS = {"graph": "hip_graph_probe", "bf16": "bf16_probe"}
COMMON = [
    "tools/amd_measure/" + name for name in ("plan.md", "job.py", "worker.py", "inputs.py")
] + [
    "experiments/2026-11-28-training-speed-bench/" + name for name in ("bench.py", "config.json", "fused_gru.py")
] + [
    "experiments/2026-11-15-m4-13-long-train/" + name for name in ("config.json", "train.py", "t15.py")
] + [
    SUPERVISOR, "tools/gpu_queue/windows_job.py", "tools/gpu_queue/watchdog_resume.py",
    "tools/session/claims.py", "src/fidetype/decoders/lookahead_gru.py",
    "src/fidetype/utils/atomic.py", "src/fidetype/adapters/b2t25.py",
]


def require(ok):
    if not ok:
        raise ValueError("AMD probe admission failed")


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def sources(kind):
    if kind == "tiny":
        return [
            "tools/amd_measure/" + name for name in ("recovery.md", "job.py", "worker.py", "tiny_gru.py")
        ] + [
            "experiments/2026-11-28-training-speed-bench/config.json",
            "tools/hip_graph_probe/probe.py", QUEUE, SUPERVISOR, "tools/gpu_queue/windows_job.py",
            "tools/gpu_queue/watchdog_resume.py", "tools/session/claims.py",
        ]
    return COMMON + [f"tools/{KINDS[kind]}/{name}" for name in ("probe.py", "README.md")]


def manifest(kind, snapshot):
    code = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in sources(kind)}
    if kind == "tiny":
        require(snapshot is None)
        return digest(dict(recipe=TINY_ID, code=code, device="gfx1101",
                           torch="2.9.1+rocm7.2.1", timeout=TINY_LIMIT))
    return digest(dict(recipe="amd-v1", kind=kind, code=code, train=snapshot, device="gfx1101",
                       torch="2.9.1+rocm7.2.1", timeout=LIMIT))


def job(kind, pin):
    require(re.fullmatch("[0-9a-f]{64}", pin))
    name = TINY_ID if kind == "tiny" else f"amd-{kind}-{pin[:12]}"
    timeout = TINY_LIMIT if kind == "tiny" else LIMIT
    base = "~/bci-data/derived/" + name
    return dict(id=name, approved=False, auto_restart=False, mode="foreground", timeout_s=timeout,
                command=[str(ROOT / ".venv/Scripts/python.exe"), "-I", "-B", "tools/amd_measure/job.py",
                         "supervised", kind, pin], cwd=".", log=base + ".log", pause_file=base + ".stop",
                done_marker=base + "/DONE", output_dir=base, gate_files=sources(kind))


def in_job():
    flag = ctypes.c_int()
    return bool(ctypes.windll.kernel32.IsProcessInJob(ctypes.c_void_p(-1), None, ctypes.byref(flag))
                and flag.value)


def parent_pid(pid):
    """Read only the parent PID of the queue's Windows process."""
    from ctypes import wintypes as w

    class Entry(ctypes.Structure):
        _fields_ = [
            ("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD),
            ("heap", ctypes.c_size_t), ("module", w.DWORD), ("threads", w.DWORD),
            ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD),
            ("exe", w.WCHAR * 260),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    snapshot = kernel.CreateToolhelp32Snapshot
    snapshot.restype = w.HANDLE
    handle = snapshot(2, 0)  # TH32CS_SNAPPROCESS
    require(handle and handle != ctypes.c_void_p(-1).value)
    item = Entry()
    item.size = ctypes.sizeof(item)
    try:
        read = kernel.Process32FirstW
        while read(w.HANDLE(handle), ctypes.byref(item)):
            if item.pid == pid:
                return item.parent
            read = kernel.Process32NextW
    finally:
        kernel.CloseHandle(w.HANDLE(handle))
    raise ValueError("missing queue process")


def ownership(q, expected, state, spec, sup):
    current = state["current"]
    require(current["id"] == expected["id"] and state["jobs"][expected["id"]]["attempts"] == 1)
    previous = state["jobs"].get(SMOKE)
    require(isinstance(previous, dict) and previous.get("status") == "done")
    require(type(previous.get("attempts")) is int and previous["attempts"] == 1)
    require(type(previous.get("last_exit")) is int and previous["last_exit"] == 0)
    # Either Python entry point may run through a Windows venv redirector.
    # The queue records the launcher, sup.json the actual supervisor.
    launcher = current["supervisor_pid"]
    start = current["supervisor_ident"]
    require(start and q.is_alive(launcher, start))
    actual = q.proc_identity(sup["pid"])
    require(actual and (sup["pid"] == launcher or parent_pid(sup["pid"]) == launcher))
    require(sup["job_pid"] in (os.getpid(), os.getppid()) and sup["job_ident"]
            and q.is_alive(sup["job_pid"], sup["job_ident"]))
    require(start <= actual <= sup["job_ident"] and parent_pid(sup["job_pid"]) == sup["pid"])
    require(q.is_alive(sup["pid"], actual) and q.is_alive(launcher, start))
    for field in ("id", "command", "timeout_s", "mode"):
        require(spec[field] == expected[field])
    require(Path(spec["state_dir"]) == STATE and Path(spec["cwd"]) == ROOT)
    for key in ("output_dir", "pause_file", "log"):
        require(Path(spec[key]) == Path(expected[key]).expanduser())


LOCAL_QUEUE = STATE.parent / "amd-measure" / "queue.json"


def probe_queue(q, public, expected, state):
    """Bind each dispatch to its exact insertion and all existing queue restrictions."""
    require(q.git_committed(ROOT, QUEUE)[0])
    jobs = public["jobs"]
    require(jobs[-1]["id"] == "p15-62" and jobs[-1]["approved"] is False)
    require(all(state["jobs"].get(row["id"], {}).get("status") == "done" for row in jobs[:-1]))
    deferred = state["jobs"].get("p15-62", {})
    require(deferred.get("status", "pending") == "pending")
    require(type(deferred.get("attempts", 0)) is int and deferred.get("attempts", 0) == 0)
    local = q.read_json(LOCAL_QUEUE)
    require(not q.validate_queue(local))
    pair = local["jobs"][-3:-1]
    require(len(pair) == 2)
    checked = []
    for kind, row in zip(("graph", "bf16"), pair):
        proposal = job(kind, row["command"][-1])
        checked.append(dict(proposal, approved=proposal == expected))
    if expected["id"] == TINY_ID:
        # The private benchmark queue remains byte-for-byte untouched. Require
        # both disabled entries and the original interruption, never a retry.
        require(expected == job("tiny", manifest("tiny", None)))
        require(digest(local) == digest(dict(public, jobs=jobs[:-1] + checked + jobs[-1:])))
        graph, bf16 = (row["id"] for row in checked)
        previous = state["jobs"].get(graph, {})
        require(previous.get("status") == "failed" and previous["last_exit"] is None)
        require(type(previous.get("attempts")) is int and previous["attempts"] == 1)
        require(bf16 not in state["jobs"])
        require(all(not k.startswith("amd-") or k in (graph, TINY_ID) for k in state["jobs"]))
        diagnostic = q.read_json(queue_path(expected))
        require(not q.validate_queue(diagnostic))
        rows = jobs[:-1] + [dict(expected, approved=True)] + checked + jobs[-1:]
        require(digest(diagnostic) == digest(dict(public, jobs=rows)))
        return diagnostic
    require(sum(x["approved"] for x in checked) == 1)
    # Include every PID guard, resource, predecessor and unapproved successor.
    require(digest(local) == digest(dict(public, jobs=jobs[:-1] + checked + jobs[-1:])))
    # A different source pin must never give an interrupted probe a new attempt.
    for name in state["jobs"]:
        if name.startswith(("amd-graph-", "amd-bf16-")):
            require(name in {x["id"] for x in checked})
    if checked[0]["approved"]:
        require(checked[1]["id"] not in state["jobs"])
    if checked[1]["approved"]:
        first = state["jobs"].get(checked[0]["id"], {})
        require(first.get("status") == "done" and type(first["last_exit"]) is int and first["last_exit"] == 0)
        require(type(first["attempts"]) is int and first["attempts"] == 1)
        require(Path(checked[0]["done_marker"]).expanduser().is_file())
    return local


def dispatch_receipt(q, config, current, pid):
    launcher = current["supervisor_pid"]
    started = current["supervisor_ident"]
    require(started and q.is_alive(launcher, started) and parent_pid(launcher) == pid)
    identity = q.proc_identity(pid)
    require(identity and identity <= started and q.is_alive(pid, identity))
    return dict(queue=digest(config), supervisor=launcher, started=started,
                run=current["run_dir"], operator=pid, identity=identity)


def queue_path(expected):
    return LOCAL_QUEUE.with_name("tiny.json") if expected["id"] == TINY_ID else LOCAL_QUEUE


def diagnostic_ram(q, cfg):
    free, total = checked_ram(q.PROBE.ram_gb())  # GiB, unlike the decimal CPU claim
    require(free >= max(16., q.ram_floor(cfg, total, "start"), q.ram_floor(cfg, total, "watch")))


def reconcile_tiny(runner, original):
    """Called under the tick lock. Watchdog samples can change during a run."""
    runner.state = runner.load_state()
    current = runner.state.get("current")
    if current:
        identity = ("id", "run_dir", "supervisor_pid", "supervisor_ident", "started")
        require(original["id"] == TINY_ID and all(current[k] == original[k] for k in identity))
        runner.check_current(act=True)
    finished = runner.state["jobs"][TINY_ID]
    require(finished["status"] == "done" and finished["attempts"] == 1)
    require(type(finished["last_exit"]) is int and finished["last_exit"] == 0)


def dispatch(q, expected):
    """Use the stock tick and keep its Windows launcher alive through supervised exit."""
    require(os.name == "nt" and Path.cwd() == ROOT)
    require(not any(k in os.environ for k in ("FIDETYPE_GPU_QUEUE_STATE", "FIDETYPE_CLAIMS")))
    receipt = LOCAL_QUEUE.with_name(expected["id"] + ".dispatch")
    require(not receipt.exists() and not receipt.with_suffix(".dispatch.pending").exists())
    public = q.read_json(ROOT / QUEUE)
    require(not q.validate_queue(public))

    tiny = expected["id"] == TINY_ID

    class OnlyExpected(q.Runner):
        def start(self, row):
            # Additional veto under the stock tick lock, after its admission checks.
            require(row == dict(expected, approved=True))
            require(row["id"] not in self.state["jobs"])
            require(digest(self.queue) == digest(probe_queue(q, public, expected, self.state)))
            require(not any((STATE / "runs").glob("amd-" + row["command"][-2] + "-*")))
            require(not any(Path(row[k]).expanduser().exists() for k in ("output_dir", "log", "pause_file")))
            # Do not consume the attempt if memory is already below the claim threshold.
            free, total = checked_ram(runpy.run_path(str(ROOT / "tools/session/claims.py"))["ram_gb"]())
            require(free >= max(8., total * .25) + 4)
            if tiny:
                diagnostic_ram(q, self.res)
            super().start(row)

    runner = OnlyExpected(queue_path(expected), STATE, probe=CheckedProbe(q.PROBE))
    require(not runner.state.get("current") and expected["id"] not in runner.state["jobs"])
    require(digest(runner.queue) == digest(probe_queue(q, public, expected, runner.state)))
    if tiny:
        diagnostic_ram(q, runner.res)
    require(runner.tick() == 0)
    cur = runner.state.get("current")
    require(cur and cur["id"] == expected["id"])
    proof = dispatch_receipt(q, runner.queue, cur, os.getpid())
    staged = receipt.with_suffix(".dispatch.pending")
    with staged.open("x", encoding="utf-8") as f:
        json.dump(proof, f)
    staged.rename(receipt)
    deadline = time.monotonic() + expected["timeout_s"] + 45
    while q.is_alive(cur["supervisor_pid"], cur["supervisor_ident"]):
        require(time.monotonic() < deadline)
        time.sleep(0.5)
    if tiny:
        # Reconcile just this exit under the shared lock. Never advance to a
        # following entry, including on a missing or unsuccessful receipt.
        lock = STATE / "tick.lock"
        require(q.take_lock(lock))
        try:
            reconcile_tiny(runner, cur)
        finally:
            lock.unlink(missing_ok=True)
    result = q.read_json(Path(cur["run_dir"]) / "exit.json")
    require(result["source"] == "process" and type(result["code"]) is int and result["code"] == 0)
    require(Path(expected["done_marker"]).expanduser().is_file())
    return 0


def admitted(q, expected):
    require(os.name == "nt" and in_job() and Path.cwd() == ROOT)
    require(not any(k in os.environ for k in ("FIDETYPE_GPU_QUEUE_STATE", "FIDETYPE_CLAIMS")))
    config = q.read_json(ROOT / QUEUE)
    require(not q.validate_queue(config))
    cfg = q.resources_cfg(config)
    for key in ("start_ram_floor_gb", "start_ram_floor_frac", "watch_ram_floor_gb", "watch_ram_floor_frac",
                "start_out_disk_floor_gb", "start_system_disk_floor_gb", "watch_out_disk_floor_gb",
                "watch_system_disk_floor_gb"):
        require(cfg[key] >= q.DEFAULT_RESOURCES[key])
    # The supervisor and runner publish their process identities after spawn.
    for _ in range(100):
        state = q.read_json(STATE / "state.json")
        cur = state.get("current")
        if cur and cur["id"] == expected["id"] and not (STATE / "state.json.pending").exists():
            run = Path(cur["run_dir"])
            require(run.parent == STATE / "runs" and run.name.startswith(expected["id"] + "-"))
            sup = q.read_json(run / "sup.json", {})
            receipt = LOCAL_QUEUE.with_name(expected["id"] + ".dispatch")
            if "job_pid" in sup and receipt.is_file():
                spec = q.read_json(run / "job.json")
                ownership(q, expected, state, spec, sup)
                approved = probe_queue(q, config, expected, state)
                require([x for x in approved["jobs"] if x["id"] == expected["id"]] == [dict(expected, approved=True)])
                require(spec["resources"] == cfg)
                proof = q.read_json(receipt)
                require(proof == dispatch_receipt(q, approved, cur, proof["operator"]))
                return cfg
        time.sleep(0.1)
    raise ValueError("missing queue receipt")


def claim(*args):
    result = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools/session/claims.py"), *args],
                            capture_output=True, text=True, timeout=40, check=True)
    return result.stdout.strip()


def checked_ram(reading):
    free, total = reading
    require(all(type(v) in (int, float) and math.isfinite(v) for v in (free, total)))
    require(0 <= free <= total and total > 0)
    return free, total


class CheckedProbe:
    """Pass the stock probe through with the same RAM validation at both start gates."""

    def __init__(self, probe):
        self.probe = probe

    def disk_free_gb(self, path):
        return self.probe.disk_free_gb(path)

    def ram_gb(self):
        try:
            return checked_ram(self.probe.ram_gb())
        except Exception:
            # The stock admission check treats an unreadable sample as a refusal.
            return None


def memory_stop_reason(q, cfg):
    """Check host headroom on each child poll, independently of the slow queue watchdog."""
    try:
        free, total = checked_ram(q.PROBE.ram_gb())
        floor = max(8.0, total / 4, q.ram_floor(cfg, total, "start"), q.ram_floor(cfg, total, "watch"))
        if free < floor:
            return f"available host RAM {free:.2f} GiB below {floor:.2f} GiB"
    except Exception:
        return "RAM reading unavailable"
    return None


def supervise(q, kind, pin, snapshot, run):
    started = time.monotonic()
    item = job(kind, pin)
    cfg = admitted(q, item)
    out = Path(item["output_dir"]).expanduser()
    stop = Path(item["pause_file"]).expanduser()

    memory_stop = None

    def remaining():
        nonlocal memory_stop
        if memory_stop or stop.exists() or (out / "stop").exists():
            return 0.0
        memory_stop = memory_stop_reason(q, cfg)
        if memory_stop:
            # Return immediately. The worker drains its Windows Job before we log.
            return 0.0
        return max(0.0, item["timeout_s"] - 10 - (time.monotonic() - started))

    require(remaining() > 0 and not out.exists())
    require(not q.check_start_resources(cfg, out.parent, CheckedProbe(q.PROBE), extra_dirs=[STATE]))
    if kind == "tiny":
        diagnostic_ram(q, cfg)
    reservation = claim("cpu", "--owner", "codex", "--threads", "4", "--hours", "1",
                        "--ram-gb", "4", "--pid", str(os.getpid()), "--note", item["id"])
    require(re.fullmatch("[a-f0-9]{8}", reservation))
    try:
        require(manifest(kind, snapshot()) == pin and remaining() > 0)
        out.mkdir()
        with (out / "manifest.sha256").open("x", encoding="ascii") as file:
            file.write(pin)
        if kind == "tiny":
            diagnostic_ram(q, cfg)
        if run(kind, out, pin, remaining) is not True:
            return 5
        require(remaining() > 0 and manifest(kind, snapshot()) == pin and remaining() > 0)
    finally:
        claim("release", reservation, "--owner", "codex")
        if memory_stop:
            print(f"AMD probe stopped: {memory_stop}", file=sys.stderr, flush=True)
    require(remaining() > 0)
    (out / "DONE").touch(exist_ok=False)
    return 0


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("mode", choices=("draft", "supervised", "dispatch"))
    parser.add_argument("kind", choices=(*KINDS, "tiny"))
    parser.add_argument("pin", nargs="?")
    args = parser.parse_args()
    try:
        require(sys.flags.isolated and sys.dont_write_bytecode)
        for key in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
            os.environ[key] = "-1"
        for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
            os.environ[key] = "1"
        sys.path.insert(0, str(HERE))
        if args.kind == "tiny":
            def snapshot():
                return None
        else:
            from inputs import snapshot
        q = SimpleNamespace(**runpy.run_path(str(ROOT / SUPERVISOR)))
        if args.mode == "draft":
            require(args.pin is None)
            data = snapshot()
            row = job(args.kind, manifest(args.kind, data))
            require(not q.validate_queue(dict(jobs=[row])))
            print(json.dumps(dict(train=data, job=row), allow_nan=False))
            return 0
        if args.mode == "dispatch":
            return dispatch(q, job(args.kind, args.pin))
        if args.kind == "tiny":
            from worker import run_tiny as run
        else:
            from worker import run
        return supervise(q, args.kind, args.pin, snapshot, run)
    except Exception:
        print("AMD probe refused or incomplete. Check queue and reservation status.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
