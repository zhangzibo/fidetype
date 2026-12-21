"""Card G1.1.2 / G1.1.3: ErrP top-up size curve. Follows prereg.md (frozen 2026-12-20).

INTERNAL BENCHMARK ONLY: the dataset is CC BY-NC-ND 4.0. No weights are saved.
Reads the C2 epoch cache, the C2 and C2b per-trial outputs and the C2b map parameters (read only).
Per-trial outputs, map parameters and fallbacks go to <bci-data>/derived/2026-12-21-ghost-topup-curve/.
Only aggregate numbers go to results/summary.json; the console output goes to results/run.log.

Hashes (I0, run_py_sha256) are SHA-256 over the working-tree bytes of the files, as read from disk.

Run from the repo root:

    OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
        .venv/Scripts/python.exe -I experiments/2026-12-21-ghost-topup-curve/run.py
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

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
C2 = REPO / "experiments" / "2026-12-19-ghost-errp"
C2B = REPO / "experiments" / "2026-12-20-ghost-errp-recal"
sys.path.insert(0, str(REPO / "src"))

from fidetype.ghost.detectors.errp import ErrPDetector, _logit  # noqa: E402

# C2b map rules and metric helpers, reused as-is (same fit_platt, fit_beta, apply_map, ece, hce, bins, auc).
_spec = importlib.util.spec_from_file_location("c2b_run", C2B / "run.py")
c2b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(c2b)

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
C2_OUT = DATA / "derived" / "2026-12-19-ghost-errp"
C2B_OUT = DATA / "derived" / "2026-12-20-ghost-errp-recal"
OUT = DATA / "derived" / "2026-12-21-ghost-topup-curve"
FS = 512.0
PRE = c2b.PRE
KEEP = c2b.KEEP
N_BOOT = 2000
SIZES = (0.05, 0.10, 0.20, 0.40)
R_START = 0.40
MIN_ERR, MIN_COR = 10, 10
P4_MIN = 60
HCE_TARGET, HCE_UPPER = 0.10, 0.15
OVR_POINT = -0.05
LABEL = "internal benchmark (BNCI 013-2015, CC BY-NC-ND 4.0)"

# prereg section 2a (labels only; checked by I4)
EXPECTED = {
    "n2": [555, 574, 538, 559, 558, 546],
    "T": {0.05: ([28, 29, 27, 28, 28, 28], [3, 2, 3, 4, 6, 7]), 0.10: ([56, 58, 54, 56, 56, 55], [8, 10, 8, 9, 11, 10]),
          0.20: ([111, 115, 108, 112, 112, 110], [16, 28, 17, 19, 24, 21]), 0.40: ([222, 230, 216, 224, 224, 219], [39, 50, 32, 41, 52, 39])},
    "L_err": {0.05: [2, 5, 4, 3, 4, 4], 0.10: [13, 11, 7, 10, 14, 9], 0.20: [23, 22, 15, 22, 28, 18], 0.40: [39, 50, 32, 41, 52, 39]},
    "R": ([333, 344, 322, 335, 334, 327], [78, 79, 57, 67, 70, 53]),
}


class Tee:
    def __init__(self, path: Path):
        self.f = open(path, "w", encoding="utf-8")

    def __call__(self, *a):
        s = " ".join(str(x) for x in a)
        print(s, flush=True)
        self.f.write(s + "\n")
        self.f.flush()


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tag(f: float) -> str:
    return f"{int(round(f * 100)):02d}"


# --------------------------------------------------------------------------- metrics


def gap(p, y, lo):
    m = p >= lo
    return float(p[m].mean() - y[m].mean()) if m.any() else float("nan")


def point_metrics(p, y, g):
    per = [c2b.auc(p[g == k], y[g == k]) for k in np.unique(g)]
    h, nh = c2b.hce(p, y)
    return {
        "ece": c2b.ece(p, y),
        "hce": h,
        "n_high": nh,
        "brier": float(np.mean((p - y) ** 2)),
        "auc": float(np.nanmean(per)),
        "gap_0.3": gap(p, y, 0.3),
        "gap_H": gap(p, y, 0.5),
    }


KEYS = ("ece", "hce", "brier", "auc", "gap_0.3", "gap_H", "n_high")


def ci(v):
    ok = np.isfinite(v)
    if not ok.any():
        return [None, None], int((~ok).sum())
    lo, hi = np.percentile(v[ok], [2.5, 97.5])
    return [float(lo), float(hi)], int((~ok).sum())


def jsonable(o):
    return c2b.jsonable(o)


def main() -> int:
    t0 = time.time()
    (HERE / "results").mkdir(exist_ok=True)
    log = Tee(HERE / "results" / "run.log")
    log(f"G1.1.3 top-up curve run; {LABEL}")
    # I0: freeze hashes over working-tree bytes
    fz = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))["sha256"]
    i0 = {
        "prereg": sha256(HERE / "prereg.md") == fz["prereg.md"],
        "c2_prereg": sha256(C2 / "prereg.md") == fz["../2026-12-19-ghost-errp/prereg.md"],
        "c2b_prereg": sha256(C2B / "prereg.md") == fz["../2026-12-20-ghost-errp-recal/prereg.md"],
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
    post = d["x"][:, :, PRE:]
    log(f"epochs {len(y)}; preprocessing ...")
    det0 = ErrPDetector(calibration="platt")
    prep = np.stack([det0.preprocess(post[i], FS, list(KEEP)) for i in range(len(y))])
    log(f"preprocessed {prep.shape} ({time.time() - t0:.0f} s)")
    c2p = np.load(C2_OUT / "per_trial_predictions.npz", allow_pickle=False)
    c2bp = np.load(C2B_OUT / "per_trial_predictions.npz", allow_pickle=False)
    c2b_m4 = {i["subject"]: i["map"] for i in json.loads((C2B_OUT / "map_params.json").read_text())["M4"]}

    maps = ["M0", "B"] + [f"{a}_{tag(f)}" for a in ("U", "F", "L") for f in SIZES]
    P = {m: [] for m in maps}
    AB = {m: [] for m in maps}
    Y, G, TAU, IDX = [], [], [], []
    params, counts = [], []
    i1 = i2 = i3 = 0.0
    i4_ok = True
    off = 0  # offset into the C2 / C2b subject-specific per-trial arrays (fold order 1..6)
    for k in range(1, 7):
        tr = np.flatnonzero((S == k) & (SE == 1) & (RUN <= 7))
        ca = np.flatnonzero((S == k) & (SE == 1) & (RUN >= 8))
        te = np.flatnonzero((S == k) & (SE == 2))
        assert np.all(np.diff(RUN[te].astype(int)) >= 0)
        det = ErrPDetector(calibration="platt")
        det.fit_classifier_arrays(prep[tr], y[tr])
        det.calibrate_arrays(prep[ca], y[ca])
        tau = float(det.tau)
        s_ca, s_te = det._scores(prep[ca]), det._scores(prep[te])
        y_te = y[te]
        n2 = len(te)
        b = math.ceil(R_START * n2)
        R = np.arange(b, n2)
        m0 = {"kind": "platt", "a": float(det._cal[0]), "c": float(det._cal[1])}
        d0 = float(det.delta)
        p0_all = c2b.apply_map(m0, s_te)
        i1 = max(i1, float(np.max(np.abs(p0_all[R] - c2p["subject_specific__detector_xdawn_ts__p"][off : off + n2][R]))))
        mb = c2b.fit_beta(s_ca, y[ca])
        pb_all = c2b.apply_map(mb, s_te)
        assert np.all(c2bp["subject_specific__subject"][off : off + n2] == k)
        i2 = max(i2, float(np.max(np.abs(pb_all[R] - c2bp["subject_specific__M1_beta__p"][off : off + n2][R]))))
        db = c2b.delta_for(c2b.apply_map(mb, s_ca), tau)
        fit = {"M0": (m0, d0, False), "B": (mb, db, False)}
        cnt = {"subject": k, "n2": n2, "R": [len(R), int(y_te[R].sum())]}
        for f in SIZES:
            t = math.ceil(f * n2)
            sets = {"U": np.arange(0, t), "F": np.arange(0, t), "L": np.arange(b - t, b)}
            for arm, ix in sets.items():
                ne, nc = int(y_te[ix].sum()), int(len(ix) - y_te[ix].sum())
                usable = (ne >= MIN_ERR and nc >= MIN_COR) if arm in ("U", "L") else (ne >= 1 and nc >= 1)
                if usable:
                    mp = c2b.fit_platt(s_te[ix], y_te[ix])
                    dl = c2b.delta_for(c2b.apply_map(mp, s_te[ix]), tau)
                    fit[f"{arm}_{tag(f)}"] = (mp, dl, False)
                else:
                    fit[f"{arm}_{tag(f)}"] = (dict(m0, fallback="M0"), d0, True)
                cnt[f"{arm}_{tag(f)}"] = [len(ix), ne]
        u20 = fit["U_20"][0]
        i3 = max(i3, abs(u20["a"] - c2b_m4[k]["a"]), abs(u20["c"] - c2b_m4[k]["c"]))
        # I4 label counts
        j = k - 1
        ok = n2 == EXPECTED["n2"][j] and cnt["R"] == [EXPECTED["R"][0][j], EXPECTED["R"][1][j]]
        for f in SIZES:
            ok &= cnt[f"U_{tag(f)}"] == [EXPECTED["T"][f][0][j], EXPECTED["T"][f][1][j]]
            ok &= cnt[f"L_{tag(f)}"][1] == EXPECTED["L_err"][f][j]
        i4_ok &= bool(ok)
        for m in maps:
            mp, dl, _ = fit[m]
            p = c2b.apply_map(mp, s_te[R])
            P[m].append(p)
            AB[m].append(np.abs(_logit(p) - _logit(tau)) < dl)
        Y.append(y_te[R])
        G.append(np.full(len(R), k))
        TAU.append(np.full(len(R), tau))
        IDX.append(te[R])
        params.append({"subject": k, "tau": tau, "maps": {m: {"map": fit[m][0], "delta": fit[m][1], "fallback_to_M0": fit[m][2]} for m in maps}})
        counts.append(cnt)
        off += n2
        log(f"subject {k} done ({time.time() - t0:.0f} s); fallbacks: {[m for m in maps if fit[m][2]]}")

    integrity = {
        "I0_freeze_hashes_match": i0,
        "I1_M0_max_abs_dp_vs_C2": i1,
        "I1_pass": i1 <= 1e-9,
        "I2_B_max_abs_dp_vs_C2b_M1": i2,
        "I2_pass": i2 <= 1e-9,
        "I3_U20_max_abs_dparam_vs_C2b_M4": i3,
        "I3_pass": i3 <= 1e-9,
        "I4_label_counts_match_prereg": i4_ok,
    }
    log(f"integrity: {integrity}")
    if not (integrity["I1_pass"] and integrity["I2_pass"] and integrity["I3_pass"] and i4_ok):
        log("integrity failed; stop")
        (HERE / "results" / "summary.json").write_text(json.dumps(jsonable({"label": LABEL, "integrity": integrity, "stopped": True}), indent=1))
        return 3

    yy, gg, tt = np.concatenate(Y), np.concatenate(G), np.concatenate(TAU)
    pm = {m: np.concatenate(P[m]) for m in maps}
    am = {m: np.concatenate(AB[m]) for m in maps}
    res = {}
    for m in maps:
        p = pm[m]
        r = point_metrics(p, yy, gg)
        pred = (p >= tt).astype(int)
        r["balanced_accuracy"] = c2b.bal_acc(pred, yy)
        r["abstain_rate"] = float(am[m].mean())
        r["per_subject_auc"] = {int(k): c2b.auc(p[gg == k], yy[gg == k]) for k in np.unique(gg)}
        r["reliability_bins"] = c2b.bins(p, yy)
        r["n_fallback_subjects"] = int(sum(pp["maps"][m]["fallback_to_M0"] for pp in params))
        res[m] = r
    log(f"point metrics done ({time.time() - t0:.0f} s); bootstrap ...")

    rng = np.random.default_rng(0)
    gidx = [np.flatnonzero(gg == k) for k in np.unique(gg)]
    boot = {m: {k: np.empty(N_BOOT) for k in KEYS} for m in maps}
    for bi in range(N_BOOT):
        ix = np.concatenate([rng.choice(i, size=len(i), replace=True) for i in gidx])
        yb, gb = yy[ix], gg[ix]
        for m in maps:
            r = point_metrics(pm[m][ix], yb, gb)
            for k in KEYS:
                boot[m][k][bi] = r[k]
        if (bi + 1) % 500 == 0:
            log(f"  bootstrap {bi + 1}/{N_BOOT} ({time.time() - t0:.0f} s)")

    def delta(m, base):
        out = {}
        for k in KEYS:
            c, nd = ci(boot[m][k] - boot[base][k])
            out[k] = {"point": res[m][k] - res[base][k], "ci95": c, "dropped_reps": nd}
        return out

    for m in maps:
        res[m]["ci95"] = {}
        res[m]["dropped_reps"] = {}
        for k in KEYS:
            c, nd = ci(boot[m][k])
            res[m]["ci95"][k] = c
            res[m]["dropped_reps"][k] = nd
        if m != "M0":
            res[m]["delta_vs_M0"] = delta(m, "M0")
        if m not in ("M0", "B"):
            res[m]["delta_vs_B"] = delta(m, "B")
    adjacent = {}
    for arm in ("U", "F", "L"):
        for a, b_ in zip(SIZES[:-1], SIZES[1:]):
            adjacent[f"{arm}_{tag(b_)}-{arm}_{tag(a)}"] = delta(f"{arm}_{tag(b_)}", f"{arm}_{tag(a)}")

    def rules(m, base):
        dd = res[m][f"delta_vs_{base}"]
        up = dd["hce"]["ci95"][1]
        r = {
            "P1_dHCE_upper_lt_0": bool(up is not None and up < 0),
            "P2_dECE_le_0.010": bool(dd["ece"]["point"] <= 0.010),
            "P3_dBrier_le_0.002": bool(dd["brier"]["point"] <= 0.002),
            "P4_n_high_ge_60": bool(res[m]["n_high"] >= P4_MIN),
        }
        return {"rules": r, "PASS": bool(all(r.values()))}

    per_size = {}
    for arm in ("U", "F", "L"):
        for f in SIZES:
            m = f"{arm}_{tag(f)}"
            vm0, vb = rules(m, "M0"), rules(m, "B")
            hu = res[m]["ci95"]["hce"][1]
            target = bool(res[m]["hce"] <= HCE_TARGET and hu is not None and hu <= HCE_UPPER and all(list(vm0["rules"].values())[1:]))
            g3, g3u = res[m]["gap_0.3"], res[m]["ci95"]["gap_0.3"][1]
            ovr = bool(g3 <= OVR_POINT and g3u is not None and g3u < 0)
            per_size[m] = {"beats_M0": vm0, "beats_B": vb, "meets_target": target, "overshoot_flag": ovr, "clean": bool(target and not ovr)}

    def smallest(arm, key):
        for f in SIZES:
            v = per_size[f"{arm}_{tag(f)}"]
            ok = v["beats_M0"]["PASS"] if key == "beats_M0" else v[key]
            if ok:
                return f
        return None

    headline = {}
    for arm in ("U", "F", "L"):
        headline[arm] = {"S_min": smallest(arm, "beats_M0"), "S_target": smallest(arm, "meets_target"), "S_clean": smallest(arm, "clean")}
    verdict = "PASS" if headline["U"]["S_min"] is not None else "FAIL"

    summary = {
        "label": LABEL,
        "card": "G1.1.2 prereg / G1.1.3 run",
        "prereg_sha256": fz["prereg.md"],
        "c2_prereg_sha256": fz["../2026-12-19-ghost-errp/prereg.md"],
        "c2b_prereg_sha256": fz["../2026-12-20-ghost-errp-recal/prereg.md"],
        "run_py_sha256": sha256(Path(__file__)),
        "hash_note": "SHA-256 over working-tree bytes as read from disk",
        "integrity": integrity,
        "scoring_set": {"n": int(len(yy)), "n_errors": int(yy.sum()), "rule": "per person, session-2 positions ceil(0.4 n2) .. n2-1"},
        "counts": counts,
        "maps": res,
        "adjacent_size_deltas": adjacent,
        "per_size": per_size,
        "headline": headline,
        "card_verdict": verdict,
        "n_boot": N_BOOT,
    }
    summary["runtime_s"] = round(time.time() - t0, 1)
    pt = {f"{m}__p": pm[m] for m in maps}
    pt.update({f"{m}__abstain": am[m] for m in maps})
    pt.update({"y": yy, "subject": gg, "tau": tt, "index": np.concatenate(IDX)})
    np.savez(OUT / "per_trial_predictions.npz", **pt)
    (OUT / "map_params.json").write_text(json.dumps(jsonable(params), indent=1))
    (HERE / "results" / "summary.json").write_text(json.dumps(jsonable(summary), indent=1))

    log("map      ECE    HCE    |H|  Brier   AUC    G0.3    GH     dHCE vs M0 [CI]           fallbacks")
    for m in maps:
        r = res[m]
        dh = r.get("delta_vs_M0", {}).get("hce")
        dhs = f"{dh['point']:+.3f} [{dh['ci95'][0]:+.3f}, {dh['ci95'][1]:+.3f}]" if dh else "-"
        log(f"{m:7s} {r['ece']:.3f}  {r['hce']:.3f}  {r['n_high']:4d}  {r['brier']:.4f}  {r['auc']:.3f}  {r['gap_0.3']:+.3f}  {r['gap_H']:+.3f}  {dhs:28s} {r['n_fallback_subjects']}")
    for m, v in per_size.items():
        log(f"{m}: beats M0 {v['beats_M0']['PASS']} {v['beats_M0']['rules']}; beats B {v['beats_B']['PASS']}; target {v['meets_target']}; overshoot {v['overshoot_flag']}")
    log(f"headline {headline}")
    log(f"card verdict G1.1.3 {verdict}; runtime {summary['runtime_s']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
