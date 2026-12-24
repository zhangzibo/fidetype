"""F7.2.11 shared setup: paths, write-once logs, stages, hash pins (G-S6) and the read-only, hash-pinned imports of
the F7.2.10 card (sn_*.py and its run.py), which load the F7.2.9 engine, the F6.2.11 / F6.2.10 / F6.2.8 modules,
and of the F5.4.3 card (run.py, for the X-IK recipe). Our own code, Apache-2.0.

Module names. Each earlier file is loaded by path under a unique name (f710_sn_common, f710_sn_stack, ...,
f710_run, f543_run). The F7.2.10 modules import each other by bare name (`import sn_common`), so the bare names
sn_common, sn_stack, sn_layer, sn_arms and sn_score are aliases of the same module objects. No earlier run.py is
ever registered as `run` (that name stays the F6.2.8 driver, which ns_common loads).

Every pin is checked BEFORE the file is executed: this card's freeze.json, then the F7.2.10, F7.2.9 and F6.2.11
freeze pins (code and data; changed wiki pages there are a record).
Every earlier writer is blocked; every earlier logger writes to this card's log; no earlier derived folder is written.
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
F543_DIR = EXP / "2026-12-23-firewall-pooled-errp"
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT = DATA / "derived" / "2026-12-27-firewall-kueper-pairing"
RESULTS = HERE / "results"
F543_OUT = DATA / "derived" / "2026-12-23-firewall-pooled-errp"
KUEPER_ZIP = DATA / "raw" / "kueper2024-orthosis-errp" / "EEG.zip"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import kp_core as K  # noqa: E402

OWN = ("kp_core.py", "kp_common.py", "kp_errp.py", "kp_score.py", "run.py", "launch.sh")
FROZEN = ("prereg.md", "power.py", "results/power.json")

_STATE = dict(log=None, smoke=False, t0=time.time())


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


def init_log(smoke: bool) -> Path:
    """results/run.log, then run_<n>.log (one per process). A smoke run logs only to <OUT>/smoke/smoke[_n].log."""
    _STATE["smoke"] = smoke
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
    raise RuntimeError("earlier cards' files and derived folders are read-only in F7.2.11")


def peak_gb() -> float:
    """Peak working set of this process in GB (Windows); NaN elsewhere (ns_common.peak_gb once it is loaded)."""
    m = sys.modules.get("ns_common")
    return m.peak_gb() if m is not None else float("nan")


# ---------------------------------------------------------------- G-S6 pins, checked before any earlier file runs

def check_own_pins() -> dict:
    """Every file pinned in this card's freeze.json equals its bytes on disk. A changed wiki page is a record,
    not a stop (the F7.2.10 rule)."""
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


def check_input_pins(with_zip: bool = True) -> dict:
    """The Kueper inputs (bytes only): F5.4.3 cache, X-IK per-trial file, meta file and EEG.zip."""
    inp = freeze()["inputs"]
    paths = dict(kueper_cache_npz=F543_OUT / "kueper_cache.npz", per_trial_X_IK_npz=F543_OUT / "per_trial_X_IK.npz",
                 kueper_meta_json=F543_OUT / "kueper_meta.json")
    if with_zip:
        paths["kueper_eeg_zip"] = KUEPER_ZIP
    out = {}
    for k, p in paths.items():
        ok = p.exists() and sha256_file(p) == inp[k]["sha256"]
        if not ok:
            raise SystemExit(f"G-S6: input {k} differs from freeze.json")
        out[k] = True
    return out


def check_earlier_pins() -> dict:
    """F7.2.10 pins (its freeze.json sha256), then the code and data pins of the F7.2.9 and F6.2.11 freeze files.
    Same rule as F7.2.10 sn_common.check_pins (re-implemented so that it runs before any earlier file executes)."""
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
    C10 = ST = SL = A = SS = R10 = F543 = None
    L = TR = FIT = EN = S = RTC = NC = EC = None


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
    R10 = _load("f710_run", F710_DIR / "run.py")          # helpers only; main() is never called
    F543 = _load("f543_run", F543_DIR / "run.py")         # X-IK recipe functions; main() is never called
    if "run" in sys.modules and Path(sys.modules["run"].__file__).resolve().parent in (F710_DIR, F543_DIR):
        raise SystemExit("an earlier run.py is registered as `run`")
    # block every earlier writer; route every earlier logger to this card's log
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
    for m in (C10, ST, SL, A, SS, R10, C10.RTC, C10.L, C10.TR, C10.FIT, C10.EN, C10.S, C10.RNS):
        if hasattr(m, "log"):
            m.log = log
    F543.OUT = F543_OUT        # read only: build_kueper loads the cache; a missing cache stops below
    Earlier.C10, Earlier.ST, Earlier.SL, Earlier.A, Earlier.SS, Earlier.R10, Earlier.F543 = C10, ST, SL, A, SS, R10, F543
    Earlier.L, Earlier.TR, Earlier.FIT, Earlier.EN, Earlier.S = C10.L, C10.TR, C10.FIT, C10.EN, C10.S
    Earlier.RTC, Earlier.NC, Earlier.EC = C10.RTC, C10.NC, C10.EC
    return Earlier


def route_logs() -> None:
    """After init_log: the F7.2.10 and F6.2.11 loggers write to this card's log file."""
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


class KBoot:
    """Prereg 11: Kueper-person cluster bootstrap (8 clusters), seed gen(purpose, M, (0,)); rt_score.Boot.stat."""

    def __init__(self, reps: int = K.REPS, purpose: str = "kp_boot"):
        S = Earlier.S
        g = K.gen(purpose, K.M, (K.CI,))
        self.n = K.N_KP
        self.reps = reps
        self.W = g.multinomial(K.N_KP, np.full(K.N_KP, 1 / K.N_KP), size=reps).astype(float)
        self.J = 1.0 - np.eye(K.N_KP)
        self._stat = S.Boot.stat

    def stat(self, fn, line=None, side=None) -> dict:
        return self._stat(self, fn, line, side)
