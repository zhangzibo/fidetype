"""F7.2.17 shared setup: paths, write-once logs, stages, hash pins (G-S6), raw-file checks (G-S6, G-E file part),
the file list, and the read-only, hash-pinned imports. Our own code, Apache-2.0.

Reused modules. The F7.2.16 modules load by path under unique names (f716_e7_core, f716_e7_common, f716_e7_fit,
f716_e7_replay); each SHA-256 must equal freeze.json reused_pins. They import each other by their bare names
(e7_core, e7_common, ...), so the bare names are aliases of the same objects. f716_e7_common.load_earlier then
checks the F7.2.16 freeze (own, reused and code pins) and the F7.2.10, F7.2.9 and F6.2.11 freeze pins, and loads
the F7.2.10 modules and through them F7.2.9, F6.2.11, F6.2.10 and F6.2.8, by their own rules. Before that call
this module points the F7.2.16 output folder, out_dir and log at this card, and blocks every earlier writer.
Earlier derived folders are read only.

Privacy of the log. File names hold dates, so no data file name, path or error text of a data read is ever logged:
only booleans and counts.
"""
from __future__ import annotations

import datetime
import hashlib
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
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import p17_core as K  # noqa: E402

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT = DATA / "derived" / "2027-01-02-firewall-putemg"
RAW = DATA / "raw" / "putemg"
SUMS = RAW / "SHA256SUMS.local"
RESULTS = HERE / "results"
E7 = "experiments/2027-01-01-firewall-epn107/"
OWN = ("p17_core.py", "p17_common.py", "p17_read.py", "p17_fit.py", "p17_replay.py", "p17_score.py", "run.py",
       "launch.sh")
NAME = re.compile(r"^emg_gestures-(\d+)-(repeats_long|repeats_short|sequential)-"
                  r"(\d{4})-(\d{2})-(\d{2})-(\d{2})-(\d{2})-(\d{2})-(\d{3})\.hdf5$")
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
    assert OUT in path.parents, "stage files go under the card's derived folder only"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(path)


def load(path: Path):
    with open(path, "rb") as f:
        return pickle.load(f)


def stage(name: str, fn, *a, **k):
    """Stage file under <OUT> (the checkpoint). The log names the stage kind only (no person index)."""
    p = out_dir() / f"{name}.pkl"
    kind = re.sub(r"(_[0-9]+)+$", "_*", name)
    if p.exists():
        log(f"reuse stage {kind}")
        return load(p)
    t0 = time.time()
    r = fn(*a, **k)
    save(p, r)
    log(f"stage {kind} done in {time.time() - t0:.0f} s; peak RAM {peak_gb():.2f} GB")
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


sha256_file = K.sha256_file


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


freeze = K.freeze


def peak_gb() -> float:
    m = sys.modules.get("ns_common")          # the F6.2.11 rule (as F7.2.16), once the earlier modules are loaded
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
    raise RuntimeError("earlier cards' files and derived folders are read-only in F7.2.17")


# ---------------------------------------------------------------- G-S6 pins

def check_own_pins() -> dict:
    """Every own pin (prereg, power, structure) and every reused pin equals freeze.json (wiki pins: record)."""
    fz = freeze()
    bad = [k for k, v in fz["own_pins"].items() if not (REPO / k).exists() or sha256_file(REPO / k) != v]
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
    return dict(n_own=len(fz["own_pins"]), n_reused=n, wiki_pins_equal=sum(rec.values()), wiki_pins=len(rec))


def log_script_hashes() -> None:
    """G-S6: own scripts, frozen files and every imported module of the repo, at run start."""
    for f in OWN:
        p = HERE / f
        log(f"G-S6 script sha256 {f} {sha256_file(p) if p.exists() else 'absent'}")
    for k in freeze()["own_pins"]:
        log(f"G-S6 frozen sha256 {Path(k).relative_to('experiments/2027-01-02-firewall-putemg').as_posix()} "
            f"{sha256_file(REPO / k)}")
    log(f"G-S6 frozen sha256 freeze.json {sha256_file(HERE / 'freeze.json')}")
    seen = set()
    for name, mod in sorted(sys.modules.items()):
        fp = getattr(mod, "__file__", None)
        if not fp:
            continue
        p = Path(fp).resolve()
        if ((REPO / "experiments") in p.parents or (REPO / "src") in p.parents) and p not in seen and \
                p.parent != HERE:
            seen.add(p)
            log(f"G-S6 imported module sha256 {p.relative_to(REPO).as_posix()} ({name}) {sha256_file(p)}")


# ---------------------------------------------------------------- raw files (G-S6 raw part, G-E file part)

