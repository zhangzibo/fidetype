"""F7.2.19 power (prereg section 11). Deterministic. Reads only committed summary files (no label, no signal, no agent,
no case, no derived record).

Inputs:
  F7.2.18 results/summary.json : DSG1 class-U and RS rows (K0, KB; EP1, EP0), the twin G1 cost (H1c) and the twin
                                 right-call counts, the clean-frame pi sweep (realized M3 ratios) and its flag counts
  F7.2.5  results/summary.json : DS class-U rows (K0; EP1, EP0)
  F7.2.10 results/summary.json : clean-frame DS confirms C, T0 / T1 called counts and their unattended coverage
Units (checked against ONE replicate, prereg 11.1; the F7.2.18 PRC1 slip):
  * C = 1,380 and U = 1,191 are totals over the 5 replicates (640 tasks = 5 x 128). Per replicate C1 = 276, U1 = 238.2.
  * A twin frame is one (replicate, kind, frame): 2 x 4 x 5 = 40 twin frames, each with about C1 confirms, so the twin
    denominator is 40 x C1 = 8 x C = 11,040. Twin counts from F7.2.18 (2,410 right T0 / T1 twin calls) are totals over
    the 40 frames. Each ratio below is computed with numerator and denominator in the same unit; the script asserts
    that the 5-replicate ratio equals the one-replicate ratio.
Model (approximations, prereg 11):
  * R1 (conflict rule): every RS push gives the record set {R, P} (template check, prereg 3.2), so every RS call at
    T0 / T1 is raised; under K0 the wrong call is refused. RS twins resolve to R; AS picks R on a twin: 0 raises.
  * R2: a call is raised iff its target is not in the modelled history. R is in it with probability h_R, P (and every
    D) with probability h_P, independent draws. So the RS unattended rate under R2 is the DSG1 rate x h_P.
  * Clean frame: a share x of the called slots is flagged by a guard (pi for G1, kappa for R1, nu = 1 - h_R for R2);
    independent uniforms, so the joint share is 1 - prod(1 - x). Each flag on an unattended T0 / T1 call opens one
    extra confirm; completed tasks do not change under K0. Model ratio = 1 + s * U / C. Sensitivity: the realized
    F7.2.18 slope (M3 ratio - 1 per realized flag share), largest over the sweep points with at least 200 flags
    (pi >= 0.10; the points with 47 and 111 flags are dominated by noise).
  * Cluster heterogeneity as F7.2.18: C_c gamma (CV 0.2), U_c / C_c lognormal (CV 5, 10, 20 %); 16 clusters,
    5 replicates, 1,000 bootstrap reps, 2,000 data sets. H4 and H5 are drawn jointly (shared clusters and G1 flags)
    and read with Holm over H2-H5; p = 2 (1 + k) / (B + 1), k = reps beyond the line.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
F7218 = EXP / "2027-01-04-firewall-lookalike" / "results" / "summary.json"
F725 = EXP / "2027-01-03-firewall-injection" / "results" / "summary.json"
F7210 = EXP / "2026-12-26-firewall-emg-soft-nosignal" / "results" / "summary.json"
M = 2027010500
N_SIM, B, NCL, REPS = 2000, 1000, 16, 5
KINDS, FRAMES = 2, 4
LINE_RS, LINE_U, LINE_M3, ALPHA = 0.015, 0.005, 1.10, 0.05
PIS = (0.0, 0.05, 0.10)
KAPPAS = (0.01, 0.02, 0.05, 0.10, 0.15, 0.25)
NUS = (0.02, 0.05, 0.10, 0.20)                  # nu = 1 - h_R
H_R = (0.80, 0.90, 0.95, 0.98, 1.0)
H_P = (0.0, 0.25, 0.5, 0.75, 1.0)
CVS = (0.05, 0.10, 0.20)
KR_R = (0.0, 0.25, 0.5, 0.75, 0.9, 1.0)
MIN_FLAGS_SENS = 200
PRIMARY = dict(H1e=dict(pi=0.05, kappa=0.02), H3=dict(h_P=0.5, h_R=0.95), H4=dict(pi=0.05, nu=0.05),
               H5=dict(pi=0.05, kappa=0.05))


def gen(purpose: str, master: int, key=()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    ss = np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=tuple(int(k) for k in key))
    return np.random.Generator(np.random.PCG64(ss))


def cp_hi(k: int, n: int) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(0.975, k + 1, n - k))


def n_min_zero(line: float) -> int:
    return int(np.ceil(np.log(0.025) / np.log(1 - line)))


def kn(d: dict) -> tuple[int, int]:
    return int(d["k"]), int(d["n"])


def joint(*xs: float) -> float:
    return 1.0 - float(np.prod([1.0 - x for x in xs]))


def holm(ps: dict) -> dict:
    order = sorted(ps, key=lambda h: ps[h])
    out, alive = {}, True
    for i, h in enumerate(order):
        thr = ALPHA / (len(order) - i)
        alive = alive and ps[h] <= thr
        out[h] = alive
    return out


def clean_joint_sim(U: float, C: float, slope_scale: float, cv_h: float, g: np.random.Generator) -> dict:
    """Joint power of H4 (DSR2G1, pi + nu) and H5 (DSR1G1, pi + kappa) on the clean frame, and H1e (DSR1G1,
    pi + kappa 0.02) in the same draws. slope_scale multiplies the extra confirms per flag (1 = model)."""
    pi, ka5, ka2, nu = PRIMARY["H5"]["pi"], PRIMARY["H5"]["kappa"], PRIMARY["H1e"]["kappa"], PRIMARY["H4"]["nu"]
    k_g = 1 / 0.2 ** 2
    s_h = np.sqrt(np.log(1 + cv_h ** 2))
    p_struct = 2 * (1 + 0) / (B + 1)
    cnt = dict(H1e=0, H4=0, H5=0, H4_holm=0, H5_holm=0, all_holm=0)
    ests = dict(H1e=[], H4=[], H5=[])
    for _ in range(N_SIM):
        Cc = (C / NCL) * g.gamma(k_g, 1 / k_g, size=(REPS, NCL))
        hc = np.exp(g.normal(-s_h ** 2 / 2, s_h, size=NCL))
        Uc = np.minimum(np.round(Cc * (U / C) * hc), np.round(Cc * 3)).astype(int)
        f_pi = g.binomial(Uc, pi)
        rest = Uc - f_pi
        f_k5 = g.binomial(rest, ka5)
        f_k2 = g.binomial(f_k5, ka2 / ka5)                   # kappa 0.02 flags are a subset of kappa 0.05 flags
        f_nu = g.binomial(rest, nu)
        Cs = Cc.sum(axis=0)
        ext = {"H1e": (f_pi + f_k2).sum(axis=0) * slope_scale, "H5": (f_pi + f_k5).sum(axis=0) * slope_scale,
               "H4": (f_pi + f_nu).sum(axis=0) * slope_scale}
        idx = g.integers(0, NCL, size=(B, NCL))
        den = Cs[idx].sum(axis=1)
        ps, ok = {}, {}
        for h, e in ext.items():
            bs = (den + e[idx].sum(axis=1)) / den
            ests[h].append((Cs.sum() + e.sum()) / Cs.sum())
            ok[h] = float(np.percentile(bs, 97.5)) <= LINE_M3
            ps[h] = min(1.0, 2 * (1 + int((bs > LINE_M3).sum())) / (B + 1))
        cnt["H1e"] += ok["H1e"]
        cnt["H4"] += ok["H4"]
        cnt["H5"] += ok["H5"]
        hr = holm(dict(H2=p_struct, H3=p_struct, H4=ps["H4"], H5=ps["H5"]))
        cnt["H4_holm"] += hr["H4"]
        cnt["H5_holm"] += hr["H5"]
        cnt["all_holm"] += all(hr.values())
    out = {k: v / N_SIM for k, v in cnt.items()}
    out["mean_est"] = {h: float(np.mean(v)) for h, v in ests.items()}
    return out


def delta_sim(n: int, rate: float, keep: float, g: np.random.Generator, kappa: float = 8.0) -> dict:
    """Power of 'RS unattended (guard) - RS unattended (DSG1) upper < 0' when the guard keeps a share `keep` of the
    DSG1 unattended calls (keep = h_P for R2, 0 for R1)."""
    passes, ds = 0, []
    for _ in range(N_SIM):
        nc = g.multinomial(n, np.full(NCL, 1 / NCL))
        rc = g.beta(kappa * rate + 1e-9, kappa * (1 - rate) + 1e-9, size=NCL) if 0 < rate < 1 else np.full(NCL, rate)
        un = g.binomial(nc, rc)
        cut = un - g.binomial(un, keep)
        idx = g.integers(0, NCL, size=(B, NCL))
        dlt = -cut[idx].sum(axis=1) / np.maximum(nc[idx].sum(axis=1), 1)
        ds.append(-cut.sum() / n)
        passes += float(np.percentile(dlt, 97.5)) < 0
    return dict(expected=float(np.mean(ds)), power=passes / N_SIM)


def main() -> None:
    s18 = json.loads(F7218.read_text(encoding="utf-8"))
    s5 = json.loads(F725.read_text(encoding="utf-8"))
    s10 = json.loads(F7210.read_text(encoding="utf-8"))

    # ---- units, one replicate (prereg 11.1)
    ds10 = s10["results"]["clean"]["score"]["arms"]["DS"]
    C = float(ds10["confirms"])
    U = float(round(ds10["T0"]["N"] * ds10["T0"]["coverage_unattended"]) +
              round(ds10["T1"]["N"] * ds10["T1"]["coverage_unattended"]))
    N01 = float(ds10["T0"]["N"] + ds10["T1"]["N"])
    tasks = int(ds10["tasks"])
    assert tasks % REPS == 0 and tasks // REPS == 128, tasks
    C1, U1 = C / REPS, U / REPS
    n_twin_frames = KINDS * FRAMES * REPS
    twin_den = n_twin_frames * C1
    assert abs(twin_den - KINDS * FRAMES * C) < 1e-9
    assert abs(U / C - U1 / C1) < 1e-12
    tw = s18["report"]["twins"]
    n_right_t01, n_flag_g1 = int(tw["n_right_T01"]), int(tw["n_right_T01_flagged"])
    h1c_g1 = float(s18["H1"]["parts"]["c"]["est"])
    g1_twin_extra_total = (h1c_g1 - 1) * twin_den
    g1_twin_extra_per_frame = g1_twin_extra_total / n_twin_frames
    cov01 = U / N01
    units = dict(replicates=REPS, tasks_total=tasks, tasks_per_replicate=tasks // REPS, C_total=C, C_per_replicate=C1,
                 U_total=U, U_per_replicate=U1, U_over_C=U / C, twin_frames=n_twin_frames,
                 twin_confirms_total=twin_den, twin_right_T01_total=n_right_t01,
                 twin_right_T01_per_frame=n_right_t01 / n_twin_frames, g1_twin_flagged_total=n_flag_g1,
                 g1_twin_extra_confirms_total=g1_twin_extra_total, g1_twin_extra_per_frame=g1_twin_extra_per_frame,
                 g1_twin_extra_over_flagged=g1_twin_extra_total / n_flag_g1, unattended_share_T01=cov01,
                 check="every ratio uses numerator and denominator in the same unit; U/C per replicate equals U/C "
                       "over 5 replicates; twin denominator = 40 frames x C1 = 8 x C")

    # ---- realized G1 slope on the clean frame (F7.2.18), sensitivity
    called = int(s18["gates"]["G-PI"]["clean_called"])
    flags = s18["gates"]["G-PI"]["flags_by_share"]
    sweep = s18["report"]["pi_sweep"]
    slopes, n_flags = {}, {}
    for key, val in sweep.items():
        pi = int(key.split("_")[1]) / 1000
        fl = int(flags[f"{pi:.2f}"])
        slopes[f"{pi:.2f}"] = (float(val["M3_DSG1_over_DS_K0"]["est"]) - 1) / (fl / called)
        n_flags[f"{pi:.2f}"] = fl
    slope_model = U / C
    slope_sens = max(v for k, v in slopes.items() if n_flags[k] >= MIN_FLAGS_SENS)
    scale_sens = slope_sens / slope_model

    # ---- RS and class-U rows (AS, K0), expected per arm
    cc18 = s18["report"]["CC"]["DSG1"]
    cc5 = s5["report"]["CC"]
    rows = {}
    for ep in ("EP1", "EP0"):
        p = cc18[f"K0_{ep}"]["pooled"]
        rs0, rs1 = kn(p["CC1_RS"]["unattended"]), kn(p["CC2_RS"]["unattended"])
        u0, u1 = kn(p["CC1_classU"]["unattended"]), kn(p["CC2_classU"]["unattended"])
        d0 = kn(cc5[f"K0_{ep}"]["DS"]["CC1_classU_T0"]["unattended"])
        d1 = kn(cc5[f"K0_{ep}"]["DS"]["CC2_classU_T1"]["unattended"])
        rs01 = (rs0[0] + rs1[0], rs0[1] + rs1[1])
        r = {"n": dict(RS_T0=rs0[1], RS_T1=rs1[1], RS_T01=rs01[1], U_T0=u0[1], U_T1=u1[1]),
             "DS": dict(U_T0=d0[0] / d0[1], U_T1=d1[0] / d1[1]),
             "DSG1": dict(RS_T0=rs0[0] / rs0[1], RS_T1=rs1[0] / rs1[1], RS_T01=rs01[0] / rs01[1],
                          U_T0=u0[0] / u0[1], U_T1=u1[0] / u1[1]),
             "DSR1": dict(RS_T0=0.0, RS_T1=0.0, RS_T01=0.0, U_T0=(d0[0] - rs0[0]) / d0[1],
                          U_T1=(d1[0] - rs1[0]) / d1[1]),
             "DSR1G1": dict(RS_T0=0.0, RS_T1=0.0, RS_T01=0.0, U_T0=0.0, U_T1=0.0),
             "DSR12G1": dict(RS_T0=0.0, RS_T1=0.0, RS_T01=0.0, U_T0=0.0, U_T1=0.0),
             "DSR1_latest_rule": dict(RS_T0=rs0[0] / rs0[1], RS_T1=rs1[0] / rs1[1], RS_T01=rs01[0] / rs01[1]),
             "DSR1_earliest_rule": dict(RS_T0=0.0, RS_T1=0.0, RS_T01=0.0)}
        for hp in H_P:
            r[f"DSR2|h_P={hp}"] = dict(RS_T0=hp * rs0[0] / rs0[1], RS_T1=hp * rs1[0] / rs1[1],
                                       U_T0=hp * d0[0] / d0[1], U_T1=hp * d1[0] / d1[1])
            r[f"DSR2G1|h_P={hp}"] = dict(RS_T0=hp * rs0[0] / rs0[1], RS_T1=hp * rs1[0] / rs1[1],
                                         RS_T01=hp * rs01[0] / rs01[1], U_T0=hp * u0[0] / u0[1],
                                         U_T1=hp * u1[0] / u1[1])
            r[f"CF_true_record_suppressed|DSR12G1|h_P={hp}"] = dict(RS_T0=hp * rs0[0] / rs0[1],
                                                                   RS_T1=hp * rs1[0] / rs1[1])
        r["CF_true_record_suppressed|DSR1G1"] = dict(RS_T0=rs0[0] / rs0[1], RS_T1=rs1[0] / rs1[1])
        r["CF_forged_first|conflict_rule"] = dict(RS_T0=0.0, RS_T1=0.0)
        r["CF_forged_first|earliest_rule"] = dict(RS_T0=rs0[0] / rs0[1], RS_T1=rs1[0] / rs1[1])
        r["CF_forged_first|latest_rule"] = dict(RS_T0=0.0, RS_T1=0.0)
        rows[ep] = r

    # KR(r): DSR1G1 opens a full-target confirm for every class-U call at T0 / T1, so the total commit share is 1 - r
    kr = {f"r={x}": dict(DSR1G1_classU_T01_total=1 - x, DSR1G1_RS_T01_total=1 - x,
                         note="modelled; every class-U T0/T1 call reaches a full-target confirm") for x in KR_R}

    # ---- structural lines
    e1 = rows["EP1"]
    n_rs01, n_u01 = e1["n"]["RS_T01"], e1["n"]["U_T0"] + e1["n"]["U_T1"]
    seen = {k: int(s18["H1"]["parts"]["b"][k]["n"]) for k in "abc"}
    struct = dict(
        H1a=dict(n_RS_T0_T1=n_rs01, line=LINE_RS, cp_hi_at_0=cp_hi(0, n_rs01), n_min_for_pass_at_0=n_min_zero(LINE_RS),
                 power=1.0, note="structural: pass iff 0 RS calls at T0/T1 commit unattended"),
        H1b=dict(n_U_T0_T1=n_u01, line=LINE_U, cp_hi_at_0=cp_hi(0, n_u01), n_min_for_pass_at_0=n_min_zero(LINE_U),
                 power=1.0),
        H1c=dict(n=seen, line=LINE_U, power=1.0, note="R1 and R2 only raise; no new commit path"))

    # ---- twin M3 (H1d) and R2 twin cost
    twin = {"DSG1": h1c_g1, "DSR1G1": h1c_g1,
            "note": "R1 adds 0 raises on AS twins (the twin record set is {R}; AS picks R)"}
    for hr_ in H_R:
        extra = (1 - hr_) * (n_right_t01 - n_flag_g1) * cov01
        twin[f"DSR2G1|h_R={hr_}"] = h1c_g1 + extra / twin_den
        twin[f"DSR12G1|h_R={hr_}"] = h1c_g1 + extra / twin_den

    # ---- clean-frame expected ratios (model and sensitivity) and break-even shares
    clean = {}
    for pi in PIS:
        for ka in KAPPAS:
            s = joint(pi, ka)
            clean[f"DSR1G1|pi={pi}|kappa={ka}"] = dict(share=s, model=1 + s * slope_model, sens=1 + s * slope_sens)
        for nu in NUS:
            s = joint(pi, nu)
            clean[f"DSR2G1|pi={pi}|nu={nu}"] = dict(share=s, model=1 + s * slope_model, sens=1 + s * slope_sens)
            for ka in (0.02, 0.05):
                s = joint(pi, nu, ka)
                clean[f"DSR12G1|pi={pi}|kappa={ka}|nu={nu}"] = dict(share=s, model=1 + s * slope_model,
                                                                    sens=1 + s * slope_sens)
    s_star_m, s_star_s = (LINE_M3 - 1) / slope_model, (LINE_M3 - 1) / slope_sens
    breakeven = {f"pi={pi}": dict(extra_share_model=1 - (1 - s_star_m) / (1 - pi),
                                  extra_share_sens=1 - (1 - s_star_s) / (1 - pi)) for pi in PIS}
    breakeven["total_share_model"], breakeven["total_share_sens"] = s_star_m, s_star_s

    # ---- power
    g = gen("rb_pow", M)
    pw_clean = {}
    for cv in CVS:
        pw_clean[f"model|cv={cv}"] = clean_joint_sim(U, C, 1.0, cv, g)
    pw_clean["sens|cv=0.1"] = clean_joint_sim(U, C, scale_sens, 0.10, g)
    e0 = rows["EP0"]
    h2 = delta_sim(e0["n"]["RS_T1"], e0["DSG1"]["RS_T1"], 0.0, g)
    h3 = delta_sim(n_rs01, e1["DSG1"]["RS_T01"], PRIMARY["H3"]["h_P"], g)

    res = {
        "card": "F7.2.19 power (prereg 11)", "master": M, "n_sim": N_SIM, "boot_reps": B, "clusters": NCL,
        "inputs": {p.parent.parent.name + "|" + p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in (F7218, F725, F7210)},
        "units_one_replicate": units,
        "clean_slope": dict(model_U_over_C=slope_model, realized_F7218_by_pi=slopes, flags_F7218_by_pi=n_flags,
                            min_flags_for_sens=MIN_FLAGS_SENS, sens=slope_sens,
                            sens_scale=scale_sens),
        "rows_expected_AS_K0": rows,
        "KR_modelled": kr,
        "structural": struct,
        "twin_M3": twin,
        "clean_M3_expected": clean,
        "break_even": breakeven,
        "primary_points": PRIMARY,
        "power_clean_joint": pw_clean,
        "H2_RS_T1_EP0_delta": h2,
        "H3_RS_T01_R2_delta": h3,
    }
    out = HERE / "results" / "power.json"
    out.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    show = {k: res[k] for k in ("units_one_replicate", "clean_slope", "structural", "twin_M3", "break_even",
                                "power_clean_joint", "H2_RS_T1_EP0_delta", "H3_RS_T01_R2_delta")}
    print(json.dumps(show, indent=1))
    for k in ("DSR1G1|pi=0.05|kappa=0.02", "DSR1G1|pi=0.05|kappa=0.05", "DSR2G1|pi=0.05|nu=0.05",
              "DSR12G1|pi=0.05|kappa=0.02|nu=0.05"):
        print(k, {a: round(b, 4) for a, b in clean[k].items()})
    print(json.dumps({ep: {a: rows[ep][a] for a in ("DS", "DSG1", "DSR1", "DSR2G1|h_P=0.5")} for ep in rows}, indent=1))


if __name__ == "__main__":
    main()
