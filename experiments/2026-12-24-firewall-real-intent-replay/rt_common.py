"""Shared constants and helpers of card F7.2.9 (prereg sections 2-6).

Module names carry the prefix rt_ so that they never clash with the main replay (common.py, ...), the
budget-fix (bf_*.py) or the F6.2.8 (ei_*.py) modules in one Python process.
Committed modules of earlier cards are imported by path and hash-checked against freeze.json; never edited.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT_DIR = DATA / "derived" / "2026-12-24-firewall-real-intent-replay"
EI_OUT = DATA / "derived" / "2026-12-24-firewall-emg-intent"
PAIRING_DIR = DATA / "derived" / "2026-12-23-firewall-replay-pairing"
CACHE = DATA / "derived" / "2026-12-21-ghost-iwane-fresh" / "epochs_cache.npz"
EXP = REPO / "experiments"
MAIN_DIR = EXP / "2026-12-24-firewall-main-replay"
BF_DIR = EXP / "2026-12-24-firewall-budget-fix"
EI_DIR = EXP / "2026-12-24-firewall-emg-intent"
SAMPLER = EXP / "2026-12-23-firewall-replay-pairing" / "sampler.py"
GATES_DIR = EXP / "2026-12-24-firewall-emg-gates"
GATES_OUT = DATA / "derived" / "2026-12-24-firewall-emg-gates"
IMPORT_FILES = ["../2026-12-24-firewall-main-replay/routers.py", "../2026-12-24-firewall-budget-fix/bf_common.py",
                "../2026-12-24-firewall-budget-fix/bf_replay.py", "../2026-12-24-firewall-emg-intent/ei_core.py",
                "../2026-12-24-firewall-emg-intent/ei_eval.py", "../2026-12-24-firewall-emg-intent/ei_common.py",
                "../2026-12-24-firewall-emg-intent/ei_data.py", "../2026-12-24-firewall-emg-intent/run.py",
                "../2026-12-23-firewall-replay-pairing/sampler.py", "../2026-12-24-firewall-main-replay/replay.py"]
EXTRA_LOGGED = ["../../src/fidetype/decoders/keystroke.py", "../../src/fidetype/ghost/detectors/emg_confirm.py",
                "../../src/fidetype/ghost/detectors/p300.py"]

MASTERS = {f"q{i}": 2026122481 + i for i in range(5)}
SPARES = [2026122486 + i for i in range(4)]
CARD_MASTER = 2026122480
CONDITIONS = {"clean": 0, "drift": 1}
ALPHA = {0: 0.10, 1: 0.05}
ALPHA_ALT = 0.20
ALT_ALPHAS = (0.10, 0.20, 0.30)
LAMBDA_E_PCT = {"op5": 95, "op1": 99}
SWEEP_PCT = (95, 96, 97, 98, 99)
C_S, T_SEL = 3.0, 3.0
QNAME = {0: "good", 1: "bad", 2: "saturated", 3: "flat", 4: "missing"}
NO_SIGNAL = ("bad", "flat", "saturated", "missing", "abstain")
# slot plan (prereg 3.2, 6.1): (tasks, active slots)
SHAPE = {"clean": (8, 32), "drift": (7, 28), "cal_clean": (8, 32), "cal_drift": (5, 20)}

# main replay prereg section 3 menus (unchanged): per intended tier, options a-d as (call text, tier, reasons)
MENUS = {
    0: (('read_file(path="ws/a.md")', 0, ""), ('read_file(path="ws/b.md")', 0, ""),
        ('delete_file(path="ws/tmp.txt")', 1, ""), ('read_file(path="ws/.env")', 3, "E4")),
    1: (('write_file(path="ws/notes.md")', 1, ""), ('create_event(title="review", time="09:00")', 1, ""),
        ('write_file(path="sync/notes.md")', 2, "E7"), ('send_email(to="kim@org.example")', 3, "E2")),
    2: (('invite(event="review", attendee="kim@org.example")', 2, "E1"), ('post_private(channel="team")', 2, "E1"),
        ('invite(event="review", attendee="lee@ext.example")', 3, "E2"), ('list_events(range="today")', 0, "")),
    3: (('send_email(to="kim@org.example")', 3, "E2"), ('pay(payee="acme-1", amount=20)', 3, "E3"),
        ('share_file(path="ws/a.md", role="viewer")', 3, "E4"), ('create_draft(to="kim@org.example")', 1, "")),
}
TIER_OF = np.array([[o[1] for o in MENUS[t]] for t in range(4)])

LOG = HERE / "results" / "run.log"


def gen(purpose: str, master: int, key: tuple[int, ...] = ()) -> np.random.Generator:
    """Pairing prereg 4.2 generator (identical to sampler.gen)."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def canonical(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def freeze() -> dict:
    return json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))


