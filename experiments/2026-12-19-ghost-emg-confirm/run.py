"""C4 (P21-09): held-out-person evaluation of the EMG confirm detector (CPU, numpy only).

Reads the feature cache from ``prep.py`` and follows ``prereg.md`` exactly.
Writes ``results/aggregate.json`` and ``results/run.log``.

Post-hoc reporting addition (2026-12-20, card C7, not in the prereg): the
per-window calibrated p, label and abstain flag of the primary evaluation
(real, held-out people) go to <bci-data>/derived/2026-12-19-ghost-emg-confirm/
per_trial_predictions.npz, outside the repo. Output only: it changes no fitted
model and no number in aggregate.json. The reliability bins are computed by
experiments/2026-12-20-ghost-calibration-report/reliability.py.

Run (repo root):
    .venv/Scripts/python.exe -I experiments/2026-12-19-ghost-emg-confirm/run.py
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from fidetype.adapters import toronto_semg as T  # noqa: E402
from fidetype.ghost.contract import Epoch, emit  # noqa: E402
from fidetype.ghost.detectors.emg_confirm import EmgConfirmDetector, shift_features  # noqa: E402

BCI = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
RAW = BCI / "raw" / "toronto-semg" / "extracted"
CACHE = BCI / "cache" / "ghost-emg-confirm" / "v1"
OUT = HERE / "results"
DERIVED = BCI / "derived" / "2026-12-19-ghost-emg-confirm"  # output only (post-hoc, C7); never inside the repo
SEED = 20261219
B = 10_000
RATES = (0.8, 0.9)
CH = [f"A-{i:03d}" for i in range(T.N_CHANNELS)]
FS = T.SAMPLE_RATE_HZ
W0, W1 = -0.2, 0.3


def check_freeze() -> str:
    fz = json.loads((HERE / "freeze.json").read_text(encoding="utf-8"))
    h = hashlib.sha256((HERE / "prereg.md").read_bytes()).hexdigest()
    if h != fz["sha256"]:
        raise SystemExit(f"prereg.md changed since freeze ({h} != {fz['sha256']})")
    return h


def log(msg: str) -> None:
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with open(OUT / "run.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def auc(s, y) -> float:
    s, y = np.asarray(s, float), np.asarray(y, bool)
    n1, n0 = y.sum(), (~y).sum()
    if n1 == 0 or n0 == 0:
        return float("nan")
    order = np.argsort(s, kind="mergesort")
    r = np.empty(len(s))
    ss = s[order]
    # average ranks for ties
    i = 0
    while i < len(ss):
        j = i
        while j + 1 < len(ss) and ss[j + 1] == ss[i]:
            j += 1
        r[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def ece(p, y, bins: int = 10) -> float:
    p, y = np.asarray(p, float), np.asarray(y, float)
    idx = np.minimum((p * bins).astype(int), bins - 1)
    e = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            e += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(e)


def boot(values: np.ndarray, rng_seed: int = SEED) -> dict:
    v = np.asarray(values, float)
    rng = np.random.default_rng(rng_seed)
    idx = rng.integers(0, len(v), (B, len(v)))
    m = np.nanmean(v[idx], axis=1)
    return {"mean": float(np.nanmean(v)), "ci95": [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]}


def make_folds(n_people: int):
    rng = np.random.default_rng(SEED)
    perm = list(rng.permutation(n_people))
    sizes = [4, 4, 4, 4, 3]
    folds, k = [], 0
    for sz in sizes:
        folds.append(perm[k:k + sz])
        k += sz
    out = []
    for fi, test in enumerate(folds):
        after = [q for f in folds[fi + 1:] + folds[:fi] for q in f]  # permutation order after the test fold (cyclic)
        out.append({"test": test, "cal": after[:4], "fit": after[4:]})
    return out


def main() -> None:
    OUT.mkdir(exist_ok=True)
    (OUT / "run.log").write_text("", encoding="utf-8")
    sha = check_freeze()
    t_start = time.time()
    z = np.load(CACHE / "features.npz")
    sessions = json.loads((CACHE / "sessions.json").read_text(encoding="utf-8"))
    files = json.loads((CACHE / "files.json").read_text(encoding="utf-8"))
    info = json.loads((CACHE / "info.json").read_text(encoding="utf-8"))
    kind = z["kind"].astype(int)
    sess = z["session"].astype(int)
    det0 = EmgConfirmDetector(CH, FS, window=(W0, W1))
    F = shift_features(z["F"], np.zeros(len(CH)), det0.n_sub)
    F = F - np.repeat(z["log_baseline"], 3 * det0.n_sub, axis=1)[sess]  # per-session label-free baseline
    people = sorted({s["participant"] for s in sessions}, key=lambda q: int(q[1:]))
    pid = np.array([people.index(sessions[s]["participant"]) for s in sess])
    log(f"prereg sha256 {sha}; cache {info['kind_counts']}; {len(people)} people")
    folds = make_folds(len(people))

    def fit_eval(tr_mask, ca_mask, ylab, fold_seed=None, shuffle=False):
        # fitted on baseline-shifted features, so predict() needs a baseline first
        d = EmgConfirmDetector(CH, FS, window=(W0, W1), needs_baseline=True)
        y_tr, y_ca = ylab[tr_mask].copy(), ylab[ca_mask].copy()
        if shuffle:
            rng = np.random.default_rng(fold_seed)
            for m, yy in ((tr_mask, y_tr), (ca_mask, y_ca)):
                ss = sess[m]
                for s_ in np.unique(ss):
                    j = np.where(ss == s_)[0]
                    yy[j] = yy[rng.permutation(j)]
        d.fit_lda(F[tr_mask], y_tr)
        d.calibrate(F[ca_mask], y_ca)
        return d

    per = {c: [None] * len(people) for c in ("real", "shuffled", "shifted")}
    fold_info = []
    main_kinds = np.isin(kind, [0, 1, 2])
    shift_kinds = np.isin(kind, [3, 4])
    y_all = (kind == 0) | (kind == 3)
    per_trial = {"p": [], "y": [], "abstain": [], "person": [], "kind": []}  # output only (post-hoc, C7)
    for fi, fd in enumerate(folds):
        fit_p, cal_p, test_p = (np.isin(pid, fd[k]) for k in ("fit", "cal", "test"))
        d = fit_eval(fit_p & main_kinds, cal_p & main_kinds, y_all)
        ds = fit_eval(fit_p & main_kinds, cal_p & main_kinds, y_all, fold_seed=1000 + fi, shuffle=True)
        dt = fit_eval(fit_p & shift_kinds, cal_p & shift_kinds, y_all)
        fold_info.append({"fold": fi, "test": [people[q] for q in fd["test"]], "cal": [people[q] for q in fd["cal"]],
                          "fit": [people[q] for q in fd["fit"]], "platt": list(d.platt), "abstain_conf": d.abstain_conf,
                          "thresholds": {str(k): v for k, v in d.thresholds.items()},
                          "n_fit": int((fit_p & main_kinds).sum()), "n_cal": int((cal_p & main_kinds).sum()),
                          "calibration_id": d.calibration_id})
        for q in fd["test"]:
            mq = pid == q
            # real
            m = mq & main_kinds
            p = d.proba_features(F[m])
            k = kind[m]
            y = k == 0
            ab = d.abstains(p)
            r = {"auc": auc(p, y), "auc_letter": auc(p[k != 2], y[k != 2]), "ece": ece(p, y),
                 "abstain_rate": float(ab.mean()),
                 "selective_acc": float(((p[~ab] >= 0.5) == y[~ab]).mean()) if (~ab).any() else float("nan"),
                 "n_space": int((k == 0).sum()), "n_letter": int((k == 1).sum()), "n_rest": int((k == 2).sum())}
            pn = d.proba_features(F[mq & (kind == 5)])
            for dr in RATES:
                tau = d.thresholds[dr]
                hit = p >= tau
                kept = hit & ~ab
                r[f"det@{dr}"] = float(hit[k == 0].mean())
                r[f"fcr_letter@{dr}"] = float(hit[k == 1].mean())
                r[f"fcr_rest@{dr}"] = float(hit[k == 2].mean())
                r[f"fcr_all@{dr}"] = float(hit[k != 0].mean())
                r[f"det_kept@{dr}"] = float(kept[k == 0].mean())
                r[f"fcr_letter_kept@{dr}"] = float(kept[k == 1].mean())
                r[f"fcr_rest_kept@{dr}"] = float(kept[k == 2].mean())
                r[f"fcr_noise@{dr}"] = float((pn >= tau).mean())
            r["noise_mean_p"] = float(pn.mean())
            per["real"][q] = r
            for key, val in (("p", p), ("y", y), ("abstain", ab), ("person", np.full(len(p), q)), ("kind", k)):
                per_trial[key].append(np.asarray(val).copy())
            # shuffled
            ps = ds.proba_features(F[m])
            per["shuffled"][q] = {"auc": auc(ps, y), "fcr_letter@0.8": float((ps >= ds.thresholds[0.8])[k == 1].mean()),
                                  "det@0.8": float((ps >= ds.thresholds[0.8])[k == 0].mean())}
            # timing-shifted
            mt = mq & shift_kinds
            pt = dt.proba_features(F[mt])
            per["shifted"][q] = {"auc_letter": auc(pt, kind[mt] == 3)}
        log(f"fold {fi}: test {fold_info[-1]['test']} thresholds {fold_info[-1]['thresholds']} "
            f"abstain_conf {d.abstain_conf:.2f}; AUC {[round(per['real'][q]['auc'], 3) for q in fd['test']]}")
        if fi == 0:
            e2e = end_to_end_check(d, fd["test"][0], people, sessions, files, z, F, pid, kind)
            log(f"end-to-end check: {e2e}")

    # flat windows must abstain
    fd = copy.copy(d).set_baseline(rms=np.ones((1, len(CH))))  # flat input hits the input guard; baseline irrelevant
    flat_ok = all(fd.predict(Epoch(np.zeros((len(CH), d.n_samples)), FS, CH, 0.0, 0.5))[1] for _ in range(50))

    def agg(cond, key):
        return boot(np.array([per[cond][q][key] for q in range(len(people))]))

    keys = [k for k in per["real"][0] if not k.startswith("n_")]
    res = {"real": {k: agg("real", k) for k in keys},
           "shuffled": {k: agg("shuffled", k) for k in per["shuffled"][0]},
           "shifted": {k: agg("shifted", k) for k in per["shifted"][0]}}
    diff = np.array([per["real"][q]["auc_letter"] - per["shifted"][q]["auc_letter"] for q in range(len(people))])
    res["diff_auc_letter_real_minus_shifted"] = boot(diff)
    res["flat_windows_all_abstain"] = bool(flat_ok)
    R = res["real"]
    checks = {
        "P1_auc_ci_lo_gt_0.85": R["auc"]["ci95"][0] > 0.85,
        "P2_fcr_letter@0.8_mean_le_0.10_and_ci_hi_le_0.15": R["fcr_letter@0.8"]["mean"] <= 0.10 and R["fcr_letter@0.8"]["ci95"][1] <= 0.15,
        "P3_fcr_rest@0.8_mean_le_0.02": R["fcr_rest@0.8"]["mean"] <= 0.02,
        "P4_det@0.8_in_0.70_0.90": 0.70 <= R["det@0.8"]["mean"] <= 0.90,
        "P5_ece_mean_le_0.10": R["ece"]["mean"] <= 0.10,
        "P6a_shuffled_auc_ci_hi_lt_0.60": res["shuffled"]["auc"]["ci95"][1] < 0.60,
        "P6b_shifted_auc_letter_mean_lt_0.60": res["shifted"]["auc_letter"]["mean"] < 0.60,
        "P6c_diff_ci_lo_gt_0": res["diff_auc_letter_real_minus_shifted"]["ci95"][0] > 0,
        "P6d_noise_fcr@0.8_le_0.01": R["fcr_noise@0.8"]["mean"] <= 0.01,
        "P6e_flat_all_abstain": flat_ok,
    }
    out = {"card": "C4 / P21-09", "prereg_sha256": sha, "dataset": "Toronto sEMG typing (Achituve et al. 2025), CC BY 4.0, doi:10.5683/SP3/KV65VI",
           "confirm": "space-bar press; negatives = letter presses + rest", "cache_info": info,
           "people": people, "folds": fold_info, "results": res, "checks": checks,
           "pass": bool(all(checks.values())), "per_person": per, "bootstrap": {"B": B, "seed": SEED, "unit": "person"},
           "seconds": round(time.time() - t_start, 1)}
    (OUT / "aggregate.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    DERIVED.mkdir(parents=True, exist_ok=True)
    np.savez(DERIVED / "per_trial_predictions.npz", people=np.array(people),
             **{f"real__{k}": np.concatenate(v) for k, v in per_trial.items()})
    for k, v in checks.items():
        log(f"{k}: {'PASS' if v else 'FAIL'}")
    log(f"overall: {'PASS' if out['pass'] else 'FAIL'}; AUC {R['auc']}; FCR-letter@0.8 {R['fcr_letter@0.8']}; "
        f"det@0.8 {R['det@0.8']}; ({out['seconds']} s)")


def end_to_end_check(d, q, people, sessions, files, z, F, pid, kind):
    """Cut 3 real windows of one test person from the raw file and run predict()/emit() on them.

    The p must match the cached-feature p (same code path, raw signal in)."""
    pname = people[q]
    si = next(i for i, s in enumerate(sessions) if s["participant"] == pname)
    fi = next(i for i, f in enumerate(files) if f["participant"] == pname and f["session"] == sessions[si]["session"])
    key = files[fi]["key"]
    rec_info = next(r for r in T.list_recordings(RAW / "CleanData") if r.key == key)
    rec = T.read_rhd(rec_info.path)
    rows = np.where((z["file_idx"] == fi) & (kind <= 2))[0][:3]
    dd = EmgConfirmDetector(CH, FS, window=(W0, W1))
    dd.__dict__.update({k: v for k, v in d.__dict__.items() if k not in ("baseline",)})
    dd.set_baseline(rms=np.exp(z["log_baseline"][si])[None])  # this session's label-free baseline
    out = []
    for j in rows:
        i0 = int(round((z["t"][j] + W0) * FS))
        x = rec.amplifier_uv[:, i0:i0 + dd.n_samples].astype(np.float64)
        ev = emit(dd, Epoch(x, FS, CH, float(z["t"][j] + W0), float(z["t"][j] + W1)), t_emit=float(z["t"][j] + W1))
        p_cache = float(d.proba_features(F[j:j + 1])[0])
        out.append({"p_emit": round(ev.p, 6), "p_cache": round(p_cache, 6), "abstain": ev.abstain})
    return out


if __name__ == "__main__":
    main()
