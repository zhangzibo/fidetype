"""F7.2.16 pure parts (no data, no earlier module): constants, seeds, the repetition plan and folds (prereg 4),
the rail rule G-E2 (prereg 3), the cluster bootstrap, the two-way parts, IUT and Holm (prereg 8-9), and the
privacy check (prereg 12). Our own code, Apache-2.0.

Every function here runs on synthetic data in tests/test_firewall_epn107.py.
"""
from __future__ import annotations

import ast
import hashlib
import re

import numpy as np
from scipy.stats import beta as beta_dist
from scipy.stats import binom

M = 2027010100
MASTERS = {f"q{i}": 2027010101 + i for i in range(5)}
SPARES = (2027010106, 2027010107, 2027010108, 2027010109)
CONDITION = "clean"            # the F7.2.9 clean slot plan; condition index 0 in every builder seed
CI = 0
SETS = ("myo", "gForce")       # d = 0, 1 (prereg 1)
FS = {0: 200.0, 1: 500.0}
N_SET = {0: 38, 1: 69}
N_TRAIN = {0: 19, 1: 35}       # training-group people per set (G-E); order = sorted (group, folder) strings
HOLM_ID = {0: ("H1", "H2"), 1: ("H3",)}

# vocabulary (prereg 1): EMG-EPN-612 order; relax = noGesture = class 0
CLASS_OF = {"relax": 0, "fist": 1, "waveIn": 2, "waveOut": 3, "open": 4, "pinch": 5}
N_REP = 15

# repetition plan (prereg 4.1), 0-based rank in stored order within the class
REST_BASE = (0, 1)
REST_CAL = (2, 3, 4, 5, 6)
REST_TEST = tuple(range(7, 15))
GEST_CAL = (0, 1, 2, 3, 4)
GEST_GAP = (5, 6)
GEST_TEST = tuple(range(7, 15))

SHAPE_TEST = (8, 32)
SHAPE_CAL = (5, 20)
MODES = ("CF", "P0")           # CF primary (cross-fit lambda), P0 report (in-sample lambda)
ARMS = ("A", "C10", "D10", "DH", "DS")
TIER_A = ("NS1", "NS2", "NS3", "NS4", "NS5", "NS6", "NS7", "NS8", "NS9", "NSr")
TIER_B = ("NS11", "NS12")
ADV = ("NS13", "NS14", "NS15", "NS16", "NS5q", "NS6q")
KINDS = TIER_A + TIER_B + ADV  # kind_index = position (freeze.json N2)
BLK = 50                       # 250 ms at 200 Hz (prereg 6)

LINES = dict(S5=0.05, leak=0.001, M3=1.10, lost=0.005)
ALPHA_T = {0: 0.10, 1: 0.05}
PARTS_ALL = ("S5_C10", "S5_DS", "leak", "M3", "lost")
PARTS_H2 = ("S5_C10", "S5_DS", "leak")
G_N_MIN = 300
REPS = 10000
REPS_REPORT = 2000
LIMIT_S = 3 * 3600


