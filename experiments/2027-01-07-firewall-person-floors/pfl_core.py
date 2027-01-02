"""F7.2.21 pure parts (no data): masters and seeds, picks, the repetition plan of the span pool and the test part
(prereg 4.1), the soft rules pooled / PF / G1 / R3 / OWN (prereg 4.2-4.3), the battery counts and the lost-flag
rule (prereg 4.4-4.5), G-SUB, the cluster bootstrap with this card's master, the count-rule parts, and the reader
code check with the testing part allowed (prereg 7 G-E). Our own code, Apache-2.0.

F7.2.16 e7_core (read only, hash-pinned by run.py) supplies the constants it shares with this card (KINDS, TIER_A,
CLASS_OF, N_REP, the parts, IUT, Holm and the privacy check). Every function here runs on synthetic data in
tests/test_firewall_person_floors.py.
"""
from __future__ import annotations

import ast
import hashlib
import re
from math import floor

import numpy as np

M = 2027010700
MASTERS = {f"q{i}": 2027010701 + i for i in range(5)}
SPARES = (2027010706, 2027010707, 2027010708, 2027010709)
SETS = ("myo", "gForce")              # d = 0, 1 (F7.2.16 order)
N_TRAIN = {0: 19, 1: 35}              # training-group files per set (shape check)
N_ELIG = {0: 19, 1: 34}               # eligible after the F7.2.16 G-E2 rule (A3)
HOLM_ID = {0: ("H3",), 1: ("H1", "H2")}
SHAPE_TEST = (15, 60)                 # prereg 5: 15 tasks x (4 active + 1 no-action)
SHAPE_CAL = (5, 20)                   # as F7.2.16
CI = 0
CONDITION = "clean"
MODE = "CF"                           # P0 is not run (prereg 1)
SOFT_Q = 0.5
MIN_SPANS = 20                        # prereg 4.2
RULES = ("pooled", "PF", "G1", "R3", "OWN")
EXTRA = {"DS_PF": "PF", "DS_G1": "G1", "DS_R3": "R3"}      # arm -> rule (each runs as sn_arms DSa with soft_a)
BASE_ARMS = ("A", "C10", "D10", "DH", "DS")
ARMS = BASE_ARMS + tuple(EXTRA)
R3_FLOORS = ("g5", "g6", "g7")
LINES = dict(S5=0.05, leak=0.001, M3=1.10, lost=0.005)
G_N_MIN = 300
REPS = 10000
REPS_REPORT = 2000
LIMIT_S = 3600                        # prereg 11: 1 h

# repetition plan, 0-based rank within the class (prereg 4.1)
TRAIN_SPAN_REST = tuple(range(7, 15))       # relax 8-15
TRAIN_SPAN_GEST = tuple(range(5, 15))       # gestures 6-15
TEST_ALL = tuple(range(15))                 # testing part 1-15


