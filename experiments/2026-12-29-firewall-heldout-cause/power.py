"""F7.2.13 power (prereg 9). Reads only committed aggregates: the F7.2.12 and F7.2.10 summary.json files.

Normal approximation of the one-sided cluster-bootstrap test of each H-line at the Holm levels 0.05 / 3 (worst)
and 0.05 (best). Every assumption is stated in the output. Run from the repo root:
    .venv/Scripts/python.exe -I experiments/2026-12-29-firewall-heldout-cause/power.py
Writes experiments/2026-12-29-firewall-heldout-cause/results/power.json (aggregates only).
"""
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
F712 = HERE.parent / "2026-12-28-firewall-fresh-emg" / "results" / "summary.json"
F710 = HERE.parent / "2026-12-26-firewall-emg-soft-nosignal" / "results" / "summary.json"
ALPHA_T1 = 0.05


def phi(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def z_of(p: float) -> float:
    lo, hi = -10.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if phi(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def power(delta: float, se: float, level: float) -> float:
    return phi(delta / se - z_of(1.0 - level))


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    s12 = json.loads(F712.read_text(encoding="utf-8"))
    s10 = json.loads(F710.read_text(encoding="utf-8"))
    g = s12["results"]["w2048"]["score"]
    c10 = g["arms"]["C10"]["T1"]
    n23, k23 = int(c10["N"]), int(c10["wrong_commits"])
    emg = g["gates_S5_emg_report"]["C10"]["T1"]
    p23 = k23 / n23
    se_cl23 = (emg["hi"] - emg["lo"]) / (2 * 1.959964)          # EMG-person cluster SE, F7.2.12
    se_bin23 = math.sqrt(p23 * (1 - p23) / n23)
    deff = se_cl23 / se_bin23                                     # SE inflation by person clustering
    drift = s10["results"]["drift"]["score"]["gates_S5"]["C10"]["T1"]
    n_drift = int(s10["results"]["drift"]["score"]["arms"]["C10"]["T1"]["N"])

    # Assumptions (prereg 9).
    n1h = 500          # T1 called slots on held-out session-1 runs, 5 replicates (prereg 5.3 plan; 2,560 active)
    n23_rg = n_drift   # Rg sessions 2-3 T1 called slots: the F7.2.10 drift count as a stand-in
    rows = {}
    levels = {"holm_worst": 0.05 / 3, "alpha": 0.05}
    # H1 shift: Delta_S = R23 - R1h (same fold models). Under "shift only", R1h ~ alpha.
    se1h = math.sqrt(ALPHA_T1 * (1 - ALPHA_T1) / n1h) * deff
    for rho in (0.0, 0.3, 0.5):
        se = math.sqrt(se_cl23 ** 2 + se1h ** 2 - 2 * rho * se_cl23 * se1h)
        rows[f"H1_rho{rho}"] = {f"delta_{d}": {k: round(power(d, se, lv), 3) for k, lv in levels.items()}
                                for d in (0.04, 0.06, 0.08)} | {"se": round(se, 4)}
    # H2 optimism: Delta_O = R23(lambda_in) - R23(lambda_out), same slots and models; SE = f x se_cl23.
    for f in (0.35, 0.5, 0.7):
        se = f * se_cl23
        rows[f"H2_f{f}"] = {f"delta_{d}": {k: round(power(d, se, lv), 3) for k, lv in levels.items()}
                            for d in (0.02, 0.04, 0.06)} | {"se": round(se, 4)}
    # H3 channels (GRABMyo Rg, 16 people): Delta_C = R23(wrist P_w) - R23(28-ch P); paired over the same people.
    p_rg = float(drift["est"])
    se_rg = math.sqrt(0.08 * 0.92 / n23_rg) * deff * math.sqrt(20 / 16)
    for rho in (0.3, 0.5):
        se = math.sqrt(2 * se_rg ** 2 * (1 - rho))
        rows[f"H3_rho{rho}"] = {f"delta_{d}": {k: round(power(d, se, lv), 3) for k, lv in levels.items()}
                                for d in (0.03, 0.05, 0.08)} | {"se": round(se, 4)}
    out = dict(
        card="F7.2.13",
        inputs={str(F712.relative_to(HERE.parent.parent)).replace("\\", "/"): sha(F712),
                str(F710.relative_to(HERE.parent.parent)).replace("\\", "/"): sha(F710)},
        from_summaries=dict(F7212_C10_T1=dict(N=n23, wrong=k23, est=round(p23, 5), emg_ci=[emg["lo"], emg["hi"]],
                                               se_cluster=round(se_cl23, 5), se_binomial=round(se_bin23, 5),
                                               deff_se=round(deff, 3)),
                            F7210_drift_C10_T1=dict(N=n_drift, est=round(p_rg, 5), ci=[drift["lo"], drift["hi"]])),
        assumptions=[
            "normal approximation of the one-sided percentile cluster bootstrap; Holm worst level 0.05/3",
            "held-out session-1 T1 called slots n1h = 500 over 5 replicates; SE inflated by the F7.2.12 design effect",
            "sessions 2-3 SE under the fold models = the F7.2.12 EMG-person cluster SE of C10 T1",
            "H1: correlation rho of the per-person held-out and later-session rates 0 / 0.3 / 0.5",
            "H2: same slots and models, only lambda differs; SE = f x the sessions 2-3 SE, f 0.35 / 0.5 / 0.7",
            "H3: Rg rate 8 % for the SE, n = the F7.2.10 drift T1 count, 16 clusters (x sqrt(20/16)), rho 0.3 / 0.5",
            "effect scenarios: F7.2.12 excess over alpha at T1 is 0.080 (13.0 % - 5 %); the scenarios split it",
        ],
        power=rows)
    p = HERE / "results" / "power.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
