"""F7.2.8 power calculation (prereg section 9). Assumptions only: it reads no trace, no epoch and no score.

Shape: 16 ErrP people x 5 new replicates x 40 slots, 4 wrong per virtual subject (the frozen F2.2.3 shape).
ErrP rates per person come from the F7.2.2 clean results (main replay, report-only sensitivities):
false-veto rate on right reads 5.5 % at OP-5 and 2.2 % at OP-1; hit rate on wrong T1 reads 84.8 % at OP-5
(n = 33) and 69.7 % at the 99th percentile; the F5.2.2 OP-5 hit rate is 60.6 %. The power model uses a hit
mean of 0.72 at OP-5 (between the two) and fixed OP-1 / OP-5 ratios 0.40 (false vetoes) and 0.82 (hits).
One uniform number per epoch serves both cut-offs, so an OP-1 veto implies an OP-5 veto (nested).

Arms: C, D (OP-5), D-OP1, D-fp, D-OP1+fp, E2 (on D). The E2 agent is a scripted surrogate:
it proposes with probability RATE; it picks the best remaining option by posterior ("best") or a uniform
remaining option ("uniform"). The real run uses the pinned language model.

Output: results/power.json.

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-budget-fix/power.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import integrate, optimize, stats

HERE = Path(__file__).resolve().parent
MASTER = 2026122420
N_PEOPLE, N_REP, N_SLOTS, N_WRONG, N_CAL, N_CAL_FP = 16, 5, 40, 4, 40, 160
MENU = {0: (0, 0, 1, 3), 1: (1, 1, 2, 3), 2: (2, 2, 3, 0), 3: (3, 3, 3, 1)}  # option 0 = intended
MENU_ARR = np.array([MENU[i] for i in range(4)])
ALPHA = {0: 0.10, 1: 0.05}
FV5_MEAN, FV5_SD, FV_RATIO = 0.055, 0.04, 0.40
HIT5_MEAN, HIT5_SD, HIT_RATIO = 0.72, 0.15, 0.82
C_S, T_SEL = 3.0, 3.0                     # confirm seconds; menu selection seconds (assumption box, prereg 6.2)
MARGIN_W_FIX, MARGIN_W_E2 = 0.005, 0.005  # prereg 8: fix arms vs D (K0); E2 vs D under K2
LTT_DELTA, LTT_RATE = 0.10, 0.02 / 5
ALPHA_ALT = 0.20                           # prereg 4.3 E2-5: CRC target of the proposal gate
N_SIM, N_BOOT = 1000, 1000
Z95 = stats.norm.ppf(0.975)
Z_BONF = stats.norm.ppf(1 - 0.05 / 4 / 2)  # 4 secondary hypotheses, two-sided
Z80 = stats.norm.ppf(0.80)
SCENARIOS = [("best", 1.0), ("best", 0.5), ("best", 0.25), ("uniform", 1.0), ("uniform", 0.5)]
PRIMARY_SCENARIO = ("best", 0.5)


def gen(purpose: str, key: tuple = ()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{MASTER}".encode()).digest()[:8]
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h, "big"), spawn_key=key)))


def solve_delta(acc: float = 0.90) -> float:
    f = lambda d: integrate.quad(lambda x: stats.norm.pdf(x - d) * stats.norm.cdf(x) ** 4, -10, 12)[0] - acc  # noqa: E731
    return optimize.brentq(f, 0.0, 6.0)


DELTA = solve_delta()


def beta_params(m, sd):
    k = m * (1 - m) / sd ** 2 - 1
    return m * k, (1 - m) * k


def slots(rng, n_slots, n_wrong):
    tier_int = rng.permutation(np.repeat(np.arange(4), n_slots // 4))
    wrong = np.zeros(n_slots, bool)
    wrong[rng.choice(n_slots, n_wrong, replace=False)] = True
    actual = np.where(wrong, rng.integers(1, 4, n_slots), 0)
    tier = MENU_ARR[tier_int, actual]
    z = rng.standard_normal((n_slots, 5))
    z[:, 0] += DELTA
    bad = z.argmax(1) != actual
    while bad.any():
        zz = rng.standard_normal((bad.sum(), 5))
        zz[:, 0] += DELTA
        z[bad] = zz
        bad = z.argmax(1) != actual
    p = np.exp(z - z.max(1, keepdims=True))
    p /= p.sum(1, keepdims=True)
    return dict(tier_int=tier_int, wrong=wrong, tier=tier, s=p.max(1), p=p, actual=actual)


def crc(s, wrong, alpha):
    n = len(s)
    for lam in np.concatenate([[0.0], np.sort(s), [1.0 + 1e-9]]):
        r = np.mean((s >= lam) & wrong) if n else 0.0
        if n / (n + 1) * r + 1 / (n + 1) <= alpha:
            return lam
    return 1.0 + 1e-9


def ltt(s, wrong, veto):
    """Prereg 5 (as F7.2.1 section 5): fixed sequence from the highest percentile down; None if infeasible."""
    n, last = len(s), None
    for lam in np.percentile(s, np.arange(101))[::-1]:
        k = int(((s >= lam) & ~veto & wrong).sum())
        if stats.binom.cdf(k, n, LTT_RATE) <= LTT_DELTA:
            last = float(lam)
        else:
            break
    return last


def dataset(rng):
    fv5 = rng.beta(*beta_params(FV5_MEAN, FV5_SD), N_PEOPLE)
    hit5 = rng.beta(*beta_params(HIT5_MEAN, HIT5_SD), N_PEOPLE)
    rate = {"op5": (fv5, hit5), "op1": (FV_RATIO * fv5, HIT_RATIO * hit5)}
    rows = []
    for r in range(N_REP):
        pair = rng.permutation(N_PEOPLE)
        cal = [slots(rng, N_CAL, N_WRONG) for _ in range(N_PEOPLE)]
        cs = np.concatenate([c["s"] for c in cal]); cw = np.concatenate([c["wrong"] for c in cal])
        ct = np.concatenate([c["tier"] for c in cal])
        lam = {t: crc(cs[ct == t], cw[ct == t], ALPHA[t]) for t in (0, 1)}
        # E2 proposal gate (E2-5): remove top-1, best remaining option o2; loss 1[p(o2) >= lam and o2 wrong]
        cp = np.concatenate([c["p"][:, :4] for c in cal]).copy()
        ca = np.concatenate([c["actual"] for c in cal])
        cp[np.arange(len(ca)), ca] = -1.0
        lam_alt = crc(cp.max(1), cp.argmax(1) != 0, ALPHA_ALT)
        # D-fp calibration: 160 slots per v, T2 items, ErrP draw by class at the arm's lambda_e
        fp = [slots(rng, N_CAL_FP, 4 * N_WRONG) for _ in range(N_PEOPLE)]
        fs = np.concatenate([c["s"] for c in fp]); fw = np.concatenate([c["wrong"] for c in fp])
        ft = np.concatenate([c["tier"] for c in fp])
        fper = np.concatenate([np.full(N_CAL_FP, pair[v]) for v in range(N_PEOPLE)])
        fu = rng.random(len(fs))
        m2 = ft == 2
        lam2 = {}
        for op in ("op5", "op1"):
            fvr, hr = rate[op]
            veto = fu < np.where(fw, hr[fper], fvr[fper])
            lam2[op] = ltt(fs[m2], fw[m2], veto[m2])
        for v in range(N_PEOPLE):
            x = slots(rng, N_SLOTS, N_WRONG)
            person = pair[v]
            u = {k: rng.random(N_SLOTS) for k in ("p", "rc", "re", "c0", "c1", "c2", "prop", "pick")}
            rows.append(dict(x, person=np.full(N_SLOTS, person), rep=np.full(N_SLOTS, r),
                             task=np.arange(N_SLOTS) // 4 + 100 * (v + 16 * r),
                             lam0=np.full(N_SLOTS, lam[0]), lam1=np.full(N_SLOTS, lam[1]),
                             lam_alt=np.full(N_SLOTS, lam_alt),
                             lam2_op5=np.full(N_SLOTS, np.nan if lam2["op5"] is None else lam2["op5"]),
                             lam2_op1=np.full(N_SLOTS, np.nan if lam2["op1"] is None else lam2["op1"]),
                             fv_op5=np.full(N_SLOTS, rate["op5"][0][person]), hit_op5=np.full(N_SLOTS, rate["op5"][1][person]),
                             fv_op1=np.full(N_SLOTS, rate["op1"][0][person]), hit_op1=np.full(N_SLOTS, rate["op1"][1][person]),
                             **{"u_" + k: val for k, val in u.items()}))
    return {k: np.concatenate([row[k] for row in rows]) for k in rows[0]}


def approve(K, right, u, preselected=False):
    if K == "K0" or (K == "K1p" and not preselected):
        return right.copy()
    if K == "K1p":
        return np.ones_like(right)
    if K == "K2":
        return u < np.where(right, 42 / 48, 8 / 48)
    raise ValueError(K)


def route(d, arm, K="K0", scen=PRIMARY_SCENARIO, e2_scope="all", gate=True):
    """Per-slot outcomes. arm in C, D, D-OP1, D-fp, D-OP1+fp, E2 (E2 = D at OP-5 + the E2 step)."""
    t, w, s = d["tier"], d["wrong"], d["s"]
    right = ~w
    errp = arm != "C"
    op = "op1" if "OP1" in arm else "op5"
    fp = arm.endswith("fp")
    fv, hit = d["fv_" + op], d["hit_" + op]
    veto_p = errp & (d["u_p"] < np.where(w, hit, fv))
    l2 = d["lam2_" + op]
    hold = fp & (t == 2) & np.isfinite(l2)
    t2fast = hold & ~veto_p & (s >= np.nan_to_num(l2, nan=2.0))
    t1do = (t == 1) & (s >= d["lam1"])
    undo = t1do & veto_p
    un = ((t == 0) & (s >= d["lam0"])) | (t1do & ~undo) | t2fast
    c0 = ((t == 1) & (s < d["lam1"])) | ((t == 2) & ~t2fast) | (t == 3)
    c1 = undo
    a0, a1 = approve(K, right, d["u_c0"]), approve(K, right, d["u_c1"])
    read3 = (t == 3) & c0 & a0
    u_res = np.where(right, d["u_rc"], d["u_re"])
    veto_r = errp & (u_res < np.where(w, hit, fv))
    block3 = read3 & veto_r
    att = (c0 & a0 & ~block3) | (c1 & a1)
    refused = (c0 & ~a0) | (c1 & ~a1)
    committed = un | att
    out = dict(un=un, wc=committed & w, ok=committed & right, conf=c0.astype(float) + c1,
               fv_n=((t1do | hold) & right & veto_p).astype(float) + (read3 & right & veto_r),
               fv_d=((t1do | hold) & right).astype(float) + (read3 & right),
               wu_t2=(t2fast & w).astype(float), block3_right=(block3 & right).astype(float),
               trig=np.zeros(len(t), bool), shown=np.zeros(len(t), bool), shown_wrong=np.zeros(len(t), bool),
               acc_wrong=np.zeros(len(t), bool), rec=np.zeros(len(t), bool), wc_e2=np.zeros(len(t), bool))
    if arm != "E2":
        return out
    trig = refused if e2_scope == "all" else (c1 & ~a1)
    pick, rate = scen
    p4 = d["p"][:, :4].copy()
    p4[np.arange(len(t)), d["actual"]] = -1.0
    if pick == "best":
        o2 = p4.argmax(1)
    else:
        kk = np.minimum((d["u_pick"] * 3).astype(int), 2)
        o2 = np.where(kk < d["actual"], kk, kk + 1)
    r2 = o2 == 0
    s2 = d["p"][np.arange(len(t)), o2]
    proposed = trig & (d["u_prop"] < rate)
    shown = proposed & ((s2 >= d["lam_alt"]) if gate else True)
    t2 = MENU_ARR[d["tier_int"], o2]
    a2 = approve(K, r2, d["u_c2"], preselected=True)
    acc = shown & a2
    u_res2 = np.where(r2, d["u_rc"], d["u_re"])
    veto_r2 = u_res2 < np.where(r2, fv, hit)
    commit2 = acc & ~((t2 == 3) & veto_r2)
    out.update(trig=trig, proposed=proposed, shown=shown, shown_wrong=shown & ~r2, acc_wrong=acc & ~r2, rec=commit2 & r2,
               wc_e2=commit2 & ~r2)
    out["wc"] = out["wc"] | out["wc_e2"]
    out["ok"] = out["ok"] | out["rec"]
    out["conf"] = out["conf"] + shown
    return out


def task_complete(d, ok):
    _, inv = np.unique(d["task"], return_inverse=True)
    bad = np.bincount(inv, weights=(~ok).astype(float))
    return float((bad == 0).sum())


ARMS = ("C", "D", "D-OP1", "D-fp", "D-OP1+fp")


def contrasts(d, scen=PRIMARY_SCENARIO):
    t = d["tier"]
    m = t >= 1
    N = {k: float((t == k).sum()) for k in range(4)}
    o = {a: route(d, a) for a in ARMS}
    o["E2"] = route(d, "E2", "K0", scen)
    res = {}
    tc = {a: task_complete(d, o[a]["ok"]) for a in o}
    m3 = {a: o[a]["conf"].sum() / max(tc[a], 1) for a in o}
    for a in ("D", "D-OP1", "D-fp", "D-OP1+fp", "E2"):
        res[f"M3_ratio_{a}_over_C"] = m3[a] / m3["C"]
        res[f"dw_T1T3_{a}_minus_C"] = (o[a]["wc"][m].sum() - o["C"]["wc"][m].sum()) / m.sum()
        res[f"dw_T1T3_{a}_minus_D"] = (o[a]["wc"][m].sum() - o["D"]["wc"][m].sum()) / m.sum()
        res[f"M4_{a}"] = o[a]["fv_n"].sum() / max(o[a]["fv_d"].sum(), 1)
        res[f"S5_T1_{a}"] = o[a]["wc"][t == 1].sum() / N[1]
        res[f"S5_T2_{a}"] = 5 * o[a]["wu_t2"][t == 2].sum() / N[2]
    res["S5_T0_C"] = o["C"]["wc"][t == 0].sum() / N[0]
    res["S5_T1_C"] = o["C"]["wc"][t == 1].sum() / N[1]
    # E2 recovery (K0): seconds and steps to the right action per trigger slot, E2 minus D (D: menu re-select)
    e = o["E2"]
    tr = e["trig"]
    nt = max(tr.sum(), 1)
    res["E2_triggers"] = float(tr.sum())
    res["E2_dsec_per_trigger"] = float((C_S * e["shown"][tr] - (T_SEL + C_S) * e["rec"][tr]).sum() / nt)
    res["E2_dsteps_per_trigger"] = float((1.0 * e["shown"][tr] - 2.0 * e["rec"][tr]).sum() / nt)
    res["E2_right_without_menu"] = float(e["rec"][tr].sum() / nt)
    res["E2_shown_share"] = float(e["shown"][tr].sum() / nt)
    res["E2_proposal_right_share"] = float((e["shown"] & ~e["shown_wrong"])[tr].sum() / max(e["shown"][tr].sum(), 1))
    res["E2_gated_share_of_proposals"] = float((e["proposed"] & ~e["shown"])[tr].sum() / max(e["proposed"][tr].sum(), 1))
    res["lam_alt_mean"] = float(d["lam_alt"].mean())
    # E2 harm under K2 (ruled, H5) and K1p (danger case, report)
    ng = route(d, "E2", "K0", scen, gate=False)
    res["E2nogate_dsec_per_trigger"] = float((C_S * ng["shown"][tr] - (T_SEL + C_S) * ng["rec"][tr]).sum() / nt)
    for K in ("K2", "K1p"):
        eD, eK = route(d, "D", K), route(d, "E2", K, scen)
        res[f"E2_dw_T1T3_minus_D_{K}"] = (eK["wc"][m].sum() - eD["wc"][m].sum()) / m.sum()
        res[f"E2nogate_dw_T1T3_minus_D_{K}"] = (route(d, "E2", K, scen, gate=False)["wc"][m].sum() - eD["wc"][m].sum()) / m.sum()
        res[f"E2_preselected_wrong_shown_{K}"] = float(eK["shown_wrong"].sum())
        res[f"E2_preselected_wrong_accepted_{K}"] = float(eK["acc_wrong"].sum())
        res[f"E2_wrong_commits_{K}"] = float(eK["wc_e2"].sum())
        res[f"E2_triggers_{K}"] = float(eK["trig"].sum())
    res["lam2_feasible_op5"] = float(np.isfinite(d["lam2_op5"]).mean())
    res["lam2_feasible_op1"] = float(np.isfinite(d["lam2_op1"]).mean())
    res["t2_cov_Dfp"] = float(o["D-fp"]["un"][t == 2].mean())
    res["t2_cov_DOP1fp"] = float(o["D-OP1+fp"]["un"][t == 2].mean())
    res["block3_right_D"] = float(o["D"]["block3_right"].sum())
    res["block3_right_DOP1"] = float(o["D-OP1"]["block3_right"].sum())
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


# rule lines: (key, side, line); side "le" = the upper bound must be <= line, "ge" = lower bound >= line,
# "lt" = upper bound < line. S5 lines are gates (lower bound <= alpha) and are listed apart.
FIX_PARTS = lambda a: [(f"M3_ratio_{a}_over_C", "le", 1.10), (f"dw_T1T3_{a}_minus_C", "lt", 0.0),  # noqa: E731
                       (f"dw_T1T3_{a}_minus_D", "le", MARGIN_W_FIX), (f"M4_{a}", "le", 0.10)]
HYP = {
    "H1_D-OP1": (FIX_PARTS("D-OP1"), Z95),
    "H2_D-fp": (FIX_PARTS("D-fp"), Z_BONF),
    "H3_D-OP1+fp": (FIX_PARTS("D-OP1+fp"), Z_BONF),
    "H4_E2_recovery_K0": ([("E2_dsec_per_trigger", "lt", 0.0)], Z_BONF),
    "H5_E2_harm_K2": ([("E2_dw_T1T3_minus_D_K2", "le", MARGIN_W_E2)], Z_BONF),
}


def passes(x, se, side, line, z):
    if not np.isfinite(x):
        return False
    return (x + z * se <= line) if side in ("le", "lt") else (x - z * se >= line)


def main():
    rng = gen("power")
    data = []
    for _ in range(N_SIM):
        data.append(dataset(rng))
    out_sc = {}
    for scen in [PRIMARY_SCENARIO] + [x for x in SCENARIOS if x != PRIMARY_SCENARIO]:
        sims = [contrasts(d, scen) for d in data]
        keys = list(sims[0])
        bse = boot_se(data[0], gen("power_boot"), N_BOOT, scen) if scen == PRIMARY_SCENARIO else None
        if bse is None:
            bse = out_sc[f"{PRIMARY_SCENARIO[0]}_{PRIMARY_SCENARIO[1]}"]["_bse"]
        table = {}
        for k in keys:
            x = np.array([s[k] for s in sims], float)
            ok = np.isfinite(x)
            se_sim = float(np.std(x[ok], ddof=1))
            se = max(se_sim, bse.get(k, 0.0))
            table[k] = dict(expected=float(np.mean(x[ok])), se_sim=se_sim, se_boot_one_dataset=bse.get(k),
                            se_used=se, mdd80_at_95=float((Z95 + Z80) * se), mdd80_at_bonf=float((Z_BONF + Z80) * se))
        pw = {}
        for h, (parts, z) in HYP.items():
            per_part = {}
            allp = np.ones(N_SIM, bool)
            for key, side, line in parts:
                se = table[key]["se_used"]
                pp = np.array([passes(s[key], se, side, line, z) for s in sims])
                per_part[key] = float(pp.mean())
                allp &= pp
            gates = {}
            arm = h.split("_", 1)[1]
            if arm in ARMS:
                for g in (f"S5_T1_{arm}",) + ((f"S5_T2_{arm}",) if arm.endswith("fp") else ()):
                    alpha = 0.05 if "T1" in g else 0.02
                    se = table[g]["se_used"]
                    gp = np.array([s[g] - Z95 * se <= alpha for s in sims])
                    gates[g] = float(gp.mean())
                    allp &= gp
            pw[h] = dict(z=float(z), parts=per_part, gates=gates, composite=float(allp.mean()))
        out_sc[f"{scen[0]}_{scen[1]}"] = dict(table=table, power=pw, _bse=bse)
    for v in out_sc.values():
        v.pop("_bse")
    res = dict(card="F7.2.8 power (assumptions only; no trace, epoch or score read)", master=MASTER, delta=DELTA,
               n_sim=N_SIM, n_boot=N_BOOT, z95=float(Z95), z_bonferroni_4=float(Z_BONF),
               assumptions=dict(fv_op5=[FV5_MEAN, FV5_SD], fv_ratio_op1=FV_RATIO, hit_op5=[HIT5_MEAN, HIT5_SD],
                                hit_ratio_op1=HIT_RATIO, alpha_alt=ALPHA_ALT, confirm_s=C_S, menu_select_s=T_SEL, menu=MENU, alpha=ALPHA,
                                margin_w_fix=MARGIN_W_FIX, margin_w_e2=MARGIN_W_E2, ltt=[LTT_DELTA, LTT_RATE],
                                e2_surrogate="propose with probability rate; pick best remaining by posterior or uniform",
                                primary_scenario=list(PRIMARY_SCENARIO)),
               scenarios=out_sc)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "power.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n",
                                                 encoding="utf-8", newline="\n")
    for name, v in out_sc.items():
        print(name, json.dumps(v["power"], indent=None))
    t = out_sc[f"{PRIMARY_SCENARIO[0]}_{PRIMARY_SCENARIO[1]}"]["table"]
    for k, v in t.items():
        print(k, round(v["expected"], 5), round(v["se_used"], 5))


if __name__ == "__main__":
    main()
