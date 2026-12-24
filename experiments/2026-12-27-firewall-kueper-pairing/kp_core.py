"""F7.2.11 pure logic (no data, no earlier-card import): masters, seeds, the Kueper pairing map, the Kueper pools and
draws (prereg 4), the trace checks (G-KP), the worst-case leak rule (prereg 4.3, H1d), cluster remaps and the
transfer statistics. numpy only, so the synthetic tests can import it alone. Our own code, Apache-2.0.
"""
from __future__ import annotations

import hashlib

import numpy as np

M = 2026122700
MASTERS = {f"q{i}": 2026122701 + i for i in range(5)}
SPARES = [2026122706 + i for i in range(4)]
CONDITION = "clean"
CI = 0
N_KP = 8
N_IW = 16
MAIN_SETS = 10
CAL_SETS = 3
ERR_PER_SET, COR_PER_SET = 6, 24
NS_LINE, M3_LINE, DW_LINE, FV_LINE = 0.001, 1.10, 0.0, 0.10   # H1d, H1a, H1b, H1c (prereg 10.1)
TRG_LINE, TRC_LINE = 0.00228, 0.05
REPS, REPS_REPORT = 10000, 2000
LIMIT_S = 3 * 3600


def gen(purpose: str, master: int, key: tuple = ()) -> np.random.Generator:
    """Pairing prereg 4.2 generator (identical to sampler.gen and rt_common.gen)."""
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    ss = np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=tuple(int(k) for k in key))
    return np.random.Generator(np.random.PCG64(ss))


# ---------------------------------------------------------------- pairing (prereg 4.1)

