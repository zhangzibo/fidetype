"""F7.2.10 shared setup: paths, masters, seeds, write-once logs, hash pins, and the read-only imports of the
F6.2.11 modules (ns_*.py, which load F6.2.10 and F6.2.8) and of the F7.2.9 replay engine (rt_*.py).
Our own code, Apache-2.0.

Import order matters. ns_common puts the F6.2.8 folder first while the F6.2.10 modules load, so the module name
`run` is always the F6.2.8 driver. The F7.2.9 folder is appended after that; its driver run.py is never imported
(this card copies the few lines it needs). The F6.2.11 driver run.py is never imported either.
Every earlier logger is routed to this card's log; every earlier writer is blocked.
"""
from __future__ import annotations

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
REPO = HERE.parents[1]
EXP = REPO / "experiments"
F611_DIR = EXP / "2026-12-25-firewall-emg-nosignal"
F729_DIR = EXP / "2026-12-24-firewall-real-intent-replay"
F610_DIR = EXP / "2026-12-24-firewall-emg-gates"
F628_DIR = EXP / "2026-12-24-firewall-emg-intent"
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT = DATA / "derived" / "2026-12-26-firewall-emg-soft-nosignal"
RESULTS = HERE / "results"

M = 2026122600
MASTERS = {f"q{i}": 2026122601 + i for i in range(5)}
SPARES = [2026122606 + i for i in range(4)]
CONDITIONS = {"clean": 0, "drift": 1}
ALPHA_T = {0: 0.10, 1: 0.05}
NS_LINE = 0.001        # H1a
M3_LINE = 1.10         # H1b
LOST_LINE = 0.005      # H1c
FV_LINE = 0.10         # H1d
HARD_Q = 0.01          # DSb hard level (percent units, as numpy percentile)
SOFT_Q = 0.5           # M3b level (frozen)
REPS = 10000
REPS_REPORT = 2000
LIMIT_S = 3 * 3600

OWN = ("sn_common.py", "sn_stack.py", "sn_layer.py", "sn_arms.py", "sn_score.py", "run.py", "launch.sh")
FROZEN = ("prereg.md", "power.py", "results/power.json")

_STATE = dict(log=None, smoke=False, t0=time.time())


# ---------------------------------------------------------------- logging, write-once files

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


def init_log(smoke: bool) -> Path:
    """results/run.log, then run_<n>.log (one per process). A smoke run logs only to <OUT>/smoke/smoke[_n].log."""
    _STATE["smoke"] = smoke
    _STATE["log"] = _excl(out_dir() / "smoke.log") if smoke else _excl(RESULTS / "run.log")
    return _STATE["log"]


def log(msg: str) -> None:
    line = f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}"
    if _STATE["log"] is not None:
        with open(_STATE["log"], "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
    print(line, flush=True)


def out_dir() -> Path:
    return OUT / "smoke" if _STATE["smoke"] else OUT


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
    """Checkpoint of one stage under <OUT> (or <OUT>/smoke)."""
    p = out_dir() / f"{name}.pkl"
    if p.exists():
        log(f"reuse stage {name}")
        return load(p)
    t0 = time.time()
    r = fn(*a, **k)
    save(p, r)
    log(f"stage {name} done in {time.time() - t0:.0f} s; peak RAM {peak_gb():.2f} GB")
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
    if time.time() - _STATE["t0"] > LIMIT_S:
        log(f"STOP RULE: {LIMIT_S} s passed at {where}; nothing partial is scored")
        raise SystemExit(4)


def jbytes(obj) -> bytes:
    return (json.dumps(obj, indent=1, sort_keys=True, default=_np) + "\n").encode("utf-8")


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


def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def freeze() -> dict:
    return json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))


def _forbidden(*_a, **_k):
    raise RuntimeError("earlier cards' files and derived folders are read-only in F7.2.10")


# ---------------------------------------------------------------- hash pins before any import of earlier code

