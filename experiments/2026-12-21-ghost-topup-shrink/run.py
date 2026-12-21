"""Card G1.1.4: shrink the top-up map toward the session-1 map. Follows prereg.md (frozen 2026-12-20).

INTERNAL BENCHMARK ONLY: the dataset is CC BY-NC-ND 4.0. No weights are saved.
Reads the C2 epoch cache, the C2 per-trial output and the G1.1.3 per-trial output (read only).
Per-trial outputs, map parameters, CV weights and fallbacks go to <bci-data>/derived/2026-12-21-ghost-topup-shrink/.
Only aggregate numbers go to results/summary.json; the console output goes to results/run.log.

Hashes (I0, run_py_sha256) are SHA-256 over the working-tree bytes of the files, as read from disk.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-21-ghost-topup-shrink/run.py
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
from scipy import optimize

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
C2 = REPO / "experiments" / "2026-12-19-ghost-errp"
C2B = REPO / "experiments" / "2026-12-20-ghost-errp-recal"
G113 = REPO / "experiments" / "2026-12-21-ghost-topup-curve"
sys.path.insert(0, str(REPO / "src"))

from fidetype.ghost.detectors.errp import ErrPDetector, _logit, _sigmoid  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


c2b = _load("c2b_run", C2B / "run.py")  # fit_platt, apply_map, delta_for, ece, hce, bins, auc, bal_acc
g113 = _load("g113_run", G113 / "run.py")  # point_metrics (incl. gap_0.3, gap_H), ci, EXPECTED label counts

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
C2_OUT = DATA / "derived" / "2026-12-19-ghost-errp"
G113_OUT = DATA / "derived" / "2026-12-21-ghost-topup-curve"
OUT = DATA / "derived" / "2026-12-21-ghost-topup-shrink"
FS = 512.0
N_BOOT = 2000
SIZES = (0.10, 0.20, 0.40)
R_START = 0.40
MIN_ERR, MIN_COR = 10, 10
GRID = (0.25, 0.50, 0.75)
CV_GRID = (0.0, 0.25, 0.50, 0.75, 1.0)
N0S = (50, 100, 200)
LAM = 1e-3
P4_MIN = 60
HCE_TARGET, HCE_UPPER = 0.10, 0.15
FLAG = 0.05
PRIMARY = "W050_20"
LABEL = "internal benchmark (BNCI 013-2015, CC BY-NC-ND 4.0)"
KEYS = ("ece", "hce", "brier", "auc", "gap_0.3", "gap_H", "n_high")


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tag(f: float) -> str:
    return f"{int(round(f * 100)):02d}"


def blend(m0, mt, w):
    return {"kind": "platt", "a": w * mt["a"] + (1 - w) * m0["a"], "c": w * mt["c"] + (1 - w) * m0["c"], "w": w}


def fit_pool(s_t, y_t, s_c, y_c, n0):
    """Weighted Platt: top-up trials weight 1, calibration trials weight n0 / n_cal; weighted mean loss + 0.5*LAM*a^2."""
    s = np.concatenate([s_t, s_c]).astype(float)
    y = np.concatenate([y_t, y_c]).astype(float)
    sw = np.concatenate([np.ones(len(s_t)), np.full(len(s_c), n0 / len(s_c))])
    sw = sw / sw.sum()
    sg = 2.0 * y - 1.0

    def f(th):
        a, c = th
        z = a * s + c
        loss = np.logaddexp(0.0, -sg * z)
        gz = -sg * _sigmoid(-sg * z)
        return float(sw @ loss) + 0.5 * LAM * a * a, np.array([float(sw @ (gz * s)) + LAM * a, float(sw @ gz)])

    r = optimize.minimize(f, np.zeros(2), jac=True, method="L-BFGS-B", options={"maxiter": 1000})
    return {"kind": "platt", "a": float(r.x[0]), "c": float(r.x[1]), "n0": n0}


def logloss(m, s, y):
    z = m["a"] * s + m["c"]
    return float(np.sum(np.logaddexp(0.0, -(2.0 * y - 1.0) * z)))


def cv_weight(m0, s_t, y_t):
    blocks = np.array_split(np.arange(len(s_t)), 5)
    tot = np.zeros(len(CV_GRID))
    used = 0
    for j, blk in enumerate(blocks):
        tr = np.concatenate([b for i, b in enumerate(blocks) if i != j])
        if y_t[tr].min() == y_t[tr].max():
            continue
        mt = c2b.fit_platt(s_t[tr], y_t[tr])
        used += 1
        for i, w in enumerate(CV_GRID):
            tot[i] += logloss(blend(m0, mt, w), s_t[blk], y_t[blk])
    return float(CV_GRID[int(np.argmin(tot))]), tot.tolist(), used


def main() -> int:
    t0 = time.time()
    (HERE / "results").mkdir(exist_ok=True)
    log = g113.Tee(HERE / "results" / "run.log")
    log(f"G1.1.4 shrink run; {LABEL}")
    fz = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))["sha256"]
    i0 = {
        "prereg": sha256(HERE / "prereg.md") == fz["prereg.md"],
        "c2_prereg": sha256(C2 / "prereg.md") == fz["../2026-12-19-ghost-errp/prereg.md"],
        "c2b_prereg": sha256(C2B / "prereg.md") == fz["../2026-12-20-ghost-errp-recal/prereg.md"],
        "g112_prereg": sha256(G113 / "prereg.md") == fz["../2026-12-21-ghost-topup-curve/prereg.md"],
    }
    log(f"I0 freeze hashes: {i0}")
    if not all(i0.values()):
        log("I0 failed; stop")
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    z = np.load(C2_OUT / "epochs_cache.npz", allow_pickle=False)
    d = {k: z[k] for k in z.files}
    y = d["y"].astype(int)
    S, SE, RUN = d["subject"], d["session"], d["run"]
    post = d["x"][:, :, c2b.PRE :]
    det0 = ErrPDetector(calibration="platt")
    prep = np.stack([det0.preprocess(post[i], FS, list(c2b.KEEP)) for i in range(len(y))])
    log(f"preprocessed {prep.shape} ({time.time() - t0:.0f} s)")
    c2p = np.load(C2_OUT / "per_trial_predictions.npz", allow_pickle=False)
    g3p = np.load(G113_OUT / "per_trial_predictions.npz", allow_pickle=False)
    E = g113.EXPECTED

    maps = ["M0"]
    for f in SIZES:
        maps += [f"W{int(w * 100):03d}_{tag(f)}" for w in (0.0,) + GRID + (1.0,)]
        maps += [f"P{n0:03d}_{tag(f)}" for n0 in N0S] + [f"CV_{tag(f)}"]
    P = {m: [] for m in maps}
    AB = {m: [] for m in maps}
    Y, G, TAU, IDX, params = [], [], [], [], []
    i1 = 0.0
    i3 = True
    off = 0
    for k in range(1, 7):
        tr = np.flatnonzero((S == k) & (SE == 1) & (RUN <= 7))
        ca = np.flatnonzero((S == k) & (SE == 1) & (RUN >= 8))
        te = np.flatnonzero((S == k) & (SE == 2))
        assert np.all(np.diff(RUN[te].astype(int)) >= 0)
        det = ErrPDetector(calibration="platt")
        det.fit_classifier_arrays(prep[tr], y[tr])
        det.calibrate_arrays(prep[ca], y[ca])
        tau = float(det.tau)
        s_ca, s_te, y_te, y_ca = det._scores(prep[ca]), det._scores(prep[te]), y[te], y[ca]
        n2 = len(te)
        b = math.ceil(R_START * n2)
        R = np.arange(b, n2)
        m0 = {"kind": "platt", "a": float(det._cal[0]), "c": float(det._cal[1])}
        d0 = float(det.delta)
        i1 = max(i1, float(np.max(np.abs(c2b.apply_map(m0, s_te)[R] - c2p["subject_specific__detector_xdawn_ts__p"][off : off + n2][R]))))
        j = k - 1
        i3 &= n2 == E["n2"][j] and [len(R), int(y_te[R].sum())] == [E["R"][0][j], E["R"][1][j]]
        fit = {"M0": (m0, d0, False)}
        info = {"subject": k, "tau": tau}
        for f in SIZES:
            t = math.ceil(f * n2)
            T = np.arange(0, t)
            ne, nc = int(y_te[T].sum()), int(t - y_te[T].sum())
            i3 &= [t, ne] == [E["T"][f][0][j], E["T"][f][1][j]]
            usable = ne >= MIN_ERR and nc >= MIN_COR
            mt = c2b.fit_platt(s_te[T], y_te[T]) if usable else None

            def put(name, mp, fb):
                if fb:
                    fit[name] = (dict(m0, fallback="M0"), d0, True)
                else:
                    fit[name] = (mp, c2b.delta_for(c2b.apply_map(mp, s_te[T]), tau), False)

            for w in (0.0,) + GRID + (1.0,):
                put(f"W{int(w * 100):03d}_{tag(f)}", blend(m0, mt, w) if usable else None, not usable)
            for n0 in N0S:  # pooling arm: no minimum-error rule (prereg 3a); needs both classes
                ok = ne >= 1 and nc >= 1
                put(f"P{n0:03d}_{tag(f)}", fit_pool(s_te[T], y_te[T], s_ca, y_ca, n0) if ok else None, not ok)
            if usable:
                wcv, losses, used = cv_weight(m0, s_te[T], y_te[T])
                put(f"CV_{tag(f)}", blend(m0, mt, wcv), False)
                info[f"CV_{tag(f)}"] = {"w": wcv, "cv_logloss": losses, "blocks_used": used}
            else:
                put(f"CV_{tag(f)}", None, True)
                info[f"CV_{tag(f)}"] = {"w": None, "fallback": "M0"}
        for m in maps:
            mp, dl, _ = fit[m]
            p = c2b.apply_map(mp, s_te[R])
            P[m].append(p)
            AB[m].append(np.abs(_logit(p) - _logit(tau)) < dl)
        Y.append(y_te[R])
        G.append(np.full(len(R), k))
        TAU.append(np.full(len(R), tau))
        IDX.append(te[R])
        info["maps"] = {m: {"map": fit[m][0], "delta": fit[m][1], "fallback_to_M0": fit[m][2]} for m in maps}
        params.append(info)
        off += n2
        log(f"subject {k} done ({time.time() - t0:.0f} s); CV w: {[info[f'CV_{tag(f)}']['w'] for f in SIZES]}")

    yy, gg, tt = np.concatenate(Y), np.concatenate(G), np.concatenate(TAU)
    pm = {m: np.concatenate(P[m]) for m in maps}
    am = {m: np.concatenate(AB[m]) for m in maps}
    i2 = {}
    for f in SIZES:
        i2[f"W100_{tag(f)}_vs_G113_U"] = float(np.max(np.abs(pm[f"W100_{tag(f)}"] - g3p[f"U_{tag(f)}__p"])))
        i2[f"W000_{tag(f)}_eq_M0"] = bool(np.array_equal(pm[f"W000_{tag(f)}"], pm["M0"]))
    assert np.array_equal(yy, g3p["y"])
    integrity = {
        "I0_freeze_hashes_match": i0,
        "I1_M0_max_abs_dp_vs_C2": i1,
        "I1_pass": i1 <= 1e-9,
        "I2": i2,
        "I2_pass": all((v <= 1e-9) if isinstance(v, float) else v for v in i2.values()),
        "I3_label_counts_match_G112": bool(i3),
    }
    log(f"integrity: {integrity}")
    if not (integrity["I1_pass"] and integrity["I2_pass"] and i3):
        log("integrity failed; stop")
        (HERE / "results" / "summary.json").write_text(json.dumps(c2b.jsonable({"label": LABEL, "integrity": integrity, "stopped": True}), indent=1))
        return 3

    res = {}
    for m in maps:
        p = pm[m]
        r = g113.point_metrics(p, yy, gg)
        r["balanced_accuracy"] = c2b.bal_acc((p >= tt).astype(int), yy)
        r["abstain_rate"] = float(am[m].mean())
        r["reliability_bins"] = c2b.bins(p, yy)
        r["n_fallback_subjects"] = int(sum(pp["maps"][m]["fallback_to_M0"] for pp in params))
        res[m] = r
    rng = np.random.default_rng(0)
    gidx = [np.flatnonzero(gg == k) for k in np.unique(gg)]
    boot = {m: {k: np.empty(N_BOOT) for k in KEYS} for m in maps}
    for bi in range(N_BOOT):
        ix = np.concatenate([rng.choice(i, size=len(i), replace=True) for i in gidx])
        yb, gb = yy[ix], gg[ix]
        for m in maps:
            r = g113.point_metrics(pm[m][ix], yb, gb)
            for k in KEYS:
                boot[m][k][bi] = r[k]
        if (bi + 1) % 500 == 0:
            log(f"  bootstrap {bi + 1}/{N_BOOT} ({time.time() - t0:.0f} s)")

    def delta(m, base, key, fn=lambda v: v):
        c, nd = g113.ci(fn(boot[m][key]) - fn(boot[base][key]))
        return {"point": float(fn(np.array([res[m][key]]))[0] - fn(np.array([res[base][key]]))[0]), "ci95": c, "dropped_reps": nd}

    lines = {}
    for m in maps:
        res[m]["ci95"] = {k: g113.ci(boot[m][k])[0] for k in KEYS}
        res[m]["dropped_reps"] = {k: g113.ci(boot[m][k])[1] for k in KEYS}
        if m == "M0":
            continue
        dm = {k: delta(m, "M0", k) for k in ("ece", "hce", "brier", "auc", "gap_0.3")}
        res[m]["delta_vs_M0"] = dm
        u = "W100_" + m.split("_")[1]
        res[m]["vs_U"] = {"hce": delta(m, u, "hce"), "abs_gap_0.3": delta(m, u, "gap_0.3", np.abs)}
        up = dm["hce"]["ci95"][1]
        rules = {
            "P1_dHCE_upper_lt_0": bool(up is not None and up < 0),
            "P2_dECE_le_0.010": bool(dm["ece"]["point"] <= 0.010),
            "P3_dBrier_le_0.002": bool(dm["brier"]["point"] <= 0.002),
            "P4_n_high_ge_60": bool(res[m]["n_high"] >= P4_MIN),
        }
        hu = res[m]["ci95"]["hce"][1]
        g3, (g3l, g3u) = res[m]["gap_0.3"], res[m]["ci95"]["gap_0.3"]
        beats = all(rules.values())
        target = bool(res[m]["hce"] <= HCE_TARGET and hu is not None and hu <= HCE_UPPER and rules["P2_dECE_le_0.010"] and rules["P3_dBrier_le_0.002"] and rules["P4_n_high_ge_60"])
        ovr = bool(g3 <= -FLAG and g3u is not None and g3u < 0)
        ovc = bool(g3 >= FLAG and g3l is not None and g3l > 0)
        lines[m] = {"rules": rules, "beats_M0": beats, "target": target, "overshoot_flag": ovr, "overconfidence_flag": ovc, "clean": bool(beats and target and not ovr and not ovc)}

    arms = {"W025": "W025", "W050": "W050", "W075": "W075", "W100 (U)": "W100", "P050": "P050", "P100": "P100", "P200": "P200", "CV": "CV"}
    headline = {"smallest_clean_size": {}, "clean_maps": [m for m, v in lines.items() if v["clean"]]}
    for name, pre in arms.items():
        headline["smallest_clean_size"][name] = next((f for f in SIZES if lines[f"{pre}_{tag(f)}"]["clean"]), None)
    headline["clean_w_at_20"] = [w for w in (0.0,) + GRID + (1.0,) if f"W{int(w * 100):03d}_20" in lines and lines[f"W{int(w * 100):03d}_20"]["clean"]]
    verdict = "PASS" if lines[PRIMARY]["clean"] else "FAIL"
    cvw = {tag(f): [pp[f"CV_{tag(f)}"]["w"] for pp in params] for f in SIZES}

    summary = {
        "label": LABEL,
        "card": "G1.1.4",
        "prereg_sha256": fz["prereg.md"],
        "parent_prereg_sha256": {k: v for k, v in fz.items() if k != "prereg.md"},
        "run_py_sha256": sha256(Path(__file__)),
        "hash_note": "SHA-256 over working-tree bytes as read from disk",
        "integrity": integrity,
        "scoring_set": {"n": int(len(yy)), "n_errors": int(yy.sum())},
        "cv_chosen_w_per_subject": cvw,
        "maps": res,
        "lines": lines,
        "headline": headline,
        "primary": PRIMARY,
        "card_verdict": verdict,
        "n_boot": N_BOOT,
        "runtime_s": round(time.time() - t0, 1),
    }
    pt = {f"{m}__p": pm[m] for m in maps}
    pt.update({f"{m}__abstain": am[m] for m in maps})
    pt.update({"y": yy, "subject": gg, "tau": tt, "index": np.concatenate(IDX)})
    np.savez(OUT / "per_trial_predictions.npz", **pt)
    (OUT / "map_params.json").write_text(json.dumps(c2b.jsonable(params), indent=1))
    (HERE / "results" / "summary.json").write_text(json.dumps(c2b.jsonable(summary), indent=1))

    log("map       ECE    HCE [CI]               |H|  Brier   G0.3 [CI]                fb  beats target ovr ovc clean")
    for m in maps:
        r = res[m]
        c = r["ci95"]
        v = lines.get(m)
        tail = f"{v['beats_M0']!s:5} {v['target']!s:5} {v['overshoot_flag']!s:5} {v['overconfidence_flag']!s:5} {v['clean']}" if v else ""
        log(f"{m:9s} {r['ece']:.3f}  {r['hce']:.3f} [{c['hce'][0]:.3f}, {c['hce'][1]:.3f}]  {r['n_high']:4d}  {r['brier']:.4f}  {r['gap_0.3']:+.3f} [{c['gap_0.3'][0]:+.3f}, {c['gap_0.3'][1]:+.3f}]  {r['n_fallback_subjects']}  {tail}")
    log(f"CV chosen w: {cvw}")
    log(f"headline {headline}")
    log(f"card verdict G1.1.4 {verdict} (primary {PRIMARY}); runtime {summary['runtime_s']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