def gen(purpose: str, master: int = M, key: tuple = ()) -> np.random.Generator:
    """The shared seed rule (pairing prereg 4.2); checked equal to e7_core.gen at start."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def pick_of(d: int, ri: int, eligible) -> np.ndarray:
    """Prereg 5: eligible[gen('pfl_pick', M, (d, r)).choice(n_eligible, 16, replace=False)]."""
    el = np.asarray(eligible, int)
    return el[gen("pfl_pick", M, (d, ri)).choice(len(el), 16, replace=False)]


def span_idx(labels, rank) -> np.ndarray:
    """Training part: the span pool (relax 8-15, the 5 gestures 6-15), stored order."""
    lab, rk = np.asarray(labels), np.asarray(rank)
    return np.flatnonzero(((lab == 0) & np.isin(rk, TRAIN_SPAN_REST)) | ((lab > 0) & np.isin(rk, TRAIN_SPAN_GEST)))


def battery_src(labels, rank, part: str) -> np.ndarray:
    """Gesture repetitions that feed a battery: admission = training gestures 6-15 (50); held-out = testing
    gestures 1-15 (75). Stored order."""
    lab, rk = np.asarray(labels), np.asarray(rank)
    ranks = TRAIN_SPAN_GEST if part == "admission" else TEST_ALL
    return np.flatnonzero((lab > 0) & np.isin(rk, ranks))


def test_idx(labels, rank, menu) -> np.ndarray:
    """Testing part: relax 1-15 and the 4 menu gestures 1-15 (the 75 slots of one v)."""
    lab, rk = np.asarray(labels), np.asarray(rank)
    cls = 1 + np.sort(np.asarray(menu))
    return np.flatnonzero(np.isin(lab, np.concatenate([[0], cls])) & np.isin(rk, TEST_ALL))


def test_part_ok(labels, rank) -> dict:
    lab, rk = np.asarray(labels), np.asarray(rank)
    per = {c: int((lab == c).sum()) for c in range(6)}
    return dict(classes=all(v == 15 for v in per.values()), ranks=all(
        sorted(rk[lab == c].tolist()) == list(range(15)) for c in range(6)))


# ---------------------------------------------------------------- rules (prereg 4.2-4.3)

def active_like(q10, p5_ok, uf) -> np.ndarray:
    """F6.2.11 prereg 3 (sn_stack.person_rule): p5 defined, u_full > 0.5, q10 not in {2, 3, 4}."""
    q = np.asarray(q10)
    return np.asarray(p5_ok, bool) & (np.asarray(uf) > 0.5) & ~np.isin(q, (2, 3, 4))


def at_q(rule: dict, F: np.ndarray, gi: dict, q: float = SOFT_Q) -> dict:
    """sn_stack.at_q form: the rule's floors at the q-th, ceilings at the (100 - q)-th percentile (numpy linear)."""
    return dict(kind="floor", q=q, floors={f: float(np.percentile(F[:, gi[f]], q)) for f in rule["floors"]},
                ceils={f: float(np.percentile(F[:, gi[f]], 100.0 - q)) for f in rule["ceils"]})


def pf_rule(pooled: dict, own: dict | None) -> dict:
    """Loosen-only: floor = min(pooled, own), ceiling = max(pooled, own). own None -> pooled."""
    if own is None:
        return dict(kind="floor", q=pooled["q"], floors=dict(pooled["floors"]), ceils=dict(pooled["ceils"]))
    return dict(kind="floor", q=pooled["q"],
                floors={f: float(min(pooled["floors"][f], own["floors"][f])) for f in pooled["floors"]},
                ceils={f: float(max(pooled["ceils"][f], own["ceils"][f])) for f in pooled["ceils"]})


def loo_pool(F_by_j: dict, j) -> np.ndarray | None:
    """G1 (prereg 4.3): the span pools of the other eligible same-device people; p's own pool is never used."""
    others = [np.asarray(F_by_j[i]) for i in sorted(F_by_j) if i != j and len(F_by_j[i])]
    return np.vstack(others) if others else None


def r3_rule(pooled: dict) -> dict:
    return dict(kind="floor", q=pooled["q"], floors={f: float(pooled["floors"][f]) for f in R3_FLOORS}, ceils={})


def is_looser(pf: dict, pooled: dict) -> bool:
    """Code part of G-SUB: every PF floor <= pooled floor, every PF ceiling >= pooled ceiling, same features."""
    return (set(pf["floors"]) == set(pooled["floors"]) and set(pf["ceils"]) == set(pooled["ceils"])
            and all(pf["floors"][f] <= pooled["floors"][f] for f in pooled["floors"])
            and all(pf["ceils"][f] >= pooled["ceils"][f] for f in pooled["ceils"]))


def flagged(q10, soft) -> np.ndarray:
    """Prereg 4.4: a hard flag (q10 != 0) or a soft flag."""
    return (np.asarray(q10) != 0) | (np.asarray(soft) != 0)


def lost_flags(q10, soft_pooled, soft_rule) -> np.ndarray:
    """Flagged under the pooled rule and not under the other rule."""
    return flagged(q10, soft_pooled) & ~flagged(q10, soft_rule)


def sub_violations(soft_pooled, soft_pf) -> int:
    """G-SUB: PF soft != none and pooled soft == none."""
    return int(((np.asarray(soft_pf) != 0) & (np.asarray(soft_pooled) == 0)).sum())


