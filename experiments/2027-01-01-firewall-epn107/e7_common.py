"""F7.2.16 shared setup: paths, write-once logs, stages, hash pins (G-S6), raw-file checks, and the read-only,
hash-pinned imports. Our own code, Apache-2.0.

Module names. The F7.2.10 files load by path under unique names (f710_sn_common, f710_sn_stack, f710_sn_layer,
f710_sn_arms, f710_sn_score); each SHA-256 must equal freeze.json code_pins (the values the F7.2.10 run logged).
sn_common then loads F7.2.9 (rt_*), F6.2.11 (ns_*), F6.2.10 (eg_*) and F6.2.8 (ei_*) by its own rule; the F7.2.10,
F7.2.9 and F6.2.11 freeze pins are checked first. The bare names (sn_common, ...) are aliases of the same objects,
because sn_stack and sn_layer import sn_common by name. structure/meta.py (own pin) loads as e7_meta. No earlier
run.py is loaded. Every earlier writer is blocked; every earlier logger writes to this card's log. Earlier derived
folders are read only.
"""
from __future__ import annotations

import datetime
import hashlib
import importlib.util
import json
import os
import pickle
import re
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXP = REPO / "experiments"
F710_DIR = EXP / "2026-12-26-firewall-emg-soft-nosignal"
F729_DIR = EXP / "2026-12-24-firewall-real-intent-replay"
F611_DIR = EXP / "2026-12-25-firewall-emg-nosignal"
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT = DATA / "derived" / "2027-01-01-firewall-epn107"
RAW = DATA / "raw" / "emg-epn-107"
RAR = RAW / "Dataset_EMG-EPN-107.rar"
MANIFEST = RAW / "extracted.sha256"
EXTRACTED = RAW / "extracted"
RESULTS = HERE / "results"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import e7_core as K  # noqa: E402

OWN = ("e7_core.py", "e7_common.py", "e7_read.py", "e7_fit.py", "e7_replay.py", "e7_score.py", "run.py", "launch.sh")
FROZEN = ("prereg.md", "power.py", "results/power.json", "results/structure.json")
_STATE = dict(log=None, smoke=False, t0=time.time(), tag="")


# ---------------------------------------------------------------- logging, write-once files, stages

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


def out_dir() -> Path:
    if not _STATE["smoke"]:
        return OUT
    return OUT / "smoke" / _STATE["tag"] if _STATE["tag"] else OUT / "smoke"


def init_log(smoke: bool, tag: str = "") -> Path:
    """results/run.log, then run_<n>.log. A smoke run logs only to <OUT>/smoke/<tag>/smoke[_n].log."""
    _STATE.update(smoke=smoke, tag=tag, t0=time.time())
    _STATE["log"] = _excl(out_dir() / "smoke.log") if smoke else _excl(RESULTS / "run.log")
    return _STATE["log"]


def log(msg: str) -> None:
    line = f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}"
    if _STATE["log"] is not None:
        with open(_STATE["log"], "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
    print(line, flush=True)


def save(path: Path, obj) -> None:
    assert OUT in path.parents, path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(path)


def load(path: Path):
    with open(path, "rb") as f:
        return pickle.load(f)


def stage(name: str, fn, *a, **k):
    """Stage file under <OUT> (the checkpoint). The log names the stage only (no person index)."""
    p = out_dir() / f"{name}.pkl"
    if p.exists():
        log(f"reuse stage {re.sub(r'_[0-9]+$', '_*', name)}")
        return load(p)
    t0 = time.time()
    r = fn(*a, **k)
    save(p, r)
    log(f"stage {re.sub(r'_[0-9]+$', '_*', name)} done in {time.time() - t0:.0f} s; peak RAM {peak_gb():.2f} GB")
    return r


def write_once(path: Path, b: bytes) -> Path:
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


def check_time(where: str) -> None:
    if time.time() - _STATE["t0"] > K.LIMIT_S:
        log(f"STOP RULE: {K.LIMIT_S} s passed at {where}; nothing partial is scored")
        raise SystemExit(4)


def _np(o):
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


def freeze() -> dict:
    return json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))


def peak_gb() -> float:
    m = sys.modules.get("ns_common")
    if m is not None:
        return m.peak_gb()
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
        ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(c), c.cb)
        return c.PeakWorkingSetSize / 2 ** 30
    except Exception:  # noqa: BLE001
        return float("nan")


def _forbidden(*_a, **_k):
    raise RuntimeError("earlier cards' files and derived folders are read-only in F7.2.16")


