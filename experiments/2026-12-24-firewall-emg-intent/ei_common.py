"""F6.2.8 shared constants and helpers (prereg sections 2-6). Our own code, Apache-2.0.

Reads EMG-EPN-612 JSON members from inside the zip (no extraction). Never opens a photo member and never
reads the `userInfo` block. Reads GRABMyo WFDB records from inside its zip.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
EPN_ZIP = DATA / "raw" / "emg-epn-612" / "EMG_EPN612_Dataset.zip"
GRAB_ZIP = DATA / "raw" / "grabmyo" / "grabmyo-1.1.0.zip"
GRAB_LOG = DATA / "raw" / "grabmyo" / "download.log"
OUT = DATA / "derived" / "2026-12-24-firewall-emg-intent"
RESULTS = HERE / "results"
M = 2026122450
ALPHA_R = 0.01
EPN_CLASSES = ("noGesture", "fist", "waveIn", "waveOut", "open", "pinch")  # index 0 = rest
GRAB_GESTURES = (11, 12, 13, 14, 15, 16)  # rest = 17; class index 0 = rest, 1..6 = these
GROUPS = ("trainingJSON", "testingJSON")
BLOCKS = ("trainingSamples", "testingSamples")  # block A, block B


def gen(purpose: str, master: int = M, key: tuple[int, ...] = ()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def epn_member(group: str, user: int) -> str:
    return f"EMG_EPN612_Dataset/{group}/user{user}/user{user}.json"


def idx_order(block: dict) -> list[str]:
    return sorted(block.keys(), key=lambda k: int(k.split("_")[1]))


def epn_load(zf: zipfile.ZipFile, group: str, user: int) -> dict:
    """Parse one user JSON from the zip. Drops `userInfo` at once (never read)."""
    name = epn_member(group, user)
    if not re.search(r"\.json$", name):
        raise ValueError("only JSON members are opened")
    try:
        d = json.loads(zf.read(name))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:  # corrupt member in the published zip (CRC ok)
        raise EpnUnreadable(name) from e
    d.pop("userInfo", None)
    return d


class EpnUnreadable(Exception):
    """The JSON member does not parse (the published bytes are corrupt). The person is not eligible."""


def epn_trials(d: dict, block: str):
    """Yield (rank, idx_key, label or None, emg (8, n) int16 array, gt (start, end) or None)."""
    blk = d.get(block, {})
    for rank, k in enumerate(idx_order(blk)):
        s = blk[k]
        emg = s["emg"]
        x = np.array([emg[f"ch{c}"] for c in range(1, 9)], dtype=np.float64)
        gt = s.get("groundTruthIndex")
        gt = (int(gt[0]), int(gt[1])) if gt is not None and len(gt) == 2 else None
        yield rank, k, s.get("gestureName"), x, gt


def json_dumps(obj) -> bytes:
    return (json.dumps(obj, indent=1, sort_keys=True, default=_np) + "\n").encode("utf-8")


def _np(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def log(msg: str) -> None:
    RESULTS.mkdir(exist_ok=True)
    import datetime
    line = f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}"
    with open(RESULTS / "run.log", "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")
    print(line, flush=True)
