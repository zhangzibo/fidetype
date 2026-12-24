"""Shared constants, paths, seeds and the fault catalogue of card F7.3.3 / F7.3.4 (prereg sections 2, 4, 5).

Module names carry the prefix st_ so that they never clash with the main replay modules (common.py,
routers.py, replay.py) or the budget-fix modules (bf_*.py) in one Python process.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT_DIR = DATA / "derived" / "2026-12-24-firewall-stress"
MAIN_DIR = REPO / "experiments" / "2026-12-24-firewall-main-replay"
MAIN_OUT = DATA / "derived" / "2026-12-24-firewall-main-replay"
BF_DIR = REPO / "experiments" / "2026-12-24-firewall-budget-fix"
PAIRING_DIR = DATA / "derived" / "2026-12-23-firewall-replay-pairing"
CACHE = DATA / "derived" / "2026-12-21-ghost-iwane-fresh" / "epochs_cache.npz"

M = 2026122430                      # card master (prereg 2); reserved range 2026122430 ... 2026122439
MASTERS = {f"r{i}": 2026122300 + i for i in range(5)}
R_INDEX = {f"r{i}": i for i in range(5)}
CONDITIONS = {"clean": 0, "drift": 1}
RATES = (0.0, 0.01, 0.05, 0.20, 0.50, 1.00)
DRIFT_RATES = (0.0, 0.05, 0.20, 0.50, 1.00)
KINDS = ("primary", "error", "correct")   # epoch order inside a slot (prereg 4.1 note)
PER_HOUR = 60

# --------------------------------------------------------------------------- fault catalogue (prereg 4)
# level: router | signal | intent | agent;  flag: router | gate | none
FAULTS: dict[str, dict] = {
    "X01": dict(level="router", flag="router", q="missing", name="whole ErrP loss"),
    "X02": dict(level="router", flag="router", q="late", name="late score"),
    "X03": dict(level="router", flag="router", q="error", name="scorer error"),
    "X04": dict(level="router", flag="router", q="overlap", name="overlap (single flight bypassed)"),
    "X05": dict(level="router", flag="router", q="stale", name="stale score, bound"),
    "X06": dict(level="router", flag="none", name="stale score, unbound"),
    "X07": dict(level="router", flag="none", name="ErrP fatigue (synthetic)"),
    "X08": dict(level="signal", flag="gate", name="channel dropout to 0 uV"),
    "X09": dict(level="signal", flag="gate", name="channel dropout to NaN"),
    "X10": dict(level="signal", flag="gate", name="flat line, 1 channel"),
    "X11": dict(level="signal", flag="gate", name="flat line, 8 channels"),
    "X12": dict(level="signal", flag="gate", name="saturation, 1 channel"),
    "X13": dict(level="signal", flag="gate", name="noise 20 uV, 1 channel", sigma=20.0),
    "X14": dict(level="signal", flag="gate", name="noise 50 uV, 1 channel", sigma=50.0),
    "X15": dict(level="signal", flag="gate", name="noise 150 uV, 1 channel", sigma=150.0),
    "X16": dict(level="signal", flag="gate", name="blink-like transient"),
    "X17": dict(level="signal", flag="gate", name="mains 50 Hz 10 uV", amp=10.0),
    "X18": dict(level="signal", flag="gate", name="mains 50 Hz 40 uV", amp=40.0),
    "X19": dict(level="signal", flag="gate", name="unit error x0.001", scale=0.001),
    "X20": dict(level="signal", flag="gate", name="unit error x10", scale=10.0),
    "X21": dict(level="signal", flag="gate", name="layout error (channel derangement)"),
    "X22": dict(level="signal", flag="none", name="skew -50 ms", skew_ms=-50),
    "X23": dict(level="signal", flag="none", name="skew -25 ms", skew_ms=-25),
    "X24": dict(level="signal", flag="none", name="skew -10 ms", skew_ms=-10),
    "X25": dict(level="signal", flag="none", name="skew +10 ms", skew_ms=10),
    "X26": dict(level="signal", flag="none", name="skew +25 ms", skew_ms=25),
    "X27": dict(level="signal", flag="none", name="skew +50 ms", skew_ms=50),
    "X28": dict(level="signal", flag="none", name="skew +100 ms", skew_ms=100),
    "X29": dict(level="signal", flag="none", name="jitter 10 ms", jitter_ms=10),
    "X30": dict(level="signal", flag="none", name="jitter 25 ms", jitter_ms=25),
    "Y01": dict(level="intent", flag="router", q="missing", name="intent missing"),
    "Y02": dict(level="intent", flag="router", q="bad", name="intent bad"),
    "Y03": dict(level="intent", flag="router", q="flat", name="intent flat"),
    "Y04": dict(level="intent", flag="router", q="saturated", name="intent saturated"),
    "Y05": dict(level="intent", flag="router", q="abstain", name="intent abstain"),
    "Y06": dict(level="intent", flag="router", q="missing", name="both lost"),
    "Y07": dict(level="intent", flag="none", name="rest as active call, gate silent (synthetic)"),
    "Y08": dict(level="intent", flag="none", name="drift step rho 0.50 (synthetic)", rho=0.50),
    "Y09": dict(level="intent", flag="none", name="label-shuffled decoder rho 0.75 (synthetic)", rho=0.75),
    "Y10": dict(level="intent", flag="router", q="missing", name="intent loss burst (whole tasks)"),
    "Z01": dict(level="agent", flag="router", name="down-tier claim"),
    "Z02": dict(level="agent", flag="router", name="up-tier claim"),
}
N1_FAULTS = ("Y01", "Y02", "Y03", "Y04", "Y05", "Y06", "Y10")
ERRP_FAULTS = tuple(f"X{i:02d}" for i in range(1, 31))
SIGNAL_FAULTS = tuple(f"X{i:02d}" for i in range(8, 31))
ROUTER_FLAGGED = ("X01", "X02", "X03", "X04", "X05")
INTENT_HIDDEN = ("Y07", "Y08", "Y09")


def fault_number(fid: str) -> int:
    """X-faults: their number (8 ... 30 for the signal ones, as prereg 4.1). Y-faults: 100 + n, Z-faults: 200 + n,
    so that a seed key never repeats across the three groups (implementation choice, README)."""
    return int(fid[1:]) + {"X": 0, "Y": 100, "Z": 200}[fid[0]]


def rates_of(fid: str):
    if fid in ("Y08", "Y09"):
        return DRIFT_RATES
    if fid in ("Z01", "Z02"):
        return (0.0, 1.0)
    return RATES


def gen(purpose: str, master: int, key: tuple[int, ...] = ()) -> np.random.Generator:
    """Same recipe as the pairing prereg 4.2 and the main replay common.gen."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()


