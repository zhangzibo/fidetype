"""Import-only CPU supervisor for one admitted AMD measurement. See plan.md.

run(kind, out, manifest, seconds_left) requires a fresh private out directory,
a verified SHA-256 and the queue's live budget callback. The queue's bounded
foreground Job owns the hard deadline. No child has a receipt path or a CLI.
"""

from contextlib import ExitStack, contextmanager
from hashlib import sha256
import importlib.util
import json
import math
import mmap
import os
from pathlib import Path
import re
import struct
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
ROCM = Path("C:/venvs/fidetype-rocm/Scripts/python.exe")
TORCH_BUILD = "2.9.1+rocm7.2.1"
ARCH = "gfx1101"
BENCH = ROOT / "experiments/2026-11-28-training-speed-bench/bench.py"
THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
MASKS = ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")
PHASES = {"graph": ("graph",), "bf16": ("controls", "candidate")}
SIZE = 131072
CHANNEL = "_FIDETYPE_AMD_CHANNEL"


class UnsupportedDevice(Exception):
    pass


class Stopped(Exception):
    pass


def _require(ok):
    if not ok:
        raise ValueError("invalid worker state")


def _load(path):
    spec = importlib.util.spec_from_file_location("amd_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _job(interpreter):
    # Fail closed outside bounded supervision. The innermost Job must kill its
    # entire tree on close, including any Windows venv redirector descendants.
    _require(os.name == "nt" and sys.flags.isolated and sys.dont_write_bytecode)
    _require(Path(sys.executable) == interpreter)
    job = _load(ROOT / "tools/gpu_queue/windows_job.py")
    limits = job.ExtendedLimits()
    job.checked(job.query_info(None, 9, job.c.byref(limits), job.c.sizeof(limits), None))
    _require(limits.basic.flags & 0x2000)
    return job


# Upper bound on job-accounted commit per phase, rounded down to a page.
# This does not cap driver allocations or replace physical RAM monitoring.
COMMIT_LIMIT = (4_000_000_000 // mmap.PAGESIZE) * mmap.PAGESIZE
JOB_MEMORY = 0x200  # JOB_OBJECT_LIMIT_JOB_MEMORY


def _limit_commit(job):
    # The existing outer Job owns kill-on-close and drains the entire tree.
    # Nest a separate Job on the actual interpreter, including future children.
    c, w = job.c, job.w
    current = job.api("GetCurrentProcess", w.HANDLE)()
    assign = job.api("AssignProcessToJobObject", w.BOOL, w.HANDLE, w.HANDLE)
    contains = job.api("IsProcessInJob", w.BOOL, w.HANDLE, w.HANDLE, c.POINTER(w.BOOL))
    handle = job.checked(job.create_job(None, None))
    try:
        limits = job.ExtendedLimits()
        limits.basic.flags = JOB_MEMORY
        limits.memory_limits[1] = COMMIT_LIMIT  # JobMemoryLimit, not ProcessMemoryLimit
        job.checked(job.set_info(handle, 9, c.byref(limits), c.sizeof(limits)))
        job.checked(assign(handle, current))
        member = w.BOOL()
        job.checked(contains(current, handle, c.byref(member)))
        _require(member.value)
        actual = job.ExtendedLimits()
        job.checked(job.query_info(handle, 9, c.byref(actual), c.sizeof(actual), None))
        _require(actual.basic.flags == JOB_MEMORY and actual.memory_limits[1] == COMMIT_LIMIT)
    finally:
        # No kill-on-close on this inner Job. Membership keeps its limits alive.
        job.checked(job.close(handle))


def _encode(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode("ascii")


def _decode(raw):
    value = json.loads(raw)
    _require(isinstance(value, dict) and _encode(value) == raw)
    return value


# The queue's nested Job launcher supplies null stdin and a single log handle.
# Use a per-child pagefile mapping instead of a log or disk for the private
# exchange. Single writer per turn. Publish the state byte last.
def _post(channel, state, raw):
    _require(0 < len(raw) <= SIZE - 16)
    channel[16:16 + len(raw)] = raw
    channel[8:16] = struct.pack("<Q", len(raw))
    channel[:1] = state


def _read(channel, state):
    _require(channel[:1] == state)
    n, = struct.unpack("<Q", channel[8:16])
    _require(0 < n <= SIZE - 16)
    return channel[16:16 + n]


TINY_STAGES = ("setup", "import", "device", "eager", "capture", "replay", "comparison")


def _tiny_folder(manifest):
    # Never take a path from the exchange. Only the isolated synthetic job
    # may publish stage markers, under its single-use private directory.
    root = Path.home() / "bci-data/derived/amd-tiny-v1"
    _require(not root.is_symlink() and not root.is_junction())
    _require((root / "manifest.sha256").read_bytes() == manifest.encode("ascii"))
    folder = root / "worker"
    _require(folder.is_dir() and not folder.is_symlink() and not folder.is_junction())
    return folder


def _tiny(request, remaining):
    folder = _tiny_folder(request["manifest"])
    completed = []

    @contextmanager
    def stage(name):
        _require(name == TINY_STAGES[len(completed)] and _positive(remaining()))
        _save(folder / (name + ".start"), name.encode("ascii"))
        yield
        _save(folder / (name + ".end"), name.encode("ascii"))
        completed.append(name)
        _require(_positive(remaining()))

    with stage("setup"):
        probe = _load(ROOT / "tools/amd_measure/tiny_gru.py")
    _require(probe.run(stage) is True and tuple(completed) == TINY_STAGES)
    return _encode(dict(request, status="complete"))


def run_tiny(kind, out, manifest, seconds_left):
    """One isolated generated diagnostic, never a graph benchmark receipt."""
    _require(kind == "tiny" and re.fullmatch("[a-f0-9]{64}", manifest))
    _require(all(os.environ.get(k) == "-1" for k in MASKS))
    _require(all(os.environ.get(k) == "1" for k in THREADS))
    job = _job(ROOT / ".venv/Scripts/python.exe")
    folder = out / "worker"
    folder.mkdir()
    _require(folder == _tiny_folder(manifest))

    def remaining():
        value = seconds_left()
        if not _positive(value):
            raise Stopped
        return value

    request = dict(phase="tiny", manifest=manifest)
    raw = _exchange(job, request, remaining)
    _require(_decode(raw) == dict(request, status="complete"))
    for name in TINY_STAGES:
        for suffix in (".start", ".end"):
            _require((folder / (name + suffix)).read_bytes() == name.encode("ascii"))
    remaining()
    _save(folder / "result.json", raw)
    return True


def _perform(request, remaining):
    phase, manifest = request["phase"], request["manifest"]
    _require(re.fullmatch("[a-f0-9]{64}", manifest))
    if phase == "tiny":
        return _tiny(request, remaining)
    _require(phase in ("graph", "controls", "candidate"))
    if phase == "graph":
        probe = _load(ROOT / "tools/hip_graph_probe/probe.py")
        report = probe.run_queued(lambda: remaining() > 0)
        return _encode(dict(report, manifest=manifest, phase=phase, pid=os.getpid()))

    probe = _load(ROOT / "tools/bf16_probe/probe.py")
    kwargs = {}
    if phase == "candidate":
        raw = request["controls"].encode("ascii")
        _require(sha256(raw).hexdigest() == request["digest"])
        kwargs.update(controls=raw, controls_sha256=request["digest"])
    bench = _load(BENCH)
    torch = bench.torch
    verified = False

    def device_error():
        return _encode(dict(status="error", phase=phase, pid=os.getpid(), operation="device",
                            setup=dict(probe="P2-22-v1", manifest=manifest)))

    if sys.platform != "win32" or str(torch.__version__) != TORCH_BUILD or not torch.version.hip:
        return device_error()

    def budget():
        # Device discovery initializes HIP. run_phase checks for a fresh
        # interpreter before its first budget request, ahead of all loading.
        nonlocal verified
        left = remaining()
        if verified or not _positive(left):
            return left
        cuda = torch.cuda
        if not cuda.is_available():
            raise UnsupportedDevice
        index = cuda.current_device()
        props = cuda.get_device_properties(index)
        name = getattr(props, "gcnArchName", None)
        if index != 0 or not isinstance(name, str) or name.partition(":")[0] != ARCH:
            raise UnsupportedDevice
        verified = True
        return remaining()  # Discovery may have consumed the budget.

    try:
        raw = probe.run_phase(bench, phase, manifest_sha256=manifest, seconds_left=budget, **kwargs)
    except UnsupportedDevice:
        return device_error()
    return raw if verified else device_error()


def _child():
    # Called only by the private interpreter bootstrap. No fall-through to a
    # device import without an initial request AND a live parent response.
    job = _job(ROCM)
    tag = os.environ.pop(CHANNEL)
    with mmap.mmap(-1, SIZE, tagname=tag) as channel:
        request = _decode(_read(channel, b"I"))

        def remaining():
            channel[:1] = b"?"
            while channel[:1] == b"?":
                time.sleep(0.01)
            _require(channel[:1] == b"A")
            seconds, = struct.unpack("<d", channel[8:16])
            _require(math.isfinite(seconds) and seconds > 0)
            return seconds

        _limit_commit(job)
        remaining()
        for key in ("ROCR_VISIBLE_DEVICES", "GPU_DEVICE_ORDINAL", "HSA_OVERRIDE_GFX_VERSION"):
            os.environ.pop(key, None)
        os.environ["MIOPEN_FIND_MODE"] = "FAST"
        os.environ.update(dict.fromkeys(MASKS, "0"))
        os.environ.update(dict.fromkeys(THREADS, "4"))
        _post(channel, b"R", _perform(request, remaining))


@contextmanager
def _launch(job, tag):
    code = "import runpy;runpy.run_path('tools/amd_measure/worker.py')['_child']()"
    command = [str(ROCM), "-I", "-B", "-c", code]
    # A separate nested Job per phase is essential. Killing only the venv
    # executable may leave its interpreter alive. launch drains on every exit.
    with open(os.devnull, "wb") as sink, ExitStack() as lifetime:
        # The single-threaded parent supplies the mapping name at creation
        # only. Keep it out of command lines and any subsequent child.
        _require(CHANNEL not in os.environ)
        os.environ[CHANNEL] = tag
        try:
            proc = lifetime.enter_context(job.launch(command, str(ROOT), sink))
        finally:
            del os.environ[CHANNEL]
        yield proc


def _exchange(job, request, remaining):
    tag = "Local\\amd-" + uuid.uuid4().hex
    with mmap.mmap(-1, SIZE, tagname=tag) as channel:
        _require(channel[:1] == b"\0")
        _post(channel, b"I", _encode(request))
        remaining()
        with _launch(job, tag) as proc:
            admitted = False
            while True:
                code = proc.poll()
                if code is not None:
                    _require(code == 0 and admitted)
                    return _read(channel, b"R")
                seconds = remaining()
                if channel[:1] == b"?":
                    channel[8:16] = struct.pack("<d", seconds)
                    channel[:1] = b"A"
                    admitted = True
                time.sleep(min(0.1, seconds))


def _save(path, raw):
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _positive(value):
    return _finite(value) and value > 0


def _done(row, n):
    losses = row["losses"]
    return (row["status"] == "done" and row["nonfinite"] == 0 and row["steps"] == n
            and isinstance(losses, list) and len(losses) == n and all(map(_finite, losses))
            and _positive(row["s_per_step_median"]) and _positive(row["peak_mem_gb"]))


def _accepted(report, phase, manifest, digest):
    _require(report["phase"] == phase and type(report["pid"]) is int and report["pid"] > 0)
    if report["status"] in ("measured", "controls_ready", "pass"):
        _require("error" not in report and "exception" not in report)
    if phase == "graph":
        _require(report["manifest"] == manifest)
        return (report["status"] == "measured" and report["stage"] == "complete"
                and report["curve"]["ok"] is True and report["curve"]["finite"] is True
                and len(report["grad_checks"]) == 2 and all(g["ok"] is True for g in report["grad_checks"])
                and report["graph"]["timed_graph_chunks"] >= 2 and _positive(report["speedup_vs_A"]))
    _require(report["setup"]["manifest"] == manifest and report["setup"]["probe"] == "P2-22-v1")
    if report["status"] in ("controls_ready", "pass"):
        _require(report["setup"]["torch"] == TORCH_BUILD)
    if phase == "controls":
        return (report["status"] == "controls_ready" and report["grad"]["ok"] is True
                and _finite(report["floor"]) and report["floor"] >= 0
                and _done(report["base"], 300) and _done(report["repeat"], 60))
    return (report["status"] == "pass" and report["controls_sha256"] == digest
            and report["curve_check"]["ok"] is True and report["curve_check"]["finite"] is True
            and _done(report["candidate"], 100) and _positive(report["speedup_vs_A"]))


def _verify_pin(folder, controls, digest):
    _require((folder / "controls.json").read_bytes() == controls)
    _require((folder / "controls.sha256").read_bytes() == digest.encode("ascii"))


def run(kind: str, out: Path, manifest: str, seconds_left: callable) -> bool:
    """Run serially, once. A phase receipt alone never means the attempt succeeded."""
    try:
        _require(kind in PHASES and re.fullmatch("[a-f0-9]{64}", manifest))
        _require(all(os.environ.get(k) == "-1" for k in MASKS)
                 and all(os.environ.get(k) == "1" for k in THREADS))
        _require(out.is_dir() and not out.is_symlink() and not out.is_junction())
        folder = out / "worker"
        folder.mkdir()  # Exclusive reservation, retained even on a crash.
    except Exception:
        return False

    deadline = time.monotonic() + 3300

    def remaining():
        nonlocal deadline
        start = time.monotonic()
        left = seconds_left()
        if not _positive(left):
            raise Stopped
        deadline = min(deadline, start + left)
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise Stopped
        return seconds

    summary = dict(kind=kind, manifest=manifest, status="error")
    try:
        remaining()
        job = _job(ROOT / ".venv/Scripts/python.exe")
        digest = None
        for phase in PHASES[kind]:
            summary["phase"] = phase
            request = dict(phase=phase, manifest=manifest)
            remaining()
            if phase == "candidate":
                _verify_pin(folder, controls, digest)
                request.update(controls=controls.decode("ascii"), digest=digest)
            raw = _exchange(job, request, remaining)
            report = _decode(raw)
            accepted = _accepted(report, phase, manifest, digest)
            _save(folder / (phase + ".json"), raw)
            if phase == "candidate":
                _verify_pin(folder, controls, digest)
                _require(report["pid"] != control_pid)
            if not accepted:
                summary["status"] = "failed"
                break
            if phase == "controls":
                control_pid = report["pid"]
                controls = raw
                digest = sha256(controls).hexdigest()
                summary["controls_sha256"] = digest
                _save(folder / "controls.sha256", digest.encode("ascii"))
            remaining()
        else:
            summary["status"] = "complete"
    except Stopped:
        summary["status"] = "stopped"
    except Exception:
        pass  # No traceback, child output, exception text or private paths.
    try:
        _save(folder / "result.json", _encode(summary))
    except Exception:
        return False
    return summary["status"] == "complete"
