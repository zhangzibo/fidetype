"""F7.2.12 shared setup: paths, write-once logs, stages, hash pins (G-S6, with the raw archives), the read-only,
hash-pinned imports of the earlier cards, the per-rate devices, and the two cluster bootstraps. Our own code,
Apache-2.0.

Module names. Each earlier file is loaded by path under a unique name (f710_sn_common, f710_sn_stack, ...,
f628_ei_grab). The F7.2.10 modules import each other by bare name (`import sn_common`), so the bare names are
aliases of the same module objects. No earlier run.py is registered under any name by this card (the name `run`
stays the F6.2.8 driver that ns_common loads for its own helpers; this card never calls it).

Every pin is checked BEFORE the file is executed: this card's freeze.json, then the F7.2.10, F7.2.9 and F6.2.11
freeze pins (code and data; changed wiki pages there are a record). Every earlier writer is blocked; every earlier
logger writes to this card's log; no earlier derived folder is written.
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

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXP = REPO / "experiments"
F710_DIR = EXP / "2026-12-26-firewall-emg-soft-nosignal"
F729_DIR = EXP / "2026-12-24-firewall-real-intent-replay"
F611_DIR = EXP / "2026-12-25-firewall-emg-nosignal"
F610_DIR = EXP / "2026-12-24-firewall-emg-gates"
F628_DIR = EXP / "2026-12-24-firewall-emg-intent"
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT = DATA / "derived" / "2026-12-28-firewall-fresh-emg"
RESULTS = HERE / "results"
FLOW_ZIP = DATA / "raw" / "grabmyoflow" / "grabmyo-flow-1.0.0.zip"
EPN107_RAR = DATA / "raw" / "emg-epn-107" / "Dataset_EMG-EPN-107.rar"
OZ_DIR = DATA / "raw" / "ozdemir2022"
OZ_LIST = DATA / "raw" / "ozdemir2022.sha256"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import fe_core as K  # noqa: E402

OWN = ("fe_core.py", "fe_common.py", "fe_fit.py", "fe_flow.py", "fe_replay.py", "fe_score.py", "fe_oz.py", "run.py",
       "launch.sh")
FROZEN = ("prereg.md", "power.py", "results/power.json")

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


def init_log(smoke: bool, tag: str = "") -> Path:
    """results/run.log, then run_<n>.log (one per process). A smoke run logs only to <OUT>/smoke/<tag>/smoke[_n].log
    (each tag is its own smoke folder; old smoke folders are kept)."""
    _STATE["smoke"] = smoke
    _STATE["tag"] = tag
    _STATE["t0"] = time.time()
    _STATE["log"] = _excl(out_dir() / "smoke.log") if smoke else _excl(RESULTS / "run.log")
    return _STATE["log"]


def log(msg: str) -> None:
    line = f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}"
    if _STATE["log"] is not None:
        with open(_STATE["log"], "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
    print(line, flush=True)


def out_dir() -> Path:
    if not _STATE["smoke"]:
        return OUT
    return OUT / "smoke" / _STATE["tag"] if _STATE["tag"] else OUT / "smoke"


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


def _forbidden(*_a, **_k):
    raise RuntimeError("earlier cards' files and derived folders are read-only in F7.2.12")


def peak_gb() -> float:
    m = sys.modules.get("ns_common")
    return m.peak_gb() if m is not None else float("nan")


# ---------------------------------------------------------------- G-S6 pins, checked before any earlier file runs

def check_own_pins() -> dict:
    fz = freeze()["sha256"]
    rec, bad = {}, []
    for k, v in fz.items():
        p = (HERE / k).resolve()
        ok = p.exists() and sha256_file(p) == v
        if k.startswith("../../wiki/"):
            rec[k] = ok
        elif not ok:
            bad.append(k)
    if bad:
        raise SystemExit(f"G-S6: pinned files differ from freeze.json: {bad}")
    return dict(n_pins=len(fz), wiki_pins_equal=rec)


def check_earlier_pins() -> dict:
    """F7.2.10, F7.2.9 and F6.2.11 freeze pins (the F7.2.10 rule; wiki pages there are a record)."""
    n, rec = 0, {}
    for d in (F710_DIR, F729_DIR, F611_DIR):
        for k, v in json.loads((d / "freeze.json").read_text(encoding="utf-8"))["sha256"].items():
            p = (d / k).resolve()
            ok = p.exists() and sha256_file(p) == v
            n += 1
            if k.startswith("../../wiki/"):
                rec[f"{d.name}:{k}"] = ok
            elif not ok:
                raise SystemExit(f"G-S6: {d.name} pin {k} differs")
    return dict(n_earlier_pins=n, wiki_pins_equal=rec)


def check_raw_archives(smoke: bool = False) -> dict:
    """G-S6: every raw archive SHA-256 equals the pinned value. Ozdemir: the per-file list is pinned; each of the
    40 files must equal its line in that list. GRABMyo: the F6.2.8 freeze value. smoke=True skips the two large
    zips (logged as skipped)."""
    raw = freeze()["raw_archives"]
    out = {}
    want = {FLOW_ZIP: raw["<bci-data>/raw/grabmyoflow/grabmyo-flow-1.0.0.zip"],
            EPN107_RAR: raw["<bci-data>/raw/emg-epn-107/Dataset_EMG-EPN-107.rar"]}
    f628 = json.loads((F628_DIR / "freeze.json").read_text(encoding="utf-8"))
    want[EARLIER_GRAB_ZIP()] = f628["inputs"]["grabmyo_zip"]["sha256"]
    for p, h in want.items():
        if smoke and p.stat().st_size > 1 << 30:
            out[p.name] = "skipped in the smoke run"
            continue
        ok = sha256_file(p) == h
        out[p.name] = ok
        if not ok:
            raise SystemExit(f"G-S6: raw archive {p.name} differs from its pin")
    lst = raw["<bci-data>/raw/ozdemir2022.sha256 (per-file list, 40 files)"]
    if sha256_file(OZ_LIST) != lst:
        raise SystemExit("G-S6: the Ozdemir file list differs from its pin")
    n = 0
    for line in OZ_LIST.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        h, name = line.split()[0], line.split()[-1].lstrip("*").replace("\\", "/").split("/")[-1]
        if sha256_file(OZ_DIR / name) != h:
            raise SystemExit(f"G-S6: Ozdemir file {name} differs from the list")
        n += 1
    if n != 40:
        raise SystemExit(f"G-S6: Ozdemir list has {n} files, not 40")
    out["ozdemir_files_equal"] = n
    return out


def EARLIER_GRAB_ZIP() -> Path:
    return DATA / "raw" / "grabmyo" / "grabmyo-1.1.0.zip"


# ---------------------------------------------------------------- loading earlier modules by path

def _load(unique: str, path: Path, bare: str | None = None):
    rel = os.path.relpath(path, HERE).replace("\\", "/")
    want = freeze()["sha256"].get(rel)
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


class Earlier:
    """Handles to the earlier modules (set by load_earlier)."""
    C10 = ST = SL = A = SS = EG = None
    L = TR = FIT = EN = S = RTC = NC = EC = None
    N = NE = NG = SC = F10 = CORE = D = E = GG10 = S10 = None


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
    EG = _load("f628_ei_grab", F628_DIR / "ei_grab.py", "ei_grab")
    if "run" in sys.modules and Path(sys.modules["run"].__file__).resolve().parent != F628_DIR:
        raise SystemExit("`run` is not the F6.2.8 driver")
    for m in (C10,):
        m.save = m.write_once = m.stage = m.init_log = m.log_script_hashes = _forbidden
        m.OUT = OUT
        m.out_dir = out_dir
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
    EG.D.save = _forbidden
    for m in (C10, ST, SL, A, SS, EG, C10.RTC, C10.L, C10.TR, C10.FIT, C10.EN, C10.S, C10.RNS):
        if hasattr(m, "log"):
            m.log = log
    E = Earlier
    E.C10, E.ST, E.SL, E.A, E.SS, E.EG = C10, ST, SL, A, SS, EG
    E.L, E.TR, E.FIT, E.EN, E.S, E.RTC, E.NC, E.EC = C10.L, C10.TR, C10.FIT, C10.EN, C10.S, C10.RTC, NC, C10.EC
    E.N, E.NE, E.NG, E.SC, E.F10, E.CORE = C10.N, C10.NE, C10.NG, C10.SC, C10.F10, C10.CORE
    E.D, E.E, E.GG10, E.S10 = C10.D, C10.E, C10.GG10, C10.S10
    if K.gen("x", 1, (2,)).integers(1 << 30) != E.EC.gen("x", 1, (2,)).integers(1 << 30):
        raise SystemExit("fe_core.gen differs from the shared seed rule")
    return Earlier


def route_logs() -> None:
    E = Earlier
    E.C10._STATE["log"] = _STATE["log"]
    E.C10._STATE["smoke"] = _STATE["smoke"]
    E.NC._STATE["log"] = _STATE["log"]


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
        if (EXP in p.parents or (REPO / "src") in p.parents) and HERE not in p.parents and p not in seen:
            seen.add(p)
            log(f"G-S6 imported module sha256 {p.relative_to(REPO).as_posix()} ({name}) {sha256_file(p)}")


# ---------------------------------------------------------------- per-rate devices (prereg 3, 8.3)

class Variant:
    """Devices of one (channel set, rate): the F6.2.8 Device, the F6.2.10 GateDev, the F6.2.11 CtxDev."""

    def __init__(self, names: tuple, rate: str, base_fs: float = K.BASE_FS, q: int | None = None):
        E = Earlier
        rp = K.rate_params(rate, base_fs, q)
        self.names, self.rate, self.q, self.fs, self.rp = tuple(names), rate, rp["q"], rp["fs"], rp
        self.C = len(names)
        self.dev = E.CORE.make_device("grab" if base_fs == K.BASE_FS else "oz", rp["fs"], rp["step"], rp["band"],
                                      None, rp["rail"], gt_window_s=rp["gt_window_s"])
        self.gdev = E.F10.GateDev("grab", rp["fs"], rp["step"], rp["rail"], rp["gate_low"], rp["gate_high"],
                                  rp["clamp_s"], rp["clamp_rho"], rp["clamp_kappa"])
        self.cdev = E.N.CtxDev("grab", rp["fs"], rp["step"], rp["lag1"], rp["ctx_s"], rp["band"])
        self.blk = rp["adv_blk"]
        self.rail = rp["rail"]

    def native_equal(self) -> dict:
        """At 2,048 Hz every device equals the frozen GRABMyo device (F6.2.8, F6.2.10, F6.2.11)."""
        E = Earlier
        d0 = E.GG10.GRAB_DEV
        return dict(device=bool(self.dev.fs == d0.fs and self.dev.step == d0.step and np.array_equal(self.dev.sos, d0.sos)
                                and self.dev.rail == d0.rail and self.dev.gt_window_s == d0.gt_window_s),
                    gate=self.gdev == E.F10.GRAB_G, ctx=self.cdev == E.N.GRAB_C, blk=self.blk == E.NG.BLK_250MS,
                    rail=self.rail == E.NG.ADC)


# ---------------------------------------------------------------- bootstraps (prereg 9)

def boot(purpose: str, key: tuple, n: int, reps: int):
    b = K.Boot(purpose, key, n, reps)
    b.stat = lambda fn, line=None, side=None: Earlier.S.Boot.stat(b, fn, line, side)
    return b