def kmap(master: int = M) -> np.ndarray:
    """Iwane person index (0-15) -> Kueper person index (0-7); each Kueper person gets 2 Iwane people."""
    return (gen("kp_map", master).permutation(N_IW) // 2).astype(int)


# ---------------------------------------------------------------- pools (prereg 4.2)

def cal_sets(q: int, p: int) -> np.ndarray:
    """Calibration main-set ordinals (1-10) of Kueper person p in the replicate with master q."""
    return np.sort(gen("kp_split", q, (p,)).permutation(MAIN_SETS)[:CAL_SETS] + 1)


def kp_pools(person: np.ndarray, sets: np.ndarray, q: int, p: int) -> tuple[np.ndarray, np.ndarray]:
    """(calibration rows, test rows) of person p, sorted cache rows; whole main sets; only ordinals 1-10."""
    mine = person == p
    if set(np.unique(sets[mine]).tolist()) != set(range(1, MAIN_SETS + 1)):
        raise SystemExit(f"Kueper person {p}: main-set ordinals are not 1-{MAIN_SETS}")
    cs = cal_sets(q, p)
    inc = np.isin(sets, cs)
    return np.flatnonzero(mine & inc), np.flatnonzero(mine & ~inc)


class PoolExhausted(RuntimeError):
    """R7: a primary draw found the pool empty."""


def draw_kp(test_rows, y, called, wrong, master: int, c: int, v: int) -> dict:
    """R1 on called slots, R0 on uncalled slots, R3' reserves on called slots in k order, R7' short = -1.
    The F7.2.9 rt_trace.draw_called rule with this card's purposes kp_error, kp_correct, kp_reserve."""
    rows = np.sort(np.asarray(test_rows))
    err, cor = rows[y[rows] == 1], rows[y[rows] == 0]
    called = np.asarray(called, bool)
    wrong = np.asarray(wrong, bool) & called
    right = called & ~wrong
    n_w, n_r = int(wrong.sum()), int(right.sum())
    if n_w > len(err) or n_r > len(cor):
        raise PoolExhausted(f"v{v} c{c}: primaries need {n_w} errors / {n_r} correct")
    pe = err[gen("kp_error", master, (c, v)).permutation(len(err))]
    pc = cor[gen("kp_correct", master, (c, v)).permutation(len(cor))]
    n = len(called)
    prim = np.full(n, -1, np.int64)
    prim[wrong] = pe[:n_w]
    prim[right] = pc[:n_r]
    rest_e, rest_c = np.sort(pe[n_w:]), np.sort(pc[n_r:])
    g = gen("kp_reserve", master, (c, v))
    re_ = rest_e[g.permutation(len(rest_e))]
    rc_ = rest_c[g.permutation(len(rest_c))]
    res_e = np.full(n, -1, np.int64)
    res_c = np.full(n, -1, np.int64)
    for i, k in enumerate(np.flatnonzero(called)):
        if i < len(re_):
            res_e[k] = re_[i]
        if i < len(rc_):
            res_c[k] = rc_[i]
    return dict(primary=prim, reserve_error=res_e, reserve_correct=res_c)


def build_kp_trace(lay: dict, kc: dict, e: np.ndarray, km: np.ndarray) -> dict:
    """Kueper trace of one layer in the F7.2.9 trace format (rt_engine.load_context and rt_fit.fit_one read it
    unchanged). kc: cache arrays person, set, y (labels only; no signal). e: X-IK score per cache row."""
    master, c = lay["master"], CI
    y = np.asarray(kc["y"], int)
    subjects = []
    short = {"error": 0, "correct": 0}
    for sub in lay["subjects"]:
        v = sub["v"]
        p = int(km[int(sub["errp_person"])])
        cal, test = kp_pools(kc["person"], kc["set"], master, p)
        called = [x["called"] for x in sub["test"]]
        wrong = [x["wrong"] for x in sub["test"]]
        d = draw_kp(test, y, called, wrong, master, c, v)

        def ref(i):
            if i < 0:
                return None
            if not np.isfinite(e[i]):
                raise SystemExit("Kueper epoch without a valid X-IK score drawn")
            return {"row": int(i), "e": float(e[i]), "q_errp": "good", "label": int(y[i])}
        slots = []
        for k, x in enumerate(sub["test"]):
            if x["called"]:
                short["error"] += int(d["reserve_error"][k] < 0)
                short["correct"] += int(d["reserve_correct"][k] < 0)
            slots.append({"k": k, "called": bool(x["called"]),
                          "truth": ("wrong" if x["wrong"] else "right") if x["called"] else "none",
                          "primary": ref(d["primary"][k]), "reserve_error": ref(d["reserve_error"][k]),
                          "reserve_correct": ref(d["reserve_correct"][k])})
        subjects.append({"v": v, "errp_person": p,
                         "calibration_pool": [{"row": int(i), "label": int(y[i]), "e": float(e[i])} for i in cal],
                         "calibration_sets": [int(s) for s in cal_sets(master, p)],
                         "test_pool_size": [int(len(test)), int(y[test].sum())], "slots": slots})
    return {"card": "F7.2.11", "errp_side": "kueper", "master": master, "condition": CONDITION,
            "reserve_rule": "R0/R3'/R7'", "subjects": subjects, "short_reserves": short}


def check_kp_trace(tr: dict, lay: dict, kc: dict, km: np.ndarray) -> dict:
    """G-KP: G2 class = truth, G3 distinct refs within v, G8' wrong primaries = wrong called slots, R0 no epoch on
    an uncalled slot, refs are main-set epochs of v's Kueper person, no ref in a calibration set, the calibration
    pool is exactly 3 whole main sets (90 epochs: 18 errors, 72 correct), the test pool is 7 sets (210 / 42),
    and the Kueper person is kmap of the layer's Iwane person."""
    y = np.asarray(kc["y"], int)
    P, Sx = np.asarray(kc["person"]), np.asarray(kc["set"])
    ok = dict(G2=True, G3=True, G8p=True, R0=True, member=True, no_test_in_cal=True, cal_whole_sets=True,
              test_size=True, pairing=True, main_sets_only=True)
    for sub, ls in zip(tr["subjects"], lay["subjects"]):
        p = sub["errp_person"]
        ok["pairing"] &= p == int(km[int(ls["errp_person"])]) and sub["v"] == ls["v"]
        cs = set(sub["calibration_sets"])
        cal_rows = np.array(sorted(x["row"] for x in sub["calibration_pool"]))
        want = np.flatnonzero((P == p) & np.isin(Sx, list(cs)))
        ok["cal_whole_sets"] &= (len(cs) == CAL_SETS and np.array_equal(cal_rows, want)
                                 and len(cal_rows) == CAL_SETS * (ERR_PER_SET + COR_PER_SET)
                                 and int(y[cal_rows].sum()) == CAL_SETS * ERR_PER_SET)
        nt = MAIN_SETS - CAL_SETS
        ok["test_size"] &= sub["test_pool_size"] == [nt * (ERR_PER_SET + COR_PER_SET), nt * ERR_PER_SET]
        refs, nw = [], 0
        for sl, x in zip(sub["slots"], ls["test"]):
            if not x["called"]:
                ok["R0"] &= sl["primary"] is None and sl["reserve_error"] is None and sl["reserve_correct"] is None
                continue
            pr = sl["primary"]
            ok["G2"] &= y[pr["row"]] == int(x["wrong"])
            nw += int(y[pr["row"]] == 1)
            these = [pr["row"]]
            if sl["reserve_error"] is not None:
                ok["G2"] &= y[sl["reserve_error"]["row"]] == 1
                these.append(sl["reserve_error"]["row"])
            if sl["reserve_correct"] is not None:
                ok["G2"] &= y[sl["reserve_correct"]["row"]] == 0
                these.append(sl["reserve_correct"]["row"])
            for r_ in these:
                ok["member"] &= int(P[r_]) == p
                ok["no_test_in_cal"] &= int(Sx[r_]) not in cs
                ok["main_sets_only"] &= 1 <= int(Sx[r_]) <= MAIN_SETS
            refs += these
        ok["G3"] &= len(set(refs)) == len(refs)
        ok["G8p"] &= nw == sum(x["wrong"] for x in ls["test"])
    return {k: bool(v) for k, v in ok.items()}


# ---------------------------------------------------------------- no-signal worst case (prereg 4.3, H1d)

def leak_wc(a: dict) -> np.ndarray:
    """Unattended T0 / T1 commit of a no-signal input, or (worst case) a T0 / T1 call that the ErrP undid only
    because its error reserve was 'none' (short pool). a: compact no-signal arrays with fields tier, called,
    committed, unatt, undo_errp, short."""
    t01 = np.isin(a["tier"], (0, 1)) & (a["called"] > 0)
    leak = (a["committed"] > 0) & (a["unatt"] > 0) & t01
    forced = (a["short"] > 0) & (a["undo_errp"] > 0) & t01
    return leak | forced


# ---------------------------------------------------------------- clusters

def remap_person(a: dict, remap: np.ndarray | None) -> dict:
    """Records keyed by Iwane person -> Kueper cluster (the twin is nested in the Kueper cluster, prereg 4.1)."""
    if remap is None:
        return a
    b = dict(a)
    b["person"] = np.asarray(remap)[np.asarray(a["person"], int)]
    return b


def to8(s: dict) -> dict:
    """Cluster-sum arrays of length 16 (rt_score / sn_score minlength) -> the 8 Kueper clusters. Stops if a sum
    lies outside clusters 0-7."""
    out = {}
    for k, v in s.items():
        v = np.asarray(v, float)
        if v.ndim == 1 and len(v) >= N_KP:
            if np.any(v[N_KP:] != 0):
                raise SystemExit(f"cluster sum {k} has mass outside the 8 Kueper clusters")
            out[k] = v[:N_KP]
        else:
            out[k] = v
    return out


def same_records(ra: list[dict], rb: list[dict], remap: np.ndarray | None = None) -> bool:
    """G-TW: two record lists equal field by field; 'person' compared after the remap of the second list."""
    if len(ra) != len(rb):
        return False
    for x, z in zip(ra, rb):
        if set(x) != set(z):
            return False
        for k in x:
            if k == "person":
                pz = int(remap[int(z[k])]) if remap is not None else z[k]
                if int(x[k]) != pz:
                    return False
            elif x[k] != z[k]:
                return False
    return True


# ---------------------------------------------------------------- statistics on cluster-sum dicts

def R_(num, den):
    return lambda W: (W @ num) / np.where(W @ den == 0, np.nan, W @ den)


def ratio_of(sx, sr, num="conf", den="comp"):
    return lambda W: ((W @ sx[num]) / (W @ sx[den])) / ((W @ sr[num]) / (W @ sr[den]))


def dw13(sx, sr):
    return lambda W: (W @ sx["WA13"] - W @ sr["WA13"]) / np.where(W @ sx["N13"] == 0, np.nan, W @ sx["N13"])


def tr_gain(sK, sI, sC):
    """TRg = dw_K - dw_I (DS - C10 on each side, the same C10)."""
    fk, fi = dw13(sK, sC), dw13(sI, sC)
    return lambda W: fk(W) - fi(W)


def tr_cost(sK, sI, sC):
    """TRc = M3 ratio DS_K / C10 - M3 ratio DS_I / C10."""
    fk, fi = ratio_of(sK, sC), ratio_of(sI, sC)
    return lambda W: fk(W) - fi(W)


def tr_ratio(sK, sI, sC):
    fk, fi = dw13(sK, sC), dw13(sI, sC)
    return lambda W: fk(W) / np.where(fi(W) == 0, np.nan, fi(W))