def parse_names(names) -> tuple[dict, dict]:
    """people[pid] = {(1|2, trajectory): name}; session 1 = the earlier file-name date. gap[pid] = days.
    Dates are used for the order and the gap only; never logged or written. Counts in the return only."""
    by = {}
    bad = 0
    for nm in names:
        m = NAME.match(nm)
        if not m:
            bad += 1
            continue
        pid, traj = int(m.group(1)), m.group(2)
        d = datetime.date(int(m.group(3)), int(m.group(4)), int(m.group(5)))
        stamp = tuple(int(m.group(i)) for i in range(3, 10))
        by.setdefault(pid, {}).setdefault(d, []).append((stamp, traj, nm))
    people, gap, order_ok, shape_ok = {}, {}, 0, 0
    for pid in sorted(by):
        ds = sorted(by[pid])
        if len(ds) != 2:
            continue
        gap[pid] = (ds[1] - ds[0]).days
        people[pid] = {}
        for si, d in enumerate(ds, start=1):
            items = sorted(by[pid][d])
            trajs = [t for _s, t, _n in items]
            shape_ok += int(sorted(trajs) == ["repeats_long", "repeats_short", "sequential"])
            order_ok += int(trajs == ["repeats_long", "sequential", "repeats_short"])
            for _s, t, nm in items:
                people[pid][(si, t)] = nm
    info = dict(names=len(list(names)), name_pattern_misses=bad, numbers_2_sessions=len(people),
                sessions_3_trajectories=shape_ok, sessions_in_order=order_ok)
    return people, dict(info, gap=gap)


def scan_raw() -> dict:
    """G-E file part: the data folder holds only the 264 gesture files and the checksum list (no participant file,
    video, depth or zip). Counts only."""
    files = [p for p in RAW.rglob("*") if p.is_file()]
    h5 = [p for p in files if p.suffix == ".hdf5" and p.parent == RAW]
    other = [p for p in files if p not in h5 and p != SUMS]
    return dict(hdf5=len(h5), other_files=len(other), names=sorted(p.name for p in h5))


def check_raw(wanted: list[str] | None) -> dict:
    """G-S6 raw part: the checksum list SHA-256 and line count, then the SHA-256 of every listed file (wanted: a
    subset in the smoke run). Counts only."""
    fz = freeze()["raw"]
    out = dict(list_sha256_equal=sha256_file(SUMS) == fz["checksum_list_sha256"])
    lines = [x.split() for x in SUMS.read_text(encoding="utf-8").splitlines() if x.strip()]
    want = {ln[1].lstrip("*"): ln[0] for ln in lines}
    out["list_lines_264"] = len(want) == fz["checksum_list_lines"] == 264
    names = sorted(want) if wanted is None else sorted(wanted)
    miss = sum(1 for nm in names if nm not in want)
    neq = sum(1 for nm in names if nm in want and sha256_file(RAW / nm) != want[nm])
    out.update(files_checked=len(names), files_not_listed=miss, files_differ=neq)
    out["pass_"] = bool(out["list_sha256_equal"] and out["list_lines_264"] and miss == 0 and neq == 0)
    return out


# ---------------------------------------------------------------- earlier modules

class Earlier:
    """Handles (set by load_earlier)."""
    K7 = C7 = FT7 = RP7 = E = None


def load_earlier() -> type:
    if Earlier.C7 is not None:
        return Earlier
    check_own_pins()
    K7 = K.K7
    C7 = K.load_pinned("f716_e7_common", E7 + "e7_common.py", "e7_common")
    # point the F7.2.16 module at this card before it loads and patches the earlier modules
    C7.OUT, C7.out_dir, C7.log = OUT, out_dir, log
    C7.save = C7.stage = C7.write_once = C7.init_log = _forbidden
    C7._STATE["smoke"] = _STATE["smoke"]
    C7._STATE["t0"] = _STATE["t0"]
    E = C7.load_earlier()
    FT7 = K.load_pinned("f716_e7_fit", E7 + "e7_fit.py", "e7_fit")
    RP7 = K.load_pinned("f716_e7_replay", E7 + "e7_replay.py", "e7_replay")
    if K.gen("x", 1, (2,)).integers(1 << 30) != E.EC.gen("x", 1, (2,)).integers(1 << 30) or \
            K.gen("x", 1, (2,)).integers(1 << 30) != K7.gen("x", 1, (2,)).integers(1 << 30):
        raise SystemExit("p17_core.gen differs from the shared seed rule")
    Earlier.K7, Earlier.C7, Earlier.FT7, Earlier.RP7, Earlier.E = K7, C7, FT7, RP7, E
    return Earlier


def route_logs() -> None:
    E = Earlier.E
    E.C10._STATE["log"] = _STATE["log"]
    E.C10._STATE["smoke"] = _STATE["smoke"]
    E.C10._STATE["t0"] = _STATE["t0"]
    E.NC._STATE["log"] = _STATE["log"]
    Earlier.C7._STATE["log"] = _STATE["log"]