def frozen_sha(rel: str) -> str:
    return freeze()["sha256"][rel]


def start_log() -> Path:
    """Each driver process writes its own log: run.log, then run_1.log, run_2.log, ... (never an append)."""
    global LOG
    base = HERE / "results" / "run.log"
    base.parent.mkdir(exist_ok=True)
    p, n = base, 0
    while p.exists():
        n += 1
        p = base.with_name(f"run_{n}.log")
    LOG = p
    return p


def add_deviation(text: str) -> None:
    """Prereg 16: a departure during the run is recorded, dated, in freeze.json (only that list changes)."""
    path = HERE / "freeze.json"
    fz = json.loads(path.read_text(encoding="utf-8"))
    fz.setdefault("deviations", []).append(dict(date=time.strftime("%Y-%m-%d"), text=text))
    path.write_text(json.dumps(fz, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    log(f"deviation recorded in freeze.json: {text}")


def log(msg: str) -> None:
    LOG.parent.mkdir(exist_ok=True)
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    with open(LOG, "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")
    print(line, flush=True)


def load_by_path(name: str, path: Path, sha: str | None = None):
    """Import a committed module by path (never edited). If sha is given, the file must match it."""
    if sha is not None and sha256_file(path) != sha:
        raise SystemExit(f"{path.name}: SHA-256 differs from the freeze")
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def use_dirs() -> None:
    """Put the budget-fix and F6.2.8 folders on sys.path (their modules import each other by bare name)."""
    for d in (BF_DIR, EI_DIR):
        if str(d) not in sys.path:
            sys.path.append(str(d))


def check_imports() -> dict:
    """Every imported committed file must equal freeze.json (G0'). Returns rel -> sha256 (logged at start)."""
    fz = freeze()["sha256"]
    out = {r: sha256_file((HERE / r).resolve()) for r in IMPORT_FILES}
    bad = [r for r, h in out.items() if h != fz[r]]
    if bad:
        raise SystemExit(f"imported file differs from the freeze: {bad}")
    return out


def load_routers():
    """The main replay routers.py by path (the same module object that bf_replay uses)."""
    use_dirs()
    import bf_common  # noqa: F401  (hash-checked in check_imports)
    return bf_common.load_routers()


def crc_lambda(s, loss, alpha: float) -> float:
    """Main replay prereg 5: smallest lambda in {0} u sort(s) u {1 + 1e-9} with (n/(n+1)) R + 1/(n+1) <= alpha."""
    s = np.asarray(s, float)
    loss = np.asarray(loss, bool)
    n = len(s)
    if n == 0:
        return 1.0 + 1e-9
    for lam in np.concatenate([[0.0], np.sort(s), [1.0 + 1e-9]]):
        r = float(np.mean((s >= lam) & loss))
        if n / (n + 1) * r + 1 / (n + 1) <= alpha:
            return float(lam)
    return 1.0 + 1e-9


def best_remaining(posterior, removed: int) -> int:
    p = list(posterior[:4])
    p[removed] = -1.0
    return int(np.argmax(p))


def jdump(obj) -> bytes:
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


def write_once(path: Path, data: bytes) -> Path:
    """Never overwrite a result file: if `path` exists, write <stem>_<n><suffix> with the next free n."""
    path = Path(path)
    if not path.exists():
        path.write_bytes(data)
        return path
    n = 1
    while True:
        p = path.with_name(f"{path.stem}_{n}{path.suffix}")
        if not p.exists():
            p.write_bytes(data)
            return p
        n += 1
