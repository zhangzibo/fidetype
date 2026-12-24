"""F7.2.15 power (prereg 10), from committed aggregates only: the F7.2.12 and F7.2.13 summary.json files.
No signal is read. Normal approximations; the seeds (rc_pow) are used only for the Monte Carlo check of the
intersection-union power. Our own code, Apache-2.0.

Run from the repo root:  .venv/Scripts/python.exe -I experiments/2026-12-31-firewall-recalibration/power.py
"""
from __future__ import annotations

import hashlib
import json
from math import erf, sqrt
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
M = 2026123100
F712 = EXP / "2026-12-28-firewall-fresh-emg" / "results" / "summary.json"
F713 = EXP / "2026-12-29-firewall-heldout-cause" / "results" / "summary.json"
ALPHA_T1 = 0.05
K_GRID = (1, 2, 4)
N_TEST_PEOPLE = 10            # Flow half B (prereg 4)
N_V, N_REP = 16, 5
TEST_PLAN = (6, 24)           # per v: 6 tasks x (4 active + 1 no-action), runs 5-7 of sessions 2 and 3


def gen(purpose: str, key: tuple = ()) -> np.random.Generator:
    h = hashlib.sha256(f"fidetype.f2.v1|{purpose}|{M}".encode("utf-8")).digest()
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(int.from_bytes(h[:8], "big"), spawn_key=key)))


def phi(z: float) -> float:
    return 0.5 * (1 + erf(z / sqrt(2)))


def crc_allowed(n: int, alpha: float = ALPHA_T1) -> dict:
    """rt_common.crc_lambda: feasible iff 1/(n+1) <= alpha; the largest wrong-above-lambda count allowed."""
    if n <= 0 or 1 / (n + 1) > alpha:
        return dict(n=n, feasible=False, max_wrong_above=None)
    return dict(n=n, feasible=True, max_wrong_above=int(np.floor((alpha * (n + 1) - 1) + 1e-12)))


