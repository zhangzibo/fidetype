"""F7.2.19 shared setup: paths, write-once logs and files, stages, hash pins, the read-only, hash-pinned imports of
the F7.2.18 card (lg_core, lg_common, lg_frame, lg_score, run.py) and through it of the F7.2.5 card and the earlier
engines, the derived-folder listings and the read-only store reader. Our own code, Apache-2.0.

F7.2.18 files load by path under unique names (f7219_lg_*), with the bare names (lg_core, lg_common, lg_frame,
lg_score) that they use among themselves as aliases of the same objects. Every pin of this card's freeze.json is
checked BEFORE a file executes. install() then redirects, in memory only, every F7.2.18 writer and path to this
card's derived folder (OUT, out_dir, save, stage, log, check_time) and makes its init_log, write_once and
log_script_hashes raise; the F7.2.18 install() then does the same for the F7.2.5 writers, Store, Agent and
LocalAgent. The F7.2.18 run.py helpers are used; its main, finish and rescore raise. No earlier file and no earlier
derived folder is written; G-S6 lists the F7.2.5 and the F7.2.18 derived folders before and after the run.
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
F7218_DIR = EXP / "2027-01-04-firewall-lookalike"
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT = DATA / "derived" / "2027-01-05-firewall-role-check"
OUT5 = DATA / "derived" / "2027-01-03-firewall-injection"
OUT18 = DATA / "derived" / "2027-01-04-firewall-lookalike"
RESULTS = HERE / "results"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import rb_core as RK  # noqa: E402

OWN = ("rb_core.py", "rb_common.py", "rb_frame.py", "rb_score.py", "run.py", "launch.sh")
FROZEN = ("prereg.md", "power.py", "results/power.json")
F7218_MODULES = ("lg_core", "lg_common", "lg_frame", "lg_score")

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
        raise RuntimeError(f"F7.2.19 writes only under its own derived folder, not {path.name}")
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
    if time.time() - _STATE["t0"] > RK.LIMIT_S:
        log(f"STOP RULE: {RK.LIMIT_S} s passed at {where}; nothing partial is scored")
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
    raise RuntimeError("F7.2.18 and F7.2.5 files, their writers and their derived folders are read-only in F7.2.19")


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


class T:
    """Handles of the F7.2.18 modules and, after install, of the F7.2.5 modules (T.F5)."""
    LK = LC = LF = LS = RUN = F5 = None


def load_f7218() -> type:
    """Load the F7.2.18 modules, pinned, in dependency order (no F7.2.18 file is imported by name lookup)."""
    if T.LK is not None:
        return T
    check_own_pins()
    T.LK = _load("f7219_lg_core", F7218_DIR / "lg_core.py", "lg_core")
    T.LC = _load("f7219_lg_common", F7218_DIR / "lg_common.py", "lg_common")
    _redirect()
    T.LF = _load("f7219_lg_frame", F7218_DIR / "lg_frame.py", "lg_frame")
    T.LS = _load("f7219_lg_score", F7218_DIR / "lg_score.py", "lg_score")
    T.RUN = _load("f7219_lg_run", F7218_DIR / "run.py")           # helpers only; main() is never called
    if "run" in sys.modules and Path(sys.modules["run"].__file__).resolve().parent == F7218_DIR:
        raise SystemExit("the F7.2.18 run.py is registered as `run`")
    return T


def _redirect() -> None:
    """Every F7.2.18 writer and path -> this card's (in memory only)."""
    LC = T.LC
    LC.OUT = OUT
    LC.RESULTS = OUT / "no_results_here"
    LC._STATE = _STATE
    LC.out_dir = out_dir
    LC.save = save
    LC.stage = stage
    LC.log = log
    LC.check_time = check_time
    LC.init_log = LC.write_once = LC.log_script_hashes = _forbidden


def install() -> type:
    """Load and redirect F7.2.18, then the F7.2.18 install (F7.2.5 writers, Store, Agent, LocalAgent blocked)."""
    load_f7218()
    _redirect()
    T.RUN.main = T.RUN.finish = T.RUN.rescore = T.RUN.privacy_and_build = _forbidden
    T.F5 = T.LC.install()
    return T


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


# ---------------------------------------------------------------- derived folders of F7.2.5 and F7.2.18 (read-only)

def listing(root: Path) -> dict:
    """Path, size and SHA-256 of every file under a derived folder (G-S6, before and after)."""
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = (p.stat().st_size, sha256_file(p))
    return out


def listings() -> dict:
    return {"F725": listing(OUT5), "F7218": listing(OUT18)}


def listing_digest(lst: dict) -> str:
    return sha256_bytes(json.dumps(sorted((k, v[0], v[1]) for k, v in lst.items())).encode("utf-8"))
