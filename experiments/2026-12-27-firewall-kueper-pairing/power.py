"""Power and feasibility for card F7.2.11 (firewall on new ErrP people: Kueper 2024 paired with the F7.2.10 stack).

Written before the freeze. Reads ONLY two committed aggregate files (no data, no derived file, no per-trial value):
  ../2026-12-26-firewall-emg-soft-nosignal/results/summary.json   (F7.2.10: arm counts on the real EMG stack)
  ../2026-12-23-firewall-pooled-errp/results/summary.json         (F5.4.3: X-IK and W AUC, X-IK pooled reliability bins)
plus metadata counts that are not labels or signals (people, main sets, markers per set: entity page and the EEG.zip
central directory; see KUEPER_META). Writes results/power.json.

Run from this folder:  OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 ../../.venv/Scripts/python.exe -I power.py
Seed: gen("kp_pow", 2026122700, key) (sha256 -> SeedSequence, the F7.2.10 power.py form).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
F7210 = HERE.parent / "2026-12-26-firewall-emg-soft-nosignal" / "results" / "summary.json"
F543 = HERE.parent / "2026-12-23-firewall-pooled-errp" / "results" / "summary.json"
M = 2026122700
N_SIM = 2000
N_BOOT = 1000
Z = 1.959963984540054
ALPHA_HOLM1 = 0.05 / 3  # strictest Holm step over H2-H4 (a lower bound of the Holm power)
TR_GAIN_MARGIN = 0.00228  # half of the F7.2.10 Iwane gain (DS - C10 = -0.457 pp), rounded down

# Metadata counts only (no label, no signal). Source: wiki/entities/kueper-2024-orthosis-errp.md and the EEG.zip
# central directory (590 entries; 8 people x 10 main sets in <person>/data/), SHA-256 e44e7fb9...8a8803.
KUEPER_META = dict(people=8, main_sets=10, errors_per_set=6, correct_per_set=24, cal_sets=3)
IWANE_META = dict(people=16, s2_trials=6400, s2_errors=1915)  # pairing prereg 2b; half A = 5 of 10 runs
N_REP, V_PER_REP = 5, 16
OP1_PCT = 99.0


def gen(purpose: str, master: int, key=None) -> np.random.Generator:
    s = f"fidetype.f2.v1|{purpose}|{master}" + ("" if key is None else f"|{key}")
    h = int.from_bytes(hashlib.sha256(s.encode()).digest()[:16], "little")
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(h)))


def cp_upper(k: int, n: int) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(0.975, k + 1, n - k))


def fpr_op1(g, n_cal: float, size) -> np.ndarray:
    """Test false-veto rate at the numpy-linear 99th percentile of n_cal correct calibration scores (exchangeable)."""
    n = int(round(n_cal))
    u = g.random(tuple(np.atleast_1d(size)) + (n,))
    return 1.0 - np.percentile(u, OP1_PCT, axis=-1)


def dprime(auc):
    return np.sqrt(2.0) * stats.norm.ppf(np.clip(auc, 0.51, 0.995))


def hit(dp, f):
    return stats.norm.cdf(dp - stats.norm.ppf(1.0 - np.clip(f, 1e-6, 0.5)))


def pooled_bin_hit(bins, f):
    """Pooled hit rate at the pooled (1 - f) quantile of correct scores, linear inside a reliability bin."""
    cor = np.array([b["n"] - b["n_err"] for b in bins], float)[::-1]
    err = np.array([b["n_err"] for b in bins], float)[::-1]
    need, got = f * cor.sum(), 0.0
    for c, e in zip(cor, err):
        if c >= need:
            return float((got + e * (need / c if c > 0 else 1.0)) / err.sum())
        need -= c
        got += e
    return 1.0


def boot_ci(S, W, fn, alpha):
    """S: dict of cluster-sum arrays (n_clusters,); W: (B, n_clusters) multinomial weights. Percentile CI of fn."""
    bs = {k: W @ v for k, v in S.items()}
    t = fn(bs)
    t = t[np.isfinite(t)]
    if len(t) == 0:
        return np.nan, np.nan, np.nan
    return float(np.quantile(t, alpha / 2)), float(np.quantile(t, 1 - alpha / 2)), float(t.std())


def main() -> None:
    a = json.loads(F7210.read_text(encoding="utf-8"))
    b = json.loads(F543.read_text(encoding="utf-8"))
    arms = a["results"]["clean"]["score"]["arms"]
    C, D, S = arms["C10"], arms["D10"], arms["DS"]
    # ---- EMG-side counts of the F7.2.10 stack (5 replicates x 16 v = 80 v) ---------------------------------------
    n_v = N_REP * V_PER_REP
    n_t13 = sum(C[t]["N"] for t in ("T1", "T2", "T3"))
    w1 = C["T1"]["wrong_unattended_n"]                                    # wrong T1 calls C10 commits unattended
    u1 = int(round(C["T1"]["N"] * C["T1"]["coverage_unattended"]))        # unattended T1 calls of C10
    r1 = u1 - w1                                                          # right unattended T1 calls (one ErrP read)
    t3b = D["L_by_cause"]["t3_post_confirm_block"]
    fv_events = (D["undo_errp"] - D["undo_errp_wrong"]) + t3b
    right_reads = int(round(fv_events / D["M4_false_veto"]["est"]))
    r3 = right_reads - r1                                                 # right confirmed T3 calls (post-confirm read)
    conf_c, compl_c, tasks = C["confirms"], C["completed_tasks"], C["tasks"]
    loss_per_t3 = (compl_c - D["completed_tasks"]) / t3b
    soft_conf = S["confirms"] - D["confirms"]
    soft_compl = S["completed_tasks"] - D["completed_tasks"]
    iw_hit_obs = D["hit_rate"]
    wrong_per_v = (C["L_by_cause"]["wrong_call"] + C["spurious"]["calls"]) / n_v
    called_per_v = (D["lost_actions"]["active"] - D["lost_actions"]["no_call"] + C["spurious"]["calls"]) / n_v
    active_per_v = D["lost_actions"]["active"] // n_v
    spurious_per_v = C["spurious"]["calls"] / n_v
    obs = dict(dw_DS_C10=a["results"]["clean"]["score"]["report"]["dw_T1T3_DS_minus_C10"],
               ratio_DS_C10=a["results"]["clean"]["score"]["H1"]["parts"]["b"],
               m4_DS=a["results"]["clean"]["score"]["H1"]["parts"]["d"], nsu_DS=a["results"]["clean"]["score"]["H1"]["parts"]["a"])
    # ---- ErrP-side inputs ----------------------------------------------------------------------------------------
    xik = b["arms"]["X_IK"]
    wpl = b["arms"]["W"]["person_level"]
    def sd_from(o, n):
        return (o["ci95"][1] - o["ci95"][0]) / (2 * Z) * np.sqrt(n)
    auc_k, sd_k = xik["auc"]["mean_auc"], sd_from(xik["auc"], KUEPER_META["people"])
    auc_i, sd_i = wpl["mean_auc"], sd_from(wpl, IWANE_META["people"])
    n_cal_k = KUEPER_META["cal_sets"] * KUEPER_META["correct_per_set"]                       # 72 correct
    n_cal_i = (IWANE_META["s2_trials"] - IWANE_META["s2_errors"]) / IWANE_META["people"] / 2  # about 140 correct
    test_err_k = (KUEPER_META["main_sets"] - KUEPER_META["cal_sets"]) * KUEPER_META["errors_per_set"]  # 42
    test_cor_k = (KUEPER_META["main_sets"] - KUEPER_META["cal_sets"]) * KUEPER_META["correct_per_set"]  # 168
    g0 = gen("kp_pow", M, "fpr")
    f_k_mean = float(fpr_op1(g0, n_cal_k, 20000).mean())
    f_i_mean = float(fpr_op1(g0, n_cal_i, 20000).mean())
    h_pool = pooled_bin_hit(xik["M0"]["reliability_bins"], f_k_mean)
    # calibration of the binormal model against the Iwane observation (F7.2.10 D10: 11 of 23 caught)
    gi = gen("kp_pow", M, "iw_check")
    dpi = dprime(gi.normal(auc_i, sd_i, 200000))
    h_i_model = float(hit(dpi, fpr_op1(gi, n_cal_i, 200000)).mean())
    kappa = iw_hit_obs / h_i_model
    # shift of Kueper d' so that the mean personal hit equals the pooled-bin hit (pessimistic scenario)
    gk = gen("kp_pow", M, "k_shift")
    dpk0 = dprime(gk.normal(auc_k, sd_k, 200000))
    fk0 = fpr_op1(gk, n_cal_k, 200000)
    lo, hi = -2.0, 2.0
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if hit(dpk0 + mid, fk0).mean() < h_pool else (lo, mid)
    shift_pool = (lo + hi) / 2

    def simulate(scn: dict, tag: str) -> dict:
        g = gen("kp_pow", M, tag)
        kmap = gen("kp_pow", M, "kp_map").permutation(16) // 2        # model map (the run uses gen("kp_map", M) of the sampler)
        res = {k: [] for k in ("dwK", "ratioK", "ratioKD", "m4K", "trA", "trG", "trB", "dwI", "ratioI", "m4I", "hK", "hI", "fK")}
        flags = {k: [] for k in ("H1a", "H1b", "H1c", "H2", "H3", "H4", "Ival_dw", "Ival_ratio")}
        se = {k: [] for k in ("dwK", "ratioK", "dwI16", "ratioI16", "trG", "trB")}
        for _ in range(N_SIM):
            auc_kp = np.clip(g.normal(auc_k, sd_k, 8), 0.55, 0.99)
            auc_ip = np.clip(g.normal(auc_i, sd_i, 16), 0.55, 0.99)
            dpk, dpi_ = dprime(auc_kp) + scn.get("k_shift", 0.0), dprime(auc_ip)
            fK = fpr_op1(g, n_cal_k, (8, N_REP)) * scn.get("f_mult", 1.0)     # one lambda_e per (person, replicate)
            fI = fpr_op1(g, n_cal_i, (16, N_REP))
            hK = np.clip(hit(dpk[:, None], fK) * scn.get("k_kappa", 1.0), 0, 1)
            hI = np.clip(hit(dpi_[:, None], fI) * scn.get("i_kappa", 1.0), 0, 1)
            keys = ("caughtK", "fv1K", "fv3K", "lostK", "caughtI", "fv1I", "fv3I", "lostI", "conf", "compl", "soft", "softc", "R", "w1")
            SK = {k: np.zeros(8) for k in keys}
            SI = {k: np.zeros(16) for k in keys}
            for r in range(N_REP):
                perm = g.permutation(16)
                for v in range(V_PER_REP):
                    pi = perm[v]
                    pk = kmap[pi]
                    lam = g.gamma(0.5, (w1 / n_v) / 0.5)
                    W1 = g.poisson(lam)
                    R1, R3 = g.poisson(r1 / n_v), g.poisson(r3 / n_v)
                    conf = g.poisson(conf_c / n_v)
                    pc = g.beta(4.0 * compl_c / tasks, 4.0 * (1 - compl_c / tasks))
                    compl = g.binomial(tasks // n_v, pc)
                    soft, softc = g.poisson(soft_conf / n_v), g.poisson(max(soft_compl, 0) / n_v)
                    out = {}
                    for side, h, f in (("K", hK[pk, r], fK[pk, r]), ("I", hI[pi, r], fI[pi, r])):
                        c_ = g.binomial(W1, h)
                        a1, a3 = g.binomial(R1, f), g.binomial(R3, f)
                        out[side] = (c_, a1, a3, g.binomial(a3, min(loss_per_t3, 1.0)))
                    vals = dict(caughtK=out["K"][0], fv1K=out["K"][1], fv3K=out["K"][2], lostK=out["K"][3],
                                caughtI=out["I"][0], fv1I=out["I"][1], fv3I=out["I"][2], lostI=out["I"][3],
                                conf=conf, compl=compl, soft=soft, softc=softc, R=R1 + R3, w1=W1)
                    for k, x in vals.items():
                        SK[k][pk] += x
                        SI[k][pi] += x

            def m3r(s, side, soft_on=True):
                num = s["conf"] + s["caught" + side] + s["fv1" + side] + (s["soft"] if soft_on else 0)
                den = s["compl"] - s["lost" + side] + (s["softc"] if soft_on else 0)
                with np.errstate(divide="ignore", invalid="ignore"):
                    return (num / den) / (s["conf"] / s["compl"])
            fns = {
                "dwK": lambda s: -s["caughtK"] / n_t13,
                "ratioK": lambda s: m3r(s, "K"),
                "ratioKD": lambda s: m3r(s, "K", False),
                "m4K": lambda s: (s["fv1K"] + s["fv3K"]) / s["R"],
                "trA": lambda s: np.where(s["caughtI"] > 0, s["caughtK"] / np.maximum(s["caughtI"], 1e-12), np.nan),
                "trG": lambda s: (s["caughtI"] - s["caughtK"]) / n_t13,
                "trB": lambda s: m3r(s, "K") - m3r(s, "I"),
                "m4I": lambda s: (s["fv1I"] + s["fv3I"]) / s["R"],
                "dwI": lambda s: -s["caughtI"] / n_t13,
                "ratioI": lambda s: m3r(s, "I"),
            }
            WK = g.multinomial(8, np.full(8, 1 / 8), size=N_BOOT).astype(float)
            WI = g.multinomial(16, np.full(16, 1 / 16), size=N_BOOT).astype(float)
            point = {k: float(np.asarray(fn({q: np.array([v.sum()]) for q, v in SK.items()}))[0]) for k, fn in fns.items()}
            for k in res:
                if k in point:
                    res[k].append(point[k])
            res["hK"].append(float(hK.mean()))
            res["hI"].append(float(hI.mean()))
            res["fK"].append(float(fK.mean()))
            ci = {k: boot_ci(SK, WK, fns[k], 0.05) for k in ("dwK", "ratioK", "m4K")}
            ciD = {k: boot_ci(SK, WK, fns[k], ALPHA_HOLM1) for k in ("ratioKD", "m4K", "dwK", "trG", "trB")}
            flags["H1a"].append(ci["ratioK"][1] <= 1.10)
            flags["H1b"].append(ci["dwK"][1] < 0)
            flags["H1c"].append(ci["m4K"][1] <= 0.10)
            flags["H2"].append(ciD["ratioKD"][1] <= 1.10 and ciD["dwK"][1] < 0 and ciD["m4K"][1] <= 0.10)
            flags["H3"].append(ciD["trG"][1] <= TR_GAIN_MARGIN)
            flags["H4"].append(ciD["trB"][1] <= 0.05)
            ciI = {k: boot_ci(SI, WI, fns[k], 0.05) for k in ("dwI", "ratioI")}
            flags["Ival_dw"].append(ciI["dwI"][1] < 0)
            flags["Ival_ratio"].append(ciI["ratioI"][1] <= 1.10)
            se["dwK"].append(ci["dwK"][2]); se["ratioK"].append(ci["ratioK"][2])
            se["dwI16"].append(ciI["dwI"][2]); se["ratioI16"].append(ciI["ratioI"][2])
            se["trG"].append(ciD["trG"][2]); se["trB"].append(ciD["trB"][2])
        mean = {k: float(np.nanmean(v)) for k, v in res.items()}
        power = {k: float(np.mean(v)) for k, v in flags.items()}
        ses = {k: float(np.nanmean(v)) for k, v in se.items()}
        return dict(scenario=scn, expected=mean, power=power, bootstrap_sd=ses)

    scenarios = {
        "primary_binormal": {},
        "pessimistic_pooled_bins": {"k_shift": shift_pool},
        "optimistic_scaled_to_iwane_obs": {"k_kappa": kappa, "i_kappa": kappa},
        "f_x2_cal_test_shift": {"f_mult": 2.0},
    }
    out_sc = {name: simulate(scn, name) for name, scn in scenarios.items()}
    # ---- H1d: no-signal leak of DS, unattended T0/T1 commits per tier-A input, upper <= 0.1 % (R-CI rule) --------
    n_in = 10 * int(D["lost_actions"]["active"] - D["lost_actions"]["no_call"])  # 10 tier-A kinds x called active slots
    kmax = int(max(k for k in range(0, 400) if cp_upper(k, n_in) <= 0.001))
    f710_rate = obs["nsu_DS"]["hi_rci"]                                    # F7.2.10 DS zero-count upper, same EMG trials
    gl = gen("kp_pow", M, "h1d")
    leak = {}
    for lab, rate in (("F7.2.10 DS observed (0 / 25,600)", 0.0), ("F7.2.10 DS zero-count upper as true rate", f710_rate),
                      ("4 x that upper", 4 * f710_rate), ("7 x that upper", 7 * f710_rate)):
        lam = gl.gamma(1.0, max(rate, 1e-15) * n_in / 80, size=(N_SIM, 80)).sum(1)
        k = gl.poisson(lam)
        leak[lab] = dict(rate_per_input=rate, expected_k=float(lam.mean()), power=float(np.mean(k <= kmax)))
    out_h1d = dict(n_inputs=n_in, max_k_passing=kmax, zero_count_cp_upper=cp_upper(0, n_in), scenarios=leak,
                   note="The Kueper ErrP enters only on unflagged T1 calls of a no-signal input. A 'none' error reserve "
                        "counts as an unattended commit (worst case), so a short pool cannot help the line.")
    # ---- pool feasibility (R0/R3'/R7' on 7 test sets of 42 errors / 168 correct) -----------------------------------
    gf = gen("kp_pow", M, "feas")
    wv = gf.poisson(gf.gamma(0.5, wrong_per_v / 0.5, 200000))
    cv = active_per_v + gf.poisson(spurious_per_v, 200000)              # every active slot is called on this stack
    need_err = cv + wv
    need_cor = (cv - wv) + cv
    feas = dict(test_errors=test_err_k, test_correct=test_cor_k, cal_correct=n_cal_k,
                mean_error_demand=float(need_err.mean()), mean_correct_demand=float(need_cor.mean()),
                share_v_short_error_reserve=float(np.mean(need_err > test_err_k)),
                mean_short_error_reserves_per_short_v=float(np.mean((need_err - test_err_k)[need_err > test_err_k])) if np.any(need_err > test_err_k) else 0.0,
                share_v_short_correct_reserve=float(np.mean(need_cor > test_cor_k)),
                share_v_primary_stop_R7=float(np.mean((wv > test_err_k) | ((cv - wv) > test_cor_k))),
                note="Error reserves are read only by K2 approvals of wrong T3 calls and by no-signal inputs at T1; under K0 "
                     "the real-slot lines never read an error reserve.")
    comp = {k: float(np.prod([v["power"]["H1a"], v["power"]["H1b"], v["power"]["H1c"],
                              out_h1d["scenarios"]["F7.2.10 DS zero-count upper as true rate"]["power"]]))
            for k, v in out_sc.items()}
    res = dict(card="F7.2.11 power (aggregates and metadata counts only)", master=M, n_sim=N_SIM, n_boot=N_BOOT,
               inputs_sha256={str(p.relative_to(HERE.parent.parent)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in (F7210, F543)},
               metadata=dict(kueper=KUEPER_META, iwane=IWANE_META),
               stack=dict(n_v=n_v, n_T1T3=n_t13, C10_wrong_T1_unattended=w1, right_T1_unattended=r1, right_T3_reads=r3,
                          C10_confirms=conf_c, C10_completed=compl_c, tasks=tasks, tasks_lost_per_T3_block=loss_per_t3,
                          DS_minus_D10_confirms=soft_conf, DS_minus_D10_completed=soft_compl,
                          wrong_calls_per_v=wrong_per_v, called_per_v=called_per_v, f7210_observed=obs),
               errp=dict(kueper_XIK_auc=auc_k, kueper_person_sd=sd_k, iwane_W_auc=auc_i, iwane_person_sd=sd_i,
                         n_cal_correct_kueper=n_cal_k, n_cal_correct_iwane=n_cal_i,
                         expected_false_veto_kueper=f_k_mean, expected_false_veto_iwane=f_i_mean,
                         iwane_hit_observed_F7210=iw_hit_obs, iwane_hit_binormal_model=h_i_model, kappa_obs_over_model=kappa,
                         kueper_hit_pooled_bins=h_pool, k_shift_for_pooled_bins=shift_pool),
               scenarios=out_sc, H1d=out_h1d, feasibility=feas, H1_composite_power=comp,
               note=("H1a-H1c powers from a per-v simulation with an 8-cluster (Kueper person) percentile bootstrap; H2-H4 at the "
                     "strictest Holm step (alpha 0.05/3), a lower bound of the Holm power. Model check: the Iwane-only run of the same "
                     "model (16 clusters) gives bootstrap SDs to compare with the F7.2.10 jackknife SEs (stack.f7210_observed). "
                     "Composite = product of H1a, H1b, H1c and the H1d 'upper as true rate' power."))
    (HERE / "results" / "power.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: {"expected": v["expected"], "power": v["power"], "sd": v["bootstrap_sd"]} for k, v in out_sc.items()}, indent=1))
    print(json.dumps({"errp": res["errp"], "H1d": out_h1d, "feas": feas, "comp": comp}, indent=1))


if __name__ == "__main__":
    main()
