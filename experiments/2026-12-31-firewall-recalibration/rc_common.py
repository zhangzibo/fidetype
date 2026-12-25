"""F7.2.15 shared setup: paths, write-once logs, stages, hash pins (G-S6), and the read-only, hash-pinned imports.

Module names. The F7.2.12 files load by path under unique names (f712_fe_core, f712_fe_common, f712_fe_fit,
f712_fe_flow, f712_fe_replay, f712_fe_score); F7.2.12 then loads F7.2.10, F7.2.9 and F6.2.x by its own pinned rule.
The F7.2.13 files ho_core, ho_common and ho_replay load by path as f713_ho_*; this card fills the ho_common handles
with the F7.2.12 modules it loaded (it never calls the F7.2.13 load_earlier, whose pins name the pre-redaction
F7.2.12 run.log). The bare names are aliases of the same objects. No earlier run.py is loaded. Every earlier writer
is blocked; every earlier logger writes to this card's log. Earlier derived folders are read only. Our own code,
Apache-2.0.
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
F712_DIR = EXP / "2026-12-28-firewall-fresh-emg"
F713_DIR = EXP / "2026-12-29-firewall-heldout-cause"
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT = DATA / "derived" / "2026-12-31-firewall-recalibration"
F712_OUT = DATA / "derived" / "2026-12-28-firewall-fresh-emg"
F628_OUT = DATA / "derived" / "2026-12-24-firewall-emg-intent"
RESULTS = HERE / "results"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import rc_core as H  # noqa: E402

OWN = ("rc_core.py", "rc_common.py", "rc_fit.py", "rc_replay.py", "rc_score.py", "run.py", "launch.sh")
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
    """Stage file under <OUT>; the log names the stage without the participant number (public log)."""
    p = out_dir() / f"{name}.pkl"
    shown = re.sub(r"_p\d+$", "_p*", name)
    if p.exists():
        log(f"reuse stage {shown}")
        return load(p)
    t0 = time.time()
    r = fn(*a, **k)
    save(p, r)
    log(f"stage {shown} done in {time.time() - t0:.0f} s; peak RAM {peak_gb():.2f} GB")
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
    if time.time() - _STATE["t0"] > H.LIMIT_S:
        log(f"STOP RULE: {H.LIMIT_S} s passed at {where}; nothing partial is scored")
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
    return m.peak_gb() if m is not None else float("nan")


def _forbidden(*_a, **_k):
    raise RuntimeError("earlier cards' files and derived folders are read-only in F7.2.13")


# ---------------------------------------------------------------- G-S6 pins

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


def derived(name: str):
    """A derived file of an earlier card, read only, SHA-256 equal to its pin (freeze.json derived_pins, N1)."""
    pins = freeze()["derived_pins"]
    p = DATA / "derived" / name
    if name not in pins or sha256_file(p) != pins[name]:
        raise SystemExit(f"G-S6: derived file {name} is not pinned or differs")
    return load(p)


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
    spec = importlib.util.spec_from_file_location(unique, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[unique] = mod
    if bare is not None:
        sys.modules[bare] = mod
    spec.loader.exec_module(mod)
    return mod


class F:
    """Handles: K12 fe_core, FC fe_common, FF fe_fit, FL fe_flow, FRP fe_replay, FSC fe_score, E = FC.Earlier;
    HC f713 ho_common, HR f713 ho_replay."""
    K12 = FC = FF = FL = FRP = FSC = E = HC = HR = None


def load_earlier() -> type:
    if F.FC is not None:
        return F
    check_own_pins()
    for bare in ("fe_common", "ho_common", "ho_replay"):
        if bare in sys.modules:
            raise SystemExit(f"module {bare} is already loaded under a bare name")
    F.K12 = _load("f712_fe_core", F712_DIR / "fe_core.py", "fe_core")
    F.FC = _load("f712_fe_common", F712_DIR / "fe_common.py", "fe_common")
    F.FC.load_earlier()           # F7.2.12 pins (its freeze) and the F7.2.10 / F7.2.9 / F6.2.x modules
    F.FF = _load("f712_fe_fit", F712_DIR / "fe_fit.py", "fe_fit")
    F.FL = _load("f712_fe_flow", F712_DIR / "fe_flow.py", "fe_flow")
    F.FRP = _load("f712_fe_replay", F712_DIR / "fe_replay.py", "fe_replay")
    F.FSC = _load("f712_fe_score", F712_DIR / "fe_score.py", "fe_score")
    F.E = F.FC.Earlier
    _load("f713_ho_core", F713_DIR / "ho_core.py", "ho_core")
    F.HC = _load("f713_ho_common", F713_DIR / "ho_common.py", "ho_common")
    F.HR = _load("f713_ho_replay", F713_DIR / "ho_replay.py", "ho_replay")
    for nm in ("K12", "FC", "FF", "FL", "FRP", "E"):
        setattr(F.HC.F, nm, getattr(F, nm))
    for nm in ("save", "stage", "write_once", "init_log", "log_script_hashes"):
        setattr(F.FC, nm, _forbidden)
        setattr(F.HC, nm, _forbidden)
    F.HC.load_earlier = _forbidden
    F.FC.log = log
    F.HC.log = log
    if H.gen("x", 1, (2,)).integers(1 << 30) != F.E.EC.gen("x", 1, (2,)).integers(1 << 30):
        raise SystemExit("rc_core.gen differs from the shared seed rule")
    return F


def route_logs() -> None:
    F.FC._STATE["log"] = _STATE["log"]
    F.HC._STATE["log"] = _STATE["log"]
    F.FC._STATE["smoke"] = False      # F7.2.12 smoke paths stay off; its writers are blocked anyway
    F.FC._STATE["t0"] = _STATE["t0"]
    F.FC.route_logs()
    for m in (F.E.C10, F.E.ST, F.E.SL, F.E.A, F.E.SS, F.E.EG, F.E.RTC, F.E.L, F.E.TR, F.E.FIT, F.E.EN, F.E.S):
        if hasattr(m, "log"):
            m.log = log


def log_script_hashes() -> None:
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
