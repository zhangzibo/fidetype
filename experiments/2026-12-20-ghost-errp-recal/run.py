"""Card C2b: ErrP recalibration for the high-p range. Follows prereg.md (frozen).

INTERNAL BENCHMARK ONLY: the dataset is CC BY-NC-ND 4.0. No weights are saved.
Reads the C2 epoch cache and C2 per-trial predictions (read only).
Per-trial outputs and map parameters go to <bci-data>/derived/2026-12-20-ghost-errp-recal/.
Only aggregate numbers go to results/summary.json.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-20-ghost-errp-recal/run.py
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
from scipy import optimize
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
C2 = REPO / "experiments" / "2026-12-19-ghost-errp"
sys.path.insert(0, str(REPO / "src"))

from fidetype.ghost.detectors.errp import (  # noqa: E402
    DEFAULT_CHANNELS,
    DEFAULT_REFERENCE,
    ErrPDetector,
    _logit,
    _sigmoid,
    logistic_fit,
    platt_apply,
    platt_fit,
)

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
C2_OUT = DATA / "derived" / "2026-12-19-ghost-errp"
OUT = DATA / "derived" / "2026-12-20-ghost-errp-recal"
FS = 512.0
FRONTAL = ("Fp1", "Fpz", "Fp2", "AF7", "AF8")
KEEP = tuple(DEFAULT_CHANNELS) + tuple(DEFAULT_REFERENCE) + FRONTAL  # C2 cache channel order
PRE = 410
N_BOOT = 2000
LAM = 1e-3
ISO_MIN = 10
TOPUP_FRAC, TOPUP_MIN_ERR, TOPUP_CAP = 0.20, 10, 0.40
MAPS = ("M0_platt", "M1_beta", "M2_platt_smoothed", "M3_isotonic")
LABEL = "internal benchmark (BNCI 013-2015, CC BY-NC-ND 4.0)"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- maps (fit on s, y)


def fit_platt(s, y):
    a, c = platt_fit(s, y, lam=LAM)
    return {"kind": "platt", "a": a, "c": c}


def _beta_feats(s):
    s = np.asarray(s, dtype=float)
    return np.stack([-np.logaddexp(0.0, -s), np.logaddexp(0.0, s)], axis=1)  # ln sig(s), -ln(1 - sig(s))


def fit_beta(s, y):
    f = _beta_feats(s)
    w, c = logistic_fit(f, y, lam=LAM, balanced=False)
    a, b = float(w[0]), float(w[1])
    rule = "full"
    if a < 0 and b < 0:
        m = fit_platt(s, y)
        m.update({"kind": "beta-fallback-platt", "rule": "both<0"})
        return m
    if a < 0:
        w1, c = logistic_fit(f[:, 1:2], y, lam=LAM, balanced=False)
        a, b, rule = 0.0, float(w1[0]), "a<0 refit b only"
    elif b < 0:
        w1, c = logistic_fit(f[:, 0:1], y, lam=LAM, balanced=False)
        a, b, rule = float(w1[0]), 0.0, "b<0 refit a only"
    if a < 0 or b < 0:
        m = fit_platt(s, y)
        m.update({"kind": "beta-fallback-platt", "rule": rule + " still <0"})
        return m
    return {"kind": "beta", "a": a, "b": b, "c": float(c), "rule": rule}


def fit_platt_smoothed(s, y):
    s = np.asarray(s, dtype=float)
    y = np.asarray(y, dtype=int)
    n1, n0 = int(y.sum()), int(len(y) - y.sum())
    t = np.where(y == 1, (n1 + 1.0) / (n1 + 2.0), 1.0 / (n0 + 2.0))

    def f(th):
        a, c = th
        z = a * s + c
        # soft-target cross-entropy: t*log(1+e^-z) + (1-t)*log(1+e^z)
        loss = t * np.logaddexp(0.0, -z) + (1.0 - t) * np.logaddexp(0.0, z)
        g = _sigmoid(z) - t
        val = float(loss.mean()) + 0.5 * LAM * a * a
        return val, np.array([float((g * s).mean()) + LAM * a, float(g.mean())])

    r = optimize.minimize(f, np.zeros(2), jac=True, method="L-BFGS-B", options={"maxiter": 1000})
    return {"kind": "platt-smoothed", "a": float(r.x[0]), "c": float(r.x[1]), "t_pos": float(t.max()), "t_neg": float(t.min())}


def fit_isotonic(s, y):
    s = np.asarray(s, dtype=float)
    y = np.asarray(y, dtype=float)
    o = np.argsort(s, kind="mergesort")
    blocks = []  # [n, k, sum_s]
    for si, yi in zip(s[o], y[o]):
        blocks.append([1, yi, si])
        while len(blocks) > 1 and blocks[-2][1] / blocks[-2][0] > blocks[-1][1] / blocks[-1][0]:
            n, k, ss = blocks.pop()
            blocks[-1][0] += n
            blocks[-1][1] += k
            blocks[-1][2] += ss
    while len(blocks) > 1:
        small = [i for i, b in enumerate(blocks) if b[0] < ISO_MIN]
        if not small:
            break
        i = small[0]
        j = i + 1 if i + 1 < len(blocks) else i - 1
        lo, hi = min(i, j), max(i, j)
        merged = [blocks[lo][0] + blocks[hi][0], blocks[lo][1] + blocks[hi][1], blocks[lo][2] + blocks[hi][2]]
        blocks[lo : hi + 1] = [merged]
    centers = np.array([b[2] / b[0] for b in blocks])
    vals = np.maximum.accumulate(np.array([(b[1] + 1.0) / (b[0] + 2.0) for b in blocks]))
    return {"kind": "isotonic", "centers": centers.tolist(), "values": vals.tolist(), "n_blocks": len(blocks), "block_n": [int(b[0]) for b in blocks]}


def apply_map(m, s):
    s = np.asarray(s, dtype=float)
    k = m["kind"]
    if k in ("platt", "platt-smoothed", "beta-fallback-platt"):
        return platt_apply(s, m["a"], m["c"])
    if k == "beta":
        f = _beta_feats(s)
        return _sigmoid(m["a"] * f[:, 0] + m["b"] * f[:, 1] + m["c"])
    if k == "isotonic":
        return np.interp(s, np.asarray(m["centers"]), np.asarray(m["values"]))
    raise ValueError(k)


FITTERS = {"M0_platt": fit_platt, "M1_beta": fit_beta, "M2_platt_smoothed": fit_platt_smoothed, "M3_isotonic": fit_isotonic}


def delta_for(p_cal, tau):
    return float(np.quantile(np.abs(_logit(p_cal) - _logit(tau)), 0.20))


# --------------------------------------------------------------------------- metrics


def auc(p, y):
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(p)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def bin_idx(p):
    return np.clip(np.digitize(p, np.linspace(0.0, 1.0, 11)[1:-1]), 0, 9)


def ece(p, y):
    idx = bin_idx(p)
    e = 0.0
    for k in range(10):
        m = idx == k
        if m.any():
            e += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(e)


def hce(p, y):
    idx = bin_idx(p)
    h = idx >= 5
    nh = int(h.sum())
    if nh == 0:
        return float("nan"), 0
    e = 0.0
    for k in range(5, 10):
        m = idx == k
        if m.any():
            e += (m.sum() / nh) * abs(p[m].mean() - y[m].mean())
    return float(e), nh


def bins(p, y):
    idx = bin_idx(p)
    out = []
    for k in range(10):
        m = idx == k
        out.append(
            {
                "lo": round(k / 10, 1),
                "hi": round((k + 1) / 10, 1),
                "n": int(m.sum()),
                "n_err": int(y[m].sum()),
                "mean_p": float(p[m].mean()) if m.any() else None,
                "observed_rate": float(y[m].mean()) if m.any() else None,
            }
        )
    return out


def bal_acc(pred, y):
    if len(y) == 0 or y.min() == y.max():
        return float("nan")
    return float(0.5 * ((pred[y == 1] == 1).mean() + (pred[y == 0] == 0).mean()))


def point_metrics(p, y, g, s_mask):
    """All scalar metrics for one map on one index set (arrays already restricted)."""
    per = [auc(p[g == k], y[g == k]) for k in np.unique(g)]
    h, nh = hce(p, y)
    fixed = float(p[s_mask].mean() - y[s_mask].mean()) if s_mask.any() else float("nan")
    return {"ece": ece(p, y), "hce": h, "n_high": nh, "brier": float(np.mean((p - y) ** 2)), "auc": float(np.nanmean(per)), "fixed_set_gap": fixed}


def evaluate(pmaps: dict, ab: dict, tau: np.ndarray, y: np.ndarray, g: np.ndarray, s_mask: np.ndarray, base: str = "M0_platt") -> dict:
    """Point metrics, paired stratified bootstrap CIs (of each metric and of Δ vs base), verdict lines."""
    names = list(pmaps)
    res = {}
    for m in names:
        p = pmaps[m]
        r = point_metrics(p, y, g, s_mask)
        pred = (p >= tau).astype(int)
        r["balanced_accuracy"] = bal_acc(pred, y)
        r["abstain_rate"] = float(ab[m].mean())
        r["balanced_accuracy_non_abstained"] = bal_acc(pred[~ab[m]], y[~ab[m]])
        r["per_subject_auc"] = {int(k): auc(p[g == k], y[g == k]) for k in np.unique(g)}
        r["reliability_bins"] = bins(p, y)
        res[m] = r
    keys = ("ece", "hce", "brier", "auc", "fixed_set_gap")
    rng = np.random.default_rng(0)
    gidx = [np.flatnonzero(g == k) for k in np.unique(g)]
    boot = {m: {k: np.empty(N_BOOT) for k in keys} for m in names}
    for b in range(N_BOOT):
        ix = np.concatenate([rng.choice(i, size=len(i), replace=True) for i in gidx])
        yy, gg, ss = y[ix], g[ix], s_mask[ix]
        for m in names:
            r = point_metrics(pmaps[m][ix], yy, gg, ss)
            for k in keys:
                boot[m][k][b] = r[k]

    def ci(v):
        ok = np.isfinite(v)
        lo, hi = np.percentile(v[ok], [2.5, 97.5]) if ok.any() else (float("nan"), float("nan"))
        return [float(lo), float(hi)], int((~ok).sum())

    for m in names:
        res[m]["ci95"] = {}
        for k in keys:
            c, nd = ci(boot[m][k])
            res[m]["ci95"][k] = c
            if k == "hce":
                res[m]["ci95"]["hce_dropped_reps"] = nd
        if m == base:
            continue
        d = {}
        for k in keys:
            c, nd = ci(boot[m][k] - boot[base][k])
            d[k] = {"point": res[m][k] - res[base][k], "ci95": c, "dropped_reps": nd}
        res[m]["delta_vs_" + base] = d
        rules = {
            "P1_dHCE_upper_lt_0": bool(d["hce"]["ci95"][1] < 0),
            "P2_dECE_le_0.010": bool(d["ece"]["point"] <= 0.010),
            "P3_dBrier_le_0.002": bool(d["brier"]["point"] <= 0.002),
            "P4_n_high_ge_100": bool(res[m]["n_high"] >= 100),
        }
        res[m]["verdict"] = {"rules": rules, "PASS": bool(all(rules.values()))}
    return res


# --------------------------------------------------------------------------- splits (C2 run.py rule)


def splits(d):
    s, se, r = d["subject"], d["session"], d["run"]
    out = {"subject_specific": [], "loso": [], "generic": []}
    for k in range(1, 7):
        out["subject_specific"].append(
            {"test_subject": k, "fit": np.flatnonzero((s == k) & (se == 1) & (r <= 7)), "cal": np.flatnonzero((s == k) & (se == 1) & (r >= 8)), "test": np.flatnonzero((s == k) & (se == 2))}
        )
        cal_s = k % 6 + 1
        out["loso"].append({"test_subject": k, "fit": np.flatnonzero((s != k) & (s != cal_s)), "cal": np.flatnonzero(s == cal_s), "test": np.flatnonzero(s == k)})
    out["generic"].append({"test_subject": 0, "fit": np.flatnonzero((se == 1) & (r <= 7)), "cal": np.flatnonzero((se == 1) & (r >= 8)), "test": np.flatnonzero(se == 2)})
    return out


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not math.isfinite(float(o)) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def main() -> int:
    t0 = time.time()
    # R2: freeze hashes
    fz = json.loads((HERE / "freeze.json").read_text())["sha256"]
    r2 = {"prereg": sha256(HERE / "prereg.md") == fz["prereg.md"], "c2_prereg": sha256(C2 / "prereg.md") == fz["../2026-12-19-ghost-errp/prereg.md"]}
    if not all(r2.values()):
        print(f"R2 failed: {r2}; stop")
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    z = np.load(C2_OUT / "epochs_cache.npz", allow_pickle=False)
    d = {k: z[k] for k in z.files}
    y = d["y"].astype(int)
    post = d["x"][:, :, PRE:]
    print(f"epochs {len(y)}; preprocessing ...", flush=True)
    det0 = ErrPDetector()
    prep = np.stack([det0.preprocess(post[i], FS, list(KEEP)) for i in range(len(y))])
    print(f"preprocessed {prep.shape} ({time.time() - t0:.0f} s)", flush=True)
    c2p = np.load(C2_OUT / "per_trial_predictions.npz", allow_pickle=False)

    results = {
        "label": LABEL,
        "prereg_sha256": fz["prereg.md"],
        "c2_prereg_sha256": fz["../2026-12-19-ghost-errp/prereg.md"],
        "run_py_sha256": sha256(Path(__file__)),
        "R2_freeze_hashes_match": r2,
        "splits": {},
    }
    per_trial: dict[str, np.ndarray] = {}
    params: dict = {}
    sp = splits(d)
    for split, folds in sp.items():
        P = {m: [] for m in MAPS}
        AB = {m: [] for m in MAPS}
        TAU, Y, G, TE = [], [], [], []
        M4 = {"p0": [], "p4": [], "ab0": [], "ab4": [], "tau": [], "y": [], "g": [], "info": []}
        params[split] = []
        for f in folds:
            tr, ca, te = f["fit"], f["cal"], f["test"]
            det = ErrPDetector(calibration="platt")  # C2 path; the shipped default became "beta" after this card
            det.fit_classifier_arrays(prep[tr], y[tr])
            det.calibrate_arrays(prep[ca], y[ca])  # C2 path: tau, C2 Platt
            tau = float(det.tau)
            s_ca, s_te = det._scores(prep[ca]), det._scores(prep[te])
            p_c2, ab_c2 = det.predict_arrays(prep[te])
            fp = {"test_subject": f["test_subject"], "tau": tau}
            for m in MAPS:
                mp = FITTERS[m](s_ca, y[ca])
                fp[m] = mp
                p_ca, p_te = apply_map(mp, s_ca), apply_map(mp, s_te)
                dl = delta_for(p_ca, tau)
                if m == "M0_platt":
                    assert np.max(np.abs(p_te - p_c2)) < 1e-12 and abs(dl - det.delta) < 1e-12
                P[m].append(p_te)
                AB[m].append(np.abs(_logit(p_te) - _logit(tau)) < dl)
            TAU.append(np.full(len(te), tau))
            Y.append(y[te])
            G.append(d["subject"][te].astype(int))
            TE.append(te)
            if split == "subject_specific":
                # M4: session-2 top-up (te is in cache = recording order)
                runs = d["run"][te]
                assert np.all(np.diff(runs.astype(int)) >= 0)
                n2 = len(te)
                m_ = math.ceil(TOPUP_FRAC * n2)
                cap = math.ceil(TOPUP_CAP * n2)
                while y[te[:m_]].sum() < TOPUP_MIN_ERR and m_ < cap:
                    m_ += 1
                fallback = bool(y[te[:m_]].sum() < TOPUP_MIN_ERR)
                T, R = np.arange(m_), np.arange(m_, n2)
                if fallback:
                    mp4 = {"kind": "platt", "a": det._cal[0], "c": det._cal[1], "fallback": "M0"}
                    dl4 = float(det.delta)
                else:
                    mp4 = fit_platt(s_te[T], y[te[T]])
                    dl4 = delta_for(apply_map(mp4, s_te[T]), tau)
                p4 = apply_map(mp4, s_te[R])
                M4["p0"].append(p_c2[R])
                M4["ab0"].append(ab_c2[R])
                M4["p4"].append(p4)
                M4["ab4"].append(np.abs(_logit(p4) - _logit(tau)) < dl4)
                M4["tau"].append(np.full(len(R), tau))
                M4["y"].append(y[te[R]])
                M4["g"].append(np.full(len(R), f["test_subject"]))
                info = {
                    "subject": f["test_subject"],
                    "n_session2": n2,
                    "n_topup": int(m_),
                    "topup_fraction": m_ / n2,
                    "n_topup_errors": int(y[te[:m_]].sum()),
                    "n_scored": int(len(R)),
                    "fallback_to_M0": fallback,
                    "map": mp4,
                    "delta": dl4,
                }
                M4["info"].append(info)
            params[split].append(fp)
            print(f"[{split}] fold {f['test_subject']} done ({time.time() - t0:.0f} s)", flush=True)

        yy, gg, tt = np.concatenate(Y), np.concatenate(G), np.concatenate(TAU)
        pm = {m: np.concatenate(P[m]) for m in MAPS}
        am = {m: np.concatenate(AB[m]) for m in MAPS}
        s_mask = pm["M0_platt"] >= 0.5
        res: dict = {}
        # R0: reproduce C2 per-trial p
        r0 = float(np.max(np.abs(pm["M0_platt"] - c2p[f"{split}__detector_xdawn_ts__p"])))
        assert np.array_equal(yy, c2p[f"{split}__y"])
        res["R0_max_abs_diff_vs_C2"] = r0
        if split == "subject_specific" and not r0 <= 1e-9:
            print(f"R0 failed: {r0}; stop")
            return 3
        res["maps"] = evaluate(pm, am, tt, yy, gg, s_mask)
        betas = [fp["M1_beta"] for fp in params[split]]
        # R1 applies when every fitted beta map is increasing: a >= 0 and b >= 0 (fallback: a = b = Platt slope).
        mono = all(b["a"] >= 0 and b.get("b", b["a"]) >= 0 and (b["a"] + b.get("b", b["a"])) > 0 for b in betas)
        dauc = res["maps"]["M1_beta"]["auc"] - res["maps"]["M0_platt"]["auc"]
        res["R1_M1_abs_dAUC"] = abs(dauc)
        res["R1_pass"] = bool(abs(dauc) <= 0.005) if mono else None
        if split == "subject_specific" and res["R1_pass"] is False:
            print(f"R1 failed: dAUC {dauc}; stop")
            return 4
        for m in MAPS:
            per_trial[f"{split}__{m}__p"] = pm[m]
            per_trial[f"{split}__{m}__abstain"] = am[m]
        per_trial[f"{split}__y"] = yy
        per_trial[f"{split}__subject"] = gg
        per_trial[f"{split}__index"] = np.concatenate(TE)
        if split == "subject_specific":
            y4, g4 = np.concatenate(M4["y"]), np.concatenate(M4["g"])
            p0, p4 = np.concatenate(M4["p0"]), np.concatenate(M4["p4"])
            ev = evaluate(
                {"M0_platt": p0, "M4_platt_session_topup": p4},
                {"M0_platt": np.concatenate(M4["ab0"]), "M4_platt_session_topup": np.concatenate(M4["ab4"])},
                np.concatenate(M4["tau"]),
                y4,
                g4,
                p0 >= 0.5,
            )
            res["M4_on_R"] = {"per_subject": [{k: v for k, v in i.items() if k != "map"} for i in M4["info"]], "maps": ev}
            params["M4"] = M4["info"]
            per_trial["M4__M0_p"], per_trial["M4__M4_p"], per_trial["M4__y"], per_trial["M4__subject"] = p0, p4, y4, g4
        res["beta_fit_rules"] = [b.get("rule", b["kind"]) for b in betas]
        results["splits"][split] = res
        v = res["maps"]["M1_beta"]["verdict"]
        print(f"[{split}] M1 verdict {v}  R0 {r0:.2e}", flush=True)

    ss = results["splits"]["subject_specific"]
    results["C2b_verdict"] = "PASS" if ss["maps"]["M1_beta"]["verdict"]["PASS"] else "FAIL"
    results["M4_verdict"] = "PASS" if ss["M4_on_R"]["maps"]["M4_platt_session_topup"]["verdict"]["PASS"] else "FAIL"
    results["secondary_verdicts"] = {
        sp_: {m: ("PASS" if results["splits"][sp_]["maps"][m]["verdict"]["PASS"] else "FAIL") for m in MAPS if m != "M0_platt"} for sp_ in results["splits"]
    }
    results["runtime_s"] = round(time.time() - t0, 1)
    np.savez(OUT / "per_trial_predictions.npz", **per_trial)
    (OUT / "map_params.json").write_text(json.dumps(jsonable(params), indent=1))
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "summary.json").write_text(json.dumps(jsonable(results), indent=1))
    print(json.dumps({k: results[k] for k in ("C2b_verdict", "M4_verdict", "secondary_verdicts", "runtime_s")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
