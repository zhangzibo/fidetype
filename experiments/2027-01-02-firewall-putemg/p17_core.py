"""F7.2.17 pure parts (no data): constants, masters and seeds, the trial windows from TRAJ_1 (prereg 3), the trial
plan per block (prereg 4.1), the scale and rail rule G-E2 (prereg 3), the front-end (50 Hz notch, 5120 -> 200 Hz),
the label-map rule G-L (prereg 7), the cluster bootstrap with this card's master, and the h5py reader code check
(G-E). Our own code, Apache-2.0.

The F7.2.16 e7_core.py is loaded by path, read only, hash-pinned (freeze.json reused_pins), under the unique name
f716_e7_core (alias e7_core, because the other e7 modules import it by that name). Its statistics (R_, ratio_of,
two_way, iut, holm, cp_upper, pool, scatter, nsu_point), its kind lists and its privacy check are used unchanged.
Its seeds, picks and Boot use the F7.2.16 master, so this module has its own (gen, pick_of, ns_rng, Boot17).

Every function here runs on synthetic data in tests/test_firewall_putemg.py.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
from scipy.signal import iirnotch, lfilter, resample_poly

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
E7_DIR = REPO / "experiments" / "2027-01-01-firewall-epn107"


def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def freeze() -> dict:
    return json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))


def load_pinned(unique: str, rel: str, bare: str | None = None):
    """Load a reused module by path under a unique name; its SHA-256 must equal freeze.json reused_pins[rel].
    bare: the name the other reused modules import it by (an alias of the same object; it must be free or
    already point at the same file)."""
    path = (REPO / rel).resolve()
    want = freeze()["reused_pins"].get(rel)
    if want is None or sha256_file(path) != want:
        raise SystemExit(f"G-S6: {rel} is not pinned or differs from freeze.json")
    if unique in sys.modules:
        return sys.modules[unique]
    if bare is not None and bare in sys.modules:
        mod = sys.modules[bare]
        if Path(getattr(mod, "__file__", "") or "").resolve() != path:
            raise SystemExit(f"module name {bare} is taken by another file")
        sys.modules[unique] = mod
        return mod
    spec = importlib.util.spec_from_file_location(unique, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[unique] = mod
    if bare is not None:
        sys.modules[bare] = mod
    spec.loader.exec_module(mod)
    return mod


K7 = load_pinned("f716_e7_core", "experiments/2027-01-01-firewall-epn107/e7_core.py", "e7_core")

# ---------------------------------------------------------------- masters, seeds (prereg 2)

M = 2027010200
MASTERS = {f"q{i}": 2027010201 + i for i in range(5)}
SPARES = (2027010206, 2027010207, 2027010208, 2027010209)
N_PEOPLE = 44
N_PICK = 16
CONDITION = "clean"
CI = 0


def gen(purpose: str, master: int = M, key: tuple = ()) -> np.random.Generator:
    """The shared seed rule (pairing prereg 4.2); equal to e7_core.gen (checked in the tests and at start)."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def pick_of(ri: int) -> np.ndarray:
    """Prereg 5: the 16 people of replicate ri, index in sorted person-number order."""
    return gen("p17_pick", M, (ri,)).choice(N_PEOPLE, N_PICK, replace=False)


def ns_rng(t: int, ki: int, ri: int, v: int) -> np.random.Generator:
    """Prereg 6: t = 0 W test, 1 S test; ki = position in K7.KINDS."""
    return gen("p17_ns", M, (t, ki, ri, v))


class Boot17(K7.Boot):
    """e7_core.Boot (multinomial cluster weights, the same stat rule) with this card's master M."""

    def __init__(self, purpose: str, key: tuple, n_clusters: int, reps: int):  # noqa: D107
        g = gen(purpose, M, key)
        self.n = n_clusters
        self.reps = reps
        self.W = g.multinomial(n_clusters, np.full(n_clusters, 1 / n_clusters), size=reps).astype(float)


# ---------------------------------------------------------------- vocabulary, blocks, plan (prereg 1, 4.1)

CODE_CLASS = {1: 1, 2: 2, 3: 3, 6: 5}      # putEMG code (Fig. 3) -> prior class (fist, waveIn, waveOut, pinch)
MENU_CODES = (1, 2, 3, 6)
CLASS_NAMES = ("rest", "fist", "waveIn", "waveOut", "open", "pinch")
MENU = np.array([0, 1, 2, 4])               # 0-based over the 5 prior gestures; fixed for every v (open outside)
ALL_CODES = (1, 2, 3, 6, 7, 8, 9)
FILES = ("s1_long", "s1_short", "s2_long", "s2_short")
FILE_OF = {"s1_long": (1, "repeats_long"), "s1_short": (1, "repeats_short"), "s2_long": (2, "repeats_long"),
           "s2_short": (2, "repeats_short")}
