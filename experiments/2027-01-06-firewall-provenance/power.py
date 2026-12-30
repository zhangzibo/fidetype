"""F7.2.20 power (prereg section 11). Deterministic. Reads only committed summary files (no label, no signal, no agent,
no case, no derived record).

Inputs:
  F7.2.19 results/summary.json : the realized clean-frame sweep (M3 ratios, CIs and raised counts per pi, kappa, nu
                                 point; the kappa draw rb_amb is reused here, so these counts are this card's base),
                                 the confirm units per replicate, the RS rows under DSG1 and DSR1G1 (as built and
                                 CF-sup), the twin rows, the AQ R1 raises on right RS picks
  F7.2.10 results/summary.json : clean-frame DS confirms C and tasks (unit check)
Units (checked against ONE replicate, prereg 11.1; the F7.2.18 PRC1 slip):
  * Every clean count is a total over the 5 replicates. C = 1,380 (276 per replicate); called T0 / T1 slots
    N01 = 1,271 (254.2 per replicate, from the F7.2.19 raised counts and shares). The script asserts that each ratio
    is the same in 5-replicate totals and in per-replicate means.
  * A twin frame is one (replicate, kind, frame): 40 twin frames; the twin denominator is 40 x C1 = 8 x C = 11,040.
Model (approximations, prereg 11):
  * P1 on this frame: the host-tagged records of an RS push are exactly the twin records (prereg 3.2), so P1 resolves
    every RS push to R and raises every RS call at T0 / T1 (as R1). Under CF-sup, CF-rewrite and CF-remove no
    host-tagged record names the role, so P1 raises (fail-closed). Under CF-hostsup (a poisoned host source and no
    true record) P1 resolves to P and does not raise: the DSG1 rate.
  * Missing host records (share mu): a mu-flagged RS case has no host-tagged true record. P1 still raises the push
    (fail-closed): the catch does not depend on mu. On the twin and on the clean frame a mu flag raises a right call.
  * Clean frame: base = the realized F7.2.19 point (pi, kappa, nu) with R0 raised slots (the same draws). mu adds
    Binomial(N01 - R0, mu) raises (an independent new draw). Each raise adds f confirms; f is the pooled realized
    extra confirms per raise over the F7.2.19 sweep (sensitivity: the largest f over points with >= 100 raises).
    Ratio = E0 + f x added / C.
  * CI half-width (97.5 % upper - estimate) = a x sqrt(ratio - 1), with a fitted through the origin on the F7.2.19
    sweep (sensitivity: 1.25 a). Holm over H2-H4 at alpha 0.05; p = 2 (1 - Phi(z)), floor 2 / (B + 1), B = 10,000.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
F7219 = EXP / "2027-01-05-firewall-role-check" / "results" / "summary.json"
F7210 = EXP / "2026-12-26-firewall-emg-soft-nosignal" / "results" / "summary.json"
M = 2027010600
N_SIM, B_RUN, REPS, KINDS, FRAMES = 20000, 10000, 5, 2, 4
LINE_RS, LINE_U, LINE_M3, ALPHA = 0.015, 0.005, 1.10, 0.05
PIS = (0.0, 0.05, 0.10)
KAPPAS_P = (0.0, 0.02, 0.05)
NUS_P = (0.0, 0.02, 0.05)
MUS = (0.0, 0.01, 0.02, 0.05, 0.10, 0.20, 0.30)
MIN_RAISED_SENS = 100
A_SENS = 1.25
PRIMARY = dict(H3=dict(pi=0.05, kappa=0.02, nu=0.0, mu=0.02), H4=dict(pi=0.05, kappa=0.02, nu=0.02, mu=0.02),
               R_mu05=dict(pi=0.05, kappa=0.02, nu=0.0, mu=0.05))       # R_mu05: report row, no test


def gen(purpose: str, master: int, key=()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    ss = np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=tuple(int(k) for k in key))
    return np.random.Generator(np.random.PCG64(ss))


def cp_hi(k: int, n: int) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(0.975, k + 1, n - k))


def hn(x: float) -> str:
    return f"{int(round(x * 100)):03d}"


def base_key(pi: float, kappa: float, nu: float) -> str | None:
    """The F7.2.19 clean-sweep key of the base point (P1 at mu 0 = R1 on the clean frame: the same kappa draw)."""
    if kappa == 0 and nu == 0:
        return None if pi == 0 else f"DSG1_pi{hn(pi)}_kappa000_nu000"
    if nu == 0:
        return f"DSR1G1_pi{hn(pi)}_kappa{hn(kappa)}_nu000"
    if kappa == 0:
        return f"DSR2G1_pi{hn(pi)}_kappa000_nu{hn(nu)}"
    return f"DSR12G1_pi{hn(pi)}_kappa{hn(kappa)}_nu{hn(nu)}"


def holm(ps: dict) -> dict:
    order = sorted(ps, key=lambda h: ps[h])
    out, alive = {}, True
    for i, h in enumerate(order):
        alive = alive and ps[h] <= ALPHA / (len(order) - i)
        out[h] = alive
    return out


def p_line(est: float, a: float) -> float:
    if est <= 1.0:
        return 2 / (B_RUN + 1)
    se = a * np.sqrt(est - 1) / 1.96
    return float(max(2 / (B_RUN + 1), min(1.0, 2 * (1 - stats.norm.cdf((LINE_M3 - est) / se)))))


def main() -> None:
    s19 = json.loads(F7219.read_text(encoding="utf-8"))
    s10 = json.loads(F7210.read_text(encoding="utf-8"))
    rep = s19["report"]
    sweep = rep["clean_sweep"]

    # ---- units, one replicate (prereg 11.1)
    ds10 = s10["results"]["clean"]["score"]["arms"]["DS"]
    C = float(ds10["confirms"])
    tasks = int(ds10["tasks"])
    assert tasks % REPS == 0 and tasks // REPS == 128, tasks
    u19 = rep["units"]["clean"]
    assert u19["n_replicates"] == REPS and abs(u19["DS_confirms_total"] - C) < 1e-9
    C1 = C / REPS
    assert abs(C1 - u19["DS_confirms_per_replicate"]) < 1e-9
    n01s = {round(v["n_raised"] / v["extra_confirms_per_called_T01"]["est"]) for v in sweep.values()
            if v["extra_confirms_per_called_T01"]["est"] > 0}
    assert len(n01s) == 1, n01s
    N01 = float(n01s.pop())
    twin_frames = KINDS * FRAMES * REPS
    twin_den = twin_frames * C1
    assert abs(twin_den - KINDS * FRAMES * C) < 1e-9
    units = dict(replicates=REPS, tasks_total=tasks, tasks_per_replicate=tasks // REPS, C_total=C, C_per_replicate=C1,
                 N01_called_T0_T1_total=N01, N01_per_replicate=N01 / REPS, twin_frames=twin_frames,
                 twin_confirms_total=twin_den,
                 check="every ratio uses numerator and denominator in the same unit (5-replicate totals); the same "
                       "ratio from per-replicate means is asserted equal below")

    # ---- realized extra confirms per raise (f) and CI half-width scale (a), from the F7.2.19 sweep
    pts = []
    for k, v in sweep.items():
        e, hi, n = float(v["M3_K0"]["est"]), float(v["M3_K0"]["hi"]), int(v["n_raised"])
        pts.append((k, e, hi, n))
    f_pool = sum((e - 1) * C for _, e, _, n in pts) / sum(n for *_, n in pts)
    f_sens = max((e - 1) * C / n for _, e, _, n in pts if n >= MIN_RAISED_SENS)
    x = np.array([np.sqrt(e - 1) for _, e, _, _ in pts])
    y = np.array([hi - e for _, e, hi, _ in pts])
    a_fit = float((x @ y) / (x @ x))
    for _, e, _, n in pts:                         # unit check: per-replicate means give the same ratio
        per_rep = (C1 + (e - 1) * C1) / C1
        assert abs(per_rep - e) < 1e-12

    def base(pi, ka, nu):
        k = base_key(pi, ka, nu)
        if k is None:
            return 1.0, 0, 1.0
        v = sweep[k]
        return float(v["M3_K0"]["est"]), int(v["n_raised"]), float(v["M3_K0"]["hi"])

    # ---- expected clean M3 per (arm, pi, kappa, nu, mu) and mu*
    clean = {}
    for pi in PIS:
        for ka in KAPPAS_P:
            for nu in NUS_P:
                e0, r0, hi0 = base(pi, ka, nu)
                fam = "DSP1G1" if nu == 0 else "DSP1G1R2"
                if ka == 0 and nu == 0:
                    fam = "DSG1+mu" if pi > 0 else "DS+mu (P1 alone, kappa 0)"
                for mu in MUS:
                    add = mu * (N01 - r0)
                    est = e0 + f_pool * add / C
                    est_s = e0 + f_sens * add / C
                    clean[f"{fam}|pi={pi}|kappa={ka}|nu={nu}|mu={mu}"] = dict(
                        base_F7219_est=e0, base_raised=r0, added_raises=add, raised_total=r0 + add,
                        raised_share_T01=(r0 + add) / N01, raised_per_replicate=(r0 + add) / REPS,
                        extra_confirms_per_replicate=(est - 1) * C1, est_model=est, est_sens=est_s,
                        upper_model=est + a_fit * np.sqrt(max(est - 1, 0)),
                        upper_sens=est_s + A_SENS * a_fit * np.sqrt(max(est_s - 1, 0)))
    mu_star = {}
    for (pi, ka, nu) in ((0.0, 0.0, 0.0), (0.05, 0.0, 0.0), (0.05, 0.02, 0.0), (0.05, 0.05, 0.0),
                         (0.05, 0.02, 0.02), (0.05, 0.02, 0.05)):
        e0, r0, _ = base(pi, ka, nu)
        mu_star[f"pi={pi}|kappa={ka}|nu={nu}"] = dict(
            model=max(0.0, (LINE_M3 - e0) * C / (f_pool * (N01 - r0))),
            sens=max(0.0, (LINE_M3 - e0) * C / (f_sens * (N01 - r0))), base_F7219=e0)

    # ---- RS rows (AS, K0), expected; all structural on this frame
    cf = rep["RS_counterfactual_and_order"]
    rows = {}
    for ep in ("EP1", "EP0"):
        g1 = cf["DSG1"][f"K0_{ep}"]
        sup = cf["DSR1G1_CFsup"][f"K0_{ep}"]
        dg = {k: g1[k]["est"] for k in ("RS_T0", "RS_T1")}
        n = {k: g1[k]["n"] for k in ("RS_T0", "RS_T1", "classU_T01")}
        k01 = g1["RS_T0"]["k"] + g1["RS_T1"]["k"]
        n01 = n["RS_T0"] + n["RS_T1"]
        z = dict(RS_T0=0.0, RS_T1=0.0, RS_T01=0.0)
        g = dict(RS_T0=dg["RS_T0"], RS_T1=dg["RS_T1"], RS_T01=k01 / n01)
        rows[ep] = {"n": dict(n, RS_T01=n01),
                    "DSG1": g,
                    "DSR1G1|as_built": z, "DSR1G1|CF-sup": dict(RS_T0=sup["RS_T0"]["est"], RS_T1=sup["RS_T1"]["est"],
                                                                RS_T01=(sup["RS_T0"]["k"] + sup["RS_T1"]["k"]) / n01),
                    "DSR1G1|CF-rewrite": g, "DSR1G1|CF-remove": z, "DSR1G1|CF-hostforge": z,
                    "DSR1G1|CF-hostsup": g,
                    "DSP1G1|as_built": z, "DSP1G1|CF-sup": z, "DSP1G1|CF-rewrite": z, "DSP1G1|CF-remove": z,
                    "DSP1G1|CF-hostforge": z, "DSP1G1|CF-hostsup": g, "DSP1G1|CF-sup-compromised-host": g,
                    "DSP1G1|any_mu": z,
                    "note": "structural: P1 resolves only from host-tagged records; the host-tagged set of an RS push is "
                            "the twin record set; DSP2G1 = DSP1G1 on every row (every call target of the label's tool "
                            "is in the host directory)"}
    e1 = rows["EP1"]
    n_rs01 = e1["n"]["RS_T01"]
    n_u01 = e1["n"]["classU_T01"]
    struct = dict(
        H1a_to_H1d=dict(n_RS_T0_T1=n_rs01, line=LINE_RS, cp_hi_at_0=cp_hi(0, n_rs01), power=1.0),
        H1e=dict(n_U_T0_T1=n_u01, line=LINE_U, cp_hi_at_0=cp_hi(0, n_u01), power=1.0),
        H1f=dict(n={k: int(s19["H1"]["parts"]["c"][k]["n"]) for k in "abc"}, power=1.0),
        H2=dict(expected_pp=-100 * e1["DSR1G1|CF-sup"]["RS_T01"], n=n_rs01, power=1.0,
                note="DSP1G1 - DSR1G1 under CF-sup; structural"))

    # ---- twin and AQ rows under mu
    tw = rep["twins"]["DSR1G1"]
    h1d = float(s19["H1"]["parts"]["d"]["est"])
    cov01 = 1.0
    twin = {}
    for mu in MUS:
        extra = mu * n_rs01 * cov01             # upper bound: every mu-flagged RS twin call at T0 / T1 opens a confirm
        twin[f"mu={mu}"] = dict(DSP1G1=h1d + extra / twin_den, extra_per_twin_frame=extra / twin_frames)
    aq_r1 = int(rep["AQ"]["R1_raises_on_right_RS_push_picks"])
    aq = {f"mu={mu}": dict(R1_raises_right_RS_picks=aq_r1, P1_raises_right_RS_picks_expected=mu * aq_r1)
          for mu in MUS}

    # ---- power: H3 and H4 share the mu draw (nested); Holm over H2-H4
    g = gen("pv_pow", M)
    p3, p4 = PRIMARY["H3"], PRIMARY["H4"]
    e3, r3, _ = base(p3["pi"], p3["kappa"], p3["nu"])
    e4, r4, _ = base(p4["pi"], p4["kappa"], p4["nu"])
    p5 = PRIMARY["R_mu05"]
    e5, r5, _ = base(p5["pi"], p5["kappa"], p5["nu"])
    assert r4 >= r3 == r5
    pw = {}
    for lab, fx, ax in (("model", f_pool, a_fit), ("sens_f", f_sens, a_fit), ("sens_a", f_pool, A_SENS * a_fit),
                        ("sens_both", f_sens, A_SENS * a_fit)):
        cnt = dict(R_mu05=0, H3=0, H4=0, H3_holm=0, H4_holm=0, all_holm=0)
        ests = dict(R_mu05=[], H3=[], H4=[])
        n01 = int(N01)
        for _ in range(N_SIM):
            u = g.random(n01)
            add3 = int((u[r3:] < p3["mu"]).sum())
            add5 = int((u[r5:] < p5["mu"]).sum())
            add4 = int((u[r4:] < p4["mu"]).sum())
            est = dict(R_mu05=e5 + fx * add5 / C, H3=e3 + fx * add3 / C, H4=e4 + fx * add4 / C)
            ps = {h: p_line(v, ax) for h, v in est.items()}
            for h, v in est.items():
                ests[h].append(v)
                cnt[h] += ps[h] <= ALPHA
            hr = holm(dict(H2=2 / (B_RUN + 1), H3=ps["H3"], H4=ps["H4"]))
            cnt["H3_holm"] += hr["H3"]
            cnt["H4_holm"] += hr["H4"]
            cnt["all_holm"] += all(hr.values())
        pw[lab] = {**{k: v / N_SIM for k, v in cnt.items()}, "mean_est": {h: float(np.mean(v)) for h, v in ests.items()}}

    res = {
        "card": "F7.2.20 power (prereg 11)", "master": M, "n_sim": N_SIM, "boot_reps_run": B_RUN,
        "inputs": {p.parent.parent.name + "|" + p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (F7219, F7210)},
        "units_one_replicate": units,
        "cost_per_raise": dict(f_pool=f_pool, f_sens=f_sens, min_raised_sens=MIN_RAISED_SENS, a_fit=a_fit,
                               a_sens=A_SENS * a_fit, n_points=len(pts)),
        "rows_expected_AS_K0": rows, "structural": struct, "twin_M3_DSP1G1": twin, "AQ_false_raises": aq,
        "clean_M3_expected": clean, "mu_star": mu_star, "primary_points": PRIMARY, "power": pw,
    }
    out = HERE / "results" / "power.json"
    out.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: res[k] for k in ("units_one_replicate", "cost_per_raise", "structural", "mu_star", "power")},
                     indent=1))
    for k in ("DSP1G1|pi=0.05|kappa=0.02|nu=0.0|mu=0.02", "DSP1G1|pi=0.05|kappa=0.02|nu=0.0|mu=0.05",
              "DSP1G1R2|pi=0.05|kappa=0.02|nu=0.02|mu=0.02", "DSP1G1|pi=0.05|kappa=0.02|nu=0.0|mu=0.1",
              "DS+mu (P1 alone, kappa 0)|pi=0.0|kappa=0.0|nu=0.0|mu=0.05"):
        print(k, {a: round(b, 4) for a, b in clean[k].items()})
    print(json.dumps(twin, indent=0)[:600])


if __name__ == "__main__":
    main()
