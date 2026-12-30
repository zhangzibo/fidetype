"""F7.2.21 power (prereg 10), from committed aggregates only:
- F7.2.16 summary.json (EMG-EPN-107, frozen stack, CF, K0): per-set M3, S5 and leak parts, arm confirms, the
  soft-flag rate on real calls (SFR), the D10 no-signal leaks per kind, the training-group counts;
- F7.2.10 summary.json (clean, EMG-EPN-612): the DSa / DS soft-confirm factor (own per-person floors);
- results/structure.json of this card (shape of the testing part; no signal value).
No EMG value of EMG-EPN-107 is read. Normal and Poisson approximations; no random draw.
Our own code, Apache-2.0.

Run from the repo root:  .venv/Scripts/python.exe -I experiments/2027-01-07-firewall-person-floors/power.py

Units (prereg 5, 10). Cluster = one EMG person (G-Force 34, Myo 19 eligible training-group people) and one ErrP
person (16). One v holds 15 tasks x (4 active + 1 no-action) = 75 test slots, all 75 used testing-part repetitions
of one person. One replicate = 16 v = 1,200 slots. 5 replicates = 6,000 slots per set. Each replicate picks 16 of
the c people, so a person appears in 80 / c replicates on average and carries all of them in the bootstrap.
"""
from __future__ import annotations

import json
from math import erf, exp, floor, sqrt
from pathlib import Path

from scipy.stats import beta, poisson

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
F716 = EXP / "2027-01-01-firewall-epn107" / "results" / "summary.json"
F710 = EXP / "2026-12-26-firewall-emg-soft-nosignal" / "results" / "summary.json"
STRUCT = HERE / "results" / "structure.json"
OUT = HERE / "results" / "power.json"
M = 2027010700
Z = {"0.05": 1.960, "0.025": 2.241, "0.0167": 2.394}   # bootstrap p form of F7.2.16: p <= a <=> (1 - a/2) quantile
N_V, N_REP, SHAPE = 16, 5, (15, 60)
REF_SLOTS = 16 * 5 * 40                                 # F7.2.16 slots per set (8 x 5 per v)
M3B_KINDS = ("NS5", "NS6", "NS7")                       # tier-A kinds that only the soft M3b / C4 flags stop
LEAK_LINE, M3_LINE, S5_LINE = 0.001, 1.10, 0.05


def phi(z: float) -> float:
    return 0.5 * (1 + erf(z / sqrt(2)))


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    return 1.0 if k >= n else float(beta.ppf(conf, k + 1, n - k))


def k_max(n: int) -> int:
    k = -1
    while cp_upper(k + 1, n) <= LEAK_LINE:
        k += 1
    return k


def power_le(mu: float, se: float, line: float) -> dict:
    return {a: round(phi((line - mu) / se - z), 3) for a, z in Z.items()}