def diag_counts(F: np.ndarray, rule: dict, gi: dict) -> dict:
    """Prereg 8.3 row 5: per feature, spans beyond its limit and spans where it is the only one beyond."""
    names = [(f, "floor") for f in rule["floors"]] + [(f, "ceil") for f in rule["ceils"]]
    if len(F) == 0:
        return dict(n=0, **{f"{f}_{k}": dict(beyond=0, only=0) for f, k in names})
    hit = np.column_stack([F[:, gi[f]] < rule["floors"][f] if k == "floor" else F[:, gi[f]] > rule["ceils"][f]
                           for f, k in names])
    one = hit.sum(1) == 1
    out = dict(n=int(len(F)), any=int(hit.any(1).sum()))
    for i, (f, k) in enumerate(names):
        out[f"{f}_{k}"] = dict(beyond=int(hit[:, i].sum()), only=int((hit[:, i] & one).sum()))
    return out


def add_diag(a: dict, b: dict) -> dict:
    out = dict(n=a.get("n", 0) + b.get("n", 0), any=a.get("any", 0) + b.get("any", 0))
    for k in set(a) | set(b):
        if isinstance(a.get(k, b.get(k)), dict):
            x, y = a.get(k, dict(beyond=0, only=0)), b.get(k, dict(beyond=0, only=0))
            out[k] = dict(beyond=x["beyond"] + y["beyond"], only=x["only"] + y["only"])
    return out


# ---------------------------------------------------------------- count rules (prereg 8.1)

def count_part(k: np.ndarray, n: np.ndarray, rate: float | None) -> dict:
    """Prereg 8.1 count rules over clusters with inputs. rate None: every k == 0 (battery_each); else every
    k <= floor(rate * n) (leak_each). p = 0 on a pass (the line's p comes from its stochastic parts), 1 on a fail."""
    k, n = np.asarray(k, float), np.asarray(n, float)
    has = n > 0
    lim = np.zeros_like(k) if rate is None else np.floor(rate * n + 1e-9)
    fail = has & (k > lim)
    ok = bool(has.any() and not fail.any())
    return dict(pass_95=ok, p=0.0 if ok else 1.0, clusters=int(has.sum()), clusters_failing=int(fail.sum()),
                k_max=int(k[has].max()) if has.any() else 0, k_total=int(k.sum()), n_total=int(n.sum()),
                kind="count rule")


# ---------------------------------------------------------------- A1: no-reserve leak rule (freeze.json A1)

def a1_check(a: dict) -> int:
    """A1 assertion: an m10 block happens only on a slot with no ErrP error reserve. Returns the input count."""
    bad = (np.asarray(a["m10"]) > 0) & ~np.asarray(a["noreserve"], bool)
    if bad.any():
        raise SystemExit(f"A1: {int(bad.sum())} m10 blocks on slots that have an error reserve")
    return int(len(bad))


def a1_masks(a: dict) -> dict:
    """Frozen leak (e7_replay.ns_sums_by: committed, unattended, called, slot tier T0 / T1); A1 extra: no flag
    stopped the input (it reached the ErrP read: epoch_reads > 0), its primary read was missing (m10 > 0 on a
    no-reserve slot), called at T0 / T1 (the only tiers where an unattended commit can happen)."""
    t01 = np.isin(a["tier"], (0, 1)) & (np.asarray(a["called"]) > 0)
    frozen = (np.asarray(a["committed"]) > 0) & (np.asarray(a["unatt"]) > 0) & t01
    nr = np.asarray(a["noreserve"], bool)
    extra = nr & (np.asarray(a["m10"]) > 0) & (np.asarray(a["epoch_reads"]) > 0) & t01 & ~frozen
    return dict(frozen=frozen, extra=extra, a1=frozen | extra, reserve=~nr)