def main() -> None:
    a = json.loads(F712.read_text(encoding="utf-8"))
    b = json.loads(F713.read_text(encoding="utf-8"))
    s12 = a["results"]["w2048"]["score"]
    c10 = s12["gates_S5_emg_report"]["C10"]["T1"]
    ds = s12["gates_S5_emg_report"]["DS"]["T1"]
    h1b = s12["H1"]["parts"]["b"]
    h1a = s12["H1"]["parts"]["a"]
    rep = b["report"]
    r1h = rep["R_1h C1-out | T1 | C10"]
    r23 = rep["R_23 C1-out | T1 | C10"]
    fx2f, fx2r = rep["FX2 R_3 Flow | T1 | C10"], rep["FX2 R_29 Rg | T1 | C10"]

    # call rate of T1 slots on later sessions (F7.2.13 C1-out sessions 2-3: called / slots at T1)
    call = r23["counts"]["called"] / r23["counts"]["slots"]
    # T1 slots per v of a (n_tasks, n_active) plan: n_active / 4 active plus the no-action share at T1 (0.20, MIX)
    t1_per_v = lambda nt, na: na / 4 + 0.20 * nt  # noqa: E731
    cal = {}
    for k in K_GRID:
        n = int(round(N_V * t1_per_v(k, 4 * k) * call))
        cal[f"R2(k={k}) session-start block, per session"] = dict(shape=[k, 4 * k], expected_called_T1=n,
                                                                  **crc_allowed(n), user_trials_per_session=5 * k,
                                                                  user_signal_seconds_per_session=25 * k)
    n = int(round(N_V * t1_per_v(5, 20) * call))
    cal["R1 cross-fit in session 1 (runs 3-7)"] = dict(shape=[5, 20], expected_called_T1=n, **crc_allowed(n),
                                                       user_trials_per_session=0, user_signal_seconds_per_session=0)

    # S5 margin line (C10 or DS, T1 upper <= 5 %) on the test half. SE model: the F7.2.13 held-out R_1h
    # (EMG-person bootstrap, 20 clusters) scaled by sqrt(r / r_1h) (binomial form) and sqrt(20 / 10) (half the people).
    se0 = (r1h["hi"] - r1h["lo"]) / 3.92
    r0 = r1h["est"]
    s5 = {}
    for r in (0.010, 0.015, 0.020, 0.025, 0.030, 0.035, 0.040):
        se = se0 * sqrt(r / r0) * sqrt(20 / N_TEST_PEOPLE)
        s5[f"{r:.3f}"] = dict(se=round(se, 5), power=round(phi((ALPHA_T1 - 1.96 * se - r) / se), 3))
    # M3 ratio DS / C10 <= 1.10 (upper): F7.2.12 EMG-person SE, scaled to 10 clusters
    se_m = (h1b["hi_emg"] - h1b["lo_emg"]) / 3.92 * sqrt(20 / N_TEST_PEOPLE)
    m3 = {f"{x:.3f}": round(phi((1.10 - 1.96 * se_m - x) / se_m), 3) for x in (1.00, 1.02, 1.03, 1.05, 1.07, 1.127)}
    # leak line: NSU of DS, tier A, upper <= 0.1 %; F7.2.12 had 0 of 21,670 (20 people, plan (8, 32))
    n_ns = int(h1a["n"] * (N_TEST_PEOPLE / 20) * (TEST_PLAN[1] / 32))
    leak = dict(expected_inputs=n_ns, zero_count_upper=round(3.689 / n_ns, 6),
                pass_if_k_le=int(max(k for k in range(60) if _cp_upper(k, n_ns) <= 0.001)),
                power_at_zero_leak=1.0)
    # IUT power by Monte Carlo (independent parts; the S5 parts are positively correlated, so this is a lower guess)
    g = gen("rc_pow", (0,))
    iut = {}
    for r in (0.015, 0.020, 0.025, 0.030):
        for m in (1.03, 1.05, 1.127):
            se = se0 * sqrt(r / r0) * sqrt(20 / N_TEST_PEOPLE)
            rds = 0.47 * r                       # F7.2.12 DS / C10 T1 rate ratio (6.07 / 13.0)
            se_d = se0 * sqrt(rds / r0) * sqrt(20 / N_TEST_PEOPLE)
            z = g.standard_normal((20000, 3))
            ok_c = r + se * z[:, 0] + 1.96 * se <= ALPHA_T1
            ok_d = rds + se_d * z[:, 1] + 1.96 * se_d <= ALPHA_T1
            ok_m = m + se_m * z[:, 2] + 1.96 * se_m <= 1.10
            iut[f"r={r:.3f}|m3={m:.3f}"] = dict(H2_safety=round(float(np.mean(ok_c & ok_d)), 3),
                                                H1_all=round(float(np.mean(ok_c & ok_d & ok_m)), 3))
    out = dict(card="F7.2.15", master=M, inputs=dict(
        f712_C10_T1=dict(est=c10["est"], lo=c10["lo"], hi=c10["hi"]), f712_DS_T1=dict(est=ds["est"], lo=ds["lo"], hi=ds["hi"]),
        f712_M3=dict(est=h1b["est"], lo_emg=h1b["lo_emg"], hi_emg=h1b["hi_emg"]), f712_leak=dict(k=h1a["k"], n=h1a["n"]),
        f713_R1h=dict(est=r1h["est"], lo=r1h["lo"], hi=r1h["hi"]), f713_R23_C1out=dict(est=r23["est"], lo=r23["lo"], hi=r23["hi"]),
        f713_FX2_Flow=dict(est=fx2f["est"], lo=fx2f["lo"], hi=fx2f["hi"]), f713_FX2_Rg=dict(est=fx2r["est"], lo=fx2r["lo"], hi=fx2r["hi"]),
        call_rate_T1_later_sessions=call),
        calibration=cal, s5_margin_power_by_true_rate=s5, m3_se_10_clusters=se_m, m3_power_by_true_ratio=m3,
        leak=leak, iut_power=iut)
    p = HERE / "results" / "power.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(dict(cal=cal, s5=s5, m3=m3, leak=leak, iut=iut), indent=1))


def _cp_upper(k: int, n: int, conf: float = 0.95) -> float:
    from scipy.stats import beta
    return 1.0 if k >= n else float(beta.ppf(conf, k + 1, n - k))


if __name__ == "__main__":
    main()
