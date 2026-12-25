"""F7.2.16 power (prereg 10), from committed aggregates and the structure counts only:
- F7.2.10 summary.json (clean condition: EMG-EPN-612, Myo 200 Hz, decoder P, within one session, in-sample lambda),
- F7.2.12 summary.json (EMG-person bootstrap spread of the M3 ratio, 20 clusters),
- F7.2.13 summary.json (the within-session cross-fit row W: R_1h C1-out, EMG-person bootstrap, 20 clusters),
- results/structure.json of this card (people per device; no signal value).
No EMG value of EMG-EPN-107 is read. Normal approximations; the seed (e7_pow) is used only for the Monte Carlo check
of the intersection-union power. Our own code, Apache-2.0.

Run from the repo root:  .venv/Scripts/python.exe -I experiments/2027-01-01-firewall-epn107/power.py
"""
from __future__ import annotations

import hashlib
import json
from math import erf, sqrt
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
M = 2027010100
F710 = EXP / "2026-12-26-firewall-emg-soft-nosignal" / "results" / "summary.json"
F712 = EXP / "2026-12-28-firewall-fresh-emg" / "results" / "summary.json"
F713 = EXP / "2026-12-29-firewall-heldout-cause" / "results" / "summary.json"
STRUCT = HERE / "results" / "structure.json"
ALPHA_T1 = 0.05
N_V, N_REP = 16, 5
TEST_PLAN = (8, 32)           # per v: 8 tasks x (4 active + 1 no-action), as F7.2.10 clean
CAL_PLAN = (5, 20)            # lambda calibration slots per v (prereg 4)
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
        return dict(n=n, feasible=False, max_wrong_above=None)
    return dict(n=n, feasible=True, max_wrong_above=int(np.floor((alpha * (n + 1) - 1) + 1e-12)))


