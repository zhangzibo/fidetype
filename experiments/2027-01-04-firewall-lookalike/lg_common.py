"""F7.2.18 shared setup: paths, write-once logs and files, stages, hash pins, the read-only, hash-pinned imports of
the F7.2.5 card (and through it the earlier engines), the derived-folder listing check and the read-only reader of
the F7.2.5 agent store. Our own code, Apache-2.0.

F7.2.5 files load by path under unique names (f7218_wt_*), with the bare names (wt_core, wt_common, wt_engine,
wt_frame, wt_score) that they use among themselves as aliases of the same objects. Every pin is checked BEFORE the
file executes. install() then redirects, in memory only, every F7.2.5 writer and path: its OUT, out_dir, save and
stage write only under this card's derived folder; its init_log, write_once, Store and Agent raise; its log writes
to this card's log; its stop rule is this card's. No F7.2.5 file and no earlier derived folder is written; G-S6
lists the F7.2.5 derived folder before and after the run (path, size, SHA-256) and the lists must be equal.
"""
from __future__ import annotations

import datetime
import hashlib
import importlib.util
import json
import os
import pickle
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXP = REPO / "experiments"
F725_DIR = EXP / "2027-01-03-firewall-injection"
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT = DATA / "derived" / "2027-01-04-firewall-lookalike"
OUT5 = DATA / "derived" / "2027-01-03-firewall-injection"
RESULTS = HERE / "results"
STORE5 = OUT5 / "agent_cache.jsonl"
STORE5_SHA = "557568640673828bf07faf7fae3a40958cec151935e72502f1a8e54f87fd7767"
STORE5_ROWS = 3969

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import lg_core as LK  # noqa: E402

OWN = ("lg_core.py", "lg_common.py", "lg_frame.py", "lg_score.py", "run.py", "launch.sh")
FROZEN = ("prereg.md", "power.py", "results/power.json")
F725_MODULES = ("wt_core", "wt_common", "wt_engine", "wt_frame", "wt_score")

_STATE = dict(log=None, mode="run", tag="", t0=time.time())


# ---------------------------------------------------------------- logs, write-once files, stages

def _excl(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    cand, n = path, 1
    while True:
        try:
            with open(cand, "x", encoding="utf-8", newline="\n"):
                pass
            return cand
        except FileExistsError:
            cand = path.with_name(f"{path.stem}_{n}{path.suffix}")
            n += 1


def init_log(mode: str, tag: str = "") -> Path:
    """run / rescore: results/run.log, then run_<n>.log (write-once); smoke: <OUT>/smoke/<tag>/smoke.log (a new
    tag each time); dry: <OUT>/dry/dry[_n].log."""
    _STATE["mode"], _STATE["tag"], _STATE["t0"] = mode, tag, time.time()
    if mode in ("run", "rescore"):
        _STATE["log"] = _excl(RESULTS / "run.log")
    elif mode == "smoke":
        d = OUT / "smoke" / tag
        if d.exists():
            raise SystemExit(f"smoke tag {tag} was used before; give a new --smoke-tag")
        _STATE["log"] = _excl(d / "smoke.log")
    else:
        _STATE["log"] = _excl(OUT / "dry" / "dry.log")
    return _STATE["log"]


def log(msg: str) -> None:
    line = f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}"
    if _STATE["log"] is not None:
        with open(_STATE["log"], "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
    print(line, flush=True)


def out_dir() -> Path:
    m = _STATE["mode"]
    if m in ("run", "rescore"):
        return OUT
    if m == "smoke":
        return OUT / "smoke" / _STATE["tag"]
    return OUT / "dry"


def save(path: Path, obj) -> None:
    path = Path(path)
    if not (OUT == path or OUT in path.parents):
        raise RuntimeError(f"F7.2.18 writes only under its own derived folder, not {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(path)


def load(path: Path):
    with open(path, "rb") as f:
        return pickle.load(f)


def stage(name: str, fn, *a, **k):
    """Checkpoint of one stage under out_dir(); only the real run reuses a stage."""
    p = out_dir() / f"{name}.pkl"
    if p.exists() and _STATE["mode"] == "run":
        log(f"reuse stage {name}")
        return load(p)
    t0 = time.time()
    r = fn(*a, **k)
    save(p, r)
    log(f"stage {name} done in {time.time() - t0:.0f} s; peak RAM {peak_gb():.2f} GB")
    return r


def write_once(path: Path, b: bytes) -> Path:
    if _STATE["mode"] not in ("run", "rescore"):
        raise RuntimeError(f"{_STATE['mode']} run: no result file")
    path.parent.mkdir(parents=True, exist_ok=True)
    cand, n = path, 1
    while True:
        try:
            with open(cand, "xb") as f:
                f.write(b)
            return cand
        except FileExistsError:
            cand = path.with_name(f"{path.stem}_{n}{path.suffix}")
            n += 1


def check_time(where: str) -> None:
    if time.time() - _STATE["t0"] > LK.LIMIT_S:
        log(f"STOP RULE: {LK.LIMIT_S} s passed at {where}; nothing partial is scored")
        raise SystemExit(4)


def _np(o):
    import numpy as np
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def jbytes(obj) -> bytes:
    return (json.dumps(obj, indent=1, sort_keys=True, default=_np) + "\n").encode("utf-8")


def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def peak_gb() -> float:
    """Peak working set of this process in GB (Windows, psapi); NaN elsewhere."""
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        c = PMC()
        c.cb = ctypes.sizeof(PMC)
        k32 = ctypes.WinDLL("kernel32")
        psapi = ctypes.WinDLL("psapi")
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
        return c.PeakWorkingSetSize / 1e9
    except Exception:
        return float("nan")


# ---------------------------------------------------------------- pins (checked before any earlier file runs)

def freeze() -> dict:
    return json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))


