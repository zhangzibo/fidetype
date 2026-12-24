"""F6.2.9 power and feasibility (prereg section 11). Assumptions only: it reads no EMG file and no score.

Shapes come from the prereg (section 3) and from the F6.2.8 aggregates (results page, summary.json):
  E-Q  (reused): 304 people, 23 rest + 100 active test trials per person (4 menu gestures x 25).
  E-QB (fresh signal): 304 people, 150 unlabelled trials per person; about 120 'active-like' spans assumed.
  NS sets: 45,600 (E-QB), 44,992 / 38,000 (E-Q), 784 / 672 (GRABMyo Rg day 29, all trials / active).
  F6.2.8 E1 ceiling for H1: X accuracy 0.690 [0.670, 0.710] with no saturation flag (exploratory row).

Output: results/power.json.

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-emg-gates/power.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
MASTER = 2026122455
ALPHA_R = 0.01
N_SIM, N_BOOT = 400, 1000
N_Q, REST_Q, ACT_Q = 304, 23, 100
N_QB_ACTLIKE = 120


def gen(purpose: str, key: tuple[int, ...] = ()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{MASTER}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def beta_ab(mean: float, kappa: float) -> tuple[float, float]:
    return mean * kappa, (1 - mean) * kappa


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(1 - (1 - conf) / 2, k + 1, n - k))


def boot_idx(g: np.random.Generator, n: int) -> np.ndarray:
    return g.integers(0, n, size=(N_BOOT, n))


def h1r(m: float, kappa: float = 10.0, p_corr_blocked: float = 0.8) -> dict:
    """Paired accuracy cost of the new gates against the no-gate reference (prereg H1r).
    Per person a share b ~ Beta(m, kappa) of the 100 active trials is blocked; a blocked trial was a correct
    call with probability p_corr_blocked (strong gestures are often correct). Pass: lower 95 % >= -1.0 pp."""
    g = gen("h1r", (int(m * 1e4), int(kappa)))
    a, b = beta_ab(m, kappa)
    lows = []
    for _ in range(N_SIM):
        k = g.binomial(ACT_Q, g.beta(a, b, N_Q))
        c = g.binomial(k, p_corr_blocked)
        d = -c / ACT_Q
        lows.append(np.percentile(d[boot_idx(g, N_Q)].mean(1), 2.5))
    lows = np.array(lows)
    return dict(block_share=m, kappa=kappa, p_corr_blocked=p_corr_blocked, p_pass=float((lows >= -0.01).mean()),
                median_lower=float(np.median(lows)))


def h5(m: float, kappa: float = 10.0) -> dict:
    """Real keep rate on E-QB (prereg H5): blocked share of active-like spans, point <= 1.5 % and
    upper (max of cluster bootstrap 97.5th pct, CP upper) <= 2.5 %."""
    g = gen("h5", (int(m * 1e4), int(kappa)))
    a, b = beta_ab(m, kappa)
    ok, ups = [], []
    for _ in range(N_SIM):
        n = np.full(N_Q, N_QB_ACTLIKE)
        k = g.binomial(n, g.beta(a, b, N_Q))
        i = boot_idx(g, N_Q)
        bs = k[i].sum(1) / n[i].sum(1)
        up = max(float(np.percentile(bs, 97.5)), cp_upper(int(k.sum()), int(n.sum())))
        pt = k.sum() / n.sum()
        ok.append(pt <= 0.015 and up <= 0.025)
        ups.append(up)
    return dict(block_share=m, kappa=kappa, p_pass=float(np.mean(ok)), median_upper=float(np.median(ups)))


def s1(m: float, kappa: float) -> dict:
    """Conservative gate V1 on E-Q: H0 rest-as-active >= 1 %; p = share of cluster bootstrap reps >= 0.01.
    Holm family of 2: worst threshold 0.025."""
    g = gen("s1", (int(m * 1e4), int(kappa)))
    a, b = beta_ab(m, kappa)
    ps = []
    for _ in range(N_SIM):
        k = g.binomial(REST_Q, g.beta(a, b, N_Q))
        i = boot_idx(g, N_Q)
        r = k[i].sum(1) / (REST_Q * N_Q)
        ps.append(float((r >= ALPHA_R).mean()))
    ps = np.array(ps)
    return dict(mean=m, kappa=kappa, p_pass_holm_worst=float((ps <= 0.025).mean()),
                p_pass_unadjusted=float((ps <= 0.05).mean()))


def s2(d: float, kappa: float = 10.0) -> dict:
    """Cost of V1 against V0: per person an extra share e ~ Beta(d, kappa) of active trials is lost (all of
    them would have been correct, worst case). H0 delta <= -2 pp; p = share of reps with delta <= -0.02."""
    g = gen("s2", (int(d * 1e4), int(kappa)))
    a, b = beta_ab(d, kappa)
    ps = []
    for _ in range(N_SIM):
        k = g.binomial(ACT_Q, g.beta(a, b, N_Q))
        dd = -k / ACT_Q
        bm = dd[boot_idx(g, N_Q)].mean(1)
        ps.append(float((bm <= -0.02).mean()))
    ps = np.array(ps)
    return dict(extra_lost=d, p_pass_holm_worst=float((ps <= 0.025).mean()))


def main() -> dict:
    out: dict = dict(card="F6.2.9 power", master=MASTER, alpha_r=ALPHA_R, n_sim=N_SIM, n_boot=N_BOOT)
    out["H1_ceiling_from_F628_E1"] = dict(
        note=("The new rules only remove calls relative to the F6.2.8 E1 row (no saturation flag) at the same "
              "operating point. A lower tau can add at most the 36 of 30,400 active trials that the F6.2.8 rest "
              "gate lost. So X accuracy <= 0.690 + 0.0012; the H1 lower bound cannot reach 0.70."),
        e1_mean=0.6897, e1_lower=0.6702, e1_upper=0.7095, gate_lost=36, n_active=30400,
        p_pass_H1="about 0")
    out["H1r_recovery"] = [h1r(m) for m in (0.003, 0.005, 0.0075, 0.01, 0.0125)]
    out["H5_keep_fresh"] = [h5(m) for m in (0.005, 0.01, 0.0125, 0.015)]
    out["S1_v1_compliance"] = [s1(m, k) for m in (0.003, 0.005, 0.007) for k in (5.0, 20.0)]
    out["S2_v1_cost"] = [s2(d) for d in (0.005, 0.01, 0.015)]
    out["cp_upper_zero_events"] = {str(n): cp_upper(0, n) for n in (45600, 44992, 38000, 784, 672)}
    out["fa_per_hour"] = {str(r): dict(all_rest_60=60 * r, rest_share_20pct=12 * r) for r in (0.005, 0.01, 0.02)}
    return out


if __name__ == "__main__":
    res = main()
    (HERE / "results").mkdir(exist_ok=True)
    p = HERE / "results" / "power.json"
    if p.exists():
        raise SystemExit("results/power.json exists; result files are write-once")
    p.write_bytes((json.dumps(res, indent=1, sort_keys=True) + "\n").encode())
    print(json.dumps(res, indent=1))
