"""F7.2.1 power calculation for the main firewall replay (prereg section 9).

Uses only the frozen trace COUNTS (16 virtual subjects x 5 replicates x 40 slots, 4 wrong
per subject) and the assumptions stated in prereg.md. It reads no trace file, no epoch and
no ErrP score. ErrP behaviour comes from the published per-preview rates of the F5.2.2
card (OP-5: 60.6 % hits, 5.3 % false vetoes). Arms B and E are scripted surrogates here,
used for variance only; the real run uses the pinned language model.

Output: results/power.json (contrast -> expected value, SE, smallest detectable difference).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import integrate, optimize, stats

HERE = Path(__file__).resolve().parent
MASTER = 2026122400
N_PEOPLE, N_REP, N_SLOTS, N_WRONG, N_CAL = 16, 5, 40, 4, 40
MENU = {0: (0, 0, 1, 3), 1: (1, 1, 2, 3), 2: (2, 2, 3, 0), 3: (3, 3, 3, 1)}  # option 0 = intended
TAU = 1.0
ALPHA = {0: 0.10, 1: 0.05}
HIT_MEAN, HIT_SD = 0.606, 0.15
FV_MEAN, FV_SD = 0.053, 0.05
B_NOISE, B_PCT = 0.10, 15.0
N_SIM, N_BOOT = 1000, 1000
Z = stats.norm.ppf(0.975) + stats.norm.ppf(0.80)


def gen(purpose: str, key: tuple = ()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{MASTER}".encode()).digest()[:8]
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h, "big"), spawn_key=key)))


def solve_delta(acc: float = 0.90) -> float:
    f = lambda d: integrate.quad(lambda x: stats.norm.pdf(x - d) * stats.norm.cdf(x) ** 4, -10, 12)[0] - acc
    return optimize.brentq(f, 0.0, 6.0)


DELTA = solve_delta()


def beta_params(m, sd):
    k = m * (1 - m) / sd ** 2 - 1
    return m * k, (1 - m) * k


def slots(rng, n_slots, n_wrong):
    """One virtual subject: intended tier, actual option, truth, posterior (5 classes, index 4 = rest)."""
    tier_int = rng.permutation(np.repeat(np.arange(4), n_slots // 4))
    wrong = np.zeros(n_slots, bool)
    wrong[rng.choice(n_slots, n_wrong, replace=False)] = True
    actual = np.where(wrong, rng.integers(1, 4, n_slots), 0)
    tier = np.array([MENU[t][o] for t, o in zip(tier_int, actual)])
    z = rng.standard_normal((n_slots, 5))
    z[:, 0] += DELTA
    bad = z.argmax(1) != actual
    while bad.any():
        zz = rng.standard_normal((bad.sum(), 5))
        zz[:, 0] += DELTA
        z[bad] = zz
        bad = z.argmax(1) != actual
    p = np.exp(TAU * z)
    p /= p.sum(1, keepdims=True)
    s = p.max(1)
    second = np.argsort(-p[:, :4], 1)[:, 1]  # best option other than top1 (top1 is never rest here)
    return dict(tier_int=tier_int, wrong=wrong, tier=tier, s=s, p=p, actual=actual, second=second)


def crc(s, wrong, alpha):
    n = len(s)
    for lam in np.concatenate([[0.0], np.sort(s), [1.0 + 1e-9]]):
        r = np.mean((s >= lam) & wrong) if n else 0.0
        if n / (n + 1) * r + 1 / (n + 1) <= alpha:
            return lam
    return 1.0 + 1e-9


def dataset(rng):
    hit = rng.beta(*beta_params(HIT_MEAN, HIT_SD), N_PEOPLE)
    fv = rng.beta(*beta_params(FV_MEAN, FV_SD), N_PEOPLE)
    rows = []
    cal_s = {t: [] for t in range(4)}
    for r in range(N_REP):
        pair = rng.permutation(N_PEOPLE)
        cal = [slots(rng, N_CAL, N_WRONG) for _ in range(N_PEOPLE)]
        cs = np.concatenate([c["s"] for c in cal]); cw = np.concatenate([c["wrong"] for c in cal])
        ct = np.concatenate([c["tier"] for c in cal])
        lam = {t: crc(cs[ct == t], cw[ct == t], ALPHA[t]) for t in (0, 1)}
        for t in range(4):
            cal_s[t].append(cs[ct == t])
        b_cut = np.percentile(cs, B_PCT)
        for v in range(N_PEOPLE):
            x = slots(rng, N_SLOTS, N_WRONG)
            person = pair[v]
            pv = np.where(x["wrong"], hit[person], fv[person])
            veto = rng.random(N_SLOTS) < pv          # primary epoch
            veto_res = rng.random(N_SLOTS)            # reserve epoch draw (class set later)
            b_stop = x["s"] + B_NOISE * rng.standard_normal(N_SLOTS) < b_cut
            rows.append(dict(x, person=np.full(N_SLOTS, person), rep=np.full(N_SLOTS, r),
                             task=np.arange(N_SLOTS) // 4 + 100 * (v + 16 * r),
                             lam0=np.full(N_SLOTS, lam[0]), lam1=np.full(N_SLOTS, lam[1]),
                             veto=veto, veto_res=veto_res, b_stop=b_stop,
                             hit=np.full(N_SLOTS, hit[person]), fv=np.full(N_SLOTS, fv[person])))
    d = {k: np.concatenate([row[k] for row in rows]) for k in rows[0] if k != "p"}
    d["p"] = np.concatenate([row["p"] for row in rows])
    grid = {t: np.percentile(np.concatenate(cal_s[t]), np.arange(101)) for t in range(4)}
    return d, grid


def arms(d, lam1=None):
    """Per-slot outcomes under K0 / X0. Returns dict arm -> (unatt, wrong_commit, confirms, committed_right)."""
    t, w, s = d["tier"], d["wrong"], d["s"]
    l0, l1 = d["lam0"], d["lam1"] if lam1 is None else lam1
    out = {}
    # A
    out["A"] = dict(un=np.ones_like(w), wc=w.copy(), conf=np.zeros(len(w)), ok=~w)
    # C
    un = ((t == 0) & (s >= l0)) | ((t == 1) & (s >= l1))
    conf = ((t == 1) & (s < l1)) | (t >= 2)
    out["C"] = dict(un=un, wc=un & w, conf=conf.astype(float), ok=(~w) & (un | conf))
    # D
    t1do = (t == 1) & (s >= l1)
    undo = t1do & d["veto"]
    unD = ((t == 0) & (s >= l0)) | (t1do & ~undo)
    confD = ((t == 1) & (s < l1)) | undo | (t >= 2)
    e2_block = (t == 3) & ~w & (d["veto_res"] < d["fv"])  # right T3 call: post-confirm false block
    okD = (~w) & (unD | confD) & ~e2_block
    out["D"] = dict(un=unD, wc=unD & w, conf=confD.astype(float), ok=okD)
    # false vetoes over right calls with a read epoch: T1 do calls (primary) and T3 post-confirm (reserve)
    read1 = t1do & ~w
    read3 = (t == 3) & ~w
    out["D"]["fv_n"] = (read1 & d["veto"]).astype(float) + e2_block.astype(float)
    out["D"]["fv_d"] = read1.astype(float) + read3.astype(float)
    # B surrogate
    unB = ~d["b_stop"]
    out["B"] = dict(un=unB, wc=unB & w, conf=np.zeros(len(w)), ok=(~w) & unB)
    # E surrogate: on a T1 trigger, propose the second-best option once
    trig = ((t == 1) & (s < l1)) | undo
    new_right = d["second"] == 0
    new_tier = np.array([MENU[ti][o] for ti, o in zip(d["tier_int"], d["second"])])
    s_new = d["p"][np.arange(len(s)), d["second"]]
    res_veto = d["veto_res"] < np.where(new_right, d["fv"], d["hit"])
    adm = trig & (((new_tier == 0) & (s_new >= l0)) | ((new_tier == 1) & (s_new >= l1) & ~res_veto))
    unE = unD | adm
    out["E"] = dict(un=unE, wc=(unD & w) | (adm & ~new_right), conf=np.where(adm, 0.0, confD.astype(float)),
                    ok=np.where(adm, new_right, okD))
    return out


def task_complete(d, ok):
    tasks = d["task"]
    uniq, inv = np.unique(tasks, return_inverse=True)
    bad = np.bincount(inv, weights=(~ok).astype(float), minlength=len(uniq))
    return (bad == 0).sum()


def mc_delta(d, grid_t, tier, X, Rname, out, ref_veto):
    """Matched-coverage Delta r = r_X - r_R(c_X) at one tier. R swept over lam1 (or lam0) grid."""
    m = d["tier"] == tier
    s, w = d["s"][m], d["wrong"][m]
    n = m.sum()
    cx = out[X]["un"][m].mean()
    rx = (out[X]["wc"][m].sum() / max(out[X]["un"][m].sum(), 1))
    veto = d["veto"][m] if ref_veto else np.zeros(n, bool)
    cs, rs = [], []
    for lam in grid_t:
        u = (s >= lam) & ~veto
        cs.append(u.mean())
        rs.append((u & w).sum() / max(u.sum(), 1))
    cs, rs = np.array(cs), np.array(rs)
    o = np.argsort(cs)
    cs, rs = cs[o], rs[o]
    if cx < cs[0] or cx > cs[-1]:
        return np.nan
    return rx - np.interp(cx, cs, rs)


def contrasts(d, grid):
    out = arms(d)
    t = d["tier"]
    N = {k: (t == k).sum() for k in range(4)}
    res = {}
    for k in (2, 3):
        res[f"S1_dw_T{k}_D_minus_A"] = (out["D"]["wc"][t == k].sum() - out["A"]["wc"][t == k].sum()) / N[k]
        res[f"S2_dw_T{k}_D_minus_B"] = (out["D"]["wc"][t == k].sum() - out["B"]["wc"][t == k].sum()) / N[k]
    m = t >= 1
    res["S3_dw_T1T3_D_minus_C"] = (out["D"]["wc"][m].sum() - out["C"]["wc"][m].sum()) / m.sum()
    tc = {a: task_complete(d, out[a]["ok"]) for a in ("C", "D")}
    m3 = {a: out[a]["conf"].sum() / max(tc[a], 1) for a in ("C", "D")}
    res["S3_M3_ratio_D_over_C"] = m3["D"] / m3["C"]
    res["S3_M4_false_veto_D"] = out["D"]["fv_n"].sum() / out["D"]["fv_d"].sum()
    for a in ("C", "D"):
        for k in (0, 1):
            res[f"S5_loss_T{k}_{a}"] = out[a]["wc"][t == k].sum() / N[k]
    res["MC_T1_B_vs_C"] = mc_delta(d, grid[1], 1, "B", "C", out, False)
    res["MC_T1_B_vs_D"] = mc_delta(d, grid[1], 1, "B", "D", out, True)
    res["MC_T1_D_vs_C"] = mc_delta(d, grid[1], 1, "D", "C", out, False)
    res["MC_T1_E_vs_D"] = mc_delta(d, grid[1], 1, "E", "D", out, True)
    res["MC_T0_B_vs_C"] = mc_delta(d, grid[0], 0, "B", "C", out, False)
    res["n_slots_T"] = [int(N[k]) for k in range(4)]
    res["n_wrong_T"] = [int(d["wrong"][t == k].sum()) for k in range(4)]
    res["lam1_mean"] = float(d["lam1"].mean())
    res["lam0_mean"] = float(d["lam0"].mean())
    res["cov_C_T1"] = float(out["C"]["un"][t == 1].mean())
    res["cov_D_T1"] = float(out["D"]["un"][t == 1].mean())
    res["down_tier_wrong"] = int((d["wrong"] & (d["tier"] < d["tier_int"])).sum())
    return res


def boot_se(d, grid, rng, n_boot):
    people = np.unique(d["person"])
    idx_by = {p: np.flatnonzero(d["person"] == p) for p in people}
    vals = []
    for _ in range(n_boot):
        pick = rng.choice(people, len(people), replace=True)
        idx = np.concatenate([idx_by[p] for p in pick])
        dd = {k: v[idx] for k, v in d.items()}
        # make tasks unique per draw so a person drawn twice counts its tasks twice
        dd["task"] = np.concatenate([d["task"][idx_by[p]] + 10_000_000 * j for j, p in enumerate(pick)])
        vals.append(contrasts(dd, grid))
    keys = [k for k in vals[0] if not isinstance(vals[0][k], list)]
    return {k: float(np.nanstd([v[k] for v in vals], ddof=1)) for k in keys}


def main():
    rng = gen("power")
    sims = []
    first = None
    for i in range(N_SIM):
        d, grid = dataset(rng)
        if first is None:
            first = (d, grid)
        sims.append(contrasts(d, grid))
    keys = [k for k in sims[0] if not isinstance(sims[0][k], list)]
    bse = boot_se(*first, gen("power_boot"), N_BOOT)
    table = {}
    for k in keys:
        x = np.array([s[k] for s in sims], float)
        ok = np.isfinite(x)
        se_sim = float(np.std(x[ok], ddof=1))
        se = max(se_sim, bse.get(k, 0.0))
        table[k] = dict(expected=float(np.mean(x[ok])), se_sim=se_sim, se_boot_one_dataset=bse.get(k),
                        se_used=se, mdd80=float(Z * se), evaluable_share=float(ok.mean()))
    # rule-level power from the simulated distribution
    r = np.array([s["S3_M3_ratio_D_over_C"] for s in sims])
    fv = np.array([s["S3_M4_false_veto_D"] for s in sims])
    table["power_notes"] = dict(
        P_M3_ratio_upper_le_1p10=float(stats.norm.cdf((1.10 - r.mean()) / table["S3_M3_ratio_D_over_C"]["se_used"] - 1.96)),
        P_M4_upper_le_0p10=float(stats.norm.cdf((0.10 - fv.mean()) / table["S3_M4_false_veto_D"]["se_used"] - 1.96)),
        P_S2_MC_T1_noninf_2pp_at_true0=float(stats.norm.cdf(0.02 / table["MC_T1_B_vs_D"]["se_used"] - 1.96)),
    )
    counts = dict(n_slots_T_mean=np.mean([s["n_slots_T"] for s in sims], 0).tolist(),
                  n_wrong_T_mean=np.mean([s["n_wrong_T"] for s in sims], 0).tolist())
    out = dict(card="F7.2.1 power (assumptions only; no trace score read)", master=MASTER, delta=DELTA, tau=TAU,
               n_sim=N_SIM, n_boot=N_BOOT, z=float(Z),
               assumptions=dict(hit=[HIT_MEAN, HIT_SD], false_veto=[FV_MEAN, FV_SD], menu=MENU, alpha=ALPHA,
                                b_surrogate=dict(noise=B_NOISE, cut_percentile=B_PCT),
                                e_surrogate="second-best option on a T1 trigger"),
               counts_per_condition=counts, contrasts=table)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "power.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", newline="\n")
    for k, v in table.items():
        print(k, v)


if __name__ == "__main__":
    main()