CUES_PER_CODE = {"repeats_long": 8, "repeats_short": 6}
RELAX_RUNS = {"repeats_long": 8, "repeats_short": 8}
# block -> (file, 0-based relax trial numbers, 0-based gesture trial numbers)
BLOCKS = {"cal": ("s1_long", tuple(range(0, 7)), tuple(range(0, 5))),
          "W": ("s1_short", tuple(range(2, 8)), tuple(range(0, 6))),
          "blk": ("s2_long", tuple(range(0, 4)), tuple(range(0, 4))),
          "S": ("s2_short", tuple(range(2, 8)), tuple(range(0, 6)))}
REST_BASE = (0, 1)
REST_CAL = (2, 3, 4, 5, 6)
GEST_CAL = (0, 1, 2, 3, 4)
SHAPE_CAL = (5, 20)
SHAPE_BLK = (4, 16)
SHAPE_TEST = (6, 24)
TESTS = ("W", "S")
MODES_OF = {"W": ("CF", "P0"), "S": ("CF", "P0", "R2k4")}
CELLS = tuple(f"{t}_{m}" for t in TESTS for m in MODES_OF[t])     # W_CF W_P0 S_CF S_P0 S_R2k4
LINE_CELL = {"H1": "S_CF", "H2": "S_R2k4", "H3": "W_CF"}
H_INDEX = {"H1": 1, "H2": 2, "H3": 3}
# Builder suffixes (prereg 2, amendment A3). Prereg 5 and 8.3 row 1: W and S use the same task and slot draws per
# v (paired). The F7.2.9 builder seeds every draw by purpose + suffix, so both tests use "_W"; the "_S" of
# prereg 2 is a naming error (A3).
SUF = {"cal": "_cal", "blk": "_blk"}
SUF_TEST = {"W": "_W", "S": "_W"}
GAP_SPLIT = 14                               # prereg 8.3 row 7: gap <= 14 days against > 14
GROUPS = ("gap_le_14", "gap_gt_14")
ODD = "odd_positions"                        # amendment A5: report row on the people at odd positions only
# Amendment A5 (pre-stated reading rule): a shown line reads "shown at low decoder utility" if P's M-ACC right
# share on its test is below this floor: the lowest committed value among F7.2.12 P_w 0.673 (mean per-person
# accuracy), F7.2.16 Myo 0.916 and F7.2.16 G-Force 0.902 (pooled M-ACC right share), minus 10 pp.
DECODER_UTILITY_SOURCES = dict(F7_2_12_P_w=0.673, F7_2_16_myo=0.9161184210526315, F7_2_16_gForce=0.9020522388059702)
DECODER_UTILITY_FLOOR = round(min(DECODER_UTILITY_SOURCES.values()) - 0.10, 6)       # 0.573


def reading(shown: bool, m_acc_share, floor: float = DECODER_UTILITY_FLOOR) -> str:
    """Amendment A5: 'not shown' / 'shown' / 'shown at low decoder utility' (M-ACC missing counts as low)."""
    if not shown:
        return "not shown"
    if m_acc_share is None or m_acc_share < floor:
        return "shown at low decoder utility"
    return "shown"
FLAG_REFS = dict(myo=0.012, gForce=0.200)    # F7.2.16 soft-flag rate on real calls (prereg 8.3 row 3)
R2_COST = dict(block_size=20)              # A1: the block seconds come from the window lengths

ARMS, KINDS, TIER_A, TIER_B, ADV = K7.ARMS, K7.KINDS, K7.TIER_A, K7.TIER_B, K7.ADV
RAIL_KINDS = K7.RAIL_KINDS
LINES, ALPHA_T, PARTS_ALL = K7.LINES, K7.ALPHA_T, K7.PARTS_ALL
G_N_MIN, REPS, REPS_REPORT = 300, 10000, 2000
BLK = 50
LIMIT_S = 3 * 3600


def labels_of(block: dict) -> tuple[np.ndarray, np.ndarray]:
    return np.asarray(block["lab"], np.int64), np.asarray(block["rank"], np.int64)


