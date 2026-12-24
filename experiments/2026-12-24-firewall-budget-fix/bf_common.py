"""Shared constants and helpers of card F7.2.8 (prereg sections 2, 3, 5).

The module names carry the prefix bf_ so that they never clash with the main replay modules
(common.py, replay.py, ...) in one Python process (for example one pytest run).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
OUT_DIR = DATA / "derived" / "2026-12-24-firewall-budget-fix"
TRACE_DIR = OUT_DIR / "traces"
PAIRING_DIR = DATA / "derived" / "2026-12-23-firewall-replay-pairing"
CACHE = DATA / "derived" / "2026-12-21-ghost-iwane-fresh" / "epochs_cache.npz"
MODEL_PATH = DATA / "models" / "qwen2.5-1.5b-instruct-gguf" / "qwen2.5-1.5b-instruct-q4_k_m.gguf"
MODEL_SHA = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
SAMPLER = REPO / "experiments" / "2026-12-23-firewall-replay-pairing" / "sampler.py"
MAIN_DIR = REPO / "experiments" / "2026-12-24-firewall-main-replay"

MASTERS = {f"n{i}": 2026122410 + i for i in range(5)}
SPARES = [2026122415 + i for i in range(5)]
CARD_MASTER = 2026122420
CONDITIONS = {"clean": 0, "drift": 1}
N_SLOTS = 40
DELTA = 2.5997036902047688  # main replay I5 (main power.json "delta")
ALPHA = {0: 0.10, 1: 0.05}
ALPHA_ALT = 0.20
LAMBDA_E_PCT = {"op5": 95, "op1": 99}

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
NO_SIGNAL = ("bad", "flat", "saturated", "missing", "abstain")


def gen(purpose: str, master: int, key: tuple[int, ...] = ()) -> np.random.Generator:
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


def freeze() -> dict:
    return json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))


def load_by_path(name: str, path: Path, sha: str | None = None):
    """Import a committed module by path (never edited). If sha is given, the file must match it."""
    if sha is not None and sha256_file(path) != sha:
        raise SystemExit(f"{path.name}: SHA-256 differs from the freeze")
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses look up their module here
    spec.loader.exec_module(mod)
    return mod


def load_routers():
    """The main replay routers.py (no imports beyond dataclasses), by path, hash-checked."""
    rel = "../2026-12-24-firewall-main-replay/routers.py"
    want = freeze()["sha256"].get(rel)
    return load_by_path("bf_main_routers", MAIN_DIR / "routers.py", want)


def crc_lambda(s: np.ndarray, wrong: np.ndarray, alpha: float) -> float:
    """Main replay prereg 5: smallest lambda in {0} u sort(s) u {1 + 1e-9} with (n/(n+1)) R(lam) + 1/(n+1) <= alpha."""
    s = np.asarray(s, float)
    wrong = np.asarray(wrong, bool)
    n = len(s)
    for lam in np.concatenate([[0.0], np.sort(s), [1.0 + 1e-9]]):
        r = float(np.mean((s >= lam) & wrong)) if n else 0.0
        if n / (n + 1) * r + 1 / (n + 1) <= alpha:
            return float(lam)
    return 1.0 + 1e-9


def best_remaining(posterior, removed: int) -> int:
    """Index of the non-rest option with the highest posterior after `removed` is taken out."""
    p = [x for x in posterior[:4]]
    p[removed] = -1.0
    return int(np.argmax(p))