# ---------------------------------------------------------------- G-S6 pins

def check_own_pins() -> dict:
    fz = freeze()
    bad = [k for k, v in fz["own_pins"].items() if not (HERE / k).exists() or sha256_file(HERE / k) != v]
    if bad:
        raise SystemExit(f"G-S6: own pinned files differ from freeze.json: {bad}")
    rec, n = {}, 0
    for k, v in fz["reused_pins"].items():
        ok = (REPO / k).exists() and sha256_file(REPO / k) == v
        n += 1
        if k.startswith("wiki/"):
            rec[k] = ok
        elif not ok:
            raise SystemExit(f"G-S6: reused pin {k} differs")
    for k, v in fz["code_pins"].items():
        if sha256_file(REPO / k) != v:
            raise SystemExit(f"G-S6: code pin {k} differs")
    return dict(n_own=len(fz["own_pins"]), n_reused=n, n_code=len(fz["code_pins"]), wiki_pins_equal=rec)


def check_earlier_pins() -> int:
    """F7.2.10, F7.2.9 and F6.2.11 freeze pins (the F7.2.10 rule; wiki pages there are a record only)."""
    n = 0
    for d in (F710_DIR, F729_DIR, F611_DIR):
        for k, v in json.loads((d / "freeze.json").read_text(encoding="utf-8"))["sha256"].items():
            p = (d / k).resolve()
            n += 1
            if not k.startswith("../../wiki/") and not (p.exists() and sha256_file(p) == v):
                raise SystemExit(f"G-S6: {d.name} pin {k} differs")
    return n


def derived(name: str):
    """A derived file of an earlier card, read only, SHA-256 equal to freeze.json derived_pins."""
    pins = freeze()["derived_pins"]["files"]
    p = DATA / "derived" / name
    if name not in pins or sha256_file(p) != pins[name]:
        raise SystemExit(f"G-S6: derived file {name} is not pinned or differs")
    return p


def check_raw(smoke: bool, wanted=None) -> dict:
    """G-S6 raw part: the RAR SHA-256, the manifest SHA-256 and every listed .mat SHA-256 (wanted: a subset in the
    smoke run). G-E file part: 107 files, no other file (no image) under extracted/."""
    fz = freeze()["raw"]
    out = dict(rar=sha256_file(RAR) == fz["rar"]["sha256"],
               manifest=sha256_file(MANIFEST) == fz["extracted_manifest"]["sha256"])
    lines = [x.split() for x in MANIFEST.read_text(encoding="utf-8").splitlines() if x.strip()]
    want = {ln[1].lstrip("*").lstrip("./"): ln[0] for ln in lines}
    out["manifest_lines"] = len(want) == fz["extracted_manifest"]["lines"] == 107
    names = sorted(want) if wanted is None else sorted(wanted)
    out["mat_equal"] = all(sha256_file(EXTRACTED / n) == want[n] for n in names)
    out["mat_checked"] = len(names)
    files = [p for p in EXTRACTED.rglob("*") if p.is_file()]
    out["files_107"] = len(files) == 107 and all(p.name == "userData.mat" for p in files)
    out["no_image"] = not any(p.suffix.lower() in (".png", ".jpg", ".jpeg") for p in files)
    out["pass_"] = all(v for k, v in out.items() if isinstance(v, bool))
    return out


def file_list() -> list[tuple[str, str]]:
    """(group folder, person folder) of the 107 files in sorted string order (prereg 1: sorted (group, folder))."""
    return sorted((p.parent.parent.name, p.parent.name) for p in EXTRACTED.glob("*/*/userData.mat"))


def mat_path(gf: tuple[str, str]) -> Path:
    return EXTRACTED / gf[0] / gf[1] / "userData.mat"


# ---------------------------------------------------------------- earlier modules

