"""Power and feasibility for card F7.2.12 (frozen soft no-signal firewall on fresh EMG people), before the freeze.

Reads ONLY one committed aggregate file (no data, no derived file, no per-trial value):
  ../2026-12-26-firewall-emg-soft-nosignal/results/summary.json   (F7.2.10)
plus the metadata counts read from archive headers before the freeze (prereg 0.3), written below as constants.
Writes results/power.json. Run: .venv/Scripts/python.exe -I power.py (from this folder).
Seed: gen("fe_pow", 2026122800, key) as the pairing prereg generator (sha256 -> SeedSequence).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
F7210 = HERE.parent / "2026-12-26-firewall-emg-soft-nosignal" / "results" / "summary.json"
M = 2026122800
N_SIM = 20000
Z = 1.959963984540054

# ---- metadata counts (prereg 0.3; headers only) ------------------------------------------------------------
FLOW_PEOPLE, FLOW_SESSIONS, FLOW_LABELS, FLOW_TRIALS = 20, 3, 17, 7
FLOW_HEADERS = 7140                     # static .hea members, all 16 signals, 2,048 Hz, 10,240 samples
TEST_ACTIVE_PER_PERSON = 4 * 7 * 2      # 4 menu gestures x 7 runs x sessions 2-3
TEST_REST_PER_PERSON = 7 * 2
V, REPS, ACT_PER_V, REST_PER_V = 16, 5, 32, 8
TIER_A_KINDS = 10
OZ_PEOPLE, OZ_SAMPLES, OZ_FS = 40, 1_280_000, 2000


def gen(purpose: str, master: int, key=None) -> np.random.Generator:
    s = f"fidetype.f2.v1|{purpose}|{master}" + ("" if key is None else f"|{key}")
    h = int.from_bytes(hashlib.sha256(s.encode()).digest()[:16], "little")
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(h)))


def cp_upper(k: int, n: int) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(0.975, k + 1, n - k))


def max_k(n: int, line: float) -> int:
    k = -1
    while cp_upper(k + 1, n) <= line:
        k += 1
    return k


def main() -> None:
    s = json.loads(F7210.read_text(encoding="utf-8"))
    cl, dr = s["results"]["clean"]["score"], s["results"]["drift"]["score"]
    out = dict(card="F7.2.12 power (before the freeze)", master=M,
               counts=dict(flow_people=FLOW_PEOPLE, flow_headers=FLOW_HEADERS, test_active_per_person=TEST_ACTIVE_PER_PERSON,
                           test_rest_per_person=TEST_REST_PER_PERSON, active_slots=V * REPS * ACT_PER_V,
                           no_action_slots=V * REPS * REST_PER_V,
                           slot_reuse_active=V * REPS * ACT_PER_V / (FLOW_PEOPLE * TEST_ACTIVE_PER_PERSON),
                           slot_reuse_rest=V * REPS * REST_PER_V / (FLOW_PEOPLE * TEST_REST_PER_PERSON),
                           ozdemir=dict(people=OZ_PEOPLE, seconds=OZ_SAMPLES / OZ_FS, test_segments=102, cal_segments=25)))
    # ---- H1a: NSU <= 0.1 % (CP on all tier-A inputs; zero-leak expectation) -----------------------------------
    n_in = V * REPS * ACT_PER_V * TIER_A_KINDS            # upper bound: every active slot called
    called_share = 0.93                                   # F7.2.9 drift called share 2,140 / 2,240 (context)
    n_ns = int(round(n_in * called_share))
    kmax = max_k(n_ns, 0.001)
    g = gen("fe_pow", M, "h1a")
    h1a = {}
    for label, rate in (("zero (as GRABMyo, X_G no tier-A call)", 0.0), ("1/45,600 (NS12-like)", 1 / 45600),
                        ("64/456,000 (M3a near miss)", 64 / 456000), ("10 x M3a", 640 / 456000), ("30 x M3a", 1920 / 456000)):
        # person heterogeneity: Gamma-Poisson over 20 EMG people (CV 1)
        lam = g.gamma(1.0, rate * n_ns / FLOW_PEOPLE, size=(N_SIM, FLOW_PEOPLE)).sum(1) if rate else np.zeros(N_SIM)
        k = g.poisson(lam)
        h1a[label] = dict(expected_k=float(rate * n_ns), power=float(np.mean(k <= kmax)))
    out["H1a"] = dict(n_inputs=n_ns, pass_iff_k_le=kmax, zero_count_upper=cp_upper(0, n_ns), rows=h1a,
                      note="EMG-person bootstrap upper is 0 when k = 0, so the CP upper decides at small k")
    # ---- H1b: M3 ratio DS / C10 <= 1.10 -----------------------------------------------------------------------
    a_cl, a_dr = cl["arms"], dr["arms"]
    r0 = float(np.mean([a_cl["D10"]["M3"]["est"] / a_cl["C10"]["M3"]["est"], a_dr["D10"]["M3"]["est"] / a_dr["C10"]["M3"]["est"]]))
    se_errp = float(np.mean([(cl["H"]["DS"]["b"]["hi"] - cl["H"]["DS"]["b"]["est"]) / Z,
                             (dr["H"]["DS"]["b"]["hi"] - dr["H"]["DS"]["b"]["est"]) / Z]))
    sfr_dr = sum(v["flagged"] for v in dr["report"]["SFR"]["by_tier"].values()) / sum(v["called"] for v in dr["report"]["SFR"]["by_tier"].values())
    sfr_cl = sum(v["flagged"] for v in cl["report"]["SFR"]["by_tier"].values()) / sum(v["called"] for v in cl["report"]["SFR"]["by_tier"].values())
    kappa = 1.0
    h1b = {}
    for infl in (1.0, 1.5):
        se = se_errp * infl
        rows = {}
        for f in (0.01, 0.02, 0.04, round(sfr_dr, 4), 0.08):
            mu = r0 * (1 + kappa * f)
            rows[str(f)] = dict(expected_ratio=mu, power=float(stats.norm.cdf((1.10 - Z * se - mu) / se)))
        h1b[f"se_x{infl}"] = dict(se=se, rows=rows)
    out["H1b"] = dict(model="ratio = r0 (1 + kappa f)", r0=r0, kappa=kappa, sfr_f7210_clean=sfr_cl, sfr_f7210_drift=sfr_dr,
                      se_errp=se_errp, note="se_x1.5: EMG-person bootstrap with 20 people assumed 1.5 x the ErrP-person SE",
                      by_se=h1b)
    # ---- H1c, H1d ---------------------------------------------------------------------------------------------
    fv = dr["H"]["DS"]["d"]
    se_fv = (fv["hi"] - fv["est"]) / Z
    out["H1c"] = dict(expected_pp=0.0, power=1.0, note="structural under K0: a soft-confirmed right call is approved")
    out["H1d"] = dict(expected=fv["est"], se=se_fv,
                      power=float(stats.norm.cdf((0.10 - Z * 1.5 * se_fv - fv["est"]) / (1.5 * se_fv))))
    # ---- H2: RA-E2E of DS <= 2 % --------------------------------------------------------------------------------
    n_na = V * REPS * REST_PER_V
    k2 = max_k(n_na, 0.02)
    p_dr = a_dr["DS"]["RA_E2E"]["k"] / a_dr["DS"]["RA_E2E"]["n"]
    g = gen("fe_pow", M, "h2")
    h2 = {}
    for label, p in (("F7.2.10 drift DS rate", p_dr), ("x2", 2 * p_dr), ("x3", 3 * p_dr), ("F7.2.10 drift A rate", a_dr["A"]["RA_E2E"]["k"] / a_dr["A"]["RA_E2E"]["n"])):
        # person heterogeneity (Beta, SD = mean) over 20 people; each person's rest trials reused about 2.3 x
        sd = p
        kk = p * (1 - p) / sd ** 2 - 1
        pp = g.beta(max(p * kk, 1e-3), max((1 - p) * kk, 1e-3), size=(N_SIM, FLOW_PEOPLE))
        k = g.binomial(n_na // FLOW_PEOPLE, pp).sum(1)
        h2[label] = dict(rate=p, expected_k=p * n_na, power=float(np.mean(k <= k2)))
    out["H2"] = dict(n_no_action_slots=n_na, pass_iff_k_le_cp=k2, rows=h2,
                     note="slot counts reuse each rest trial about 2.3 x; the EMG-person bootstrap may be the binding upper")
    comp = out["H1a"]["rows"]["zero (as GRABMyo, X_G no tier-A call)"]["power"] * out["H1d"]["power"]
    out["H1_composite"] = {f: comp * out["H1b"]["by_se"]["se_x1.5"]["rows"][f]["power"] for f in out["H1b"]["by_se"]["se_x1.5"]["rows"]}
    (HERE / "results").mkdir(exist_ok=True)
    p = HERE / "results" / "power.json"
    p.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
