"""F7.2.21 shared setup: paths, write-once logs, stages, hash pins (G-S6), and the read-only, hash-pinned F7.2.16
modules. Our own code, Apache-2.0.

Module loading. The six F7.2.16 modules (e7_core, e7_common, e7_read, e7_fit, e7_replay, e7_score) and its
structure/meta.py load by path under their own bare names; each SHA-256 must equal this card's freeze.json
reused_pins. e7_common.load_earlier() then loads F7.2.10, F7.2.9, F6.2.11, F6.2.10 and F6.2.8 by the F7.2.16 rule
(its own freeze.json pins, unchanged). Then every writer of e7_common (save, stage, write_once, init_log, out_dir)
is blocked, its log and stop-rule clock are this card's, and every earlier logger writes to this card's log.
The F7.2.16 derived folder is read only, and only for the G-R10 fit files (pinned here) and the G-R9 inputs
(pinned by F7.2.16).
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

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXP = REPO / "experiments"
F716 = EXP / "2027-01-01-firewall-epn107"
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT = DATA / "derived" / "2027-01-07-firewall-person-floors"
F716_OUT = DATA / "derived" / "2027-01-01-firewall-epn107"
RESULTS = HERE / "results"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import pfl_core as P  # noqa: E402

OWN = ("pfl_core.py", "pfl_common.py", "pfl_read.py", "pfl_fit.py", "pfl_replay.py", "pfl_score.py", "run.py",
       "launch.sh")
E7_MODULES = ("e7_core", "e7_common", "e7_read", "e7_fit", "e7_replay", "e7_score")
_STATE = dict(log=None, smoke=False, t0=time.time(), tag="")


class X:
    """Handles: K7 (e7_core), C7 (e7_common), R7 (e7_read), FT (e7_fit), RP (e7_replay), SC7 (e7_score), META,
    E (the F7.2.16 Earlier handles)."""
    K7 = C7 = R7 = FT = RP = SC7 = META = E = None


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
    p = out_dir() / f"{name}.pkl"
    if p.exists():
        log(f"reuse stage {re.sub(r'_[0-9_]+$', '_*', name)}")
        return load(p)
    t0 = time.time()
    r = fn(*a, **k)
    save(p, r)
    log(f"stage {re.sub(r'_[0-9_]+$', '_*', name)} done in {time.time() - t0:.0f} s; peak RAM {peak_gb():.2f} GB")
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
    if time.time() - _STATE["t0"] > P.LIMIT_S:
        log(f"STOP RULE: {P.LIMIT_S} s passed at {where}; nothing partial is scored")
        raise SystemExit(4)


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
    if X.C7 is not None:
        return X.C7.peak_gb()
    return float("nan")


def _forbidden(*_a, **_k):
    raise RuntimeError("earlier cards' writers and derived folders are read-only in F7.2.21")


# ---------------------------------------------------------------- G-S6 pins

def check_own_pins() -> dict:
    fz = freeze()
    bad = [k for k, v in fz["own_pins"].items() if not (HERE / k).exists() or sha256_file(HERE / k) != v]
    if bad:
        raise SystemExit(f"G-S6: own pinned files differ from freeze.json: {bad}")
    rec = {}
    for k, v in fz["reused_pins"].items():
        ok = (REPO / k).exists() and sha256_file(REPO / k) == v
        if k.startswith("wiki/"):
            rec[k] = ok
        elif not ok:
            raise SystemExit(f"G-S6: reused pin {k} differs")
    return dict(n_own=len(fz["own_pins"]), n_reused=len(fz["reused_pins"]), wiki_pins_equal=rec)


def f716_fit(d: int, j: int) -> bytes:
    """G-R10 input: the F7.2.16 fit file of (d, j), read only, SHA-256 equal to freeze.json derived_pins."""
    name = f"2027-01-01-firewall-epn107/fit_{d}_{j}.pkl"
    pins = freeze()["derived_pins"]["files"]
    p = DATA / "derived" / name
    if name not in pins or sha256_file(p) != pins[name]:
        raise SystemExit(f"G-R10: derived file {name} is not pinned or differs")
    return p.read_bytes()


# ---------------------------------------------------------------- F7.2.16 modules

def _load(bare: str, path: Path):
    rel = path.resolve().relative_to(REPO).as_posix()
    want = freeze()["reused_pins"].get(rel)
    if want is None or sha256_file(path) != want:
        raise SystemExit(f"G-S6: {rel} is not pinned or differs from freeze.json")
    if bare in sys.modules:
        mod = sys.modules[bare]
        if Path(getattr(mod, "__file__", "")).resolve() != path.resolve():
            raise SystemExit(f"module name {bare} is taken by {getattr(mod, '__file__', None)}")
        return mod
    spec = importlib.util.spec_from_file_location(bare, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[bare] = mod
    spec.loader.exec_module(mod)
    return mod


def load_f716(load_chain: bool = True) -> type:
    """The F7.2.16 modules (pinned here) and, with load_chain, the earlier chain through e7_common.load_earlier."""
    if X.K7 is None:
        check_own_pins()
        mods = {b: _load(b, F716 / f"{b}.py") for b in E7_MODULES}
        X.K7, X.C7, X.R7, X.FT, X.RP, X.SC7 = (mods[b] for b in E7_MODULES)
        C7 = X.C7
        for nm in ("save", "stage", "write_once", "init_log", "out_dir"):
            setattr(C7, nm, _forbidden)
        C7.log = log
        C7.check_time = check_time
        C7._STATE["log"] = _STATE["log"]
        C7._STATE["smoke"] = _STATE["smoke"]
        C7._STATE["t0"] = _STATE["t0"]
        if X.K7.gen("x", 1, (2,)).integers(1 << 30) != P.gen("x", 1, (2,)).integers(1 << 30):
            raise SystemExit("pfl_core.gen differs from the shared seed rule")
    if load_chain and X.E is None:
        X.E = X.C7.load_earlier()        # checks the F7.2.16 own pins, its code pins and the earlier freezes
        X.C7.route_logs()
        X.META = X.C7.load_meta()
        rel = (F716 / "structure" / "meta.py").resolve().relative_to(REPO).as_posix()
        if sha256_file(F716 / "structure" / "meta.py") != freeze()["reused_pins"][rel]:
            raise SystemExit("G-S6: structure/meta.py differs")
    return X


def log_script_hashes() -> None:
    for f in OWN:
        p = HERE / f
        log(f"G-S6 script sha256 {f} {sha256_file(p) if p.exists() else 'absent'}")
    for f, v in freeze()["own_pins"].items():
        log(f"G-S6 frozen sha256 {f} {v}")
    log(f"G-S6 frozen sha256 freeze.json {sha256_file(HERE / 'freeze.json')}")
    seen = set()
    for name, mod in sorted(sys.modules.items()):
        fp = getattr(mod, "__file__", None)
        if not fp:
            continue
        p = Path(fp).resolve()
        if (EXP in p.parents or (REPO / "src") in p.parents) and p not in seen and p.parent != HERE:
            seen.add(p)
            log(f"G-S6 imported module sha256 {p.relative_to(REPO).as_posix()} ({name}) {sha256_file(p)}")