def check_pins() -> dict:
    """G-S6 (dependency part): every file pinned in this card's freeze.json equals its bytes on disk. Code and
    data pins of the F7.2.9 and F6.2.11 freeze files are checked too (wiki pages there: record only)."""
    fz = freeze()["sha256"]
    bad = [k for k, v in fz.items() if sha256_file((HERE / k).resolve()) != v]
    if bad:
        raise SystemExit(f"G-S6: pinned files differ from freeze.json: {bad}")
    rec, n = {}, 0
    for d in (F729_DIR, F611_DIR):
        for k, v in json.loads((d / "freeze.json").read_text(encoding="utf-8"))["sha256"].items():
            p = (d / k).resolve()
            ok = p.exists() and sha256_file(p) == v
            n += 1
            if k.startswith("../../wiki/"):
                rec[f"{d.name}:{k}"] = ok          # a changed wiki page is a record, not a stop
            elif not ok:
                raise SystemExit(f"G-S6: {d.name} pin {k} differs")
    return dict(n_pins=len(fz), n_earlier_pins=n, wiki_pins_equal=rec)


# ---------------------------------------------------------------- earlier modules (read only)

_saved = list(sys.path)
sys.path.insert(0, str(F611_DIR))
import ns_common as NC  # noqa: E402  (F6.2.11; puts F6.2.8 first while the F6.2.10 modules load)

NC._STATE["smoke"] = False           # ns_* read paths point at the F6.2.11 derived folder (read only)
NC.save = NC.write_once = NC.stage = _forbidden
NC.init_log = _forbidden
NC.log_script_hashes = _forbidden
import ns_feat as N  # noqa: E402
import ns_epn as NE  # noqa: E402
import ns_grab as NG  # noqa: E402
import ns_score as SC  # noqa: E402

for _m in (NE, NG, SC):
    for _n in ("save", "stage", "write_once"):
        if hasattr(_m, _n):
            setattr(_m, _n, _forbidden)
sys.path[:] = [p for p in sys.path if p != str(F611_DIR)] + [str(F611_DIR)]
if str(F729_DIR) not in sys.path:
    sys.path.append(str(F729_DIR))
import rt_common as RTC  # noqa: E402  (F7.2.9)

RTC.add_deviation = RTC.start_log = RTC.write_once = _forbidden
RTC.LOG = OUT / "never_written.log"   # rt_common.log is replaced below; this path is never opened
import rt_layer as L  # noqa: E402
import rt_trace as TR  # noqa: E402
import rt_fit as FIT  # noqa: E402
import rt_engine as EN  # noqa: E402
import rt_score as S  # noqa: E402
import rt_ns as RNS  # noqa: E402

for _m in (RTC, L, TR, FIT, EN, S, RNS):
    if hasattr(_m, "log"):
        _m.log = log
for _m in (TR,):
    if hasattr(_m, "build_all"):
        _m.build_all = _forbidden
_ = _saved

F10, CORE, EC, E, D, P10, GG10, S10, G10 = NC.F10, NC.CORE, NC.EC, NC.E, NC.D, NC.P10, NC.GG10, NC.S10, NC.G10


def route_nc_log() -> None:
    """After init_log: every earlier logger writes to this card's log (ns_common keeps its own pointer)."""
    NC._STATE["log"] = _STATE["log"]


def gen(purpose: str, master: int, key: tuple = ()) -> np.random.Generator:
    return RTC.gen(purpose, master, tuple(int(k) for k in key))


def peak_gb() -> float:
    return NC.peak_gb()


class SBoot(S.Boot):
    """Prereg 9: ErrP-person cluster bootstrap, seed gen('sns_boot', M, (c,)) (F7.2.9 Boot otherwise)."""

    def __init__(self, c: str, n_clusters: int = 16, reps: int = REPS, purpose: str = "sns_boot"):
        g = gen(purpose, M, (CONDITIONS[c],))
        self.n = n_clusters
        self.reps = reps
        self.W = g.multinomial(n_clusters, np.full(n_clusters, 1 / n_clusters), size=reps).astype(float)
        self.J = 1.0 - np.eye(n_clusters)


def log_script_hashes() -> None:
    """G-S6: own scripts, frozen files and every imported earlier module, at run start (before any data read)."""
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
        if EXP in p.parents and HERE not in p.parents and p not in seen:
            seen.add(p)
            log(f"G-S6 imported module sha256 {p.relative_to(REPO).as_posix()} ({name}) {sha256_file(p)}")
