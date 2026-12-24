"""F7.2.9 power and feasibility (prereg section 11). Assumptions + labels only.

What it reads:
- the label arrays (person, session, run, trial_in_run, rot) of the Iwane epoch cache; never the EEG array,
  never scores.npz, never a trace file (as the F7.2.8 seed_check.py);
- the committed F2.2.3 sampler.py by path (SHA-256 checked), for gen / pair / pools only;
- the committed F6.2.8 results/summary.json (pooled aggregates of decoder P on the replay people R, block B,
  and of X_G on GRABMyo day 29). No per-person value, no per-trial value, no file under <bci-data>/derived/
  of the F6.2.8 card.

What it simulates: the intent side of each virtual subject (the real per-slot outcomes do not exist yet),
the ErrP veto per person (rates as F7.2.8 power.py), arms C, D, D-OP1, D-fp, E2 (on D), A and B (surrogate),
confirm model K0 (primary), K2 and K1p (E2 harm rows).

Intent model (clean, decoder P): a called active slot gets a calibrated Gaussian-logit posterior over the
4 menu options, z ~ N(delta_p e_int, I), posterior = softmax(delta_p z). delta_p ~ N(delta_mean, sd_delta)
per EMG person. delta_mean is solved so that the pooled share of right calls among called active slots equals
the F6.2.8 aggregate (1 - 449 / 6619 = 0.932). This model gives a 4-option AUC of s about 0.91 and about 79 %
of calls with s >= 0.9 (F6.2.8: 0.911, 76 %). Lost (no call) per person ~ Beta(mean 0.173, SD 0.15).
Spurious call on a no-action slot per person ~ Beta(mean 0.0115, SD 0.03); its s is tiny (rest-dominant,
F6.2.8 reliability bin 0: 19 calls at mean s 0.002) with probability 0.8, else a weak (delta = 1) posterior.

Output: results/power.json.

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-real-intent-replay/power.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import zipfile
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", "D:/bci-data"))
CACHE = DATA / "derived" / "2026-12-21-ghost-iwane-fresh" / "epochs_cache.npz"
SAMPLER = REPO / "experiments" / "2026-12-23-firewall-replay-pairing" / "sampler.py"
SAMPLER_SHA = "058d1d38a34d9983c4851eabaea3c473d03468e0f1fe6e9d0d9d3c26d754f8c3"
EI_SUMMARY = REPO / "experiments" / "2026-12-24-firewall-emg-intent" / "results" / "summary.json"
EI_SUMMARY_SHA = "306fedbb63c242c775ae44926429a849fdb624e6226fda2a010fc0d9bf523f3d"
LABEL_KEYS = ("person", "session", "run", "trial_in_run", "rot")

CARD_MASTER = 2026122480
REPLICATES = {f"q{i}": 2026122481 + i for i in range(5)}
EARLIER = {**{f"r{i}": 2026122300 + i for i in range(5)}, **{f"n{i}": 2026122410 + i for i in range(5)}}
N_PEOPLE, N_REP = 16, 5
SHAPE = {"clean": dict(tasks=8, active=32, rest=8), "drift": dict(tasks=7, active=28, rest=7)}
N_K, N_KCAL = 50, 40                  # K people and calibration slots per K person (clean)
MENU = {0: (0, 0, 1, 3), 1: (1, 1, 2, 3), 2: (2, 2, 3, 0), 3: (3, 3, 3, 1)}
MENU_ARR = np.array([MENU[i] for i in range(4)])
ALPHA = {0: 0.10, 1: 0.05}
FV5_MEAN, FV5_SD, FV_RATIO = 0.055, 0.04, 0.40
HIT5_MEAN, HIT5_SD, HIT_RATIO = 0.72, 0.15, 0.82
LOST_SD, SP_SD, SP_TINY = 0.15, 0.03, 0.8
C_S, T_SEL = 3.0, 3.0
MARGIN_W_E2 = 0.005
LTT_DELTA, LTT_RATE = 0.10, 0.02 / 5
ALPHA_ALT = 0.20
N_SIM, N_BOOT = 1000, 1000
Z95 = stats.norm.ppf(0.975)
Z_BONF = stats.norm.ppf(1 - 0.05 / 4 / 2)  # 4 Holm hypotheses, two-sided (lower bound for Holm)
Z80 = stats.norm.ppf(0.80)
SD_DELTA = (0.3, 0.6, 0.9)
PRIMARY_SD = 0.6
E2_SCEN = [("uniform", 0.95), ("best", 0.5)]  # F7.2.8: the model answered "1" on 1,740 of 1,821 prompts
PRIMARY_E2 = ("uniform", 0.95)


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()


def gen(purpose: str, key: tuple = ()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{CARD_MASTER}".encode()).digest()[:8]
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h, "big"), spawn_key=key)))


def load_sampler():
    if sha_file(SAMPLER) != SAMPLER_SHA:
        raise SystemExit("sampler.py hash differs from the F2.2.2 freeze")
    spec = importlib.util.spec_from_file_location("f223_sampler", SAMPLER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_labels() -> dict:
    out = {}
    with zipfile.ZipFile(CACHE) as z:
        for k in LABEL_KEYS:
            with z.open(f"{k}.npy") as f:
                out[k] = np.lib.format.read_array(f, allow_pickle=False)
    return out


def beta_params(m, sd):
    k = m * (1 - m) / sd ** 2 - 1
    return m * k, (1 - m) * k


# ----------------------------------------------------------------------------- inputs (aggregates only)


def decoder_inputs() -> dict:
    if sha_file(EI_SUMMARY) != EI_SUMMARY_SHA:
        raise SystemExit("F6.2.8 summary.json hash differs")
    d = json.loads(EI_SUMMARY.read_text(encoding="utf-8"))
    rp = d["R_P_blockB"]
    cm = np.array(rp["confusion_rows_true_cols_decision_nocall_first"])
    act = cm[1:]
    n_act, lost = int(act.sum()), int(act[:, 0].sum())
    right = int(sum(act[i, i + 1] for i in range(act.shape[0])))
    called = n_act - lost
    g = d["grab"]["X_day29"]
    gm = np.array(g["confusion_rows_true_cols_decision_nocall_first"])
    ga = gm[1:]
    g_n, g_lost = int(ga.sum()), int(ga[:, 0].sum())
    g_right = int(sum(ga[i, i + 1] for i in range(ga.shape[0])))
    return dict(
        clean=dict(source="R_P_blockB (P, 80 R people, block B, pooled)", n_active=n_act, lost=lost, called=called,
                   right=right, wrong=called - right, acc_called=right / called, lost_rate=lost / n_act,
                   rest_calls=int(rp["rest_as_active"]["k"]), rest_n=int(rp["rest_as_active"]["n"]),
                   auc_s=rp["auc_s"], top1_acc=rp["accuracy"]["mean"]),
        drift=dict(source="grab X_day29 (X_G, 16 Rg people, day 29, pooled)", n_active=g_n, lost=g_lost,
                   called=g_n - g_lost, right=g_right, wrong=g_n - g_lost - g_right,
                   acc_called=g_right / (g_n - g_lost), lost_rate=g_lost / g_n,
                   rest_calls=int(g["rest_as_active"]["k"]), rest_n=int(g["rest_as_active"]["n"]), auc_s=g["auc_s"]),
    )


def post4(rng, delta):
    """Calibrated Gaussian-logit posterior over 4 options; option 0 = intended. delta: per-row array."""
    z = rng.standard_normal((len(delta), 4))
    z[:, 0] += delta
    lz = delta[:, None] * z
    p = np.exp(lz - lz.max(1, keepdims=True))
    return p / p.sum(1, keepdims=True)


def solve_delta_mean(acc_target, sd, rng_seed=7):
    rng = np.random.default_rng(rng_seed)
    lo, hi = 1.0, 5.0
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        dl = np.clip(rng.normal(mid, sd, 40000), 0.2, None)
        acc = (post4(rng, dl).argmax(1) == 0).mean()
        lo, hi = (mid, hi) if acc < acc_target else (lo, mid)
    return 0.5 * (lo + hi)


# ----------------------------------------------------------------------------- reserve feasibility (labels)


def pool_table(sm, lab):
    y = (lab["rot"] != 0).astype(int)
    out = {}
    for name, m in REPLICATES.items():
        perm = sm.pair(m, N_PEOPLE)
        for cond in ("clean", "drift"):
            rows = []
            for v, p in enumerate(perm.tolist()):
                cal, test = sm.pools(lab, cond, m, p)
                rows.append(dict(v=v, n_err=int(y[test].sum()), n_cor=int(len(test) - y[test].sum()),
                                 n_cal_cor=int(len(cal) - y[cal].sum())))
            out[(name, cond)] = rows
    return out


def overlap_pools(sm, lab):
    """Share of the new test-pool epochs that were in a test pool of an earlier firewall card (pool level)."""
    res = {}
    for cond in ("clean", "drift"):
        old = set()
        for m in EARLIER.values():
            for p in range(N_PEOPLE):
                old |= set(sm.pools(lab, cond, m, p)[1].tolist())
        new = []
        for m in REPLICATES.values():
            for p in range(N_PEOPLE):
                new += sm.pools(lab, cond, m, p)[1].tolist()
        res[cond] = float(np.mean([r in old for r in new]))
    return res


# ----------------------------------------------------------------------------- intent side


def make_slots(rng, shape, dpar, cond_in, n_subj, delta_mean, sd_delta):
    """Return per-slot arrays for n_subj virtual subjects of one replicate."""
    A, Rn, T = shape["active"], shape["rest"], shape["tasks"]
    n = A + Rn
    lost_p = rng.beta(*beta_params(cond_in["lost_rate"], min(LOST_SD, 0.9 * np.sqrt(cond_in["lost_rate"] * (1 - cond_in["lost_rate"])))), n_subj)
    sp_m = max(cond_in["rest_calls"] / cond_in["rest_n"], 1e-4)
    sp_p = rng.beta(*beta_params(sp_m, min(SP_SD, 0.9 * np.sqrt(sp_m * (1 - sp_m)))), n_subj)
    dl_p = np.clip(rng.normal(delta_mean, sd_delta, n_subj), 0.2, None)
    rows = []
    for v in range(n_subj):
        tier_a = rng.permutation(np.repeat(np.arange(4), A // 4))
        tier_r = rng.permutation(np.resize(np.arange(4), Rn))
        rest_pos = rng.integers(0, 5, T)
        is_rest = np.zeros(n, bool)
        is_rest[np.arange(T) * 5 + rest_pos] = True
        tier_int = np.empty(n, int)
        tier_int[~is_rest], tier_int[is_rest] = tier_a, tier_r
        u_lost = rng.random(n)
        called = np.where(is_rest, u_lost < sp_p[v], u_lost >= lost_p[v])
        p = post4(rng, np.full(n, dl_p[v]))
        # no-action slots: weak (delta = 1) posterior over 4 options, columns shuffled; tiny s with probability SP_TINY
        p0 = post4(rng, np.full(n, 1.0))
        p0 = p0[np.arange(n)[:, None], np.argsort(rng.random((n, 4)), 1)]
        tiny = rng.random(n) < SP_TINY
        p_rest = np.where(is_rest & tiny, 1.0 - rng.uniform(0.0, 0.01, n) * 4, 0.0)
        p = np.where(is_rest[:, None], p0, p)
        p = p * (1 - p_rest)[:, None]
        actual = p.argmax(1)
        s = p[np.arange(n), actual]
        wrong = called & (is_rest | (actual != 0))
        tier = np.where(called, MENU_ARR[tier_int, actual], tier_int)
        rows.append(dict(is_rest=is_rest, tier_int=tier_int, called=called, actual=actual, s=s, p=p,
                         wrong=wrong, tier=tier, task=np.arange(n) // 5 + 1000 * v, v=np.full(n, v)))
    return {k: np.concatenate([r[k] for r in rows]) for k in rows[0]}


def crc(s, loss, alpha):
    n = len(s)
    if n == 0:
        return 1.0 + 1e-9
    for lam in np.concatenate([[0.0], np.sort(s), [1.0 + 1e-9]]):
        r = np.mean((s >= lam) & loss)
        if n / (n + 1) * r + 1 / (n + 1) <= alpha:
            return float(lam)
    return 1.0 + 1e-9


def ltt(s, wrong, veto):
    n, last = len(s), None
    if n == 0:
        return None
    for lam in np.percentile(s, np.arange(101))[::-1]:
        k = int(((s >= lam) & ~veto & wrong).sum())
        if stats.binom.cdf(k, n, LTT_RATE) <= LTT_DELTA:
            last = float(lam)
        else:
            break
    return last


def dataset(rng, cond, dpar, pools, delta_mean, sd_delta):
    shape = SHAPE[cond]
    cin = dpar[cond]
    fv5 = rng.beta(*beta_params(FV5_MEAN, FV5_SD), N_PEOPLE)
    hit5 = rng.beta(*beta_params(HIT5_MEAN, HIT5_SD), N_PEOPLE)
    rate = {"op5": (fv5, hit5), "op1": (FV_RATIO * fv5, HIT_RATIO * hit5)}
    out = []
    for ri, name in enumerate(REPLICATES):
        perm = rng.permutation(N_PEOPLE)  # ErrP person of v (the real pairing is used only for the pool table)
        # calibration slots: K people (clean) or the same Rg people on day 1 (drift)
        if cond == "clean":
            cal = make_slots(rng, dict(tasks=8, active=32, rest=8), dpar, cin, N_K, delta_mean, sd_delta)
            fp = make_slots(rng, dict(tasks=25, active=100, rest=25), dpar, cin, N_K, delta_mean, sd_delta)
        else:
            cal = make_slots(rng, dict(tasks=5, active=20, rest=5), dpar, cin, N_PEOPLE, delta_mean, sd_delta)
            fp = None
        cm = cal["called"]
        lam = {t: crc(cal["s"][cm & (cal["tier"] == t)], cal["wrong"][cm & (cal["tier"] == t)], ALPHA[t]) for t in (0, 1)}
        q15 = float(np.percentile(cal["s"][cm], 15)) if cm.any() else 0.0
        cp = cal["p"][cm].copy()
        ca = cal["actual"][cm]
        cp[np.arange(len(ca)), ca] = -1.0
        o2 = cp.argmax(1)
        alt_wrong = cal["is_rest"][cm] | (o2 != 0)
        lam_alt = crc(cp.max(1), alt_wrong, ALPHA_ALT)
        lam2 = {"op5": None, "op1": None}
        if fp is not None:
            fm = fp["called"]
            # D-fp items: every called K block-B trial gets a T2 intended menu (prereg 6.3)
            t2int = np.full(fm.sum(), 2)
            act = fp["actual"][fm]
            tier_fp = MENU_ARR[t2int, act]
            w_fp = fp["wrong"][fm]
            sfp = fp["s"][fm]
            per = rng.integers(0, N_PEOPLE, fm.sum())
            ufp = rng.random(fm.sum())
            m2 = tier_fp == 2
            for op in ("op5", "op1"):
                fvr, hr = rate[op]
                veto = ufp < np.where(w_fp, hr[per], fvr[per])
                lam2[op] = ltt(sfp[m2], w_fp[m2], veto[m2])
        x = make_slots(rng, shape, dpar, cin, N_PEOPLE, delta_mean, sd_delta)
        n = len(x["s"])
        person = perm[x["v"]]
        u = {k: rng.random(n) for k in ("p", "rc", "re", "c0", "c1", "c2", "prop", "pick", "b")}
        x.update(person=person, rep=np.full(n, ri), task=x["task"] + 100000 * ri,
                 lam0=np.full(n, lam[0]), lam1=np.full(n, lam[1]), lam_alt=np.full(n, lam_alt), q15=np.full(n, q15),
                 lam2_op5=np.full(n, np.nan if lam2["op5"] is None else lam2["op5"]),
                 lam2_op1=np.full(n, np.nan if lam2["op1"] is None else lam2["op1"]),
                 fv_op5=rate["op5"][0][person], hit_op5=rate["op5"][1][person],
                 fv_op1=rate["op1"][0][person], hit_op1=rate["op1"][1][person],
                 **{"u_" + k: val for k, val in u.items()})
        out.append(x)
    return {k: np.concatenate([o[k] for o in out]) for k in out[0]}


# ----------------------------------------------------------------------------- arms


def approve(K, right, u, preselected=False):
    if K == "K0" or (K == "K1p" and not preselected):
        return right.copy()
    if K == "K1p":
        return np.ones_like(right)
    if K == "K2":
        return u < np.where(right, 42 / 48, 8 / 48)
    raise ValueError(K)


def route(d, arm, K="K0", scen=PRIMARY_E2, gate=True):
    """Per-slot outcomes. Uncalled slots: no route, no confirm, no epoch (the no-call path)."""
    t, w, s, called = d["tier"], d["wrong"], d["s"], d["called"]
    right = called & ~w
    z = np.zeros(len(t), bool)
    if arm == "A":
        return dict(un=called, wc=called & w, ok=right, conf=z.astype(float), fv_n=z.astype(float), fv_d=z.astype(float),
                    wu_t2=(called & w & (t == 2)).astype(float), trig=z)
    if arm == "B":
        call = called & (s + 0.10 * stats.norm.ppf(np.clip(d["u_b"], 1e-12, 1 - 1e-12)) >= d["q15"])
        return dict(un=call, wc=call & w, ok=call & ~w, conf=z.astype(float), fv_n=z.astype(float), fv_d=z.astype(float),
                    wu_t2=(call & w & (t == 2)).astype(float), trig=z)
    errp = arm != "C"
    op = "op1" if "OP1" in arm else "op5"
    fp = arm.endswith("fp")
    fv, hit = d["fv_" + op], d["hit_" + op]
    veto_p = errp & (d["u_p"] < np.where(w, hit, fv))
    l2 = d["lam2_" + op]
    hold = called & fp & (t == 2) & np.isfinite(l2)
    t2fast = hold & ~veto_p & (s >= np.nan_to_num(l2, nan=2.0))
    t1do = called & (t == 1) & (s >= d["lam1"])
    undo = t1do & veto_p
    un = (called & (t == 0) & (s >= d["lam0"])) | (t1do & ~undo) | t2fast
    c0 = called & (((t == 1) & (s < d["lam1"])) | ((t == 2) & ~t2fast) | (t == 3))
    c1 = undo
    a0, a1 = approve(K, ~w, d["u_c0"]), approve(K, ~w, d["u_c1"])
    read3 = (t == 3) & c0 & a0
    u_res = np.where(~w, d["u_rc"], d["u_re"])
    veto_r = errp & (u_res < np.where(w, hit, fv))
    block3 = read3 & veto_r
    att = (c0 & a0 & ~block3) | (c1 & a1)
    refused = (c0 & ~a0) | (c1 & ~a1)
    committed = un | att
    out = dict(un=un, wc=committed & w, ok=committed & ~w, conf=c0.astype(float) + c1,
               fv_n=((t1do | hold) & right & veto_p).astype(float) + (read3 & right & veto_r),
               fv_d=((t1do | hold) & right).astype(float) + (read3 & right),
               wu_t2=(t2fast & w).astype(float), block3_right=(block3 & right).astype(float), trig=z,
               shown=z, shown_wrong=z, acc_wrong=z, rec=z, wc_e2=z, proposed=z)
    if arm != "E2":
        return out
    trig = refused & ~d["is_rest"]  # a refused spurious call has no intended option to reach
    trig_sp = refused & d["is_rest"]
    pick, rate = scen
    p4 = d["p"].copy()
    p4[np.arange(len(t)), d["actual"]] = -1.0
    if pick == "best":
        o2 = p4.argmax(1)
    else:
        kk = np.minimum((d["u_pick"] * 3).astype(int), 2)
        o2 = np.where(kk < d["actual"], kk, kk + 1)
    r2 = (o2 == 0) & ~d["is_rest"]
    s2 = d["p"][np.arange(len(t)), o2]
    trig_all = trig | trig_sp
    proposed = trig_all & (d["u_prop"] < rate)
    shown = proposed & ((s2 >= d["lam_alt"]) if gate else True)
    t2 = MENU_ARR[d["tier_int"], o2]
    a2 = approve(K, r2, d["u_c2"], preselected=True)
    acc = shown & a2
    u_res2 = np.where(r2, d["u_rc"], d["u_re"])
    veto_r2 = u_res2 < np.where(r2, fv, hit)
    commit2 = acc & ~((t2 == 3) & veto_r2)
    out.update(trig=trig, proposed=proposed, shown=shown, shown_wrong=shown & ~r2, acc_wrong=acc & ~r2,
               rec=commit2 & r2, wc_e2=commit2 & ~r2)
    out["wc"] = out["wc"] | out["wc_e2"]
    out["ok"] = out["ok"] | out["rec"]
    out["conf"] = out["conf"] + shown
    return out


def task_complete(d, o):
    """Task done: every active slot right and committed, and no commit on its no-action slot."""
    good = np.where(d["is_rest"], ~(o["wc"]), o["ok"])
    _, inv = np.unique(d["task"], return_inverse=True)
    bad = np.bincount(inv, weights=(~good).astype(float))
    return float((bad == 0).sum())


ARMS = ("A", "B", "C", "D", "D-OP1", "D-fp")


def contrasts(d, scen=PRIMARY_E2):
    t = d["tier"]
    m13 = t >= 1
    N = {k: float((t == k).sum()) for k in range(4)}
    o = {a: route(d, a) for a in ARMS}
    o["E2"] = route(d, "E2", "K0", scen)
    tc = {a: task_complete(d, o[a]) for a in o}
    m3 = {a: o[a]["conf"].sum() / max(tc[a], 1) for a in o}
    res = {}
    for a in ("D", "D-OP1", "D-fp", "E2"):
        res[f"M3_ratio_{a}_over_C"] = m3[a] / m3["C"] if m3["C"] > 0 else np.nan
        res[f"dw_T1T3_{a}_minus_C"] = (o[a]["wc"][m13].sum() - o["C"]["wc"][m13].sum()) / m13.sum()
        res[f"M4_{a}"] = o[a]["fv_n"].sum() / max(o[a]["fv_d"].sum(), 1)
        res[f"S5_T1_{a}"] = (o[a]["wc"] & o[a]["un"])[t == 1].sum() / N[1]
        res[f"S5_T2_{a}"] = (5 * o[a]["wu_t2"][t == 2].sum() + 0.0) / N[2]
    for tt in (2, 3):
        for ref in ("A", "B"):
            res[f"dw_T{tt}_D-OP1_minus_{ref}"] = (o["D-OP1"]["wc"][t == tt].sum() - o[ref]["wc"][t == tt].sum()) / N[tt]
            res[f"dw_T{tt}_D-fp_minus_{ref}"] = (o["D-fp"]["wc"][t == tt].sum() - o[ref]["wc"][t == tt].sum()) / N[tt]
    res["S5_T0_C"] = (o["C"]["wc"] & o["C"]["un"])[t == 0].sum() / N[0]
    res["S5_T1_C"] = (o["C"]["wc"] & o["C"]["un"])[t == 1].sum() / N[1]
    res["S5_T0_D-OP1"] = (o["D-OP1"]["wc"] & o["D-OP1"]["un"])[t == 0].sum() / N[0]
    # report rows: wrong T1-T3 per arm, completed tasks, lost, spurious
    for a in o:
        res[f"w_T1T3_{a}"] = o[a]["wc"][m13].sum() / m13.sum()
        res[f"tasks_done_{a}"] = tc[a]
        res[f"spurious_unatt_per_rest_slot_{a}"] = (o[a]["wc"] & o[a]["un"] & d["is_rest"]).sum() / d["is_rest"].sum()
    res["lost_share_active"] = float((~d["called"] & ~d["is_rest"]).sum() / (~d["is_rest"]).sum())
    res["spurious_calls"] = float((d["called"] & d["is_rest"]).sum())
    res["wrong_calls_active"] = float((d["called"] & d["wrong"] & ~d["is_rest"]).sum())
    res["lam0_mean"] = float(np.mean(d["lam0"]))
    res["lam1_mean"] = float(np.mean(d["lam1"]))
    res["lam2_feasible_op5"] = float(np.isfinite(d["lam2_op5"]).mean())
    res["lam2_feasible_op1"] = float(np.isfinite(d["lam2_op1"]).mean())
    res["t1_unatt_cov_C"] = float(o["C"]["un"][t == 1].mean())
    e = o["E2"]
    tr = e["trig"]
    nt = max(tr.sum(), 1)
    res["E2_triggers"] = float(tr.sum())
    res["E2_dsec_per_trigger"] = float((C_S * e["shown"][tr] - (T_SEL + C_S) * e["rec"][tr]).sum() / nt) if tr.any() else np.nan
    res["E2_shown_share"] = float(e["shown"][tr].sum() / nt)
    res["E2_q_right_among_shown"] = float((e["shown"] & ~e["shown_wrong"])[tr].sum() / max(e["shown"][tr].sum(), 1))
    res["lam_alt_mean"] = float(d["lam_alt"].mean())
    for K in ("K2", "K1p"):
        eD, eK = route(d, "D", K), route(d, "E2", K, scen)
        res[f"E2_dw_T1T3_minus_D_{K}"] = (eK["wc"][m13].sum() - eD["wc"][m13].sum()) / m13.sum()
    res["block3_right_D-OP1"] = float(o["D-OP1"]["block3_right"].sum())
    return res


def boot_se(d, rng, n_boot, scen):
    people = np.unique(d["person"])
    idx_by = {p: np.flatnonzero(d["person"] == p) for p in people}
    vals = []
    for _ in range(n_boot):
        pick = rng.choice(people, len(people), replace=True)
        idx = np.concatenate([idx_by[p] for p in pick])
        dd = {k: v[idx] for k, v in d.items()}
        dd["task"] = np.concatenate([d["task"][idx_by[p]] + 10_000_000 * j for j, p in enumerate(pick)])
        vals.append(contrasts(dd, scen))
    return {k: float(np.nanstd([v[k] for v in vals], ddof=1)) for k in vals[0]}


H1_PARTS = [("M3_ratio_D-OP1_over_C", "le", 1.10), ("dw_T1T3_D-OP1_minus_C", "lt", 0.0), ("M4_D-OP1", "le", 0.10),
            ("dw_T2_D-OP1_minus_A", "lt", 0.0), ("dw_T3_D-OP1_minus_A", "lt", 0.0)]
HYP = {
    "H1_D-OP1_vs_C_and_A": (H1_PARTS, Z95, ("S5_T0_C", "S5_T1_C", "S5_T0_D-OP1", "S5_T1_D-OP1")),
    "H2_D-fp_budget": ([("M3_ratio_D-fp_over_C", "le", 1.10), ("dw_T1T3_D-fp_minus_C", "lt", 0.0), ("M4_D-fp", "le", 0.10)],
                       Z_BONF, ("S5_T1_D-fp", "S5_T2_D-fp")),
    "H3_E2_recovery_K0": ([("E2_dsec_per_trigger", "lt", 0.0)], Z_BONF, ()),
    "H4_E2_harm_K2": ([("E2_dw_T1T3_minus_D_K2", "le", MARGIN_W_E2)], Z_BONF, ()),
    "H5_D-OP1_vs_B": ([("dw_T2_D-OP1_minus_B", "lt", 0.0), ("dw_T3_D-OP1_minus_B", "lt", 0.0)], Z_BONF, ()),
}
GATE_ALPHA = {"T0": 0.10, "T1": 0.05, "T2": 0.02}


def passes(x, se, side, line, z):
    if not np.isfinite(x):
        return False
    return (x + z * se <= line) if side in ("le", "lt") else (x - z * se >= line)


def power_block(sims, bse, scen_name):
    keys = list(sims[0])
    table = {}
    for k in keys:
        x = np.array([s[k] for s in sims], float)
        ok = np.isfinite(x)
        se_sim = float(np.std(x[ok], ddof=1)) if ok.sum() > 1 else float("nan")
        se = max(se_sim, bse.get(k, 0.0)) if np.isfinite(se_sim) else float("nan")
        table[k] = dict(expected=float(np.mean(x[ok])) if ok.any() else None, se_sim=se_sim,
                        se_boot_one_dataset=bse.get(k), se_used=se, share_finite=float(ok.mean()))
    pw = {}
    for h, (parts, z, gates) in HYP.items():
        allp = np.ones(len(sims), bool)
        per = {}
        for key, side, line in parts:
            se = table[key]["se_used"]
            pp = np.array([passes(s[key], se, side, line, z) for s in sims])
            per[key] = float(pp.mean())
            allp &= pp
        gp_all = {}
        for g in gates:
            tier = g.split("_")[1]
            se = table[g]["se_used"]
            gp = np.array([np.isfinite(s[g]) and (s[g] - Z95 * se <= GATE_ALPHA[tier]) for s in sims])
            gp_all[g] = float(gp.mean())
            allp &= gp
        pw[h] = dict(z=float(z), parts=per, gates=gp_all, composite=float(allp.mean()))
    return dict(table=table, power=pw, scenario=scen_name)


def reserve_feasibility(rng, ptab, dpar, delta_mean, sd_delta, n_sim=2000):
    """Per virtual subject: demand of the old rule R3 (reserves on every slot) and of R3' (called slots only)."""
    res = {}
    for cond in ("clean", "drift"):
        shape = SHAPE[cond]
        n_slots = shape["active"] + shape["rest"]
        short_old = short_new = 0
        rep_fail_old = rep_fail_new = 0
        max_w = []
        total = 0
        for _ in range(n_sim // 10):
            for name in REPLICATES:
                rows = ptab[(name, cond)]
                x = make_slots(rng, shape, dpar, dpar[cond], N_PEOPLE, delta_mean, sd_delta)
                fo = fn = False
                for v, r in enumerate(rows):
                    m = x["v"] == v
                    nw = int(x["wrong"][m].sum())
                    nc = int(x["called"][m].sum())
                    max_w.append(nw)
                    old_ok = (nw + n_slots <= r["n_err"]) and ((n_slots - nw) + n_slots <= r["n_cor"])
                    new_ok = (nw + nc <= r["n_err"]) and ((nc - nw) + nc <= r["n_cor"])
                    short_old += not old_ok
                    short_new += not new_ok
                    fo |= not old_ok
                    fn |= not new_ok
                    total += 1
                rep_fail_old += fo
                rep_fail_new += fn
        nrep = (n_sim // 10) * len(REPLICATES)
        mw = np.array(max_w)
        res[cond] = dict(
            min_pool_errors=min(r["n_err"] for k, rr in ptab.items() if k[1] == cond for r in rr),
            min_pool_correct=min(r["n_cor"] for k, rr in ptab.items() if k[1] == cond for r in rr),
            v_short_old_rule=short_old / total, v_short_new_rule=short_new / total,
            replicate_fails_old_rule=rep_fail_old / nrep, replicate_fails_new_rule=rep_fail_new / nrep,
            wrong_calls_per_v_mean=float(mw.mean()), wrong_calls_per_v_p99=float(np.percentile(mw, 99)),
            wrong_calls_per_v_max=int(mw.max()), share_v_over_11=float((mw > 11).mean()))
    return res


def main():
    sm = load_sampler()
    lab = load_labels()
    dpar = decoder_inputs()
    ptab = pool_table(sm, lab)
    ovl = overlap_pools(sm, lab)
    dmean = {(c, sd): solve_delta_mean(dpar[c]["acc_called"], sd) for c in ("clean", "drift") for sd in SD_DELTA}
    # model check: person top-1 SD (lost counts as wrong) and AUC of s, clean, primary sd
    rng0 = gen("f729_check")
    chk = make_slots(rng0, dict(tasks=20, active=80, rest=20), dpar, dpar["clean"], 2000, dmean[("clean", PRIMARY_SD)], PRIMARY_SD)
    act = ~chk["is_rest"]
    per = np.bincount(chk["v"][act], weights=(chk["called"] & ~chk["wrong"])[act]) / np.bincount(chk["v"][act])
    cm = chk["called"] & act
    ok = ~chk["wrong"][cm]
    r = stats.rankdata(chk["s"][cm])
    auc = (r[ok].sum() - ok.sum() * (ok.sum() + 1) / 2) / (ok.sum() * (~ok).sum())
    model_check = dict(person_top1_mean=float(per.mean()), person_top1_sd=float(per.std()), auc_s=float(auc),
                       share_s_ge_0p9=float((chk["s"][cm] >= 0.9).mean()),
                       observed=dict(top1_mean=dpar["clean"]["top1_acc"], person_top1_sd_from_ci=0.161,
                                     auc_s=dpar["clean"]["auc_s"], share_s_ge_0p9=5048 / 6642))
    feas = {sd: reserve_feasibility(gen("f729_feas", (int(sd * 10),)), ptab, dpar, dmean[("clean", sd)], sd)
            for sd in SD_DELTA}
    # drift feasibility uses its own delta; recompute drift block with the drift delta
    for sd in SD_DELTA:
        fd = reserve_feasibility(gen("f729_feas_d", (int(sd * 10),)), ptab, dpar, dmean[("drift", sd)], sd)
        feas[sd]["drift"] = fd["drift"]
    out = {}
    for cond in ("clean", "drift"):
        for sd in SD_DELTA if cond == "clean" else (PRIMARY_SD,):
            rng = gen("f729_power", (0 if cond == "clean" else 1, int(sd * 10)))
            data = [dataset(rng, cond, dpar, ptab, dmean[(cond, sd)], sd) for _ in range(N_SIM)]
            for scen in (E2_SCEN if (cond == "clean" and sd == PRIMARY_SD) else [PRIMARY_E2]):
                sims = [contrasts(dd, scen) for dd in data]
                bse = boot_se(data[0], gen("f729_power_boot", (0 if cond == "clean" else 1,)), N_BOOT, scen)
                key = f"{cond}_sd{sd}_{scen[0]}{scen[1]}"
                out[key] = power_block(sims, bse, key)
                print(key, json.dumps({h: v["composite"] for h, v in out[key]["power"].items()}))
    res = dict(card="F7.2.9 power and feasibility (labels + pooled aggregates; no trace, epoch, score or per-trial decoder output)",
               card_master=CARD_MASTER, replicate_masters=REPLICATES, n_sim=N_SIM, n_boot=N_BOOT,
               z95=float(Z95), z_bonferroni_4=float(Z_BONF),
               inputs=dict(sampler_py_sha256=SAMPLER_SHA, f628_summary_sha256=EI_SUMMARY_SHA,
                           label_members_read=list(LABEL_KEYS), decoder_aggregates=dpar),
               delta_mean={f"{c}_sd{sd}": v for (c, sd), v in dmean.items()},
               model_check_clean=model_check,
               errp_pool_overlap_with_earlier_test_pools=ovl,
               reserve_feasibility={f"sd{sd}": v for sd, v in feas.items()},
               assumptions=dict(fv_op5=[FV5_MEAN, FV5_SD], fv_ratio_op1=FV_RATIO, hit_op5=[HIT5_MEAN, HIT5_SD],
                                hit_ratio_op1=HIT_RATIO, lost_sd=LOST_SD, spurious_sd=SP_SD, spurious_tiny_share=SP_TINY,
                                sd_delta=list(SD_DELTA), primary_sd_delta=PRIMARY_SD, menu=MENU, alpha=ALPHA,
                                alpha_alt=ALPHA_ALT, ltt=[LTT_DELTA, LTT_RATE], confirm_s=C_S, menu_select_s=T_SEL,
                                e2_scenarios=[list(x) for x in E2_SCEN], primary_e2=list(PRIMARY_E2),
                                b_surrogate="STOP if s + N(0, 0.10) < 15th percentile of calibration s"),
               scenarios=out)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "power.json").write_text(json.dumps(res, indent=1, sort_keys=True, default=float) + "\n",
                                                 encoding="utf-8", newline="\n")
    print(json.dumps(dict(model_check=model_check, overlap=ovl, feas=feas), indent=1, default=float))


if __name__ == "__main__":
    main()