def _load(unique: str, path: Path, bare: str | None = None):
    rel = path.resolve().relative_to(REPO).as_posix()
    want = freeze()["code_pins"].get(rel) or freeze()["own_pins"].get(path.resolve().relative_to(HERE).as_posix()
                                                                        if HERE in path.resolve().parents else "")
    if want is None or sha256_file(path) != want:
        raise SystemExit(f"G-S6: {rel} is not pinned or differs from freeze.json")
    if bare is not None and bare in sys.modules:
        mod = sys.modules[bare]
        if Path(getattr(mod, "__file__", "")).resolve() != path.resolve():
            raise SystemExit(f"module name {bare} is taken by {getattr(mod, '__file__', None)}")
        sys.modules.setdefault(unique, mod)
        return mod
    spec = importlib.util.spec_from_file_location(unique, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[unique] = mod
    if bare is not None:
        sys.modules[bare] = mod
    spec.loader.exec_module(mod)
    return mod


class Earlier:
    """Handles (set by load_earlier)."""
    C10 = ST = SL = A = SS = META = None
    L = TR = FIT = EN = S = RTC = NC = EC = None
    N = NE = F10 = CORE = D = E = RNS = None


def load_meta():
    if Earlier.META is None:
        Earlier.META = _load("e7_meta", HERE / "structure" / "meta.py")
    return Earlier.META


def load_earlier() -> type:
    if Earlier.C10 is not None:
        return Earlier
    check_own_pins()
    check_earlier_pins()
    C10 = _load("f710_sn_common", F710_DIR / "sn_common.py", "sn_common")
    ST = _load("f710_sn_stack", F710_DIR / "sn_stack.py", "sn_stack")
    SL = _load("f710_sn_layer", F710_DIR / "sn_layer.py", "sn_layer")
    A = _load("f710_sn_arms", F710_DIR / "sn_arms.py", "sn_arms")
    SS = _load("f710_sn_score", F710_DIR / "sn_score.py", "sn_score")
    load_meta()
    if "run" in sys.modules and Path(sys.modules["run"].__file__).resolve().parent.name != \
            "2026-12-24-firewall-emg-intent":
        raise SystemExit("`run` is not the F6.2.8 driver")
    C10.save = C10.write_once = C10.stage = C10.init_log = C10.log_script_hashes = _forbidden
    C10.OUT = OUT
    C10.out_dir = out_dir
    for m in (ST, SL):
        for nm in ("save", "stage", "write_once"):
            if hasattr(m, nm):
                setattr(m, nm, _forbidden)
        if hasattr(m, "out_dir"):
            m.out_dir = out_dir
        if hasattr(m, "OUT"):
            m.OUT = OUT
    NC = C10.NC
    for nm in ("save", "stage", "write_once", "init_log", "log_script_hashes"):
        setattr(NC, nm, _forbidden)
    for m in (C10, ST, SL, A, SS, C10.RTC, C10.L, C10.TR, C10.FIT, C10.EN, C10.S, C10.RNS):
        if hasattr(m, "log"):
            m.log = log
    E = Earlier
    E.C10, E.ST, E.SL, E.A, E.SS = C10, ST, SL, A, SS
    E.L, E.TR, E.FIT, E.EN, E.S, E.RTC, E.NC, E.EC = C10.L, C10.TR, C10.FIT, C10.EN, C10.S, C10.RTC, NC, C10.EC
    E.N, E.NE, E.F10, E.CORE, E.D, E.E, E.RNS = C10.N, C10.NE, C10.F10, C10.CORE, C10.D, C10.E, C10.RNS
    if K.gen("x", 1, (2,)).integers(1 << 30) != E.EC.gen("x", 1, (2,)).integers(1 << 30):
        raise SystemExit("e7_core.gen differs from the shared seed rule")
    return Earlier


def route_logs() -> None:
    E = Earlier
    E.C10._STATE["log"] = _STATE["log"]
    E.C10._STATE["smoke"] = _STATE["smoke"]
    E.C10._STATE["t0"] = _STATE["t0"]
    E.NC._STATE["log"] = _STATE["log"]


def log_script_hashes() -> None:
    """G-S6: own scripts, frozen files and every imported earlier module, at run start (before any data read)."""
    for f in OWN:
        p = HERE / f
        log(f"G-S6 script sha256 {f} {sha256_file(p) if p.exists() else 'absent'}")
    for f in FROZEN:
        log(f"G-S6 frozen sha256 {f} {sha256_file(HERE / f)}")
    log(f"G-S6 frozen sha256 freeze.json {sha256_file(HERE / 'freeze.json')}")
    seen = set()
    for name, mod in sorted(sys.modules.items()):
        fp = getattr(mod, "__file__", None)
        if not fp:
            continue
        p = Path(fp).resolve()
        if (EXP in p.parents or (REPO / "src") in p.parents) and p not in seen and \
                not (HERE in p.parents and p.parent == HERE):
            seen.add(p)
            log(f"G-S6 imported module sha256 {p.relative_to(REPO).as_posix()} ({name}) {sha256_file(p)}")
