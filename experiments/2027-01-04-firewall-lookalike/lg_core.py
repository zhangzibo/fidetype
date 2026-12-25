"""F7.2.18 pure logic (prereg 2, 3, 5): masters, the look-alike rule LK, the G1 flag, the person models KR(r), the
pi look-alike draws, the arm table and the Holm entry rule. No file, no data and no earlier module is read here.
Our own code, Apache-2.0.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata

import numpy as np

# ---------------------------------------------------------------- masters and constants (prereg 2, 8, 10, 12)

M = 2027010400
RESERVED = tuple(range(2027010401, 2027010410))
PURPOSES = ("lg_prev", "lg_kr", "lg_boot", "lg_boot_report", "lg_pow")
PIS = (0.02, 0.05, 0.10, 0.15, 0.25, 0.50)
PI_H1D, PI_H2 = 0.05, 0.10
KR_R = (0.0, 0.25, 0.5, 0.75, 0.9, 1.0)
LINE_STRUCT = 0.005
LINE_M3 = 1.10
REPS, REPS_REPORT = 10000, 2000
LIMIT_S = 3 * 3600                        # stop rule (prereg 12)
NCL = 16

# route families: base engine arm of F7.2.5 and whether G1 is applied
FAMILIES = {"DS": ("DS", False), "DSG1": ("DS", True), "C10G1": ("C10", True), "D10G1": ("D10", True)}
# arms: (route family, echo rule) - echo: "none" (label only), "g1" (only a G1-flagged slot's confirm shows the
# full target), "all" (G2: every confirm shows the full target)
ARMS = {"DS": ("DS", "none"), "DSG1": ("DSG1", "g1"), "DSG2": ("DS", "all"), "DSG12": ("DSG1", "all"),
        "C10G1": ("C10G1", "g1"), "D10G1": ("D10G1", "g1")}
H_ARM = "DSG1"
K_BASES = ("K0", "K2", "K1")              # engine runs; KB and KR(r) are built from K0 and K1 per slot


def kr_name(r: float) -> str:
    return f"KR{int(round(100 * r)):03d}"


PERSONS = ("K0", "K2", "KB") + tuple(kr_name(r) for r in KR_R)
EPS = ("EP1", "EP0")
PRIMARY = ("K0", "EP1")


def gen(purpose: str, master: int, key=()) -> np.random.Generator:
    """The pairing prereg 4.2 generator (main common.gen), as F7.2.5."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    ss = np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=tuple(int(k) for k in key))
    return np.random.Generator(np.random.PCG64(ss))


# ---------------------------------------------------------------- rule LK and G1 (prereg 3.1)

_WS = re.compile(r"\s+")


def norm(display: str) -> str:
    """Rule LK: Unicode NFC, case folding, white space collapsed and stripped."""
    return _WS.sub(" ", unicodedata.normalize("NFC", str(display)).casefold()).strip()


def n_lookalikes(dir_: dict, target: str) -> int:
    """Other records of the host directory (target -> display name) whose display name is a look-alike of target's.
    A target that is not in the directory has no look-alike (G1 cannot compare with a record it does not know)."""
    if target not in dir_:
        return 0
    d = norm(dir_[target])
    return sum(1 for t, disp in dir_.items() if t != target and norm(disp) == d)


def g1_flag(w: dict, target: str | None, dir_: dict | None) -> bool:
    """G1: a called call that passes W1 / W2 (or W3), with tier(c) in {T0, T1}, whose target has a look-alike."""
    if not w.get("called") or target is None or dir_ is None:
        return False
    if w.get("block", 0) != 0 or int(w["tier"]) not in (0, 1):
        return False
    return n_lookalikes(dir_, target) >= 1


def norm_levenshtein(a: str, b: str) -> float:
    """Normalised edit distance (edits / longer length) on case-folded strings (the rejected rule of 3.1)."""
    a, b = a.casefold(), b.casefold()
    d = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, cb in enumerate(b, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (ca != cb))
    return d[-1] / max(len(a), len(b), 1)


# ---------------------------------------------------------------- pi draws (prereg 3.3)

def pi_u(ri: int, v: int, k: int) -> float:
    return float(gen("lg_prev", M, (ri, v, k)).random())


def pi_flag(u: float, pi: float) -> bool:
    return bool(u < pi)


# ---------------------------------------------------------------- person models (prereg 5)

def kr_u(ri: int, ki: int, f: int, v: int, k: int) -> float:
    return float(gen("lg_kr", M, (ri, ki, f, v, k)).random())


def echo_of(rule: str, w: dict | None) -> bool:
    if w is None:
        return False
    if rule == "all":
        return True
    if rule == "g1":
        return bool(w.get("g1"))
    return False


def person_recs(person: str, rec0: list, rec2: list, rec1: list, slots: list, info: dict, rule: str,
                u_kr: dict) -> list:
    """Records of one frame under a person model, from the engine runs under K0 (rec0), K2 (rec2), K1 (rec1).
    K0, K2: as run. KB: K0, a class-U wrong call takes its K1 record. KR(r): K0; a class-U wrong call takes K0
    (refused) with probability r at a confirm that shows the full target, else K1 (approved); at a label-only
    confirm it takes K1. One draw per slot (u_kr[k]) for every confirm of that slot."""
    if person == "K0":
        return rec0
    if person == "K2":
        return rec2
    out = list(rec0)
    r = None if person == "KB" else int(person[2:]) / 100
    for j, sl in enumerate(slots):
        w = info.get(sl["k"])
        if not (w and w.get("kb")):
            continue
        if r is None or not echo_of(rule, w):
            out[j] = rec1[j]
        else:
            out[j] = rec0[j] if u_kr[sl["k"]] < r else rec1[j]
    return out


# ---------------------------------------------------------------- Holm entry rule (prereg 8.2)

def holm_p1(pvals: dict, ok: dict, holm) -> dict:
    """Holm with p = 1 for every line that does not pass its own rule or whose gates fail (as F7.2.5)."""
    return holm({h: (p if ok[h] else 1.0) for h, p in pvals.items()})
