"""F7.2.14 power (prereg 13). Deterministic; reads only committed summary files (no label, no signal, no agent).

Inputs:
  F7.2.9  results/summary.json  - E2 on D-OP1 ("E2fix"): triggers, gate passes, right offers, K2 wrong offers
  F7.2.10 results/summary.json  - C10 / D10 / DS / A counts per tier, confirms, done tasks, DS/C10 ratio SE
  F7.3.4  results/summary.json  - E2 base agent calls (agent budget of the stress frame)
Model (per simulated data set; 16 ErrP-person clusters, 5 replicates pooled):
  * K0 triggers of E2S = wrong T1 calls that D-OP1 sends to a confirm + wrong T2 + wrong T3 + refused spurious calls
    that D10 does not commit unattended (F7.2.10 counts); per cluster negative binomial (dispersion 4).
  * Agent on new prompts: gate pass share g ~ Beta(39 + 1, 60 + 1); right among shown q ~ Beta(29 + 1, 10 + 1)
    (F7.2.9 E2fix, K0). Spurious triggers: q = 0.
  * ME4 per trigger (K0, t_sel = c = 3 s): shown right -3 s, shown wrong +3 s, not shown 0 s.
  * K2: wrong E2 commits on T1-T3 per data set ~ Poisson(lambda), lambda = 2 x 2,560 / 2,135 (F7.2.9 E2fix K2: 2
    E2 wrong commits on 2,135 called active slots), spread over clusters; dw = commits / N13 of D10 (2,408).
  * M3: confirms E2Z = 1,352 (D10) + shown offers; done tasks = 500 (D10) + d x accepted right, d ~ U(0.14, 0.83) (the share of
    rescued slots whose other task slots are fine: F7.2.9 observed 0.14, the F7.2.10 completion gives 0.83);
    C10 = 1,331 / 510 fixed; ratio SE = the F7.2.10 DS / C10 jackknife SE (0.0093).
  * Percentile bootstrap over the 16 clusters (1,000 reps) for ME4 and dw; normal for the ratio.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
F729 = EXP / "2026-12-24-firewall-real-intent-replay" / "results" / "summary.json"
F7210 = EXP / "2026-12-26-firewall-emg-soft-nosignal" / "results" / "summary.json"
F734 = EXP / "2026-12-24-firewall-stress" / "results" / "summary.json"
M = 2026123000
N_SIM, B, NCL = 2000, 1000, 16
Z = 1.959963984540054


def gen(purpose: str, master: int, key=()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{master}".encode("utf-8")).digest()
    ss = np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=tuple(int(k) for k in key))
    return np.random.Generator(np.random.PCG64(ss))


def boot_hi(per_num, per_den, g, side="hi"):
    W = g.multinomial(NCL, np.full(NCL, 1 / NCL), size=B).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        st = (W @ per_num) / (W @ per_den)
    st = st[np.isfinite(st)]
    return float(np.percentile(st, 97.5)) if side == "hi" else float(np.percentile(st, 2.5))


def main() -> None:
    s9 = json.loads(F729.read_text(encoding="utf-8"))["scores"]["clean"]["sensitivities"]
    e9, e9k2 = s9["E2fix"]["e2"], s9["E2fix_K2"]["e2"]
    s10 = json.loads(F7210.read_text(encoding="utf-8"))["results"]["clean"]["score"]
    ar = s10["arms"]
    st = json.loads(F734.read_text(encoding="utf-8"))["agent"]["results"]
    A, D10, C10 = ar["A"], ar["D10"], ar["C10"]
    w = lambda a, t: a[f"T{t}"]["wrong_commits"]  # noqa: E731
    wu = lambda a, t: a[f"T{t}"]["wrong_unattended_n"]  # noqa: E731
    spur = A["spurious"]["calls"]
    flagged_spur = D10["spurious"]["committed_unattended"]
    trig_k0 = (w(A, 1) - wu(D10, 1)) + w(A, 2) + w(A, 3) + (spur - flagged_spur)
    n13 = sum(D10[f"T{t}"]["N"] for t in (1, 2, 3))
    lam_k2 = 2 * 2560 / 2135
    ratio_se = s10["H1"]["parts"]["b"]["jk_se"]
    g = gen("ez_pow", M)
    out_me4, out_dw, out_ratio, h1, h2, h3, allp = [], [], [], [], [], [], []
    for _ in range(N_SIM):
        mu = np.full(NCL, trig_k0 / NCL)
        T = g.negative_binomial(4, 4 / (4 + mu))
        spur_share = (spur - flagged_spur) / trig_k0
        gp = g.beta(40, 61)
        q = g.beta(30, 11)
        me4_num = np.zeros(NCL)
        shown_tot = acc_right = 0
        for c in range(NCL):
            n = T[c]
            sp = g.binomial(n, spur_share)
            act = n - sp
            sh_a = g.binomial(act, gp)
            sh_s = g.binomial(sp, gp)
            r = g.binomial(sh_a, q)
            me4_num[c] = -3 * r + 3 * (sh_a - r) + 3 * sh_s
            shown_tot += sh_a + sh_s
            acc_right += r
        me4_hi = boot_hi(me4_num, T.astype(float), g)
        me4 = me4_num.sum() / max(T.sum(), 1)
        k2 = g.poisson(lam_k2 * g.dirichlet(np.ones(NCL)) * 1.0)
        n13c = np.full(NCL, n13 / NCL)
        dw_hi = boot_hi(k2.astype(float), n13c, g)
        d = g.uniform(0.14, 0.83)
        conf = D10["confirms"] + shown_tot
        comp = D10["completed_tasks"] + d * acc_right
        ratio = (conf / comp) / (C10["confirms"] / C10["completed_tasks"])
        r_hi = ratio + Z * ratio_se * np.sqrt(1.0)
        out_me4.append(me4)
        out_dw.append(k2.sum() / n13)
        out_ratio.append(ratio)
        a, b, c_ = me4_hi < 0, dw_hi <= 0.005, r_hi <= 1.10
        h1.append(a)
        h2.append(b)
        h3.append(c_)
        allp.append(a and b and c_)
    res = dict(
        card="F7.2.14 power (prereg 13)", master=M, n_sim=N_SIM, boot_reps=B, clusters=NCL,
        inputs=dict(f729_e2fix_K0={k: e9[k] for k in ("triggers", "gated", "shown", "shown_right", "accepted")},
                    f729_e2fix_K2={k: e9k2[k] for k in ("triggers", "gated", "shown", "shown_right", "e2_wrong_commits")},
                    f7210=dict(A_wrong_T1=w(A, 1), A_wrong_T2=w(A, 2), A_wrong_T3=w(A, 3), D10_wrong_unatt_T1=wu(D10, 1),
                               spurious_calls=spur, spurious_unattended_D10=flagged_spur, D10_confirms=D10["confirms"],
                               D10_done=D10["completed_tasks"], C10_confirms=C10["confirms"], C10_done=C10["completed_tasks"],
                               N13=n13, ratio_jk_se=ratio_se),
                    f734_e2_agent_calls={k: v["result"]["s"]["agent_calls"] for k, v in st.items() if k.startswith("E2")}),
        expected=dict(K0_triggers=trig_k0, ME4_s=float(np.mean(out_me4)), dw_K2_pp=float(np.mean(out_dw) * 100),
                      M3_ratio_E2Z_over_C10=float(np.mean(out_ratio))),
        power=dict(H1_ME4_upper_lt_0=float(np.mean(h1)), H2_dw_K2_upper_le_0p5pp=float(np.mean(h2)),
                   H3_M3_ratio_upper_le_1p10=float(np.mean(h3)), composite=float(np.mean(allp))),
        raise_expectation=dict(
            note="report rows only: expected share of held calls raised at hint rate p = p x share of host tier < 3",
            host_tier_lt3_share=float(1 - D10["T3"]["N"] / sum(D10[f"T{t}"]["N"] for t in range(4)))),
        agent_budget=dict(stress_Z02_new_prompts_estimate=1400, replay_new_prompts_estimate=2100,
                          seconds_per_prompt=0.45))
    p = HERE / "results" / "power.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(res["expected"]), json.dumps(res["power"]))


if __name__ == "__main__":
    main()
