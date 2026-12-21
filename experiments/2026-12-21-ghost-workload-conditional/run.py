"""P21-10c (card C5c): conditional permutation test of the C5 EEG gain. Follows prereg.md (frozen 2026-12-20).

Numbers are an "internal benchmark" until the STEW licence version is confirmed.
Reuses the C5 feature cache and C5 per-window predictions read-only, and the C5
run.py functions (features, splits, model, metric). Null arrays go to
<bci-data>/derived/ghost-workload-conditional/. Only aggregate numbers go to
results/. run.py writes its own log to results/run.log (and stdout).

Run from the repo root (Git Bash):

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 .venv/Scripts/python.exe -I \
        experiments/2026-12-21-ghost-workload-conditional/run.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
C5_DIR = HERE.parent / "2026-12-20-ghost-workload"
C5B_DIR = HERE.parent / "2026-12-20-ghost-workload-gain"

_spec = importlib.util.spec_from_file_location("c5_run", C5_DIR / "run.py")
assert _spec is not None and _spec.loader is not None
c5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(c5)

from fidetype.ghost.detectors.workload import WorkloadDetector  # noqa: E402  (src path set by C5 run.py)

OUT = c5.DATA / "derived" / "ghost-workload-conditional"
CACHE = c5.OUT / "features_cache.npz"
PREDS = c5.OUT / "per_window_predictions.npz"
N_A = 14
B = 10
ROLES = ("fit", "cal", "test")
SEEDS = {"CP": range(1, 1000), "S1": range(10001, 10200)}
G2_RANGE = (-0.0642, 0.020)
G3_MIN = 0.40
MARGIN = 0.02
N_BOOT = 10_000
LOG = HERE / "results" / "run.log"


def log(msg: str) -> None:
    print(msg, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def check_hashes() -> dict[str, str]:
    fz = json.loads((HERE / "freeze.json").read_text())
    got = {"prereg": c5.sha256(HERE / "prereg.md"), "c5_prereg": c5.sha256(C5_DIR / "prereg.md"),
           "c5b_prereg": c5.sha256(C5B_DIR / "prereg.md"), "zip": c5.sha256(c5.ZIP)}
    want = {"prereg": fz["sha256"]["prereg.md"],
            "c5_prereg": fz["parent_sha256"]["../2026-12-20-ghost-workload/prereg.md"],
            "c5b_prereg": fz["parent_sha256"]["../2026-12-20-ghost-workload-gain/prereg.md"],
            "zip": fz["data_sha256"]["STEW Dataset.zip"]}
    bad = [k for k in got if got[k] != want[k]]
    if bad:
        raise SystemExit(f"SHA-256 mismatch for {bad}; stop")
    return got


def main() -> int:
    t0 = time.time()
    (HERE / "results").mkdir(exist_ok=True)
    LOG.write_text("", encoding="utf-8")
    hashes = check_hashes()
    d = dict(np.load(CACHE))
    if not d["finite"].all():
        raise SystemExit("C5 cache has dropped windows; layout assumption broken")
    y, subj = d["y"].astype(int), d["subject"].astype(int)
    Xs = c5.design(d)
    F = c5.folds()
    A = Xs["A"]
    blocks = {"AE": Xs["AE"][:, N_A:], "AE_strict": Xs["AE_strict"][:, N_A:]}
    fset = {"AE": "full", "AE_strict": "strict"}
    n = len(y)
    ones = np.ones((n, 1))
    A1 = np.concatenate([ones, A], axis=1)

    # --- per-fold A-only strata (prereg section 3, steps 1-2) --------------------------------
    masks, s_k, bins = [], [], []
    for f in F:
        m = {r: np.isin(subj, f[k]) for r, k in zip(ROLES, ("fit", "cal", "test"))}
        det = WorkloadDetector(feature_set="artefact")
        det.fit_features(A[m["fit"]], y[m["fit"]]).calibrate_features(A[m["cal"]], y[m["cal"]])
        s = det.proba_features(A)
        bk = {}
        for r in ROLES:
            idx = np.where(m[r])[0]
            bk[r] = np.array_split(idx[np.argsort(s[idx], kind="stable")], B)
        masks.append(m)
        s_k.append(s)
        bins.append(bk)
    a_p = np.full(n, np.nan)
    for m, s in zip(masks, s_k):
        a_p[m["test"]] = s[m["test"]]
    c5p = np.load(PREDS)
    assert np.array_equal(c5p["subject"], subj) and np.array_equal(c5p["y"], y)
    g0_diff = float(np.max(np.abs(a_p - c5p["A__p"])))
    g0 = g0_diff <= 1e-9

    # G3 stratum mix (pooled over folds, per role)
    mix, hi_frac = {}, {}
    for r in ROLES:
        fr = np.array([[y[b].mean(), len(b)] for bk in bins for b in bk[r]])
        ok = (fr[:, 0] >= 0.2) & (fr[:, 0] <= 0.8)
        mix[r] = float(fr[ok, 1].sum() / fr[:, 1].sum())
        hi_frac[r] = [round(float(v), 4) for v in fr[:, 0].reshape(len(F), B).mean(0)]
    g3 = all(v >= G3_MIN for v in mix.values())
    log(f"G0 max|s_k - C5 A__p| = {g0_diff:.3g} ({g0}); G3 mix {mix} ({g3}) ({time.time() - t0:.0f} s)")

    # --- residuals (step 3) ------------------------------------------------------------------
    Ehat, R = {}, {}
    for mname, E in blocks.items():
        Ehat[mname], R[mname] = [], []
        for m in masks:
            coef = np.linalg.lstsq(A1[m["fit"]], E[m["fit"]], rcond=None)[0]
            eh = A1 @ coef
            Ehat[mname].append(eh)
            R[mname].append(E - eh)

    auc_a = c5.per_subject_auc(c5.run_model(A, y, subj, "artefact", F)[0], y, subj)

    def score(Eper: list[np.ndarray], fs_: str, use_a: bool = True) -> np.ndarray:
        """Eper[k] is the (n, D) EEG block for fold k. Returns per-person AUC of A+E (or E alone)."""
        p = np.full(n, np.nan)
        for m, Ek in zip(masks, Eper):
            X = np.concatenate([A, Ek], axis=1) if use_a else Ek
            det = WorkloadDetector(feature_set=fs_)
            det.fit_features(X[m["fit"]], y[m["fit"]]).calibrate_features(X[m["cal"]], y[m["cal"]])
            p[m["test"]] = det.proba_features(X[m["test"]])
        return c5.per_subject_auc(p, y, subj)

    obs = {mn: float((score([E] * len(F), fset[mn]) - auc_a).mean()) for mn, E in blocks.items()}
    c5agg = json.loads((C5_DIR / "results" / "aggregate.json").read_text())["primary_fit_split_norm"]
    c5d = {"AE": c5agg["delta"], "AE_strict": c5agg["delta_strict"]}
    g1 = all(abs(obs[mn] - c5d[mn]["value"]) <= 1e-9 for mn in obs)
    log(f"observed {obs}; G1 {g1} ({time.time() - t0:.0f} s)")

    results: dict = {
        "label": c5.LABEL, "prereg_sha256": hashes["prereg"], "c5_prereg_sha256": hashes["c5_prereg"],
        "c5b_prereg_sha256": hashes["c5b_prereg"], "stew_zip_sha256": hashes["zip"],
        "run_py_sha256": c5.sha256(Path(__file__)), "c5_run_py_sha256": c5.sha256(C5_DIR / "run.py"),
        "B": B, "observed": {"delta": obs["AE"], "delta_strict": obs["AE_strict"]},
        "c5_reference": {"delta": c5d["AE"], "delta_strict": c5d["AE_strict"]},
        "diagnostics": {"G0_max_abs_diff": g0_diff, "stratum_mix_share": mix,
                        "hi_fraction_by_bin_rank_mean_over_folds": hi_frac},
    }

    def write(runs: dict, verdict: str, extra: dict) -> None:
        results.update(extra)
        results["verdict"] = {"c5c": verdict, **results.get("verdict", {})}
        results["runtime_s"] = round(time.time() - t0, 1)
        OUT.mkdir(parents=True, exist_ok=True)
        np.savez(OUT / "null_deltas.npz", **{k: np.array(v) for k, v in runs.items()})
        (HERE / "results" / "aggregate.json").write_text(json.dumps(results, indent=1))
        (HERE / "results" / "null_distribution.json").write_text(json.dumps(
            {"label": c5.LABEL, "seeds": {"CP": [1, 999], "S1": [10001, 10199]},
             **{k: [round(x, 6) for x in v] for k, v in runs.items()}}, indent=1))
        log(json.dumps({k: results[k] for k in ("observed", "gates", "verdict", "runtime_s")}, indent=1))

    if not (g0 and g1 and g3):
        write({}, "INVALID", {"gates": {"G0": g0, "G1": g1, "G3": g3}})
        return 0

    # --- nulls -------------------------------------------------------------------------------
    def permuted(mname: str, rng: np.random.Generator, residual: bool) -> list[np.ndarray]:
        out = []
        for k in range(len(F)):
            src = R[mname][k] if residual else blocks[mname]
            new = np.empty_like(src)
            for r in ROLES:
                for b in bins[k][r]:
                    new[b] = src[b[rng.permutation(len(b))]]
            out.append(Ehat[mname][k] + new if residual else new)
        return out

    def run_null(name: str, mname: str, seeds: range, residual: bool) -> list[float]:
        vals = [float((score(permuted(mname, np.random.default_rng(s), residual), fset[mname]) - auc_a).mean())
                for s in seeds]
        log(f"null {name}: {len(vals)} reps ({time.time() - t0:.0f} s)")
        return vals

    def summ(v: list[float], o: float) -> dict:
        a = np.array(v)
        return {"n": int(len(a)), "mean": float(a.mean()), "p2.5": float(np.percentile(a, 2.5)),
                "p97.5": float(np.percentile(a, 97.5)), "max": float(a.max()),
                "p_value": float((1 + (a >= o).sum()) / (len(a) + 1)), "margin_obs_minus_mean": float(o - a.mean())}

    runs = {"CP_AE": run_null("CP_AE", "AE", SEEDS["CP"], True)}
    nulls = {"CP_AE": summ(runs["CP_AE"], obs["AE"])}
    g2 = G2_RANGE[0] <= nulls["CP_AE"]["mean"] <= G2_RANGE[1]
    gates = {"G0": g0, "G1": g1, "G2": bool(g2), "G3": g3}
    if not g2:
        write(runs, "INVALID", {"nulls": nulls, "gates": gates})
        return 0
    runs["CP_AE_strict"] = run_null("CP_AE_strict", "AE_strict", SEEDS["CP"], True)
    runs["S1_AE"] = run_null("S1_AE", "AE", SEEDS["S1"], False)
    nulls["CP_AE_strict"] = summ(runs["CP_AE_strict"], obs["AE_strict"])
    nulls["S1_AE"] = summ(runs["S1_AE"], obs["AE"])

    # --- S2 held-out residualised control ----------------------------------------------------
    Rk, dropped = [], []
    for k, m in enumerate(masks):
        rsd = R["AE"][k][m["fit"]].std(0)
        esd = blocks["AE"][m["fit"]].std(0)
        keep = rsd >= 1e-6 * esd
        dropped.append(int((~keep).sum()))
        Rk.append(R["AE"][k][:, keep])
    auc_ar = score(Rk, "full")
    auc_r = score(Rk, "full", use_a=False)
    ix = np.random.default_rng(0).integers(0, len(c5.SUBJECTS), (N_BOOT, len(c5.SUBJECTS)))
    ci = lambda v: [float(x) for x in np.percentile(v[ix].mean(1), [2.5, 97.5])]  # noqa: E731
    s2 = {"dropped_residual_columns_per_fold": dropped,
          "A_plus_R": {"mean_auc": float(auc_ar.mean()), "ci95": ci(auc_ar)},
          "delta_R": {"value": float((auc_ar - auc_a).mean()), "ci95": ci(auc_ar - auc_a)},
          "R_only": {"mean_auc": float(auc_r.mean()), "ci95": ci(auc_r)},
          "A_only_mean_auc": float(auc_a.mean())}

    def passes(mn: str, key: str) -> bool:
        return bool(nulls[key]["p_value"] <= 0.05 and nulls[key]["margin_obs_minus_mean"] >= MARGIN
                    and c5d[mn]["ci95"][0] > 0 and c5d[mn]["value"] >= 0.02)

    ok = passes("AE", "CP_AE")
    strict = ok and passes("AE_strict", "CP_AE_strict")
    results["verdict"] = {"strict_label": bool(strict), "rules": "prereg section 6"}
    write(runs, "PASS" if ok else "FAIL", {"nulls": nulls, "gates": gates, "S2_residualised_control": s2})
    return 0


if __name__ == "__main__":
    sys.exit(main())
