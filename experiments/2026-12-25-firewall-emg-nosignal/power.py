"""F6.2.11 power and feasibility (prereg section 12). Assumptions only: it reads no EMG file, no derived file
and no per-trial score. Its only input is the committed F6.2.10 aggregate file
experiments/2026-12-24-firewall-emg-gates/results/summary.json, and only to check that the constants below
equal the committed numbers (assert). Output: results/power.json (write-once).

Shapes (F6.2.9 prereg section 3, F6.2.10 summary.json):
  E-Q  (reused): 304 people, 23 rest + 100 active test trials per person (4 menu gestures x 25).
  E-QB (reused signal, new features, new no-signal draws): 304 people, 150 unlabelled trials per person;
       38,464 active-like spans under X (about 127 per person), 37,994 under P (about 125).
  P, S1 test half (reused): 304 people, 12 rest + 52 active per person (3,648 rest, 15,808 active).
  K selection set: 50 people, 298 trials per person under X (block A minus 2 baseline + block B),
       150 per person under P (block B only).
  GRABMyo fresh signal: Rg day 8 (16 people x 49 trials = 784 per kind); Kg + Tg day 29 (27 x 49 = 1,323).

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-25-firewall-emg-nosignal/power.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
F6210 = HERE.parent / "2026-12-24-firewall-emg-gates" / "results" / "summary.json"
MASTER = 2026122560
ALPHA_R = 0.01
HOLM_WORST = 0.025  # family of 2, alpha 0.05 one-sided
N_SIM, N_BOOT = 400, 1000
N_Q, REST_Q, ACT_Q = 304, 23, 100
N_QB_ACT_X, N_QB_ACT_P = 38464, 37994
P_REST, P_ACT = 12, 52

# Committed F6.2.10 aggregates (checked against summary.json in check_constants()).
C = dict(
    x_acc_v0=0.6903289473684211,          # EQ_X_new_v0.accuracy.mean
    x_ra_k=85, x_ra_n=6992,               # EQ_X_new_v0.rest_as_active
    x_calls=30443, x_high=23783,          # EQ_X_new_v0.calibration n_calls, n_high
    x_rest_implausible=4401,              # EQ_X_new_v0.rest_flagged.implausible
    eqb_blk_k=144, eqb_blk_n=38464,       # H5
    eqb_blk_p_n=37994,                    # EQB_M_BLK_P.n
    k_blk_n=12660,                        # K_M_BLK.n
    p_acc=0.9321862348178137,             # P_S1_test_half_new_v0.accuracy.mean
    p_ra_k=43, p_ra_n=3648,               # P_S1_test_half_new_v0.rest_as_active
    p_act_n=15808,                        # P_S1_test_half_new_v0.lost.n_active
    tau_x_v0=0.9936224547043663,          # operating_points.epn.X.tau_v0
)


def check_constants() -> dict:
    d = json.loads(F6210.read_text(encoding="utf-8"))
    v0, p = d["EQ_X_new_v0"], d["P_S1_test_half_new_v0"]
    got = dict(
        x_acc_v0=v0["accuracy"]["mean"], x_ra_k=v0["rest_as_active"]["k"], x_ra_n=v0["rest_as_active"]["n"],
        x_calls=v0["calibration"]["n_calls"], x_high=v0["calibration"]["n_high"],
        x_rest_implausible=v0["rest_flagged"]["implausible"], eqb_blk_k=d["H5"]["k"], eqb_blk_n=d["H5"]["n"],
        eqb_blk_p_n=d["EQB_M_BLK_P"]["n"], k_blk_n=d["K_M_BLK"]["n"], p_acc=p["accuracy"]["mean"],
        p_ra_k=p["rest_as_active"]["k"], p_ra_n=p["rest_as_active"]["n"], p_act_n=p["lost"]["n_active"],
        tau_x_v0=d["operating_points"]["epn"]["X"]["tau_v0"])
    for k, v in C.items():
        assert got[k] == v, (k, got[k], v)
    return dict(source="experiments/2026-12-24-firewall-emg-gates/results/summary.json", all_equal=True)


def gen(purpose: str, key: tuple[int, ...] = ()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{MASTER}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def beta_ab(mean: float, kappa: float) -> tuple[float, float]:
    return mean * kappa, (1 - mean) * kappa


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(1 - (1 - conf) / 2, k + 1, n - k))


def boot_idx(g: np.random.Generator, n: int) -> np.ndarray:
    return g.integers(0, n, size=(N_BOOT, n))


def key(*xs: float) -> tuple[int, ...]:
    return tuple(int(round(x * 1e4)) for x in xs)


def h1c(m: float, tau_cost: float = 0.001, kappa: float = 10.0, p_corr: float = 0.8) -> dict:
    """Total real-gesture cost of the card's checks against the F6.2.10 primary row (prereg H1c), paired.
    Per person a share b ~ Beta(m, kappa) of the 100 active trials is blocked by the new flags; a blocked trial
    was a correct call with probability p_corr. tau_off adds a fixed tau_cost (share of active trials lost to a
    higher rest threshold, all correct, worst case). Pass: lower 95 % >= -1.0 pp."""
    g = gen("nsd_pow_h1c", key(m, tau_cost))
    a, b = beta_ab(m, kappa)
    lows = []
    for _ in range(N_SIM):
        k = g.binomial(ACT_Q, g.beta(a, b, N_Q))
        c = g.binomial(k, p_corr) + g.binomial(ACT_Q, tau_cost, N_Q)
        d = -c / ACT_Q
        lows.append(np.percentile(d[boot_idx(g, N_Q)].mean(1), 2.5))
    lows = np.array(lows)
    return dict(block_share=m, tau_cost=tau_cost, kappa=kappa, p_corr_blocked=p_corr,
                p_pass=float((lows >= -0.01).mean()), median_lower=float(np.median(lows)))


def rate_upper(k: np.ndarray, n_per: int, g: np.random.Generator) -> float:
    i = boot_idx(g, len(k))
    bs = k[i].sum(1) / (n_per * len(k))
    return max(float(np.percentile(bs, 97.5)), cp_upper(int(k.sum()), int(n_per * len(k))))


def h2(m: float, kappa: float) -> dict:
    """Rest-as-active on E-Q, X: upper (max of person bootstrap 97.5th pct, CP upper) <= 2 %."""
    g = gen("nsd_pow_h2", key(m, kappa))
    a, b = beta_ab(m, kappa)
    ups = [rate_upper(g.binomial(REST_Q, g.beta(a, b, N_Q)), REST_Q, g) for _ in range(N_SIM)]
    ups = np.array(ups)
    return dict(mean=m, kappa=kappa, p_pass=float((ups <= 0.02).mean()), median_upper=float(np.median(ups)))


def blk(m: float, n_total: int, point_line: float, upper_line: float, purpose: str, kappa: float = 10.0) -> dict:
    """Real block share of active-like spans (label-free): point <= point_line and upper <= upper_line."""
    g = gen(purpose, key(m, kappa))
    a, b = beta_ab(m, kappa)
    n_per = int(round(n_total / N_Q))
    ok, ups = [], []
    for _ in range(N_SIM):
        k = g.binomial(n_per, g.beta(a, b, N_Q))
        up = rate_upper(k, n_per, g)
        ok.append(k.sum() / (n_per * N_Q) <= point_line and up <= upper_line)
        ups.append(up)
    return dict(block_share=m, kappa=kappa, n_per_person=n_per, p_pass=float(np.mean(ok)),
                median_upper=float(np.median(ups)))


def h3_strictness() -> dict:
    """Zero-call lines: P(0 calls in n inputs) for a true per-input leak p, and the CP upper at 0 events."""
    out = {}
    for n in (45600, 44992, 38000, 14900, 7500, 784, 1323):
        out[str(n)] = dict(cp_upper_0=cp_upper(0, n),
                           p_zero_calls={f"{p:g}": float((1 - p) ** n) for p in (1e-6, 1e-5, 3e-5, 1e-4, 1e-3)})
    return out


def tier_b_max_k(line: float = 1e-3) -> dict:
    out = {}
    for n in (45600, 44992):
        k = 0
        while cp_upper(k + 1, n) <= line:
            k += 1
        out[str(n)] = dict(max_calls=k, cp_upper_at_max=cp_upper(k, n), cp_upper_next=cp_upper(k + 1, n))
    return out


def s1_y07(f: float, kappa: float = 5.0) -> dict:
    """C4 (energy check of a call) removes confident rest calls. H0: ratio M-CRA(with C4) / M-CRA(without) >= 0.8.
    p = share of person-bootstrap reps with ratio >= 0.8. Base rate of confident rest calls per rest trial =
    85 / 6,992 x 23,783 / 30,443 (F6.2.10 X; the high-confidence share of all calls is the assumption).
    Each confident rest call is removed with probability f."""
    g = gen("nsd_pow_s1", key(f, kappa))
    r0 = C["x_ra_k"] / C["x_ra_n"] * C["x_high"] / C["x_calls"]
    a, b = beta_ab(r0, kappa)
    ps, n0s = [], []
    for _ in range(N_SIM):
        k0 = g.binomial(REST_Q, g.beta(a, b, N_Q))
        k1 = k0 - g.binomial(k0, f)
        i = boot_idx(g, N_Q)
        s0, s1 = k0[i].sum(1), k1[i].sum(1)
        ratio = np.where(s0 > 0, s1 / np.maximum(s0, 1), 1.0)
        ps.append(float((ratio >= 0.8).mean()))
        n0s.append(int(k0.sum()))
    ps = np.array(ps)
    return dict(removed_share=f, kappa=kappa, base_rate=r0, median_base_calls=float(np.median(n0s)),
                p_pass_holm_worst=float((ps <= HOLM_WORST).mean()), p_pass_unadjusted=float((ps <= 0.05).mean()))


def s2_rest(m: float, kappa: float) -> dict:
    """Rest compliance under tau_off with the detector: H0 rest-as-active >= 1 %; p = share of reps >= 0.01."""
    g = gen("nsd_pow_s2", key(m, kappa))
    a, b = beta_ab(m, kappa)
    ps = []
    for _ in range(N_SIM):
        k = g.binomial(REST_Q, g.beta(a, b, N_Q))
        r = k[boot_idx(g, N_Q)].sum(1) / (REST_Q * N_Q)
        ps.append(float((r >= ALPHA_R).mean()))
    ps = np.array(ps)
    return dict(mean=m, kappa=kappa, p_pass_holm_worst=float((ps <= HOLM_WORST).mean()))


def s3_p_cost(m: float, kappa: float = 10.0, p_corr: float = 0.93) -> dict:
    """P on the S1 test half: H0 paired cost <= -1 pp; p = share of reps with delta <= -0.01."""
    g = gen("nsd_pow_s3", key(m, kappa))
    a, b = beta_ab(m, kappa)
    ps = []
    for _ in range(N_SIM):
        k = g.binomial(P_ACT, g.beta(a, b, N_Q))
        d = -g.binomial(k, p_corr) / P_ACT
        ps.append(float((d[boot_idx(g, N_Q)].mean(1) <= -0.01).mean()))
    ps = np.array(ps)
    return dict(block_share=m, p_corr_blocked=p_corr, p_pass_holm_worst=float((ps <= HOLM_WORST).mean()))


def s4_p_blk(m: float, kappa: float = 10.0) -> dict:
    """P on E-QB: H0 block share >= 1.5 %; p = share of person-bootstrap reps with share >= 0.015."""
    g = gen("nsd_pow_s4", key(m, kappa))
    a, b = beta_ab(m, kappa)
    n_per = int(round(N_QB_ACT_P / N_Q))
    ps = []
    for _ in range(N_SIM):
        k = g.binomial(n_per, g.beta(a, b, N_Q))
        r = k[boot_idx(g, N_Q)].sum(1) / (n_per * N_Q)
        ps.append(float((r >= 0.015).mean()))
    ps = np.array(ps)
    return dict(block_share=m, n_per_person=n_per, p_pass_holm_worst=float((ps <= HOLM_WORST).mean()))


def main() -> dict:
    out: dict = dict(card="F6.2.11 power", master=MASTER, alpha_r=ALPHA_R, n_sim=N_SIM, n_boot=N_BOOT,
                     constants=C, constants_check=check_constants())
    out["H1c_total_cost"] = [h1c(m, t) for t in (0.0, 0.002) for m in (0.003, 0.005, 0.0075, 0.01)]
    out["H2_rest_as_active"] = [h2(m, k) for m in (0.010, 0.0122, 0.0144, 0.016) for k in (5.0, 20.0)]
    out["H3_zero_call_strictness"] = h3_strictness()
    out["H3b_tier_b_max_calls_at_1e-3"] = tier_b_max_k()
    out["H5_block_share_X_EQB"] = [blk(m, N_QB_ACT_X, 0.015, 0.025, "nsd_pow_h5") for m in
                                   (0.005, 0.01, 0.0125, 0.015)]
    out["S1_y07_energy_check"] = [s1_y07(f) for f in (0.2, 0.3, 0.4, 0.5, 0.6)]
    out["S2_rest_compliance"] = [s2_rest(m, k) for m in (0.005, 0.007, 0.009) for k in (5.0, 20.0)]
    out["S3_P_cost"] = [s3_p_cost(m) for m in (0.005, 0.0075, 0.01)]
    out["S4_P_block_share"] = [s4_p_blk(m) for m in (0.005, 0.0075, 0.01, 0.0125)]
    out["F6210_reference"] = dict(
        x_rest_flagged_implausible_share=C["x_rest_implausible"] / C["x_ra_n"],
        x_eqb_block_share=C["eqb_blk_k"] / C["eqb_blk_n"],
        x_high_conf_share_of_calls=C["x_high"] / C["x_calls"],
        note=("Rest-as-active base 85 / 6,992 (X, tau V0 coupled). The coupling fix (tau_off) raises tau toward "
              "the F6.2.8 value 0.99505 (F6.2.10 results page), so the H2 base is between 1.22 % and 1.44 %."))
    out["fa_per_hour"] = {str(r): dict(all_rest_60=60 * r, rest_share_20pct=12 * r) for r in (0.005, 0.01, 0.02)}
    return out


if __name__ == "__main__":
    res = main()
    (HERE / "results").mkdir(exist_ok=True)
    p = HERE / "results" / "power.json"
    if p.exists():
        raise SystemExit("results/power.json exists; result files are write-once")
    with open(p, "xb") as f:
        f.write((json.dumps(res, indent=1, sort_keys=True) + "\n").encode())
    print(json.dumps(res, indent=1))