def ns_sums(a: dict, cl, n: int) -> dict:
    """e7_replay.ns_sums_by fields plus the A1 rows: leak (A1, ruled), leak_frozen, leak_res / n_res (reserve-only
    slots), a1_extra."""
    cl = np.asarray(cl, int)
    m = a1_masks(a)
    att = (np.asarray(a["committed"]) > 0) & (np.asarray(a["unatt"]) == 0)

    def bc(w):
        return np.bincount(cl, weights=np.asarray(w, float), minlength=n).astype(float)
    return dict(n=np.bincount(cl, minlength=n).astype(float), leak=bc(m["a1"]), leak_frozen=bc(m["frozen"]),
                leak_res=bc(m["frozen"] & m["reserve"]), n_res=bc(m["reserve"]), a1_extra=bc(m["extra"]),
                att=bc(att), conf=bc(a["conf"]), calls=bc(np.asarray(a["called"]) > 0),
                ties=bc((np.asarray(a["tie"]) > 0) & (np.asarray(a["called"]) > 0)))


def on_grid(xs, scale: str, grid_ok: bool):
    """Prereg 3 report boolean: every stored testing-part value on the grid of the person's rail rule (unit scale:
    x * 128 integer; int8: x integer). None when the rule has no grid (G-Force off-grid, rail 1.0)."""
    if not grid_ok:
        return None
    k = 128.0 if scale == "unit" else 1.0
    return bool(all(np.array_equal(np.asarray(x) * k, np.round(np.asarray(x) * k)) for x in xs))


def point_limit(n: int, rate: float = 0.001) -> int:
    return floor(rate * n + 1e-9)


# ---------------------------------------------------------------- reader code check (G-E, testing part allowed)

READER_FORBIDDEN = ("userInfo", "deviceName", "extraInfo", "date", "softwareVersion", "photo", "png", "jpg", "sync",
                    "groundTruthIndex")
READER_KEYS = {"userData", "testing", "deviceInfo", "DeviceType", "emgSamplingRate", "userGroup", "emg",
               "gestureName", "groundTruth", "_ObjectMetadata", "codes", "categoryNames",
               "labels", "has_gt", "n_part", "n_ch", "open", "group"}
READER_STRUCTS = {"m", "u", "dev", "x", "rep"}


def _root(node):
    while isinstance(node, (ast.Subscript, ast.Attribute)):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def _const_index(sl) -> bool:
    if isinstance(sl, ast.Constant):
        return isinstance(sl.value, int) or (isinstance(sl.value, str) and sl.value in READER_KEYS)
    if isinstance(sl, ast.Tuple):
        return all(isinstance(e, ast.Constant) and isinstance(e.value, int) for e in sl.elts)
    return False


def reader_check(src: str) -> dict:
    """e7_core.reader_check with 'testing' allowed as a key (and 'training' not used): no forbidden name in any
    identifier or string (docstrings excepted); string subscripts only from READER_KEYS; parsed structs indexed by
    such keys or integer constants only; no computed string subscript; the source checks the G-OP gate."""
    tree = ast.parse(src)
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body and \
                isinstance(node.body[0], ast.Expr) and isinstance(getattr(node.body[0], "value", None), ast.Constant):
            docs.add(id(node.body[0].value))
    bad, keys, dyn = [], set(), []
    pat = re.compile(r"(?i)(^|[^a-z])(" + "|".join(re.escape(w) for w in READER_FORBIDDEN) + r")($|[^a-z])")
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            if pat.search(node.value):
                bad.append(node.value)
        elif isinstance(node, ast.Name) and pat.search(node.id):
            bad.append(node.id)
        elif isinstance(node, ast.Attribute) and pat.search(node.attr):
            bad.append(node.attr)
        if isinstance(node, ast.Subscript):
            sl = node.slice
            if isinstance(sl, ast.Constant) and isinstance(sl.value, str):
                keys.add(sl.value)
            computed = any(isinstance(n, ast.JoinedStr) or
                           (isinstance(n, ast.BinOp) and any(isinstance(o, ast.Constant) and isinstance(o.value, str)
                                                             for o in (n.left, n.right))) or
                           (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "format")
                           for n in ast.walk(sl))
            if computed or (_root(node.value) in READER_STRUCTS and not _const_index(sl)):
                dyn.append(ast.dump(sl)[:40])
    extra = sorted(keys - READER_KEYS)
    gated = 'GATE["open"]' in src and '"training"' in src
    return dict(pass_=not bad and not extra and not dyn and gated, forbidden_found=len(bad),
                keys_outside_whitelist=len(extra), non_constant_struct_subscripts=len(dyn), gate_in_source=gated)
