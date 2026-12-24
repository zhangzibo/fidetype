"""F6.2.11 shared paths, seeds, logging, write-once output and gate helpers (prereg 2, 11). Our own code, Apache-2.0.

Imports the F6.2.10 modules of ../2026-12-24-firewall-emg-gates/ (and, through them, the F6.2.8 modules)
read-only. Their loggers and their writers are replaced at import, so no F6.2.8 / F6.2.10 file or derived file can
be written from this card.
"""
from __future__ import annotations

import ctypes
import datetime
import hashlib
import json
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
GATES = HERE.parent / "2026-12-24-firewall-emg-gates"
F8_DIR = HERE.parent / "2026-12-24-firewall-emg-intent"
# The F6.2.10 modules import the F6.2.8 driver as `run`; this card's driver is also run.py. Put the F6.2.8 folder
# first while the earlier modules load, so `run` is always the F6.2.8 driver; then restore the path order.
_saved_path = list(sys.path)
sys.path[:0] = [str(F8_DIR), str(GATES)]
if "run" in sys.modules and Path(getattr(sys.modules["run"], "__file__", "")).resolve().parent != F8_DIR:
    del sys.modules["run"]

import eg_common as G10  # noqa: E402
import eg_epn as P10  # noqa: E402
import eg_feat as F10  # noqa: E402
import eg_grab as GG10  # noqa: E402
import eg_score as S10  # noqa: E402

sys.path[:] = _saved_path + [str(GATES), str(F8_DIR)]
assert Path(G10.OLDRUN.__file__).resolve().parent == F8_DIR, "F6.2.8 driver not resolved"

EC, CORE, D, E, OLDRUN, OLDSCORE = G10.EC, G10.CORE, G10.D, G10.E, G10.OLDRUN, G10.OLDSCORE

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT11 = DATA / "derived" / "2026-12-25-firewall-emg-nosignal"
OUT10 = G10.OUT9
OUT8 = G10.OLD_OUT
RESULTS = HERE / "results"
M11 = 2026122560
M9 = G10.M9
M8 = G10.M8
ALPHA_R = 0.01

OWN_SCRIPTS = ("ns_common.py", "ns_feat.py", "ns_epn.py", "ns_grab.py", "ns_score.py", "run.py", "launch.sh")
F10_MODULES = ("eg_common.py", "eg_feat.py", "eg_epn.py", "eg_grab.py", "eg_score.py")
F8_MODULES = ("ei_common.py", "ei_core.py", "ei_data.py", "ei_eval.py", "ei_score.py", "run.py")
FROZEN = ("prereg.md", "power.py", "results/power.json")

_STATE = dict(log=None, smoke=False)


def gen11(purpose: str, key: tuple[int, ...] = ()) -> np.random.Generator:
    return EC.gen(purpose, M11, key)


def sha256_file(p: Path) -> str:
    return EC.sha256_file(p)


def out_dir() -> Path:
    return OUT11 / "smoke" if _STATE["smoke"] else OUT11


def _excl(path: Path) -> Path:
    """Create path exclusively; if it exists use <stem>_<n><suffix> with the next free n."""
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


def init_log(smoke: bool) -> Path:
    """Write-once log per process: results/run.log, then run_<n>.log. A smoke run logs only under the derived
    smoke folder, never into results/."""
    _STATE["smoke"] = smoke
    _STATE["log"] = _excl(out_dir() / "smoke.log") if smoke else _excl(RESULTS / "run.log")
    return _STATE["log"]


def log(msg: str) -> None:
    line = f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}"
    if _STATE["log"] is not None:
        with open(_STATE["log"], "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
    print(line, flush=True)


def _forbidden(*_a, **_k):
    raise RuntimeError("F6.2.8 / F6.2.10 files and derived folders are read-only in F6.2.11")


# Route every earlier logger to ours; block every earlier writer.
for _m in (G10, P10, GG10, S10, EC, OLDRUN, OLDSCORE):
    if hasattr(_m, "log"):
        _m.log = log
for _m in (G10, P10, GG10):
    for _name in ("save", "stage", "write_once"):
        if hasattr(_m, _name):
            setattr(_m, _name, _forbidden)
S10.write_once = _forbidden
D.save = _forbidden
OLDRUN.stage = _forbidden


def save(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    assert OUT11 in path.parents, path
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(path)


def load(path: Path):
    with open(path, "rb") as f:
        return pickle.load(f)


def stage(name: str, fn, *a, **k):
    p = out_dir() / f"{name}.pkl"
    if p.exists():
        log(f"reuse {name}")
        return load(p)
    t0 = time.time()
    r = fn(*a, **k)
    save(p, r)
    log(f"done {name} in {time.time() - t0:.0f} s; peak RAM {peak_gb():.2f} GB")
    return r


def old10(name: str):
    return G10.load(OUT10 / f"{name}.pkl")


def old8(name: str):
    return D.load(OUT8 / f"{name}.pkl")


def json_bytes(obj) -> bytes:
    return EC.json_dumps(obj)


def write_once(path: Path, b: bytes) -> Path:
    """Exclusive create of a result file; if it exists write <stem>_<n><suffix>. Smoke runs never write results."""
    if _STATE["smoke"]:
        raise RuntimeError("smoke run: no result file")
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


def freeze() -> dict:
    return json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))


def log_script_hashes() -> None:
    """Gate G-S: own scripts, imported F6.2.10 and F6.2.8 modules and frozen files, before any data read."""
    for f in OWN_SCRIPTS:
        p = HERE / f
        log(f"G-S script sha256 {f} {sha256_file(p) if p.exists() else 'absent'}")
    for f in F10_MODULES:
        log(f"G-S f6210 module sha256 {f} {sha256_file(GATES / f)}")
    for f in F8_MODULES:
        log(f"G-S f628 module sha256 {f} {sha256_file(G10.OLD / f)}")
    for f in FROZEN:
        log(f"G-S frozen sha256 {f} {sha256_file(HERE / f)}")


def tree_hash(root: Path) -> tuple[str, int]:
    """SHA-256 over the sorted lines '<relative path> <sha256>' of every file under root (record only)."""
    lines = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix == ".pkl":
            lines.append(f"{p.relative_to(root).as_posix()} {sha256_file(p)}")
    return hashlib.sha256("\n".join(lines).encode()).hexdigest(), len(lines)


class _PMC(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong), ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)]


def peak_gb() -> float:
    """Peak working set of this process in GB (Windows); NaN elsewhere."""
    try:
        pmc = _PMC()
        pmc.cb = ctypes.sizeof(_PMC)
        k32 = ctypes.WinDLL("kernel32")
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        fn = k32.K32GetProcessMemoryInfo
        fn.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PMC), ctypes.c_ulong]
        fn.restype = ctypes.c_int
        if not fn(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
            return float("nan")
        return pmc.PeakWorkingSetSize / 1e9
    except Exception:  # noqa: BLE001
        return float("nan")
