"""F6.2.10 shared paths, seeds, logging and write-once output (prereg F6.2.9 sections 2, 12). Our own code, Apache-2.0.

Imports the F6.2.8 modules of ../2026-12-24-firewall-emg-intent/ read-only. Their logger and their cache writer are
replaced at import, so no F6.2.8 file or F6.2.8 derived file can be written from this card.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "2026-12-24-firewall-emg-intent"
sys.path.insert(1, str(OLD))

import ei_common as EC  # noqa: E402
import ei_core as CORE  # noqa: E402
import ei_data as D  # noqa: E402
import ei_eval as E  # noqa: E402

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT9 = DATA / "derived" / "2026-12-24-firewall-emg-gates"
OLD_OUT = EC.OUT
RESULTS = HERE / "results"
M9 = 2026122455
M8 = EC.M
ALPHA_R = 0.01

OWN_SCRIPTS = ("eg_common.py", "eg_feat.py", "eg_epn.py", "eg_grab.py", "eg_score.py", "eg_run.py")
OLD_MODULES = ("ei_common.py", "ei_core.py", "ei_data.py", "ei_eval.py", "ei_score.py", "run.py")


def gen9(purpose: str, key: tuple[int, ...] = ()) -> np.random.Generator:
    return EC.gen(purpose, M9, key)


def sha256_file(p: Path) -> str:
    return EC.sha256_file(p)


def log(msg: str) -> None:
    RESULTS.mkdir(exist_ok=True)
    line = f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}"
    with open(RESULTS / "run.log", "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")
    print(line, flush=True)


def _forbidden(*_a, **_k):
    raise RuntimeError("F6.2.8 files are read-only in F6.2.10")


import run as OLDRUN  # noqa: E402  (F6.2.8 driver, imported for its helpers only; main() is never called)
import ei_score as OLDSCORE  # noqa: E402

# F6.2.8 helpers must never write: route their loggers to ours and block their cache writer.
EC.log = log
OLDRUN.log = log
OLDSCORE.log = log
D.save = _forbidden
OLDRUN.stage = _forbidden


def save(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(path)


def load(path: Path):
    with open(path, "rb") as f:
        return pickle.load(f)


def stage(name: str, fn, *a, **k):
    p = OUT9 / f"{name}.pkl"
    if p.exists():
        log(f"reuse {name}")
        return load(p)
    import time
    t0 = time.time()
    r = fn(*a, **k)
    save(p, r)
    log(f"done {name} in {time.time() - t0:.0f} s")
    return r


def old_stage(name: str):
    return D.load(OLD_OUT / f"{name}.pkl")


def json_bytes(obj) -> bytes:
    return EC.json_dumps(obj)


def write_once(path: Path, b: bytes) -> Path:
    """Exclusive create. If the path exists, write <stem>_<n><suffix> with the next free n."""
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
    """Gate G-S: every own script and every imported F6.2.8 module, before any data read."""
    for f in OWN_SCRIPTS:
        p = HERE / f
        log(f"G-S script sha256 {f} {sha256_file(p) if p.exists() else 'absent'}")
    for f in OLD_MODULES:
        log(f"G-S f628 module sha256 {f} {sha256_file(OLD / f)}")
    for f in ("prereg.md", "power.py", "results/power.json"):
        log(f"G-S frozen sha256 {f} {sha256_file(HERE / f)}")