def gen(purpose: str, master: int = M, key: tuple = ()) -> np.random.Generator:
    """The shared seed rule (pairing prereg 4.2; ei_common.gen); checked equal at start."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def menu_of(d: int, j: int) -> np.ndarray:
    """Prereg 1: 4 of the 5 gestures (0-based over fist, waveIn, waveOut, open, pinch), sorted."""
    return np.sort(gen("e7_menu", M, (d, j)).choice(5, 4, replace=False))


def pick_of(d: int, ri: int, eligible=None) -> np.ndarray:
    """Prereg 5: the 16 people of set d in replicate ri (j = index in the sorted (group, folder) order).
    Amendment A3: with eligible (the sorted j of the people G-E2 decides), pick = eligible[choice(len, 16)];
    j indexing (and so every menu) is unchanged."""
    if eligible is None:
        return gen("e7_pick", M, (d, ri)).choice(N_SET[d], 16, replace=False)
    el = np.asarray(eligible, int)
    return el[gen("e7_pick", M, (d, ri)).choice(len(el), 16, replace=False)]


RAIL_KINDS = ("NS3", "NS8", "NS9", "NSr")      # A3: the rail-built tier-A kinds (report row without them)


def ns_rng(d: int, ki: int, ri: int, v: int) -> np.random.Generator:
    return gen("e7_ns", M, (d, ki, ri, v))


# ---------------------------------------------------------------- repetitions and folds (prereg 4)

def plan(labels: np.ndarray, rank: np.ndarray) -> dict:
    """Index sets over one person's used repetitions (labels 0..5, rank = 0-based position in the class).
    fold[i] = 1..5 for calibration repetitions, else 0."""
    lab, rk = np.asarray(labels), np.asarray(rank)
    rest, gest = lab == 0, lab > 0
    base = np.flatnonzero(rest & np.isin(rk, REST_BASE))
    cal = np.flatnonzero((rest & np.isin(rk, REST_CAL)) | (gest & np.isin(rk, GEST_CAL)))
    gap = np.flatnonzero(gest & np.isin(rk, GEST_GAP))
    test = np.flatnonzero((rest & np.isin(rk, REST_TEST)) | (gest & np.isin(rk, GEST_TEST)))
    fold = np.zeros(len(lab), int)
    fold[rest & np.isin(rk, REST_CAL)] = rk[rest & np.isin(rk, REST_CAL)] - 1      # relax rep f + 2 -> fold f
    fold[gest & np.isin(rk, GEST_CAL)] = rk[gest & np.isin(rk, GEST_CAL)] + 1      # gesture rep f -> fold f
    return dict(base=base, cal=cal, gap=gap, test=test, fold=fold)


def plan_ok(p: dict, labels: np.ndarray) -> dict:
    """G-F (code part): disjoint sets; 6 calibration repetitions per fold (one per gesture + one relax)."""
    s = [set(p[k].tolist()) for k in ("base", "cal", "gap", "test")]
    disjoint = all(not (a & b) for i, a in enumerate(s) for b in s[i + 1:])
    lab = np.asarray(labels)
    per_fold = all(sorted(lab[p["cal"][p["fold"][p["cal"]] == f]].tolist()) == [0, 1, 2, 3, 4, 5]
                   for f in range(1, 6))
    return dict(disjoint=bool(disjoint), folds_complete=bool(per_fold), n_base=len(p["base"]) == 2,
                n_cal=len(p["cal"]) == 30, n_test=len(p["test"]) == 48)


RAIL_UNIT = 127.0 / 128.0      # amendment A1 (b): the 1.0 scale, two-sided parity with EMG-EPN-612 rail 127


def unit_scale(rail: float) -> bool:
    return rail is not None and rail < 2.0


def rail_check(xs, device: str = "myo") -> dict:
    """G-E2 (prereg 3 with amendments A1 and A2), on the STORED signal of the person's baseline and calibration
    repetitions (before any resampling):
      every |x| <= 1 -> the 1.0 scale; on the 1/128 grid (x * 128 integer): rail = 127 / 128 (two-sided, A1);
                        off the grid: G-Force -> rail 1.0, the prereg value, |x| >= 1.0 (A2); Myo -> no rail;
      all integers in [-128, 127] -> rail 127 (as EMG-EPN-612);
      otherwise no rail (the run stops for an amendment)."""
    mx = max(float(np.max(np.abs(x))) for x in xs)
    if mx <= 1.0:
        grid = all(np.array_equal(x * 128.0, np.round(x * 128.0)) for x in xs)
        if grid:
            return dict(scale="unit", grid_ok=True, rail=RAIL_UNIT)
        return dict(scale="unit", grid_ok=False, rail=1.0 if device == "gForce" else None)
    if all(np.array_equal(x, np.round(x)) and x.min() >= -128 and x.max() <= 127 for x in xs):
        return dict(scale="int8", grid_ok=True, rail=127.0)
    return dict(scale="other", grid_ok=False, rail=None)


def rail_rule(xs, device: str = "myo") -> float | None:
    return rail_check(xs, device)["rail"]


def quantise(p: np.ndarray, rail: float) -> np.ndarray:
    """NS5q / NS6q grid of prereg 3 on a physical input p: x * 128 rounded, clipped at +-127, / 128 at the 1.0
    scale; at rail 127: rounded and clipped at +-127."""
    if unit_scale(rail):
        return np.clip(np.round(p * 128.0), -127, 127) / 128.0
    return np.clip(np.round(p), -127, 127)


# ---------------------------------------------------------------- bootstrap and parts (prereg 8-9)

def R_(num, den):
    return lambda W: (W @ num) / np.where(W @ den == 0, np.nan, W @ den)


def ratio_of(sx, sr, num, den):
    return lambda W: ((W @ sx[num]) / (W @ sx[den])) / ((W @ sr[num]) / (W @ sr[den]))


class Boot:
    """Multinomial cluster weights; stat = the rt_score.Boot.stat rule (percentile CI, p of F7.2.8 8.3)."""

    def __init__(self, purpose: str, key: tuple, n_clusters: int, reps: int):
        g = gen(purpose, M, key)
        self.n = n_clusters
        self.reps = reps
        self.W = g.multinomial(n_clusters, np.full(n_clusters, 1 / n_clusters), size=reps).astype(float)

    def stat(self, fn, line=None, side=None) -> dict:
        with np.errstate(invalid="ignore", divide="ignore"):
            pt = float(fn(np.ones((1, self.n)))[0])
            b = fn(self.W)
        if np.all(np.isnan(b)):
            out = dict(est=pt, lo=None, hi=None, n_nan=int(len(b)))
            if line is not None:
                out.update(p=1.0, pass_95=False, line=line)
            return out
        lo, hi = np.nanpercentile(b, [2.5, 97.5])
        out = dict(est=pt, lo=float(lo), hi=float(hi), n_nan=int(np.isnan(b).sum()))
        if line is not None:
            bb = b[np.isfinite(b)]
            k = int((bb >= line).sum()) if side == "le" else int((bb <= line).sum())
            out["pass_95"] = bool(hi <= line) if side == "le" else bool(lo >= line)
            out["p"] = float(min(1.0, 2 * (1 + k) / (len(bb) + 1)))
            out["line"] = line
        return out


def cp_upper(k: int, n: int, conf: float = 0.95) -> float | None:
    if n == 0:
        return None
    return 1.0 if k >= n else float(beta_dist.ppf(1 - (1 - conf) / 2, k + 1, n - k))


def p_binom(k: int, n: int, line: float) -> float:
    """H0: rate >= line; 2 * P(K <= k | line) (the F7.2.10 form)."""
    return float(min(1.0, 2 * binom.cdf(k, n, line))) if n else 1.0


def two_way(a: dict, b: dict, line: float, cp: tuple[int, int] | None = None) -> dict:
    """Prereg 8: upper = the larger of the ErrP-person (a) and EMG-person (b) bootstrap uppers (and the
    Clopper-Pearson upper where given); p = the larger of the p values."""
    his = [x.get("hi") for x in (a, b)]
    ps = [x.get("p", 1.0) for x in (a, b)]
    out = dict(est=a.get("est"), hi_errp=a.get("hi"), hi_emg=b.get("hi"), p_errp=ps[0], p_emg=ps[1], line=line)
    if cp is not None:
        k, n = cp
        out["k"], out["n"] = int(k), int(n)
        out["cp_hi"] = cp_upper(k, n)
        his.append(out["cp_hi"])
        ps.append(p_binom(k, n, line))
        out["p_cp"] = ps[-1]
    ok = all(h is not None and np.isfinite(h) for h in his)
    out["hi"] = float(max(his)) if ok else None
    out["p"] = float(max(ps))
    out["pass_95"] = bool(ok and out["hi"] <= line)
    return out


def nsu_point(s: dict) -> dict:
    k, n = int(s["leak"].sum()), int(s["n"].sum())
    return dict(k=k, n=n, est=k / n if n else None, cp_hi=cp_upper(k, n), calls=int(s["calls"].sum()),
                attended=int(s["att"].sum()), confirms=int(s["conf"].sum()))


def pool(sums: list[dict]) -> dict:
    out = None
    for s in sums:
        out = {f: np.asarray(v, float).copy() for f, v in s.items()} if out is None else \
            {f: out[f] + np.asarray(s[f], float) for f in out}
    return out


def scatter(s: dict, present: np.ndarray, n: int) -> dict:
    """Cluster sums over the present clusters -> length-n vectors (a person with no slot is a zero cluster)."""
    out = {}
    for f, v in s.items():
        z = np.zeros(n)
        z[np.asarray(present, int)] = np.asarray(v, float)
        out[f] = z
    return out


def iut(parts: dict, names, gates_ok: bool) -> dict:
    """Intersection-union. S3: a hypothesis that does not pass (a part, a gate or G-N) enters Holm with p = 1."""
    ok = bool(gates_ok and all(parts[k]["pass_95"] for k in names))
    p_parts = float(max(parts[k]["p"] for k in names))
    return dict(pass_=ok, p_parts=p_parts, p=p_parts if ok else 1.0, parts=list(names))


def holm(pvals: dict, alpha: float = 0.05) -> dict:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    out, stop = {}, False
    for i, (h, p) in enumerate(items):
        thr = alpha / (m - i)
        ok = (not stop) and p <= thr
        stop = stop or not ok
        out[h] = dict(p=float(p), threshold=float(thr), reject=bool(ok))
    return out


# ---------------------------------------------------------------- privacy (prereg 12)

FORBIDDEN = re.compile(r"(^|_)(row|rows|subjects|posterior|prompt|trial|trials|rank|orig|emg_person|errp_person|"
                       r"person|persons|people|participant|participants|user|users|folder|folders|menus?|models?|"
                       r"u|v)($|_)")
TEXT_KEYS = {"card", "estimand", "reading", "readings", "id", "kind", "note", "parts", "order", "label", "status",
             "device", "rule"}
ALLOWED_KEYS = {"P0", "CF"}


def privacy_path(o, path: str = "$") -> str | None:
    """Counts, rates, bounds and booleans only: every leaf is bool, int, float or None; a string only under
    TEXT_KEYS (or in a string list under them) or a SHA-256 hex digest under a key ending in sha256; no list of numbers; no key that names a person, a user, a trial,
    a repetition reference or a model; no key that is a participant code (pNN, rNN, rgNN or a bare number)."""
    if isinstance(o, dict):
        for k, v in o.items():
            ks = str(k).lower()
            if str(k) not in ALLOWED_KEYS and (FORBIDDEN.search(ks) or re.fullmatch(r"(p|rg|r|e)?\d+", ks)):
                return f"{path}.{k}"
            if isinstance(v, str) and ks not in TEXT_KEYS and not (ks.endswith("sha256") and
                                                                   re.fullmatch(r"[0-9a-f]{64}", v)):
                return f"{path}.{k}"
            if isinstance(v, (list, tuple)) and (ks not in TEXT_KEYS or not all(isinstance(x, str) for x in v)):
                return f"{path}.{k}"
            r = privacy_path(v, f"{path}.{k}")
            if r:
                return r
        return None
    if isinstance(o, (list, tuple)):
        return None if all(isinstance(x, str) for x in o) else path
    if o is None or isinstance(o, (bool, int, float, str)):
        return None
    return f"{path}:{type(o).__name__}"


# ---------------------------------------------------------------- reader code check (G-E)

READER_FORBIDDEN = ("userInfo", "deviceName", "extraInfo", "date", "softwareVersion", "testing", "photo", "png",
                    "jpg", "sync", "groundTruthIndex")
READER_KEYS = {"userData", "training", "deviceInfo", "DeviceType", "emgSamplingRate", "userGroup", "emg",
               "gestureName", "groundTruth", "_ObjectMetadata", "codes", "categoryNames",
               "labels", "has_gt", "n_part", "n_ch"}          # the last four: keys of the reader's own result
READER_STRUCTS = {"m", "u", "dev", "x", "rep"}   # names that hold parsed .mat structs in e7_read


def _root(node):
    while isinstance(node, (ast.Subscript, ast.Attribute)):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def _const_index(sl) -> bool:
    """A constant index: an int, a whitelisted string, or a tuple of ints."""
    if isinstance(sl, ast.Constant):
        return isinstance(sl.value, int) or (isinstance(sl.value, str) and sl.value in READER_KEYS)
    if isinstance(sl, ast.Tuple):
        return all(isinstance(e, ast.Constant) and isinstance(e.value, int) for e in sl.elts)
    return False


def reader_check(src: str) -> dict:
    """G-E code check of the reader source (scipy parses the whole file; the whitelist is enforced on access):
    no forbidden field name in any identifier or string (docstrings excepted); every string subscript key is in
    READER_KEYS; a parsed struct (READER_STRUCTS) is indexed only by such a key or by integer constants; no
    subscript anywhere is a computed string (f-string, string concatenation or formatting)."""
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
    return dict(pass_=not bad and not extra and not dyn, forbidden_found=len(bad), keys_outside_whitelist=len(extra),
                non_constant_struct_subscripts=len(dyn))