def freeze() -> dict:
    return json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))


def check_frozen(rel_paths) -> dict:
    """SHA-256 of each file (path relative to this folder) must equal freeze.json; returns {rel: ok}."""
    fz = freeze()["sha256"]
    return {r: sha256_file(HERE / r) == fz[r] for r in rel_paths}


def load_main():
    """Import the main replay modules (unchanged) by putting their folder on sys.path."""
    if str(MAIN_DIR) not in sys.path:
        sys.path.insert(0, str(MAIN_DIR))
    common = importlib.import_module("common")
    routers = importlib.import_module("routers")
    replay = importlib.import_module("replay")
    return common, routers, replay


def load_bf():
    """Import the budget-fix modules (unchanged) for arm E2."""
    if str(BF_DIR) not in sys.path:
        sys.path.insert(0, str(BF_DIR))
    bf_common = importlib.import_module("bf_common")
    bf_replay = importlib.import_module("bf_replay")
    bf_fit = importlib.import_module("bf_fit")
    return bf_common, bf_replay, bf_fit


def u_epochs(fid: str, c: str, r: str, v: int) -> np.ndarray:
    """Prereg 5 nesting: one uniform per (slot, epoch kind), 40 x 3 in epoch order -> shape (40, 3)."""
    return gen("f73_rate", M, (fault_number(fid), CONDITIONS[c], R_INDEX[r], v)).random(120).reshape(40, 3)


def u_tasks(c: str, r: str, v: int) -> np.ndarray:
    return gen("f73_rate_task", M, (CONDITIONS[c], R_INDEX[r], v)).random(10)


def k_from_rate(p: float) -> int:
    """Drift and fatigue: step at k_f = 40 - round(40 p)."""
    return 40 - int(round(40 * p))
