"""Power and feasibility for card F7.2.10 (soft no-signal flag in the replay), before the freeze.

Reads ONLY two committed aggregate files (no data, no derived file, no per-trial value):
  ../2026-12-24-firewall-real-intent-replay/results/summary.json   (F7.2.9)
  ../2026-12-25-firewall-emg-nosignal/results/summary.json          (F6.2.12)
Writes results/power.json. Run: .venv/Scripts/python.exe -I power.py (from this folder).
Seed: gen("sns_pow", 2026122600) as the pairing prereg generator (sha256 -> SeedSequence).
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
F729 = HERE.parent / "2026-12-24-firewall-real-intent-replay" / "results" / "summary.json"
F6212 = HERE.parent / "2026-12-25-firewall-emg-nosignal" / "results" / "summary.json"
M = 2026122600
N_SIM = 20000
Z = 1.959963984540054


def gen(purpose: str, master: int, key=None) -> np.random.Generator:
    s = f"fidetype.f2.v1|{purpose}|{master}" + ("" if key is None else f"|{key}")
    h = int.from_bytes(hashlib.sha256(s.encode()).digest()[:16], "little")
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(h)))


def cp_upper(k: int, n: int) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(0.975, k + 1, n - k))


def main() -> None:
    a = json.loads(F729.read_text(encoding="utf-8"))
    b = json.loads(F6212.read_text(encoding="utf-8"))
    rs6 = a["RS"]["RS6_gate_fixes"]
    arms = a["scores"]["clean"]["arms"]
    # ---- inputs from the committed aggregates -------------------------------------------------
    called = rs6["counts"]["called_active"]                      # 2,559 called active slots, 5 replicates
    n_active = sum(a["intent_layer"]["counts"][f"q{i}_clean"]["active"] for i in range(5))  # 2,560
    r6_est, r6_se = rs6["H1a"]["est"], rs6["H1a"]["jk_se"]       # D-OP1 / C M3 ratio, F6.2.10 stack
    fv_est, fv_hi = rs6["H1c"]["est"], rs6["H1c"]["hi"]           # false vetoes, F6.2.10 stack
    lostR = b["report_R_blockB_P"]["lost"]
    f_flag = (lostR["by_cause"]["blocked_card_or_implausible"] - rs6["L_by_cause_DOP1"].get("no_call_flag_implausible", 0)
              * 8000 / n_active) / lostR["n_active"]             # share of real active R block-B trials the card flags
    prim_called = sum(a["intent_layer"]["counts"][f"q{i}_clean"]["called_active"] for i in range(5))
    conf_dop1 = arms["D-OP1"]["confirms"] * called / prim_called  # D-OP1 confirms scaled to the F6.2.10 stack
    n_t0, n_t1 = arms["D-OP1"]["T0"]["N"], arms["D-OP1"]["T1"]["N"]
    cov_t0, cov_t1 = arms["D-OP1"]["T0"]["coverage_unattended"], arms["D-OP1"]["T1"]["coverage_unattended"]
    unatt = (n_t0 * cov_t0 + n_t1 * cov_t1) * called / prim_called  # unattended T0/T1 calls, F6.2.10 stack
    # ---- H1b: M3 ratio DS / C10 <= 1.10 --------------------------------------------------------
    g = gen("sns_pow", M, "h1b")
    out_h1b = {}
    k_share = next(r["extra_block_share"] for r in b["pick"]["table"] if r["candidate"] == b["pick"]["choice"]["candidate"])
    for label, f in (("primary", f_flag), ("K_share_M3b", k_share), ("f_x2", 2 * f_flag), ("f_x4", 4 * f_flag)):
        # person heterogeneity of the flag share: Beta with mean f, SD = f (overdispersed)
        sd = f
        k = f * (1 - f) / sd ** 2 - 1
        al, be = f * k, (1 - f) * k
        n_per_v = unatt / 80.0
        ext = np.array([(g.binomial(int(round(n_per_v)), g.beta(al, be, 80))).sum() for _ in range(N_SIM // 10)])
        ratio = r6_est * (1 + ext / conf_dop1)
        se = float(np.sqrt(r6_se ** 2 + (r6_est * ext.std() / conf_dop1) ** 2))
        est = float(ratio.mean())
        out_h1b[label] = dict(flag_share=f, extra_confirms_mean=float(ext.mean()), ratio=est, se=se,
                              power=float(stats.norm.cdf((1.10 - est) / se - Z)))
    # ---- H1c: lost actions DS - D10 <= +0.5 pp -------------------------------------------------
    # Under K0 a confirmed right call is approved. A flagged unattended T1 call skips the ErrP read,
    # so DS loses no false veto there: expected change = -(flagged T1 unattended right calls) x fv.
    t1_unatt = n_t1 * cov_t1 * called / prim_called
    d_lost = -f_flag * t1_unatt * fv_est / n_active
    se_lost = float(np.sqrt(f_flag * t1_unatt * fv_est) / n_active * 2)  # x2 for clustering
    out_h1c = dict(expected_pp=100 * d_lost, se_pp=100 * se_lost,
                   power=float(stats.norm.cdf((0.005 - d_lost) / se_lost - Z)),
                   hard_reference_DH_lost_extra_pp=100 * f_flag)
    # ---- H1d: false vetoes DS <= 10 % -----------------------------------------------------------
    se_fv = (fv_hi - fv_est) / Z
    out_h1d = dict(expected=fv_est, se=se_fv, power=float(stats.norm.cdf((0.10 - fv_est) / se_fv - Z)))
    # ---- H1a: no-signal leak, unattended T0/T1 commits per input, upper <= 0.1 % ---------------
    n_in = 10 * called                                         # 10 tier-A kinds x called active slots
    p_t01 = unatt / called                                     # share of a called input that would go unattended at T0/T1
    qb = b["NS"]["EQB_P"]
    tierA = ("NS1", "NS2", "NS3", "NS4", "NS5", "NS6", "NS7", "NS8", "NS9", "NSr")
    m3a = b["report_candidates"]["M3a"]["NS_calls"]["EQB_P"]
    leak = {
        "F6.2.12_M3b_EQB_P (0 / 456,000; zero-call upper)": cp_upper(sum(qb[k]["calls"] for k in tierA), 10 * 45600),
        "NS12-like (1 / 45,600)": 1 / 45600,
        "M3a-like near miss (64 / 456,000)": sum(m3a[k] for k in tierA) / 456000,
        "10x M3a": 10 * sum(m3a[k] for k in tierA) / 456000,
    }
    g = gen("sns_pow", M, "h1a")
    out_h1a = {"n_inputs": n_in, "share_unattended_if_called_unflagged": p_t01, "zero_count_cp_upper": cp_upper(0, n_in),
               "max_k_passing": int(max(k for k in range(0, 200) if cp_upper(k, n_in) <= 0.001)), "scenarios": {}}
    for lab, r in leak.items():
        # person heterogeneity: Gamma-Poisson with CV 1 across 80 EMG people
        lam = g.gamma(1.0, r * p_t01 * n_in / 80, size=(N_SIM, 80)).sum(1)
        k = g.poisson(lam)
        out_h1a["scenarios"][lab] = dict(rate_per_call=r, expected_k=float(lam.mean()),
                                         power=float(np.mean(k <= out_h1a["max_k_passing"])))
    comp = float(np.prod([out_h1b["primary"]["power"], out_h1c["power"], out_h1d["power"],
                          out_h1a["scenarios"]["NS12-like (1 / 45,600)"]["power"]]))
    res = dict(card="F7.2.10 power (aggregates only)", master=M, inputs_sha256={
        str(F729.relative_to(HERE.parent.parent)).replace("\\", "/"): hashlib.sha256(F729.read_bytes()).hexdigest(),
        str(F6212.relative_to(HERE.parent.parent)).replace("\\", "/"): hashlib.sha256(F6212.read_bytes()).hexdigest()},
        stack=dict(called_active=called, active=n_active, flag_share_real_active=f_flag, d_op1_confirms=conf_dop1,
                   unattended_t0_t1_calls=unatt, rs6_ratio=r6_est, rs6_ratio_se=r6_se),
        H1a=out_h1a, H1b=out_h1b, H1c=out_h1c, H1d=out_h1d, H1_composite_power=comp,
        note="Composite power = product of the part powers (parts treated as independent; at most the weakest part). "
             "Variant (a) has no committed per-person data; its power is not computed. Variant (b) uses the DS values.")
    (HERE / "results" / "power.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(res, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