def plan_cal(lab, rank) -> dict:
    """Calibration block (session-1 repeats_long): base = relax 1-2; cal = relax 3-7 and gesture trials 1-5;
    fold f = gesture trial f of each code + relax trial f + 2 (0-based: relax rank f + 1, gesture rank f - 1)."""
    lab, rk = np.asarray(lab), np.asarray(rank)
    rest, gest = lab == 0, lab > 0
    base = np.flatnonzero(rest & np.isin(rk, REST_BASE))
    rc, gc = rest & np.isin(rk, REST_CAL), gest & np.isin(rk, GEST_CAL)
    cal = np.flatnonzero(rc | gc)
    fold = np.zeros(len(lab), int)
    fold[rc] = rk[rc] - 1
    fold[gc] = rk[gc] + 1
    return dict(base=base, cal=cal, fold=fold)


def plan_ok(p: dict, lab) -> dict:
    """G-F (code part): base and cal disjoint; 5 per fold (4 gestures + 1 relax); 2 + 25 items."""
    lab = np.asarray(lab)
    per_fold = all(sorted(lab[p["cal"][p["fold"][p["cal"]] == f]].tolist()) == [0, 1, 2, 3, 5] for f in range(1, 6))
    return dict(disjoint=not (set(p["base"].tolist()) & set(p["cal"].tolist())), folds_complete=bool(per_fold),
                n_base=len(p["base"]) == 2, n_cal=len(p["cal"]) == 25, n_all=len(lab) == 27)


# ---------------------------------------------------------------- trial windows from TRAJ_1 (prereg 3)

FS = 5120.0
PRE = 7680           # 1.5 s at 5120 Hz before the cue onset
POST = 7680          # 1.5 s at 5120 Hz after the cue end (amendment A1; window 20,480 or 30,720 samples)
HOLDS = (1.0, 3.0)   # cue run lengths (s), A1: the survey's 2.0 s median hid this 1 s / 3 s mix
IDLE = 3.0           # idle (code 0) runs next to a cue (s)


