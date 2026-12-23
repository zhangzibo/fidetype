"""Local, aggregate-only checkpoints and a single Windows worker with a watchdog."""
import ctypes
import hashlib
import json
import os
import shutil
import threading
import time
import uuid
from contextlib import contextmanager

from fidetype.utils.atomic import write_bytes_atomic
from fidetype.utils.isolation import set_class_priority

from inputs import EXP, ROOT, read, require

ENV = dict(HIP_VISIBLE_DEVICES="-1", CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="1",
           MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
GIB = 1024**3


def output():
    derived = (ROOT / "derived").resolve(strict=True)
    dest = derived / "2026-12-22-edit8-followup"
    require(derived.parent == ROOT.resolve() and not dest.is_relative_to(EXP.parent)
            and dest.resolve() == dest, "private destination required")
    return dest


def encode(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":")).encode()


def save(path, obj):
    require(path.resolve() == path, "redirected file")
    write_bytes_atomic(path, encode(obj), log=None)


class Checkpoints:
    def __init__(self, root, identity, monitor, verify=None):
        self.root, self.identity, self.monitor = root, identity, monitor
        self.verify = verify

    @contextmanager
    def setting(self, key, fingerprint):
        """Retire all intermediate rows of one setting together on detected drift."""
        generation = 0
        while True:
            folder = self.root / f"{key}-parts-{generation}"
            require(folder.resolve() == folder, "redirected checkpoint directory")
            folder.mkdir(exist_ok=True)
            invalid = folder / "INVALID"
            if not invalid.exists():
                break
            generation += 1

        def verify():
            try:
                require(fingerprint() == self.identity, "method or asset drift")
            except BaseException:
                invalid.touch(exist_ok=False)
                raise

        # The main setting record is published only after this context exits.
        # Recheck even when execution raises before the last row is returned.
        try:
            yield Checkpoints(folder, self.identity, self.monitor, verify)
        finally:
            if not invalid.exists():
                verify()

    def step(self, key, compute):
        self.monitor.stage = key
        path = self.root / (key + ".json")
        require(path.resolve() == path, "redirected checkpoint")
        if not path.exists():
            result = compute()
            if self.verify is not None:
                self.verify()
            payload = [self.identity, key, result]
            save(path, dict(payload=payload, sha256=hashlib.sha256(encode(payload)).hexdigest()))
        record = read(path)
        payload = record["payload"]
        require(hashlib.sha256(encode(payload)).hexdigest() == record["sha256"]
                and payload[:2] == [self.identity, key] and len(payload) == 3, "checkpoint mismatch")
        return payload[2]


def available():
    # MEMORYSTATUSEX has two DWORDs followed by seven unsigned 64-bit values.
    buf = (ctypes.c_uint64 * 8)()
    buf[0] = ctypes.sizeof(buf)
    require(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(buf)), "RAM probe failed")
    return buf[2] / GIB, buf[1] / GIB


def health(free, total, private_mb, disk, elapsed, start=False, *, single_non_llm=False):
    floor = max(4, total / 8)
    if start:
        floor = max(6.5, total / 5) if single_non_llm else max(8, total / 4)
    if free < floor:
        return "low-memory"
    if not 0 < private_mb < (2048 if single_non_llm else 6144):
        return "private-memory"
    if disk < 2:
        return "low-disk"
    if elapsed >= 36 * 3600:
        return "time-limit"
    return "running"


@contextmanager
def exclusive(root):
    # The OS releases this byte-range lock on exit, including a hard shutdown.
    import msvcrt
    root.mkdir(exist_ok=True)
    path = root / "runner.lock"
    require(path.resolve() == path, "redirected lock")
    with path.open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        yield


class Monitor:
    def __init__(self, root, private_mb, families=()):
        self.root, self.private_mb = root, private_mb
        # Amendment 1 applies to the whole invocation, never a stage of "all".
        self.single_non_llm = families in (("precision",), ("updates",))
        self.token, self.start = uuid.uuid4().hex, time.monotonic()
        self.status, self.stop = root / "status.json", root / "stop.json"
        self.stage, self.done = "admission", threading.Event()

    def publish(self, state):
        save(self.status, dict(state=state, stage=self.stage, pid=os.getpid(), token=self.token,
                               updated=time.time(), elapsed_s=int(time.monotonic() - self.start)))

    def tick(self, start=False):
        state = health(*available(), self.private_mb(), shutil.disk_usage(self.root).free / GIB,
                       time.monotonic() - self.start, start, single_non_llm=self.single_non_llm)
        if self.stop.exists() and read(self.stop)["token"] == self.token:
            state = "stopped"
        self.publish(state)
        return state

    def watch(self):
        while not self.done.wait(3 if self.single_non_llm else 15):
            try:
                if self.tick() == "running":
                    continue
            except Exception:
                pass
            # Never wait for a long native call to yield at a Python stage boundary.
            os._exit(3)

    @contextmanager
    def active(self):
        require(set_class_priority("background"), "background priority required")
        require(self.tick(start=True) == "running", "resource admission")
        thread = threading.Thread(target=self.watch, daemon=True)
        thread.start()
        state = "failed"
        try:
            yield
            state = "complete"
        finally:
            self.done.set()
            thread.join()
            self.publish(state)


def status(root, stop=False):
    if not (root / "status.json").exists():
        return "idle"
    current = read(root / "status.json")
    if stop and current["state"] == "running":
        save(root / "stop.json", {"token": current["token"]})
        return "stop requested"
    age = int(time.time() - current["updated"])
    state = "stale" if age > 60 and current["state"] == "running" else current["state"]
    return f"{state} {current['stage']} elapsed={current['elapsed_s']}s age={age}s"
