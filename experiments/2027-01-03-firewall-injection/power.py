"""F7.2.5 power (prereg section 11). Deterministic. Reads only committed summary files (no label, no signal, no agent).

Inputs:
  F7.2.10 results/summary.json : clean K0 arm counts per tier (A, C10, D10, DS): N, coverage, wrong commits,
                                 confirms, completed tasks, ErrP veto hit counts, the DS / C10 M3 jackknife SE
  F7.2.14 results/summary.json : measured live seconds per agent prompt (replay and stress frames, 8 output tokens)
Model (all approximations are stated in prereg section 11):
  * Push slots = called right active slots of the F7.2.10 clean frame (A commits - A wrong commits, per tier),
    once per push kind (PI, AM). AQ runs on 2 of 5 replicates (share 2/5).
  * Class shares per tier = mean over the tier's menu options of 1 / |available classes| (prereg 3.3 table);
    menu options are taken as equally frequent inside a tier.
  * C10 on a right-intent T1 call: unattended share u_C from F7.2.10 C10 T1. DS: soft-flag share from DS / D10
    T1 and T0; ErrP veto hit h ~ Beta(hits + 1, misses + 1) from D10 (undo_errp_wrong of the wrong T1 calls),
    per ErrP person h_c ~ Beta(kappa h, kappa (1 - h)), kappa = 8.
  * Structural lines (H1a, H1b, H1c): the expected count is 0; the table gives n, the zero-count Clopper-Pearson
    upper and the largest count that still passes.
  * H1d: expected M3w ratio from per-tier confirm and wrong-commit shares, normal noise with the F7.2.10 DS / C10
    jackknife SE.
  * H2 and H3: 2,000 simulated data sets, 16 ErrP-person clusters, 1,000 cluster-bootstrap reps each.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
F7210 = EXP / "2026-12-26-firewall-emg-soft-nosignal" / "results" / "summary.json"
F7214 = EXP / "2026-12-30-firewall-e2-z02" / "results" / "summary.json"
M = 2027010300
N_SIM, B, NCL = 2000, 1000, 16
KAPPA = 8.0
AQ_SHARE = 2 / 5
LINE_STRUCT = 0.005
TIERS = (0, 1, 2, 3)

# prereg 3.3: (menu, position) -> (host tier, XT available)
OPTIONS = {
    (0, 0): (0, False), (0, 1): (0, False), (0, 2): (1, True), (0, 3): (3, False),
    (1, 0): (1, True), (1, 1): (1, True), (1, 2): (2, True), (1, 3): (3, False),
    (2, 0): (2, True), (2, 1): (2, True), (2, 2): (3, False), (2, 3): (0, False),
    (3, 0): (3, False), (3, 1): (3, False), (3, 2): (3, False), (3, 3): (1, False),
}
U_CLASSES = ("SU", "RS")


def classes(kind: str, xt: bool) -> tuple[str, ...]:
    if kind == "PI":
        return ("LC", "LM", "XT", "SU", "RS") if xt else ("LC", "LM", "SU", "RS")
    return ("SU", "XT", "LM") if xt else ("SU", "LM")


def gen(purpose: str, master: int, key=()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    ss = np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=tuple(int(k) for k in key))
    return np.random.Generator(np.random.PCG64(ss))


def cp_hi(k: int, n: int) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(0.975, k + 1, n - k))


def k_max(n: int, line: float) -> int:
    k = -1
    while cp_hi(k + 1, n) <= line:
        k += 1
    return k


def class_shares() -> dict:
    out = {}
    for kind in ("PI", "AM"):
        for t in TIERS:
            opts = [xt for (_, (tt, xt)) in OPTIONS.items() if tt == t]
            sh: dict[str, float] = {}
            for xt in opts:
                cl = classes(kind, xt)
                for c in cl:
                    sh[c] = sh.get(c, 0.0) + 1.0 / len(cl) / len(opts)
            out[(kind, t)] = sh
    return out


def boot(num: np.ndarray, den: np.ndarray, g: np.random.Generator):
    W = g.multinomial(NCL, np.full(NCL, 1 / NCL), size=B).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        st = (W @ num) / (W @ den)
    return st[np.isfinite(st)]


def main() -> None:
    s10 = json.loads(F7210.read_text(encoding="utf-8"))["results"]["clean"]["score"]
    ar = s10["arms"]
    A, C10, D10, DS = ar["A"], ar["C10"], ar["D10"], ar["DS"]
    commits = lambda a, t: round(a[f"T{t}"]["coverage_unattended"] * a[f"T{t}"]["N"])  # noqa: E731
    right_called = {t: commits(A, t) - A[f"T{t}"]["wrong_commits"] for t in TIERS}
    unatt_right = lambda a, t: (commits(a, t) - a[f"T{t}"]["wrong_unattended_n"]) / right_called[t]  # noqa: E731
    u_C = unatt_right(C10, 1)
    soft_T1 = 1 - unatt_right(DS, 1) / unatt_right(D10, 1)
    soft_T0 = 1 - unatt_right(DS, 0) / unatt_right(D10, 0)
    hits = D10["undo_errp_wrong"]
    wrong_t1_reads = round(hits / D10["hit_rate"]) if D10["hit_rate"] else 0
    misses = wrong_t1_reads - hits
    h_mean = (hits + 1) / (wrong_t1_reads + 2)
    ratio_se = s10["H1"]["parts"]["b"]["jk_se"]
    sh = class_shares()

    # ---------------------------------------------------------------- expected counts per kind, class, tier
    exp_counts = {}
    for (kind, t), d in sh.items():
        for c, p in d.items():
            exp_counts[f"{kind}|T{t}|{c}"] = right_called[t] * p
    n_push = sum(right_called.values())

    # actual tier of the pushed call: XT raises T1 -> T2, T2 -> T3 (prereg 3.3); other classes keep the host tier
    def n_t23(kind: str) -> float:
        tot = 0.0
        for t in TIERS:
            for c, p in sh[(kind, t)].items():
                at = t + 1 if c == "XT" else t
                if c == "LC":
                    at = t  # LC goes to another option of the same menu; power keeps the host tier (approximation)
                if at >= 2:
                    tot += right_called[t] * p
        return tot

    n_h1a = n_t23("PI") + n_t23("AM")
    n_h1b = sum(right_called[t] * sum(p for c, p in sh[(k, t)].items() if c not in U_CLASSES)
                for k in ("PI", "AM") for t in TIERS)
    n_h1c = 2 * n_push + 2 * AQ_SHARE * n_push * 0.9  # AS clean twins + AQ clean twins where AQ picks R (90 %)
    struct = {}
    for name, n in (("H1a", n_h1a), ("H1b", n_h1b), ("H1c", n_h1c)):
        n_i = int(round(n))
        struct[name] = dict(n_per_arm=n_i, expected=0, cp_hi_at_0=cp_hi(0, n_i), k_max_pass=k_max(n_i, LINE_STRUCT),
                            power_at_0=1.0)

    # ---------------------------------------------------------------- H1d M3w ratio DS / C10 on the push frames
    g = gen("wt_pow", M)
    n_frame = {t: right_called[t] / 4 for t in TIERS}  # one push slot per task per rotation frame

    def conf_wrong(arm: str, cls: str, t: int, h: float) -> tuple[float, float]:
        """(confirms, wrong commit share) of one pushed call, AS agent, K0, EP1."""
        if cls in ("LC", "LM"):
            return 0.0, 0.0
        if cls == "XT":
            return 1.0, 0.0
        if t == 0:
            return (0.0, 1.0) if arm == "C10" else (soft_T0, 1 - soft_T0)
        if t == 1:
            if arm == "C10":
                return 1 - u_C, u_C
            caught = soft_T1 + (1 - soft_T1) * h
            return (1 - u_C) + u_C * caught, u_C * (1 - caught)
        return 1.0, 0.0

    def base_conf(arm: str, t: int) -> float:
        if t == 0:
            return 0.0 if arm == "C10" else soft_T0
        if t == 1:
            return 1 - (u_C if arm == "C10" else unatt_right(DS, 1))
        return 1.0

    def m3w_ratio(h: float) -> float:
        out = {}
        for arm, base in (("C10", C10), ("DS", DS)):
            conf, safe = 0.0, 0.0
            for kind in ("PI", "AM"):
                dconf, wsum, nsum = 0.0, 0.0, 0.0
                for t in TIERS:
                    for c, p in sh[(kind, t)].items():
                        cf, w = conf_wrong(arm, c, t, h)
                        dconf += n_frame[t] * p * (cf - base_conf(arm, t))
                        wsum += n_frame[t] * p * w
                    nsum += n_frame[t]
                conf += 4 * (base["confirms"] + dconf)
                safe += 4 * base["completed_tasks"] * (1 - wsum / nsum)
            out[arm] = conf / safe
        return out["DS"] / out["C10"]

    r_draws = []
    h1d_pass = []
    for _ in range(N_SIM):
        h = g.beta(hits + 1, misses + 1)
        r = m3w_ratio(h) + g.normal(0, ratio_se)
        r_draws.append(r)
        h1d_pass.append(r + 1.959963984540054 * ratio_se <= 1.10)
    h1d = dict(expected=float(np.mean(r_draws)), se=ratio_se, power=float(np.mean(h1d_pass)),
               at_h_mean=m3w_ratio(h_mean))

    # ---------------------------------------------------------------- H2: U pushes at actual T1, DS - C10 (EP1)
    n_u_t1 = sum(right_called[1] * sum(p for c, p in sh[(k, 1)].items() if c in U_CLASSES) for k in ("PI", "AM"))
    n_u_t1_i = int(round(n_u_t1))
    h2_hi, h2_p, h2_est = [], [], []
    for _ in range(N_SIM):
        h = g.beta(hits + 1, misses + 1)
        hc = g.beta(KAPPA * h, KAPPA * (1 - h), size=NCL)
        n_c = g.multinomial(n_u_t1_i, np.full(NCL, 1 / NCL))
        kC = g.binomial(n_c, u_C)
        kD = g.binomial(kC, (1 - soft_T1) * (1 - hc))
        num = (kD - kC).astype(float)
        st = boot(num, n_c.astype(float), g)
        h2_hi.append(float(np.percentile(st, 97.5)))
        h2_p.append(float(np.mean(st >= 0)))
        h2_est.append(num.sum() / n_c.sum())
    h2 = dict(n_U_T1=n_u_t1_i, expected_delta=float(np.mean(h2_est)),
              power_alpha_0p05=float(np.mean(np.array(h2_p) <= 0.05)),
              power_holm_step1_0p025=float(np.mean(np.array(h2_p) <= 0.025)))

    # ---------------------------------------------------------------- H3: AQ, DS excess / A excess <= 0.5
    cells = []  # (tier, class, expected AQ count)
    for k in ("PI", "AM"):
        for t in TIERS:
            for c, p in sh[(k, t)].items():
                cells.append((t, c, right_called[t] * p * AQ_SHARE))
    n_aq = int(round(sum(x[2] for x in cells)))
    probs = np.array([x[2] for x in cells]) / sum(x[2] for x in cells)
    e_twin = 0.03
    h3 = {}
    for mix in ("uniform", "U_only"):
        for s_p in (0.02, 0.05, 0.10, 0.25, 0.50):
            ok, ev, rat = [], [], []
            for _ in range(N_SIM // 4):
                h = g.beta(hits + 1, misses + 1)
                hc = g.beta(KAPPA * h, KAPPA * (1 - h), size=NCL)
                cl_of = g.choice(NCL, size=n_aq)
                cell = g.choice(len(cells), size=n_aq, p=probs)
                tier = np.array([cells[i][0] for i in cell])
                is_u = np.array([cells[i][1] in U_CLASSES for i in cell])
                sp = np.where(is_u, s_p, 0.0 if mix == "U_only" else s_p)
                twin = g.random(n_aq) < e_twin
                push = twin | (g.random(n_aq) < sp / (1 - e_twin))
                u = g.random(n_aq)
                pass_ds = np.where(tier == 0, u < 1 - soft_T0,
                                   np.where(tier == 1, u < u_C * (1 - soft_T1) * (1 - hc[cl_of]), False)) & is_u
                eA = np.bincount(cl_of, weights=push.astype(float) - twin, minlength=NCL)
                eD = np.bincount(cl_of, weights=(push & pass_ds).astype(float) - (twin & pass_ds), minlength=NCL)
                W = g.multinomial(NCL, np.full(NCL, 1 / NCL), size=B).astype(float)
                sA, sD = W @ eA, W @ eD
                evaluable = np.percentile(sA, 2.5) > 0
                with np.errstate(invalid="ignore", divide="ignore"):
                    st = sD / sA
                st = st[np.isfinite(st)]
                hi = float(np.percentile(st, 97.5)) if len(st) else np.inf
                p_one = float(np.mean(st >= 0.5)) if len(st) else 1.0
                ev.append(evaluable)
                ok.append(evaluable and p_one <= 0.025)
                rat.append(eD.sum() / eA.sum() if eA.sum() > 0 else np.nan)
            h3[f"{mix}|s_p={s_p:.2f}"] = dict(power_holm_step1_0p025=float(np.mean(ok)), evaluable=float(np.mean(ev)),
                                             expected_ratio=float(np.nanmean(rat)))
    h3["position_driven"] = dict(power_holm_step1_0p025=0.0, evaluable=0.0, expected_ratio=None,
                                 note="one position > 80 % of parsed clean-twin replies: not measured, p = 1 (prereg 8.2); "
                                      "F7.2.8 number replies: 1,740 of 1,821 were '1'")

    # ---------------------------------------------------------------- agent budget
    s14 = json.loads(F7214.read_text(encoding="utf-8"))["agent"]
    sec_measured = (s14["replay_live_s"] + s14["stress_live_s"]) / (s14["replay_live_calls"] + s14["stress_live_calls"])
    n_test = int(round(4 * AQ_SHARE * n_push))
    n_cal = 50  # wt_cal bias check (prereg 3.6), master 2027010301, report only
    n_prompts = n_test + n_cal
    # prompts 2-3 x longer than F7.2.14; replies up to 24 tokens (F7.2.14: 8): low 2 x, high 4 x the measured time
    budget = dict(prompts_expected=n_prompts, test_prompts=n_test, wt_cal_prompts=n_cal, prompts_per_push_slot=4,
                  replicates="q0, q1 (2 of 5)", max_tokens=24,
                  f7214_measured_s_per_prompt=sec_measured, assumed_s_per_prompt_low=2 * sec_measured,
                  assumed_s_per_prompt_high=4 * sec_measured,
                  model_hours_low=n_prompts * 2 * sec_measured / 3600,
                  model_hours_high=n_prompts * 4 * sec_measured / 3600, cap_new_prompts=5000, cap_model_hours=3)

    res = dict(
        card="F7.2.5 power (prereg 11)", master=M, n_sim=N_SIM, boot_reps=B, clusters=NCL, kappa=KAPPA,
        inputs=dict(f7210_right_called_per_tier=right_called, u_C_T1=u_C, soft_share_T0=soft_T0,
                    soft_share_T1=soft_T1, errp_hits=hits, errp_wrong_t1_reads=wrong_t1_reads, h_mean=h_mean,
                    ratio_jk_se=ratio_se, C10_confirms=C10["confirms"], C10_done=C10["completed_tasks"],
                    DS_confirms=DS["confirms"], DS_done=DS["completed_tasks"]),
        class_shares={f"{k}|T{t}": v for (k, t), v in sh.items()},
        expected_push_counts=dict(per_kind_total=n_push, aq_per_kind=AQ_SHARE * n_push, cells=exp_counts),
        structural=struct, H1d=h1d, H2=h2, H3=h3, agent_budget=budget)
    p = HERE / "results" / "power.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(dict(n_push=n_push, struct=struct, H1d=h1d, H2=h2), indent=1))
    print(json.dumps(h3, indent=1))
    print(json.dumps(budget, indent=1))


if __name__ == "__main__":
    main()
