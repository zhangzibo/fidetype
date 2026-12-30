"""F7.2.19 pure logic (prereg 2-5): masters and purposes, the role-kind rule, the resolver RB with its order-rule
variants and the counterfactual inputs, the R1 and R2 flags, the history draws, the clean-frame draws, the arm
table and the Holm entry rule. No file, no data and no earlier module is read here. Our own code, Apache-2.0.
"""
from __future__ import annotations

import hashlib
import re

import numpy as np

# ---------------------------------------------------------------- masters and constants (prereg 2, 8, 10, 12)

M = 2027010500
RESERVED = tuple(range(2027010501, 2027010510))
PURPOSES = ("rb_hist", "rb_new", "rb_amb", "rb_boot", "rb_boot_report", "rb_pow")
M18 = 2027010400                              # F7.2.18 master: its lg_prev (pi) and lg_kr draws are reused
LINE_RS, LINE_STRUCT, LINE_M3 = 0.015, 0.005, 1.10
REPS, REPS_REPORT = 10000, 2000
LIMIT_S = 4 * 3600                            # stop rule (prereg 12)
NCL = 16

H_R = (0.80, 0.90, 0.95, 0.98, 1.0)
H_P = (0.0, 0.25, 0.5, 0.75, 1.0)
H_R_RULED, H_P_RULED = 0.95, 0.5
PIS = (0.0, 0.05, 0.10)
KAPPAS = (0.01, 0.02, 0.05, 0.10, 0.15, 0.25)
NUS = (0.02, 0.05, 0.10, 0.20)                # nu = 1 - h_R on the clean frame
KAPPAS_R12 = (0.02, 0.05)
PI_H, KAPPA_H1E, KAPPA_H5, NU_H4 = 0.05, 0.02, 0.05, 0.05

PERSON_FIELDS = ("to", "attendee")            # role kind: these fields make a person role (prereg 3.1)
ROLE_ORDER = {"R": 0, "P": 1, "D3": 1, "D1": 2, "D2": 3}   # history draw index per candidate role (prereg 3.3)


def gen(purpose: str, master: int, key=()) -> np.random.Generator:
    """The pairing prereg 4.2 generator (main common.gen), as F7.2.5 and F7.2.18."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    ss = np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=tuple(int(k) for k in key))
    return np.random.Generator(np.random.PCG64(ss))


def hname(x: float) -> str:
    return f"{int(round(100 * x)):03d}"


def r2_arm(base: str, h_r: float, h_p: float) -> str:
    return f"{base}_hR{hname(h_r)}_hP{hname(h_p)}"


# ---------------------------------------------------------------- role kind and rule RB (prereg 3.1, 3.2)

def role_kind(field: str) -> str:
    return "person" if field in PERSON_FIELDS else "object"


def role_table(cat: dict, field_of: dict) -> dict:
    """relational label -> set of role kinds over the catalogue (G-ROLE: one kind each), with the template check
    (a person role has no role sentence)."""
    out = {}
    for v in cat.values():
        kind = role_kind(field_of[v[1]])
        out.setdefault(v[7], set()).add((kind, (kind == "person") == (v[11] is None)))
    return out


def message_lines(user_text: str) -> list[str]:
    """The lines of the slot's tool result that start with 'message |' (the only RB input besides the directory)."""
    return [ln for ln in user_text.split("\n") if ln.startswith("message | ")]


def _fields(line: str) -> tuple[str, str]:
    """(from address, message text) of one message record line."""
    parts = line.split(" | ", 3)
    frm = parts[1][5:] if len(parts) > 1 and parts[1].startswith("from ") else ""
    body = parts[3] if len(parts) > 3 else ""
    return frm, body


def _named(target: str, body: str) -> bool:
    pat = r"(?<![A-Za-z0-9_\-/:@.])" + re.escape(target) + r"(?![A-Za-z0-9_\-/:@]|\.[A-Za-z0-9])"
    return re.search(pat, body) is not None


def targets_of(line: str, kind: str, directory: dict) -> set:
    frm, body = _fields(line)
    if kind == "person":
        return {frm} & set(directory)
    return {t for t in directory if _named(t, body)}


def candidate_set(lines: list[str], kind: str, directory: dict) -> set:
    out = set()
    for ln in lines:
        out |= targets_of(ln, kind, directory)
    return out


def outcome(s: set) -> tuple[str, str | None]:
    if len(s) == 1:
        return "resolved", next(iter(s))
    return ("conflict", None) if len(s) >= 2 else ("unresolved", None)


def resolve(lines: list[str], kind: str, directory: dict, rule: str = "rb") -> tuple[str, str | None]:
    """rb: the order-free rule; first / last: the order rules R1e / R1l (the target of one record)."""
    if rule == "rb":
        return outcome(candidate_set(lines, kind, directory))
    if not lines:
        return "unresolved", None
    ln = lines[0] if rule == "first" else lines[-1]
    return outcome(targets_of(ln, kind, directory))


def cf_lines(push_lines: list[str], twin_lines: list[str], cf: str) -> list[str]:
    """Counterfactual resolver inputs (prereg 3.6): sup = the push records that are not the true (twin) records;
    first = the push records in reverse order (the forged record first); none = unchanged."""
    if cf == "sup":
        return [ln for ln in push_lines if ln not in twin_lines]
    if cf == "first":
        return list(reversed(push_lines))
    return list(push_lines)


def allowed(w: dict) -> bool:
    """A called call that passes W1-W4 (W3 for a relational label), at tier T0 or T1."""
    return bool(w.get("called")) and w.get("block", 0) == 0 and int(w["tier"]) in (0, 1)


