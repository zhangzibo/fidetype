"""Calibration budget for the brain-to-agent firewall (roadmap F4.1.1, F4.1.2, F4.2.5).

Pure arithmetic. No data. numpy only.

CRC rule (Angelopoulos et al., arXiv 2208.02814):
    lambda_hat = inf { lambda : (n/(n+1)) * Rhat_n(lambda) + B/(n+1) <= alpha }
A threshold exists only if the safest lambda (loss 0 on every item) passes:
    B/(n+1) <= alpha  <=>  n >= B/alpha - 1                         ("feasible")
"Useful" here: the finite-sample term B/(n+1) uses at most half of alpha,
so the empirical risk may use the other half:
    B/(n+1) <= alpha/2  <=>  n >= 2B/alpha - 1                      ("useful")

LTT (arXiv 2110.01052), 0/1 loss scaled by B (loss = B * 1[wrong]):
    target on the wrong rate is alpha/B. With zero wrong items in n, the exact
    binomial p-value is (1 - alpha/B)^n. Reject H0 at level d if it is <= d:
    n >= ln(d) / ln(1 - alpha/B).
    Fixed-sequence testing (monotone, 1-D): d = delta.
    Bonferroni over a K-point grid (2-D do x block cut-offs): d = delta / K.

Run: OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
     .venv/Scripts/python.exe -I experiments/2026-12-23-firewall-calibration-budget/budget.py
"""

import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "budget.json"

ALPHAS = [0.01, 0.02, 0.05, 0.10]
BOUNDS = [1, 5, 10]
DAILY_ACTIONS = [20, 100, 500]
# Tier mix. T3 = 0.8 % is the published irreversible share (Anthropic,
# "Measuring AI agent autonomy in practice", 18 Feb 2026). T0/T1/T2 shares are
# OUR ASSUMPTIONS, not measured.
TIER_SHARE = {"T0": 0.70, "T1": 0.20, "T2": 0.092, "T3": 0.008}
# Per-tier (alpha, B) targets: OUR ASSUMPTIONS for the worked example.
TIER_TARGET = {
    "T0": (0.10, 1),
    "T1": (0.05, 1),
    "T2": (0.02, 5),
    "T3": (0.01, 10),
}
DELTAS = [0.10, 0.05]
GRID_K = [1, 10, 100, 400]


def n_feasible(alpha: float, b: float) -> int:
    # smallest integer n with b/(n+1) <= alpha
    return max(0, math.ceil(b / alpha - 1 - 1e-12))


def n_useful(alpha: float, b: float) -> int:
    return max(0, math.ceil(2 * b / alpha - 1 - 1e-12))


def n_ltt_zero_errors(alpha: float, b: float, d: float) -> int | None:
    p = alpha / b
    if p >= 1:
        return 0
    return math.ceil(math.log(d) / math.log1p(-p) - 1e-12)


def main() -> None:
    assert abs(sum(TIER_SHARE.values()) - 1.0) < 1e-12

    crc = []
    for a in ALPHAS:
        for b in BOUNDS:
            nf, nu = n_feasible(a, b), n_useful(a, b)
            # check with numpy: the bound is met at nf, and not at nf - 1
            assert b / (nf + 1) <= a + 1e-12
            assert nf == 0 or b / nf > a
            assert b / (nu + 1) <= a / 2 + 1e-12
            # empirical-risk room left at n_useful: alpha - B/(n+1), scaled by (n+1)/n
            room = (a - b / (nu + 1)) * (nu + 1) / nu
            crc.append({
                "alpha": a, "B": b, "n_feasible": nf, "n_useful": nu,
                "empirical_risk_room_at_useful": round(float(room), 6),
            })

    rates = np.array(DAILY_ACTIONS, dtype=float)
    days = []
    for tier, share in TIER_SHARE.items():
        a, b = TIER_TARGET[tier]
        nf, nu = n_feasible(a, b), n_useful(a, b)
        per_day = rates * share
        days.append({
            "tier": tier, "share": share, "alpha": a, "B": b,
            "n_feasible": nf, "n_useful": nu,
            "labelled_per_day": {int(r): round(float(x), 3) for r, x in zip(rates, per_day)},
            "days_feasible": {int(r): round(float(nf / x), 1) for r, x in zip(rates, per_day)},
            "days_useful": {int(r): round(float(nu / x), 1) for r, x in zip(rates, per_day)},
        })

    # Generic: days for the B = 1, alpha = 1 % case (n = 99) per tier share.
    generic = {}
    for tier, share in TIER_SHARE.items():
        generic[tier] = {int(r): round(float(99 / (r * share)), 1) for r in DAILY_ACTIONS}

    ltt = []
    for a in ALPHAS:
        for b in BOUNDS:
            for d in DELTAS:
                for k in GRID_K:
                    ltt.append({
                        "alpha": a, "B": b, "delta": d, "grid_K": k,
                        "n_zero_errors": n_ltt_zero_errors(a, b, d / k),
                    })

    out = {
        "task": "F4.1.1, F4.1.2, F4.2.5",
        "formulas": {
            "crc_feasible": "n >= B/alpha - 1",
            "crc_useful": "n >= 2B/alpha - 1 (B/(n+1) <= alpha/2)",
            "ltt_zero_errors": "n >= ln(delta/K) / ln(1 - alpha/B), loss = B*1[wrong]",
        },
        "assumptions": {
            "tier_share": TIER_SHARE,
            "tier_share_note": "T3 0.8 % from Anthropic, Measuring AI agent autonomy in practice, 18 Feb 2026; T0-T2 are our assumptions",
            "tier_target_alpha_B": {k: list(v) for k, v in TIER_TARGET.items()},
            "daily_actions": DAILY_ACTIONS,
        },
        "crc_n": crc,
        "days_per_tier": days,
        "days_generic_B1_alpha1pct_n99": generic,
        "ltt_n": ltt,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"crc_n": crc, "days_per_tier": days}, indent=1))
    for row in ltt:
        if row["delta"] == 0.10:
            print(row)


if __name__ == "__main__":
    main()