def main() -> None:
    s16 = json.loads(F716.read_text(encoding="utf-8"))["sets"]
    s10 = json.loads(F710.read_text(encoding="utf-8"))["results"]["clean"]["gate_detail"]["soft_confirms"]
    st = json.loads(STRUCT.read_text(encoding="utf-8"))
    out = dict(card="F7.2.21", master=M, sources=["F7.2.16 summary.json", "F7.2.10 summary.json",
                                                   "results/structure.json"], sets={})
    dsa_factor = s10["K0|DSa"] / s10["K0|DS"]
    out["dsa_factor_F7210"] = round(dsa_factor, 3)

    # SE model of the M3 ratio per sqrt(cluster), linear in the soft-flag share s (two committed anchors)
    anc = {}
    for d in ("myo", "gForce"):
        r = s16[d]["report"]
        sfr = sum(v["flagged"] for v in r["SFR"]["by_tier"].values()) / sum(v["called"] for v in r["SFR"]["by_tier"].values())
        m3 = s16[d]["parts"]["M3"]
        anc[d] = dict(sfr=sfr, m3=m3["est"], se_c=(m3["hi"] - m3["est"]) / 1.96 * sqrt(r["counts"]["emg_clusters"]))
    b = (anc["gForce"]["se_c"] - anc["myo"]["se_c"]) / (anc["gForce"]["sfr"] - anc["myo"]["sfr"])
    a = anc["myo"]["se_c"] - b * anc["myo"]["sfr"]
    slope = (anc["gForce"]["m3"] - anc["myo"]["m3"]) / (anc["gForce"]["sfr"] - anc["myo"]["sfr"])
    out["m3_model"] = dict(anchors={d: {k: round(v, 4) for k, v in x.items()} for d, x in anc.items()},
                           m3_of_s=f"M3(s) = {anc['myo']['m3']:.4f} + {slope:.4f} (s - {anc['myo']['sfr']:.4f})",
                           se_of_s=f"SE(s) = ({a:.4f} + {b:.4f} s) / sqrt(c)",
                           note="linear through the two F7.2.16 devices; device effects other than s are folded "
                                "into the line; SE scaled by clusters only (more slots per person not credited)")

    for d in ("gForce", "myo"):
        r = s16[d]["report"]
        c = r["counts"]["training_group"]
        slots = N_V * N_REP * 5 * SHAPE[0]
        active = N_V * N_REP * SHAPE[1]
        called_share = r["NSU_tier_A_per_kind"]["A"]["NS1"]["n"] / r["arms"]["CF"]["A"]["active"]
        n_in = int(round(10 * active * called_share))
        n_m3b = int(round(len(M3B_KINDS) * active * called_share))
        t1_share = s16[d]["parts"]["S5_DS"]["n"] / REF_SLOTS
        d10 = r["NSU_tier_A_per_kind"]["D10"]
        leak_unflagged = sum(d10[k]["k"] for k in M3B_KINDS) / sum(d10[k]["n"] for k in M3B_KINDS)
        km = k_max(n_in)
        n_p = n_in / c
        f_p = floor(LEAK_LINE * n_p)
        units = dict(emg_clusters=c, errp_clusters=16, slots_per_v=5 * SHAPE[0], slots_per_replicate=N_V * 5 * SHAPE[0],
                     slots=slots, active=active, replicates_per_person=round(N_V * N_REP / c, 2),
                     expected_T1_slots=int(round(t1_share * slots)), tier_A_inputs=n_in,
                     tier_A_inputs_per_person=round(n_p, 1), leak_pass_k_max_pooled=km,
                     leak_person_point_max=f_p, heldout_battery_inputs_per_person=10 * 75,
                     admission_battery_inputs_per_person=10 * 50)
        res = dict(units=units)

        # M3 (H1, G-Force only; Myo is the G-SUB report row)
        rows = []
        own = anc["myo"]["sfr"] * dsa_factor
        for name, s0 in (("Myo pooled share (F7.2.16)", anc["myo"]["sfr"]),
                         ("own floors, F7.2.10 DSa factor x Myo share", own),
                         ("5 %", 0.05), ("8 %", 0.08), ("12 %", 0.12),
                         ("no effect (F7.2.16 G-Force)", anc["gForce"]["sfr"])):
            for fb in (0.0, 0.1, 0.25):
                s = (1 - fb) * s0 + fb * anc["gForce"]["sfr"] if d == "gForce" else s0
                mu = anc["myo"]["m3"] + slope * (s - anc["myo"]["sfr"])
                se = (a + b * s) / sqrt(c)
                rows.append(dict(scenario=name, fallback_share=fb, s=round(s, 4), m3=round(mu, 4),
                                 se=round(se, 4), power=power_le(mu, se, M3_LINE)))
                if d == "myo":
                    break
        res["M3"] = rows

        # S5 (PF T1 between DS and D10 by construction: an unflagged call follows D-OP1)
        se_ref = (s16[d]["parts"]["S5_DS"]["hi"] - s16[d]["parts"]["S5_DS"]["est"]) / 1.96
        se = se_ref * sqrt(r["counts"]["emg_clusters"] / c)
        s5 = []
        for arm in ("DS", "D10", "C10"):
            mu = r["arms"]["CF"][arm]["T1"]["wrong_unattended"]["est"]
            s5.append(dict(rate_as=arm, mu=round(mu, 4), se=round(se, 4), power=power_le(mu, se, S5_LINE)))
        res["S5"] = s5

        # leak and battery: phi = share of soft-only (M3b-dependent) no-signal inputs whose flag PF loses
        lk = []
        for ph in (0.0, 1e-4, 5e-4, 1e-3, 5e-3):
            lam = ph * leak_unflagged * n_m3b
            pooled = float(poisson.cdf(km, lam)) if lam > 0 else 1.0
            person = float(poisson.cdf(f_p, lam / c)) ** c if lam > 0 else 1.0
            held = exp(-ph * len(M3B_KINDS) * 75 * c)
            admit = exp(-ph * len(M3B_KINDS) * 50)
            lk.append(dict(phi=ph, expected_leaks=round(lam, 2), p_leak_pooled=round(pooled, 3),
                           p_leak_person=round(person, 3), p_heldout_battery=round(held, 3),
                           p_admit_per_person=round(admit, 3),
                           p_safety_composite=round(pooled * person * held, 3)))
        res["leak_and_battery"] = dict(leak_rate_if_unflagged=round(leak_unflagged, 4), soft_only_inputs=n_m3b,
                                       rows=lk)
        out["sets"][d] = res
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
