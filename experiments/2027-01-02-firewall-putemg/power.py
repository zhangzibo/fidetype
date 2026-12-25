"""F7.2.17 power (prereg 10), from committed aggregates and the structure counts only:
- F7.2.15 summary.json: R1 and R2(k=4) rows on held-back half B (GRABMyoFlow, across sessions; EMG-person bootstrap,
  10 clusters, about 595 T1 slots) and their M3 (H1b) rows;
- F7.2.16 summary.json: the within-session cross-fit rows on fresh EMG-EPN-107 people (Myo 38 and G-Force 67 clusters);
- F7.2.13 summary.json: the within-session called share at T1 (row W), for the expected calibration counts;
- results/structure.json of this card (44 people; repetitions per trajectory; no signal value).
No EMG value of putEMG is read. Normal approximations; the seed (p17_pow) is used only for the Monte Carlo check of the
intersection-union power. Our own code, Apache-2.0.

Run from the repo root:  .venv/Scripts/python.exe -I experiments/2027-01-02-firewall-putemg/power.py
"""
from __future__ import annotations

import hashlib
import json
from math import erf, sqrt
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
M = 2027010200
F713 = EXP / "2026-12-29-firewall-heldout-cause" / "results" / "summary.json"
F715 = EXP / "2026-12-31-firewall-recalibration" / "results" / "summary.json"
F716 = EXP / "2027-01-01-firewall-epn107" / "results" / "summary.json"
STRUCT = HERE / "results" / "structure.json"
ALPHA_T1 = 0.05
N_V, N_REP = 16, 5
TEST_PLAN = (6, 24)           # per v: 6 tasks x (4 active + 1 no-action) (prereg 4.1)
CAL_R1 = (5, 20)              # R1 cross-fit calibration slots per v (session 1)
CAL_R2 = (4, 16)              # R2(k=4) session-start block per v (session 2)
Z = {"0.05": 1.960, "0.025": 2.241, "0.0167": 2.394}   # two-sided bootstrap p form: p <= a <=> (1 - a/2) quantile