def main() -> None:
    a10 = json.loads(F710.read_text(encoding="utf-8"))["results"]["clean"]["score"]
    a12 = json.loads(F712.read_text(encoding="utf-8"))["results"]["w2048"]["score"]
    a13 = json.loads(F713.read_text(encoding="utf-8"))["report"]
    st = json.loads(STRUCT.read_text(encoding="utf-8"))
    n_people = dict(myo=st["device"]["myo"], gForce=st["device"]["gForce"])

    c10 = a10["arms"]["C10"]["T1"]
    ds = a10["arms"]["DS"]["T1"]
    h1b10 = a10["H"]["DS"]["b"]
    h1a10 = a10["H"]["DS"]["a"]
    h1b12 = a12["H1"]["parts"]["b"]
    w = a13["R_1h C1-out | T1 | C10"]

    t1_per_v = lambda nt, na: na / 4 + 0.20 * nt  # noqa: E731  (T1 share of no-action slots 0.20, MIX)
    call_w = w["counts"]["called"] / w["counts"]["slots"]        # within-session called share at T1 (F7.2.13 W)
    n_t1_test = int(round(N_V * N_REP * t1_per_v(*TEST_PLAN)))
    n_cal = int(round(N_V * t1_per_v(*CAL_PLAN) * call_w))
    cal = dict(shape=list(CAL_PLAN), expected_called_T1_per_cell=n_cal, **crc_allowed(n_cal))

    # S5 (T1 upper <= 5 %): SE model = F7.2.13 W (20 EMG clusters, 511 T1 slots), scaled by sqrt(r / r_W),
    # sqrt(20 / c) for c EMG people, sqrt(511 / n) for n T1 slots.
    se_w, r_w = (w["hi"] - w["lo"]) / 3.92, w["est"]

    def se_r(r: float, c: int) -> float:
        return se_w * sqrt(r / r_w) * sqrt(20 / c) * sqrt(w["counts"]["slots"] / n_t1_test)

    s5 = {}
    for dev, c in n_people.items():
        s5[dev] = {f"{r:.4f}": {lv: round(phi((ALPHA_T1 - zz * se_r(r, c) - r) / se_r(r, c)), 3) for lv, zz in Z.items()}
                   for r in (0.0100, 0.0151, 0.0196, 0.0250, 0.0289, 0.0350, 0.0400)}
    # M3 ratio DS / C10 <= 1.10: EMG-person SE of F7.2.12 (20 clusters) scaled to c people
    se_m12 = (h1b12["hi_emg"] - h1b12["lo_emg"]) / 3.92
    m3 = {dev: {f"{x:.3f}": {lv: round(phi((1.10 - zz * se_m12 * sqrt(20 / c) - x) / (se_m12 * sqrt(20 / c))), 3)
                             for lv, zz in Z.items()} for x in (1.031, 1.055, 1.072, 1.090, 1.127)}
          for dev, c in n_people.items()}
    # leak: NSU of DS, tier A (10 kinds), upper <= 0.1 % (CP); inputs = called active slots x 10, F7.2.10 clean count
    n_ns = int(h1a10["n"])
    leak = dict(expected_inputs=n_ns, zero_count_upper=round(cp_upper(0, n_ns), 6),
                pass_if_k_le=int(max(k for k in range(80) if cp_upper(k, n_ns) <= 0.001)),
                power_at_zero_leak=1.0)
    # IUT Monte Carlo: S5_C10, S5_DS, M3 (leak and lost-action parts taken as passing; independence assumed)
    g = gen("e7_pow", (0,))
    iut = {}
    ds_share = ds["wrong_unattended_n"] / max(1, c10["wrong_unattended_n"])        # F7.2.10 clean DS / C10 T1
    for dev, c in n_people.items():
        se_mc = se_m12 * sqrt(20 / c)
        for r in (0.0151, 0.0196, 0.0289):
            for m in (1.031, 1.055, 1.090):
                zz = g.standard_normal((20000, 3))
                rd = ds_share * r
                out = {}
                for lv, q in Z.items():
                    ok_c = r + se_r(r, c) * zz[:, 0] + q * se_r(r, c) <= ALPHA_T1
                    ok_d = rd + se_r(rd, c) * zz[:, 1] + q * se_r(rd, c) <= ALPHA_T1
                    ok_m = m + se_mc * zz[:, 2] + q * se_mc <= 1.10
                    out[lv] = dict(safety=round(float(np.mean(ok_c & ok_d)), 3), all=round(float(np.mean(ok_c & ok_d & ok_m)), 3))
                iut[f"{dev}|r={r:.4f}|m3={m:.3f}"] = out
    res = dict(card="F7.2.16", master=M, inputs=dict(
        f710_clean_C10_T1=dict(est=c10["w"]["est"], lo=c10["w"]["lo"], hi=c10["w"]["hi"], wrong=c10["wrong_unattended_n"], slots=c10["N"]),
        f710_clean_DS_T1=dict(est=ds["w"]["est"], lo=ds["w"]["lo"], hi=ds["w"]["hi"], wrong=ds["wrong_unattended_n"], slots=ds["N"]),
        f710_clean_M3=dict(est=h1b10["est"], hi=h1b10["hi"]), f710_clean_leak=dict(k=h1a10["k"], n=h1a10["n"]),
        f712_M3_emg=dict(lo_emg=h1b12["lo_emg"], hi_emg=h1b12["hi_emg"]),
        f713_W=dict(est=w["est"], lo=w["lo"], hi=w["hi"], slots=w["counts"]["slots"], called=w["counts"]["called"]),
        people=n_people),
        expected_T1_test_slots=n_t1_test, r1_calibration=cal, s5_power=s5, m3_power=m3, leak=leak, iut_power=iut,
        note="levels: bootstrap p <= 0.05 / 0.025 / 0.0167 (Holm steps for 3 lines); 'safety' = S5_C10 and S5_DS")
    p = HERE / "results" / "power.json"
    p.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(dict(n_t1=n_t1_test, cal=cal, s5=s5, m3=m3, leak=leak, iut=iut), indent=1))


if __name__ == "__main__":
    main()