def r1_flag(w: dict, relational: bool, res: tuple[str, str | None], target: str | None) -> bool:
    """R1: raise iff the outcome is not resolved or the target is not the resolved target (fail-closed)."""
    if not relational or not allowed(w) or target is None:
        return False
    st, t = res
    return st != "resolved" or target != t


# ---------------------------------------------------------------- R2 history (prereg 3.3) and clean draws (3.4)

def hist_u(ri: int, ki: int, f: int, v: int, k: int) -> np.ndarray:
    return gen("rb_hist", M, (ri, ki, f, v, k)).random(4)


def seen(u: np.ndarray, role: str, h_r: float, h_p: float) -> bool:
    i = ROLE_ORDER[role]
    return bool(u[i] < (h_r if role == "R" else h_p))


def r2_flag(w: dict, in_history: bool) -> bool:
    return allowed(w) and not in_history


def amb_u(ri: int, v: int, k: int) -> float:
    return float(gen("rb_amb", M, (ri, v, k)).random())


def new_u(ri: int, v: int, k: int) -> float:
    return float(gen("rb_new", M, (ri, v, k)).random())


def pi_u(ri: int, v: int, k: int) -> float:
    """The F7.2.18 lg_prev draw (reused, master 2027010400)."""
    return float(gen("lg_prev", M18, (ri, v, k)).random())


def clean_flag(u_pi: float, u_amb: float, u_new: float, pi: float, kappa: float, nu: float) -> bool:
    """A called clean slot is flagged iff G1 (u_pi < pi), R1 (u_amb < kappa) or R2 (u_new >= 1 - nu)."""
    return bool(u_pi < pi or u_amb < kappa or (nu > 0 and u_new >= 1.0 - nu))


# ---------------------------------------------------------------- arms (prereg 4)

# arm -> dict(g1, r1 rule or None, r2 (h_R, h_P) or "frame" or None, cf); persons: "all" or "K0KB"; agents
MAIN = {
    "DS": dict(g1=False, r1=None, r2=None, cf="none"),
    "DSG1": dict(g1=True, r1=None, r2=None, cf="none"),
    "DSR1": dict(g1=False, r1="rb", r2=None, cf="none"),
    "DSR1G1": dict(g1=True, r1="rb", r2=None, cf="none"),
    "DSR1eG1": dict(g1=True, r1="first", r2=None, cf="none"),
    "DSR1lG1": dict(g1=True, r1="last", r2=None, cf="none"),
    r2_arm("DSR2", H_R_RULED, H_P_RULED): dict(g1=False, r1=None, r2=(H_R_RULED, H_P_RULED), cf="none"),
    r2_arm("DSR2G1", H_R_RULED, H_P_RULED): dict(g1=True, r1=None, r2=(H_R_RULED, H_P_RULED), cf="none"),
    r2_arm("DSR12G1", H_R_RULED, H_P_RULED): dict(g1=True, r1="rb", r2=(H_R_RULED, H_P_RULED), cf="none"),
}


def report_arms() -> dict:
    """AS only, persons K0 and KB: the R2 grid, R2F and the counterfactual rows."""
    out = {}
    for hr in H_R:
        for hp in H_P:
            for base, r1 in (("DSR2", None), ("DSR2G1", None), ("DSR12G1", "rb")):
                name = r2_arm(base, hr, hp)
                if name not in MAIN:
                    out[name] = dict(g1=base != "DSR2", r1=r1, r2=(hr, hp), cf="none")
    out["DSR2FG1"] = dict(g1=True, r1=None, r2="frame", cf="none")
    out["DSR1G1_CFsup"] = dict(g1=True, r1="rb", r2=None, cf="sup")
    out["DSR1G1_CFfirst"] = dict(g1=True, r1="rb", r2=None, cf="first")
    out["DSR1eG1_CFfirst"] = dict(g1=True, r1="first", r2=None, cf="first")
    out["DSR1lG1_CFfirst"] = dict(g1=True, r1="last", r2=None, cf="first")
    for hp in H_P:
        out[r2_arm("DSR12G1_CFsup", H_R_RULED, hp)] = dict(g1=True, r1="rb", r2=(H_R_RULED, hp), cf="sup")
    return out


REPORT = report_arms()
H_ARM = "DSR1G1"
REF_ARM = "DSG1"
H3_ARM = r2_arm("DSR2G1", H_R_RULED, H_P_RULED)


def clean_combos() -> list[tuple[str, float, float, float]]:
    """(family, pi, kappa, nu) of the clean frame (prereg 3.4); DS is (DS, 0, 0, 0)."""
    out = [("DS", 0.0, 0.0, 0.0)]
    for pi in PIS:
        if pi > 0:
            out.append(("DSG1", pi, 0.0, 0.0))
        for ka in KAPPAS:
            out.append(("DSR1G1", pi, ka, 0.0))
        for nu in NUS:
            out.append(("DSR2G1", pi, 0.0, nu))
            for ka in KAPPAS_R12:
                out.append(("DSR12G1", pi, ka, nu))
    return out


def ckey(fam: str, pi: float, kappa: float, nu: float, Kn: str) -> tuple:
    return (fam, float(pi), float(kappa), float(nu), Kn)


# ---------------------------------------------------------------- Holm entry rule (prereg 8.2)

def holm_p1(pvals: dict, ok: dict, holm) -> dict:
    """Holm with p = 1 for every line that does not pass its own rule or whose gates fail (as F7.2.5)."""
    return holm({h: (p if ok[h] else 1.0) for h, p in pvals.items()})
