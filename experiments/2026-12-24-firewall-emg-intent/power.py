"""F6.2.7 power and feasibility (prereg section 10). Assumptions only: it reads no EMG file and no score.

Shapes come from the prereg (section 3 splits and section 7 counts):
  EMG-EPN-612 decoder test group Q: 306 people, 23 rest trials and 100 active trials (4 of 5 gestures x 25)
  per person after the 2 baseline rest trials; S1 test half 52 active trials per person.
  EPN calibration people K: 50 x 48 rest trials (X decoder) and 50 x 25 (P decoder, block B only).
  GRABMyo replay people Rg: 16 people, day 29: 7 rest + 28 active trials each; calibration Kg: 9 x 12 rest.
  Replay hook (clean, EPN): 32 active + 8 rest slots per virtual subject; Iwane clean pool minimum 51 errors.

Output: results/power.json.

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-24-firewall-emg-intent/power.py
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
MASTER = 2026122450
ALPHA_R = 0.01
N_SIM, N_BOOT = 400, 1000

N_Q, REST_Q, ACT_Q, ACT_S1 = 306, 23, 100, 52
N_RG, REST_G, ACT_G = 16, 7, 28
N_K_X, N_K_P, N_K_G = 50 * 48, 50 * 25, 9 * 12
SLOTS_ACT, SLOTS_REST, POOL_ERR_MIN = 32, 8, 51


def gen(purpose: str, key: tuple[int, ...] = ()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{MASTER}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def beta_ab(mean: float, kappa: float) -> tuple[float, float]:
    return mean * kappa, (1 - mean) * kappa


def beta_sd(mean: float, sd: float) -> tuple[float, float]:
    k = mean * (1 - mean) / sd ** 2 - 1
    return mean * k, (1 - mean) * k


def cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(1 - (1 - conf) / 2, k + 1, n - k))


def crc_max_exceed(n: int, alpha: float) -> int:
    """Largest k with (n/(n+1)) * k/n + 1/(n+1) <= alpha (B = 1); -1 = infeasible (no tau below the top)."""
    return int(np.floor(alpha * (n + 1) - 1 + 1e-12))


def boot_idx(g: np.random.Generator, n: int) -> np.ndarray:
    return g.integers(0, n, size=(N_BOOT, n))


def rate_upper(k: np.ndarray, n: np.ndarray, g: np.random.Generator) -> float:
    """Upper bound rule of the prereg (R-CI): max(cluster bootstrap 97.5th pct of the pooled rate, CP upper)."""
    idx = boot_idx(g, len(k))
    b = k[idx].sum(1) / n[idx].sum(1)
    return max(float(np.percentile(b, 97.5)), cp_upper(int(k.sum()), int(n.sum())))


def h1(mean: float, kappa: float) -> dict:
    g = gen("h1", (int(mean * 1e4), int(kappa)))
    a, b = beta_ab(mean, kappa)
    ups, pts = [], []
    for _ in range(N_SIM):
        k = g.binomial(REST_Q, g.beta(a, b, N_Q))
        n = np.full(N_Q, REST_Q)
        ups.append(rate_upper(k, n, g))
        pts.append(k.sum() / n.sum())
    ups = np.array(ups)
    return dict(mean=mean, kappa=kappa, p_pass=float((ups <= 2 * ALPHA_R).mean()),
                median_upper=float(np.median(ups)), median_point=float(np.median(pts)))


def h3(mu: float, sd: float = 0.12) -> dict:
    g = gen("h3", (int(mu * 1e4),))
    a, b = beta_sd(mu, sd)
    lows = []
    for _ in range(N_SIM):
        acc = g.binomial(ACT_Q, g.beta(a, b, N_Q)) / ACT_Q
        bm = acc[boot_idx(g, N_Q)].mean(1)
        lows.append(np.percentile(bm, 2.5))
    lows = np.array(lows)
    return dict(mu=mu, sd=sd, p_pass=float((lows >= 0.70).mean()), median_lower=float(np.median(lows)))


def calib_sim(g: np.random.Generator, n_people: int, n_per: int, delta: float, sigma_b: float):
    """Per person: confidences s ~ 0.2 + 0.8 * Beta(4, 1.5); P(correct) = clip(s - delta + b_person)."""
    s = 0.2 + 0.8 * g.beta(4.0, 1.5, (n_people, n_per))
    bp = g.normal(0, sigma_b, (n_people, 1))
    y = g.random((n_people, n_per)) < np.clip(s - delta + bp, 0, 1)
    bins = np.minimum((s * 10).astype(int), 9)
    cnt = np.zeros((n_people, 10))
    sp = np.zeros((n_people, 10))
    sy = np.zeros((n_people, 10))
    for j in range(10):
        m = bins == j
        cnt[:, j], sp[:, j], sy[:, j] = m.sum(1), (s * m).sum(1), (y * m).sum(1)
    return cnt, sp, sy


def ece_hce(cnt: np.ndarray, sp: np.ndarray, sy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """cnt, sp, sy: (..., 10) pooled bin sums. ECE over bins 0-9, HCE over bins 5-9 (prereg C1, C2)."""
    with np.errstate(invalid="ignore", divide="ignore"):
        gap = np.where(cnt > 0, np.abs(sp / np.maximum(cnt, 1) - sy / np.maximum(cnt, 1)), 0.0)
    ece = (cnt * gap).sum(-1) / cnt.sum(-1)
    hc = cnt[..., 5:]
    hce = (hc * gap[..., 5:]).sum(-1) / np.maximum(hc.sum(-1), 1)
    return ece, hce


def h2(delta: float, sigma_b: float, n_people: int, n_per: int, ece_line: float, hce_line: float | None,
       hce_up_line: float | None, tag: str) -> dict:
    g = gen("h2" + tag, (int(delta * 1e4), int(sigma_b * 1e4)))
    ok, eces, hups = [], [], []
    for _ in range(N_SIM):
        cnt, sp, sy = calib_sim(g, n_people, n_per, delta, sigma_b)
        e, h = ece_hce(cnt.sum(0), sp.sum(0), sy.sum(0))
        idx = boot_idx(g, n_people)
        be, bh = ece_hce(cnt[idx].sum(1), sp[idx].sum(1), sy[idx].sum(1))
        if hce_line is None:  # one-sided: upper 95 % of ECE <= line
            eu = float(np.percentile(be, 95))
            ok.append(eu <= ece_line)
            hups.append(eu)
        else:
            hu = float(np.percentile(bh, 97.5))
            ok.append(e <= ece_line and h <= hce_line and hu <= hce_up_line)
            hups.append(hu)
        eces.append(float(e))
    return dict(delta=delta, sigma_b=sigma_b, p_pass=float(np.mean(ok)), median_ece=float(np.median(eces)),
                median_upper=float(np.median(hups)))


def s1(delta: float, sd_person: float = 0.08) -> dict:
    g = gen("s1", (int(delta * 1e4),))
    lows = []
    for _ in range(N_SIM):
        base = g.beta(*beta_sd(0.75, 0.12), N_Q)
        d = g.normal(delta, sd_person, N_Q)
        ax = g.binomial(ACT_S1, base) / ACT_S1
        ap = g.binomial(ACT_S1, np.clip(base + d, 0, 1)) / ACT_S1
        dd = ap - ax
        lows.append(np.percentile(dd[boot_idx(g, N_Q)].mean(1), 5))  # one-sided 95 %
    lows = np.array(lows)
    return dict(delta=delta, p_pass_unadjusted=float((lows > 0).mean()))


def s1_mdd(sd_person: float = 0.08) -> float:
    g = gen("s1_mdd")
    base = g.beta(*beta_sd(0.75, 0.12), (2000, N_Q))
    d = g.normal(0, sd_person, (2000, N_Q))
    dd = g.binomial(ACT_S1, np.clip(base + d, 0, 1)) / ACT_S1 - g.binomial(ACT_S1, base) / ACT_S1
    se = float(dd.mean(1).std())
    return dict(se=se, mdd_one_sided_holm=(stats.norm.ppf(1 - 0.05 / 3) + 0.84) * se,
                mdd_one_sided=(1.645 + 0.84) * se)


def s2(mean: float, kappa: float = 5.0) -> dict:
    """GRABMyo day-29 rest gate: exact one-sided binomial test of H0 r >= 0.05 on pooled trials."""
    g = gen("s2", (int(mean * 1e4),))
    a, b = beta_ab(mean, kappa)
    n = N_RG * REST_G
    ps = []
    for _ in range(4000):
        k = int(g.binomial(REST_G, g.beta(a, b, N_RG)).sum())
        ps.append(stats.binom.cdf(k, n, 0.05))
    ps = np.array(ps)
    return dict(mean=mean, n=n, p_pass_unadjusted=float((ps <= 0.05).mean()),
                p_pass_holm_worst=float((ps <= 0.05 / 3).mean()))


def hook(mu: float, lost: float = 0.05, r_rest: float = ALPHA_R) -> dict:
    """Share of virtual subjects whose wrong calls exceed the Iwane clean pool (n_w > 51 - 40 = 11)."""
    g = gen("hook", (int(mu * 1e4),))
    a, b = beta_sd(mu, 0.12)
    acc = g.beta(a, b, 200000)
    p_wrong = np.clip(1 - acc - lost, 0, 1)
    nw = g.binomial(SLOTS_ACT, p_wrong) + g.binomial(SLOTS_REST, r_rest, acc.shape)
    cap = POOL_ERR_MIN - (SLOTS_ACT + SLOTS_REST)
    p_v = float((nw > cap).mean())
    return dict(mu=mu, lost=lost, cap=cap, mean_wrong=float(nw.mean()), p_v_exhausts=p_v,
                p_replicate_ok=float((1 - p_v) ** 16))


def main() -> dict:
    out: dict = dict(card="F6.2.7 power", master=MASTER, alpha_r=ALPHA_R, n_sim=N_SIM, n_boot=N_BOOT)
    out["crc_feasibility"] = {
        f"{name}_n{n}": {str(a): crc_max_exceed(n, a) for a in (0.01, 0.02, 0.05)}
        for name, n in (("epn_K_X", N_K_X), ("epn_K_P", N_K_P), ("grabmyo_Kg", N_K_G))}
    out["cp_upper_zero_events"] = dict(q_rest=cp_upper(0, N_Q * REST_Q), grab_day29_rest=cp_upper(0, N_RG * REST_G))
    out["H1_rest_gate"] = [h1(m, k) for m in (0.005, 0.01, 0.015) for k in (5.0, 20.0, 100.0)]
    out["H2_calibration"] = [h2(d, sb, N_Q, 90, 0.05, 0.10, 0.15, "q") for d in (0.0, 0.02, 0.04)
                             for sb in (0.03, 0.06)]
    out["H3_accuracy"] = [h3(m) for m in (0.70, 0.72, 0.74, 0.76, 0.80)]
    out["S1_personal"] = [s1(d) for d in (0.0, 0.01, 0.02, 0.03)]
    out["S1_mdd"] = s1_mdd()
    out["S2_grab_rest"] = [s2(m) for m in (0.0025, 0.005, 0.01, 0.02)]
    out["S3_grab_ece"] = [h2(d, 0.06, N_RG, ACT_G, 0.10, None, None, "g") for d in (0.0, 0.03, 0.05)]
    out["hook_errp_pool"] = [hook(m) for m in (0.65, 0.70, 0.75, 0.80, 0.85)]
    out["fa_per_hour"] = {str(r): dict(all_rest_60=60 * r, rest_share_20pct=12 * r) for r in (0.005, 0.01, 0.02)}
    return out


if __name__ == "__main__":
    res = main()
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "power.json").write_bytes((json.dumps(res, indent=1, sort_keys=True) + "\n").encode())
    print(json.dumps(res, indent=1))