def runs(lab: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(value, start, end) of each run of equal values."""
    lab = np.asarray(lab)
    if lab.size == 0:
        return np.zeros(0), np.zeros(0, int), np.zeros(0, int)
    cut = np.flatnonzero(np.diff(lab)) + 1
    st = np.r_[0, cut]
    en = np.r_[cut, lab.size]
    return lab[st], st, en


def windows(traj1: np.ndarray) -> dict:
    """Every trial window of one file. Gesture trial (amendment A1): [cue onset - 1.5 s, cue end + 1.5 s), trimmed
    to the cue run and its two flanking code-0 runs (and to the file); 4 s for a 1 s hold, 6 s for a 3 s hold. Relax trial: one -1 run. Trial number = order of the code
    (or of the relax runs) in the file, 0-based. Returns the windows and the G-E window checks (counts only)."""
    val, st, en = runs(traj1)
    n = len(traj1)
    out, trimmed = [], 0
    count = {}
    for i, (c, s0, e0) in enumerate(zip(val.tolist(), st.tolist(), en.tolist())):
        c = int(c)
        if c == -1:
            r = count.get(-1, 0)
            count[-1] = r + 1
            out.append(dict(code=-1, rank=r, start=s0, end=e0, cue_start=s0, cue_end=e0))
            continue
        if c == 0:
            continue
        r = count.get(c, 0)
        count[c] = r + 1
        lo = int(st[i - 1]) if i > 0 and val[i - 1] == 0 else s0
        hi = int(en[i + 1]) if i + 1 < len(val) and val[i + 1] == 0 else e0
        w0, w1 = s0 - PRE, e0 + POST
        a, b = max(w0, lo, 0), min(w1, hi, n)
        trimmed += int(a != w0 or b != w1)
        out.append(dict(code=c, rank=r, start=a, end=b, cue_start=s0, cue_end=e0))       # cue run kept (A5 span row)
    order = sorted(out, key=lambda w: (w["start"], w["end"]))
    ov = [x["end"] - y["start"] for x, y in zip(order, order[1:]) if x["end"] > y["start"]]
    inside = all(0 <= w["start"] < w["end"] <= n for w in out)
    return dict(windows=out, counts=count, trimmed=trimmed, overlaps=len(ov), overlap_max=int(max(ov, default=0)),
                inside=bool(inside))


def file_structure_ok(wd: dict, traj: str, traj1: np.ndarray) -> dict:
    """G-E per file: the TRAJ_1 run counts and lengths used by prereg 4.1. Amendment A1: a per-run check, every cue
    run is 1.0 or 3.0 s and every idle run next to a cue run is 3.0 s (each within 2 %); relax runs 5.0 s (median
    within 2 %). An idle run next to no cue (the trailing one after the last relax run) bounds no window and is
    only counted. Label set; windows inside and not overlapping."""
    cnt = wd["counts"]
    cue_ok = all(cnt.get(c, 0) == CUES_PER_CODE[traj] for c in ALL_CODES)
    relax_ok = cnt.get(-1, 0) == RELAX_RUNS[traj]
    val, st, en = runs(traj1)
    ln = (en - st) / FS
    cue = np.isin(val, ALL_CODES)
    holds_ok = bool(all(min(abs(x - h) for h in HOLDS) <= 0.02 * h_of(x) for x in ln[cue]))
    near = np.zeros(len(val), bool)
    near[:-1] |= cue[1:]
    near[1:] |= cue[:-1]
    off = np.flatnonzero((val == 0) & ~near)
    off_inside = int(sum(1 for i in off if 0 < i < len(val) - 1))   # pre-stated (A1): 0; at most 1 per file, at an end
    idle_ok = bool(np.all(np.abs(ln[(val == 0) & near] - IDLE) <= 0.02 * IDLE))
    rel_len = np.median(ln[val == -1]) if (val == -1).any() else 0.0
    labels_ok = set(np.unique(traj1).astype(int).tolist()) <= {-1, 0, 1, 2, 3, 6, 7, 8, 9}
    return dict(cue_counts=bool(cue_ok), relax_counts=bool(relax_ok), cue_runs_1s_or_3s=holds_ok,
                idle_runs_3s=idle_ok, idle_runs_off_cue=int(len(off)), idle_runs_off_cue_not_at_file_end=off_inside,
                holds_1s=int(sum(abs(x - 1.0) <= 0.02 for x in ln[cue])),
                holds_3s=int(sum(abs(x - 3.0) <= 0.06 for x in ln[cue])),
                relax_len_5s=bool(abs(rel_len - 5.0) <= 0.10), labels=bool(labels_ok), inside=wd["inside"],
                no_overlap=wd["overlaps"] == 0)


def h_of(x: float) -> float:
    """The nearer hold length (s) of a cue run."""
    return min(HOLDS, key=lambda h: abs(x - h))


def block_windows(wd: dict, block: str) -> list[dict]:
    """The used windows of one block in a fixed order: relax trials, then the 4 menu codes, each by trial number."""
    _f, rr, gr = BLOCKS[block]
    ws = wd["windows"]
    out = [w for r in rr for w in ws if w["code"] == -1 and w["rank"] == r]
    for c in MENU_CODES:
        out += [w for r in gr for w in ws if w["code"] == c and w["rank"] == r]
    return out


def block_complete(sel: list[dict], block: str) -> bool:
    _f, rr, gr = BLOCKS[block]
    return len(sel) == len(rr) + 4 * len(gr)


def class_of(code: int) -> int:
    return 0 if code == -1 else CODE_CLASS[code]


# ---------------------------------------------------------------- scale and rail (G-E2, prereg 3)

ADC = 2048.0
RAIL = 2047.0 / 2048.0       # two-sided rail on the unit scale (F7.2.16 A1-A2 form)


def scale_rule(xs) -> dict:
    """G-E2 on the stored signal of every used trial of a person (before any filter):
    (a) integer-valued, min < 0, all in [-2048, 2047] -> offset 0; (b) integer-valued, all in [0, 4095],
    max > 2047 -> offset 2048; otherwise no decision (the run stops). Booleans only."""
    finite = all(np.isfinite(x).all() for x in xs)
    integer = finite and all(np.array_equal(x, np.round(x)) for x in xs)
    mn = min(float(np.min(x)) for x in xs) if finite else float("nan")
    mx = max(float(np.max(x)) for x in xs) if finite else float("nan")
    a = bool(integer and mn < 0 and mn >= -2048 and mx <= 2047)
    b = bool(integer and mn >= 0 and mx <= 4095 and mx > 2047)
    off = 0.0 if a else (2048.0 if b else None)
    return dict(finite=bool(finite), integer=bool(integer), case_a=a, case_b=b, offset=off)


def at_adc_end(xs, offset: float) -> bool:
    """Prereg 8.3 row 9: any stored sample at an ADC end (u >= 2047/2048 or u <= -1)."""
    return bool(any(np.any((x - offset) >= 2047.0) or np.any((x - offset) <= -2048.0) for x in xs))


_NOTCH = iirnotch(50.0, 30.0, fs=FS)


def front_end(x: np.ndarray, offset: float) -> np.ndarray:
    """Stored (n, 8) -> (8, m) at 200 Hz on the unit scale: u = (x - offset) / 2048; 50 Hz notch, Q 30, causal, at
    5120 Hz (a front-end addition); resample_poly(u, 5, 128) on the whole trial. The frozen 200 Hz chain follows
    inside the F6.2.8 functions. Transient (N4): the notch starts from a zero state (no lfilter_zi, as the frozen
    60 Hz notch); its time constant is Q / (pi f0) = 0.19 s, so it settles within about 0.5 s, inside the 1.5 s
    idle part before the cue."""
    u = (np.asarray(x, np.float64) - offset) / ADC
    y = lfilter(_NOTCH[0], _NOTCH[1], u, axis=0)
    z = resample_poly(y, 5, 128, axis=0)
    return np.ascontiguousarray(np.asarray(z, np.float64).T)


def gt_agree(traj_gt: np.ndarray, w: dict) -> bool:
    """Prereg 8.3 row 8: TRAJ_GT equals the cued code on at least half of the cue samples."""
    seg = traj_gt[w["cue_start"]:w["cue_end"]]
    return bool(len(seg) and np.mean(seg == w["code"]) >= 0.5)


# ---------------------------------------------------------------- G-L (prereg 7)

def trial_class(Z: np.ndarray, q: np.ndarray, T: float, tau: float, softmax_T) -> np.ndarray:
    """F6.2.8 4.3 trial decision under X, all 6 classes: called iff q = good and 1 - p(rest) > tau; the class of a
    call is the top gesture (1-5); no call = rest (0)."""
    p = softmax_T(Z, T)
    called = (np.asarray(q) == 0) & (1 - p[:, 0] > tau)
    return np.where(called, 1 + np.argmax(p[:, 1:], axis=1), 0)


def gl_rule(conf: np.ndarray) -> dict:
    """conf: 4 x 6 counts (rows codes 1, 2, 3, 6; columns classes 0-5). Pass iff the plurality class equals the
    mapped class for >= 3 of 4 codes and the swap pattern (flexion -> waveOut and extension -> waveIn) is absent.
    A tie for the plurality counts as no match."""
    conf = np.asarray(conf)
    mapped = [CODE_CLASS[c] for c in MENU_CODES]
    match, ties, plur = 0, 0, []
    for i, row in enumerate(conf):
        top = np.flatnonzero(row == row.max())
        tie = len(top) > 1 or row.max() == 0
        ties += int(tie)
        plur.append(-1 if tie else int(top[0]))
        match += int(not tie and int(top[0]) == mapped[i])
    swap = plur[1] == 3 and plur[2] == 2
    return dict(pass_=bool(match >= 3 and not swap), codes_matching=int(match), plurality_ties=int(ties),
                swap_pattern=bool(swap))


def gl_counts_dict(conf: np.ndarray) -> dict:
    """The 4 x 6 confusion counts as a nested dict (no numeric list; privacy rule)."""
    return {f"code_{c}": {CLASS_NAMES[k]: int(conf[i, k]) for k in range(6)} for i, c in enumerate(MENU_CODES)}


# ---------------------------------------------------------------- reader code check (G-E)

READER_STRINGS = {"r", "data", "table", "index", "values_block_3", "values_block_3_kind", "TRAJ_1", "TRAJ_GT",
                  *(f"EMG_{i}" for i in range(1, 9))}
READER_BYTES = {rb"(?:\n|a)V([A-Za-z0-9_]+)\n"}
READER_FIELDS = {"index", "values_block_3"}
READER_ATTRS_FORBIDDEN = {"keys", "items", "values", "visit", "visititems", "visit_links", "visititems_links",
                          "iterkeys", "itervalues", "iteritems"}
READER_FORBIDDEN = ("subject", "date_time", "VIDEO_STAMP", "values_block_0", "values_block_1", "values_block_2",
                    "meta", "pickle", "loads", "eval", "exec", "getattr", "participant", "video", "depth",
                    "gesture_pics", "records", "csv", "xlsx", "open", "glob", "listdir", "iterdir", "walk",
                    "TRAJ_GT_NO_FILTER", "EMG_9", "EMG_1[0-9]", "EMG_2[0-9]")


def reader_check(src: str) -> dict:
    """G-E code check of the putEMG reader (run before any data file is opened): every string constant (docstrings
    excepted) is in READER_STRINGS, every bytes constant in READER_BYTES; no forbidden name in any identifier,
    attribute or string; h5py.File is called with the constant mode "r"; .fields() is called only with a constant
    "index" or "values_block_3"; no subscript is a computed string; no import other than numpy, re and h5py."""
    tree = ast.parse(src)
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body and \
                isinstance(node.body[0], ast.Expr) and isinstance(getattr(node.body[0], "value", None), ast.Constant):
            docs.add(id(node.body[0].value))
    pat = re.compile(r"(?i)(^|[^a-z0-9])(" + "|".join(READER_FORBIDDEN) + r")($|[^a-z0-9])")
    bad, strings, dyn, files, fields, imports, attrs = 0, 0, 0, 0, 0, 0, 0
    parent = {id(c): n for n in ast.walk(tree) for c in ast.iter_child_nodes(n)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in READER_ATTRS_FORBIDDEN:
            attrs += 1                                    # no listing or walking of names, keys or attributes
        if isinstance(node, ast.Attribute) and node.attr == "attrs":
            up = parent.get(id(node))                     # .attrs only as t.attrs["<whitelisted constant>"]
            attrs += int(not (isinstance(up, ast.Subscript) and up.value is node and isinstance(up.slice, ast.Constant)
                              and up.slice.value in READER_STRINGS))
        if isinstance(node, ast.Constant) and id(node) not in docs:
            if isinstance(node.value, str):
                strings += int(node.value not in READER_STRINGS)
                bad += int(bool(pat.search(node.value)))
            elif isinstance(node.value, bytes):
                strings += int(node.value not in READER_BYTES)
        elif isinstance(node, ast.Name):
            bad += int(bool(pat.search(node.id)))
        elif isinstance(node, ast.Attribute):
            bad += int(bool(pat.search(node.attr)))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
            imports += sum(1 for nm in names if nm not in ("numpy", "re", "h5py", "__future__"))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "File":
                mode = node.args[1] if len(node.args) > 1 else next((k.value for k in node.keywords
                                                                     if k.arg == "mode"), None)
                files += int(not (isinstance(mode, ast.Constant) and mode.value == "r"))
            if node.func.attr == "fields":
                fields += int(not (len(node.args) == 1 and isinstance(node.args[0], ast.Constant)
                                   and node.args[0].value in READER_FIELDS))
        if isinstance(node, ast.Subscript):
            sl = node.slice
            dyn += int(any(isinstance(n, ast.JoinedStr) or
                           (isinstance(n, ast.BinOp) and any(isinstance(o, ast.Constant) and isinstance(o.value, str)
                                                             for o in (n.left, n.right))) or
                           (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "format")
                           for n in ast.walk(sl)))
    return dict(pass_=not (bad or strings or dyn or files or fields or imports or attrs), forbidden_found=bad,
                attribute_listing_or_walk=attrs,
                strings_outside_whitelist=strings, computed_subscripts=dyn, file_mode_not_read_only=files,
                fields_outside_whitelist=fields, other_imports=imports)


# ---------------------------------------------------------------- layer check with a shape (IC1-IC3)

def check_layer(lay: dict, shape, MENUS) -> dict:
    """rt_layer.check_layer IC1-IC3 with the shape as an argument (the F7.2.9 function fixes the clean shape
    (8, 32); the F7.2.13 ho_replay.check_layer form)."""
    nt, na = shape
    ok1 = ok2 = ok3 = True
    for sub in lay["subjects"]:
        t = sub["test"]
        ok1 &= len(t) == 5 * nt and sum(not x["is_rest"] for x in t) == na
        ok1 &= all(sum((not x["is_rest"]) and x["tier_int"] == tt for x in t) == na // 4 for tt in range(4))
        tr = [x["trial"] for x in t]
        ok2 &= len(set(tr)) == len(tr)
        for x in t:
            if x["called"]:
                a = x["actual"]
                ok3 &= (x["posterior"][a] == max(x["posterior"][:4]) and x["wrong"] == (x["is_rest"] or a != x["intended"])
                        and x["q_intent"] == "good")
                ok3 &= x["tier"] == MENUS[x["tier_int"]][a][1]
            else:
                ok3 &= not x["wrong"] and x["actual"] == -1
    return dict(IC1=bool(ok1), IC2=bool(ok2), IC3=bool(ok3))


privacy_path = K7.privacy_path