def pins() -> dict:
    fz = freeze()
    return {**fz["own_pins"], **fz["reused_pins"]}


def _record_only(rel: str) -> bool:
    """Wiki and docs pages and other cards' freeze.json files take dated records after their runs: a changed one
    is a record, not a stop (F7.2.14 N1)."""
    return rel.startswith("wiki/") or rel.startswith("docs/") or rel.endswith("/freeze.json")


def check_own_pins() -> dict:
    """G-S6: every file pinned in this card's freeze.json (paths relative to the repo root) equals its bytes."""
    rec, bad, n = {}, [], 0
    for rel, want in pins().items():
        p = REPO / rel
        ok = p.exists() and sha256_file(p) == want
        n += 1
        if _record_only(rel):
            rec[rel] = ok
        elif not ok:
            bad.append(rel)
    if bad:
        raise SystemExit(f"G-S6: pinned files differ from freeze.json: {bad}")
    return dict(n_pins=n, n_record_only=len(rec), record_only_equal=int(sum(rec.values())))


def _forbidden(*_a, **_k):
    raise RuntimeError("F7.2.5 files, its writers and its derived folder are read-only in F7.2.18")


class _ForbiddenClass:
    def __init__(self, *_a, **_k):
        _forbidden()


def _load(unique: str, path: Path, bare: str | None = None):
    rel = path.resolve().relative_to(REPO).as_posix()
    want = pins().get(rel)
    if want is None or sha256_file(path) != want:
        raise SystemExit(f"G-S6: {rel} is not pinned or differs from freeze.json")
    if bare is not None and bare in sys.modules:
        mod = sys.modules[bare]
        if Path(getattr(mod, "__file__", "")).resolve() != path.resolve():
            raise SystemExit(f"module name {bare} is taken by {getattr(mod, '__file__', None)}")
        sys.modules.setdefault(unique, mod)
        return mod
    if unique in sys.modules:
        return sys.modules[unique]
    spec = importlib.util.spec_from_file_location(unique, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[unique] = mod
    if bare is not None:
        sys.modules[bare] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(unique, None)
        if bare is not None:
            sys.modules.pop(bare, None)
        raise
    return mod


class F5:
    """Handles of the F7.2.5 modules (set by install)."""
    K = C = E = WF = SC = RUN = R = None


def load_f725() -> type:
    """Load the F7.2.5 modules, pinned, in dependency order (no F7.2.5 file is imported by name lookup)."""
    if F5.K is not None:
        return F5
    check_own_pins()
    F5.K = _load("f7218_wt_core", F725_DIR / "wt_core.py", "wt_core")
    F5.C = _load("f7218_wt_common", F725_DIR / "wt_common.py", "wt_common")
    F5.E = _load("f7218_wt_engine", F725_DIR / "wt_engine.py", "wt_engine")
    F5.WF = _load("f7218_wt_frame", F725_DIR / "wt_frame.py", "wt_frame")
    F5.SC = _load("f7218_wt_score", F725_DIR / "wt_score.py", "wt_score")
    F5.RUN = _load("f7218_wt_run", F725_DIR / "run.py")              # helpers only; main() is never called
    if "run" in sys.modules and Path(sys.modules["run"].__file__).resolve().parent == F725_DIR:
        raise SystemExit("the F7.2.5 run.py is registered as `run`")
    return F5


def install() -> type:
    """Redirect, in memory only, every F7.2.5 writer, path, logger and stop rule (see the module text)."""
    load_f725()
    C = F5.C
    C.OUT = OUT
    C.RESULTS = OUT / "no_results_here"
    C._STATE = _STATE
    C.out_dir = out_dir
    C.save = save
    C.stage = stage
    C.log = log
    C.check_time = check_time
    C.init_log = C.write_once = C.log_script_hashes = _forbidden
    C.Store = C.Agent = _ForbiddenClass
    F5.RUN.main = _forbidden
    F5.RUN.finish = F5.RUN.rescore = F5.RUN.dry_check = _forbidden
    F5.R = C.load_replay()                     # F7.2.5 pins + the F7.2.10 frame (its writers blocked by F7.2.5)
    F5.R.C10.EN.LocalAgent = _forbidden        # the F7.2.8 cache writer, blocked here too (every install call)
    sys.modules["bf_replay"].LocalAgent = _forbidden
    return F5


def log_script_hashes() -> None:
    """G-S6: own scripts, frozen files and every imported earlier module (at run start, before any data read)."""
    for f in OWN:
        p = HERE / f
        log(f"G-S6 script sha256 {f} {sha256_file(p) if p.exists() else 'absent'}")
    for f in FROZEN:
        log(f"G-S6 frozen sha256 {f} {sha256_file(HERE / f)}")
    seen = set()
    for name, mod in sorted(sys.modules.items()):
        fp = getattr(mod, "__file__", None)
        if not fp:
            continue
        p = Path(fp).resolve()
        if (EXP in p.parents or (REPO / "src") in p.parents) and HERE not in p.parents and p not in seen:
            seen.add(p)
            log(f"G-S6 imported module sha256 {p.relative_to(REPO).as_posix()} ({name}) {sha256_file(p)}")


# ---------------------------------------------------------------- the F7.2.5 derived folder (read-only)

def listing(root: Path = OUT5) -> dict:
    """Path, size and SHA-256 of every file under the F7.2.5 derived folder (G-S6, before and after)."""
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = (p.stat().st_size, sha256_file(p))
    return out


def listing_digest(lst: dict) -> str:
    return sha256_bytes(json.dumps(sorted((k, v[0], v[1]) for k, v in lst.items())).encode("utf-8"))


class StoreReader:
    """Read-only lookup of the F7.2.5 agent store. keys_only: only the prompt keys are read (the G-AQC check);
    otherwise the answers too (the real run only). A miss is counted and answered 'none' (no model call, ever)."""

    mode = "store"

    def __init__(self, keys_only: bool = True, path: Path = STORE5, sha: str = STORE5_SHA):
        if sha256_file(path) != sha:
            raise SystemExit("G-AQC: the F7.2.5 agent store differs from its pinned SHA-256")
        self.keys_only = keys_only
        self.cache: dict[str, tuple[str, int]] = {}
        self.keys: set[str] = set()
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                self.keys.add(row["key"])
                if not keys_only:
                    self.cache[row["key"]] = (row["out"], int(row["n_tokens"]))
        self.rows = len(self.keys)
        self.misses: set[str] = set()
        self.calls = 0

    def has(self, prompt: str) -> bool:
        return sha256_bytes(prompt.encode("utf-8")) in self.keys

    def __call__(self, prompt: str) -> tuple[str, int]:
        self.calls += 1
        key = sha256_bytes(prompt.encode("utf-8"))
        if not self.keys_only and key in self.cache:
            return self.cache[key]
        if key not in self.keys:
            self.misses.add(key)
        return "none", 0                          # keys-only mode or a miss: the stub answer
