"""C4 POST-HOC exploration (not pre-registered; written after run.py gave FAIL, 2026-12-19).

Explains the failure; it never changes the verdict. Prints:
- EMG energy (mean log RMS) per window kind and the press-vs-rest AUC of energy alone;
- a two-stage variant: energy gate (2 % quantile of calibration press energy) + LDA space vs letter;
- a within-person variant: fit own T1, calibrate own T2 odd files, test own T2 even files.

Run (repo root): .venv/Scripts/python.exe -I experiments/2026-12-19-ghost-emg-confirm/explore_posthoc.py
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
sys.path.insert(0, str(HERE))
import run as R  # noqa: E402
from fidetype.ghost.detectors.emg_confirm import EmgConfirmDetector  # noqa: E402
z = np.load(R.CACHE / "features.npz"); sessions = json.load(open(R.CACHE / "sessions.json", encoding="utf-8"))
kind = z["kind"].astype(int); sess = z["session"].astype(int)
F = z["F"].astype(np.float64) - np.repeat(z["log_baseline"], 12, axis=1)[sess]
people = sorted({s["participant"] for s in sessions}, key=lambda q: int(q[1:]))
pid = np.array([people.index(sessions[s]["participant"]) for s in sess])
# energy = mean over channels and subwindows of log RMS (feature index f=0)
Fr = F.reshape(len(F), 16, 3, 4)
energy = Fr[:, :, 0, :].mean(axis=(1, 2))
for k, n in [(0,"space"),(1,"letter"),(2,"rest"),(5,"noise")]:
    print(n, "energy median", round(float(np.median(energy[kind==k])),3))
press = np.isin(kind,[0,1]); m = np.isin(kind,[0,1,2])
print("AUC press vs rest by energy, per-person mean:",
      round(np.mean([R.auc(energy[m&(pid==q)], press[m&(pid==q)]) for q in range(19)]),4))
# exploratory two-stage: gate = energy >= q-th quantile of calibration press energy (q=0.02), then LDA space vs letter
res = {"auc":[], "auc_letter":[], "fcr_letter":[], "fcr_rest":[], "det":[], "fcr_noise":[]}
for fi, fd in enumerate(R.make_folds(19)):
    fit_p, cal_p, test_p = (np.isin(pid, fd[k]) for k in ("fit","cal","test"))
    d = EmgConfirmDetector(R.CH, R.FS)
    pm = np.isin(kind,[0,1])
    d.fit_lda(F[fit_p&pm], kind[fit_p&pm]==0); d.calibrate(F[cal_p&pm], kind[cal_p&pm]==0)
    gate = np.quantile(energy[cal_p&pm], 0.02)
    for q in fd["test"]:
        mq = (pid==q)&np.isin(kind,[0,1,2,5]); k = kind[mq]
        p = d.proba_features(F[mq]) * (energy[mq] >= gate)
        hit = p >= d.thresholds[0.8]
        res["auc"].append(R.auc(p[k!=5], k[k!=5]==0)); res["auc_letter"].append(R.auc(p[k<2], k[k<2]==0))
        res["det"].append(hit[k==0].mean()); res["fcr_letter"].append(hit[k==1].mean())
        res["fcr_rest"].append(hit[k==2].mean()); res["fcr_noise"].append(hit[k==5].mean())
for k, v in res.items():
    b = R.boot(np.array(v)); print("two-stage", k, round(b["mean"],4), [round(x,4) for x in b["ci95"]])
# exploratory within-person: fit own T1, calibrate own T2 odd files, test own T2 even files
sname = np.array([sessions[s]["session"] for s in sess]); fidx = z["file_idx"]
w = {"auc":[], "auc_letter":[], "det":[], "fcr_letter":[], "fcr_rest":[]}
for q in range(19):
    base = (pid==q)&np.isin(kind,[0,1,2])
    fit = base&(sname=="T1"); t2 = base&(sname=="T2")
    cal = t2&(fidx%2==1); te = t2&(fidx%2==0)
    d = EmgConfirmDetector(R.CH, R.FS); d.fit_lda(F[fit], kind[fit]==0); d.calibrate(F[cal], kind[cal]==0)
    p = d.proba_features(F[te]); k = kind[te]; hit = p >= d.thresholds[0.8]
    w["auc"].append(R.auc(p, k==0)); w["auc_letter"].append(R.auc(p[k<2], k[k<2]==0))
    w["det"].append(hit[k==0].mean()); w["fcr_letter"].append(hit[k==1].mean()); w["fcr_rest"].append(hit[k==2].mean())
for k, v in w.items():
    b = R.boot(np.array(v)); print("within-person", k, round(b["mean"],4), [round(x,4) for x in b["ci95"]])