def gen(purpose: str, key: tuple = ()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{M}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def phi(z: float) -> float:
    return 0.5 * (1 + erf(z / sqrt(2)))


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    from scipy.stats import beta
    return 1.0 if k >= n else float(beta.ppf(conf, k + 1, n - k))


def crc_allowed(n: int, alpha: float = ALPHA_T1) -> dict:
    if n <= 0 or 1 / (n + 1) > alpha:
        return dict(n=n, feasible=False)
    return dict(n=n, feasible=True)


def t1_per_v(nt: int, na: int) -> float:
    return na / 4 + 0.20 * nt          # T1 share: 1 of 4 active tiers, and 0.20 of no-action slots (MIX)


def main() -> None:
    a13 = json.loads(F713.read_text(encoding="utf-8"))["report"]["R_1h C1-out | T1 | C10"]
    a15 = json.loads(F715.read_text(encoding="utf-8"))["report"]["half_b"]
    a16 = json.loads(F716.read_text(encoding="utf-8"))["sets"]
    st = json.loads(STRUCT.read_text(encoding="utf-8"))
    c = int(st["people"])                                        # 44 EMG-person clusters
    call_w = a13["counts"]["called"] / a13["counts"]["slots"]
    n_t1 = int(round(N_V * N_REP * t1_per_v(*TEST_PLAN)))
    cal = {name: dict(shape=list(p), **crc_allowed(int(round(N_V * t1_per_v(*p) * call_w))))
           for name, p in (("R1", CAL_R1), ("R2_k4", CAL_R2))}

    # S5 SE models (EMG-person bootstrap, the larger side in every earlier card): scaled by sqrt(r / r0),
    # sqrt(c0 / c) and sqrt(n0 / n_t1).
    def model(row: dict, c0: int, n0: int, two_sided: bool) -> dict:
        se0 = (row["hi_emg"] - row["lo_emg"]) / 3.92 if two_sided else (row["hi_emg"] - row["est"]) / 1.96
        return dict(r0=row["est"], se0=se0, c0=c0, n0=n0)

    models = {
        "R1_session2 (F7.2.15 R1 half B)": model(a15["R1"]["S5_C10"], 10, a15["R1"]["S5_C10"]["slots"], True),
        "R2k4_session2 (F7.2.15 R2(k=4) half B)": model(a15["R2(k=4)"]["S5_C10"], 10,
                                                        a15["R2(k=4)"]["S5_C10"]["slots"], True),
        "W_within (F7.2.16 Myo CF)": model(a16["myo"]["parts"]["S5_C10"], 38, a16["myo"]["parts"]["S5_C10"]["n"], False),
    }

    def se_r(mo: dict, r: float) -> float:
        return mo["se0"] * sqrt(max(r, 1e-6) / mo["r0"]) * sqrt(mo["c0"] / c) * sqrt(mo["n0"] / n_t1)

    grid = (0.0100, 0.0151, 0.0199, 0.0223, 0.0250, 0.0350, 0.0433, 0.0924)
    s5 = {name: {f"{r:.4f}": {lv: round(phi((ALPHA_T1 - zz * se_r(mo, r) - r) / se_r(mo, r)), 3)
                              for lv, zz in Z.items()} for r in grid} for name, mo in models.items()}
    # M3 ratio <= 1.10: one-sided EMG-person SE of F7.2.16 (Myo 38; G-Force 67 clusters), scaled to c
    m3_se = {"Myo-like (F7.2.16 Myo)": (a16["myo"]["parts"]["M3"]["hi_emg"] - a16["myo"]["parts"]["M3"]["est"]) / 1.96
             * sqrt(38 / c),
             "non-Myo (F7.2.16 G-Force)": (a16["gForce"]["parts"]["M3"]["hi_emg"] - a16["gForce"]["parts"]["M3"]["est"])
             / 1.96 * sqrt(67 / c)}
    m3 = {name: {f"{x:.3f}": {lv: round(phi((1.10 - zz * se - x) / se), 3) for lv, zz in Z.items()}
                 for x in (1.035, 1.054, 1.070, 1.090, 1.107, 1.196)} for name, se in m3_se.items()}
    # leak: 10 tier-A kinds per active test slot
    n_ns = N_V * N_REP * TEST_PLAN[1] * 10
    leak = dict(expected_inputs=n_ns, zero_count_upper=round(cp_upper(0, n_ns), 6),
                pass_if_k_le=int(max(k for k in range(80) if cp_upper(k, n_ns) <= 0.001)))
    # IUT Monte Carlo: S5_C10, S5_DS and M3 (leak and lost-action parts taken as passing; independence assumed)
    g = gen("p17_pow", (0,))
    ds_share = a16["myo"]["parts"]["S5_DS"]["k"] / a16["myo"]["parts"]["S5_C10"]["k"]
    iut = {}
    for name, mo in models.items():
        for r in (0.0151, 0.0199, 0.0250, 0.0350, 0.0924):
            for mname, se_m in m3_se.items():
                for m in (1.035, 1.054, 1.196):
                    zz = g.standard_normal((20000, 3))
                    rd = ds_share * r
                    out = {}
                    for lv, q in Z.items():
                        ok_c = r + se_r(mo, r) * zz[:, 0] + q * se_r(mo, r) <= ALPHA_T1
                        ok_d = rd + se_r(mo, rd) * zz[:, 1] + q * se_r(mo, rd) <= ALPHA_T1
                        ok_m = m + se_m * zz[:, 2] + q * se_m <= 1.10
                        out[lv] = dict(safety=round(float(np.mean(ok_c & ok_d)), 3),
                                       all=round(float(np.mean(ok_c & ok_d & ok_m)), 3))
                    iut[f"{name}|r={r:.4f}|{mname}|m3={m:.3f}"] = out
    res = dict(card="F7.2.17", master=M, people=c, expected_T1_test_slots_per_test_set=n_t1,
               called_share_T1_within=round(call_w, 4), calibration=cal,
               inputs=dict(models={k: {kk: round(vv, 6) for kk, vv in v.items()} for k, v in models.items()},
                           m3_se={k: round(v, 6) for k, v in m3_se.items()}, ds_over_c10_T1=round(ds_share, 4)),
               s5_power=s5, m3_power=m3, leak=leak, iut_power=iut,
               note="levels: bootstrap p <= 0.05 / 0.025 / 0.0167 (Holm steps for 3 lines); 'safety' = S5_C10 and "
                    "S5_DS; 'all' adds M3")
    p = HERE / "results" / "power.json"
    p.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(dict(n_t1=n_t1, cal=cal, s5=s5, m3=m3, leak=leak), indent=1))


if __name__ == "__main__":
    main()
