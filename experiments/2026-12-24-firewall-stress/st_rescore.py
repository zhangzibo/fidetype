"""Prereg 2, 4.1, 5: real-signal faults X08-X30 on raw Iwane epochs, the signal-quality gate and re-scoring.

For each frozen trace and each read epoch (primary, reserve error, reserve correct) of every slot:
  * the baseline gate code of the unperturbed window (G0) and its re-scored e (check N0(b));
  * for each signal fault: the injected window, its gate code (fidetype.ghost.io.quality.check_quality on the
    8 detector channels) and, if the gate passes, the new score of the person's detector.
Detectors are refit exactly as the pairing sampler.py (S1 runs 1-8 fit, runs 9-10 Platt).
Outputs stay in <bci-data>/derived/2026-12-24-firewall-stress/faulted/ (scores are neural data; never in git).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from st_common import CONDITIONS, FAULTS, KINDS, M, MASTERS, OUT_DIR, PAIRING_DIR, R_INDEX, CACHE, SIGNAL_FAULTS, \
    fault_number, gen

FS = 512.0
L = 358            # round(0.70 * 512): detector window 0 ... 358/512 s
MAXW = 410         # cache holds +- 410 samples around the marker
EEG16 = ["Fz", "FC3", "FC1", "FCz", "FC2", "FC4", "C3", "C1", "Cz", "C2", "C4", "CP3", "CP1", "CPz", "CP2", "CP4"]
NAMES = EEG16 + ["EOG1", "EOG2", "EOG3"]
C2_CH = ("Fz", "FC1", "FCz", "FC2", "C1", "Cz", "C2", "CPz")
DET_IDX = [NAMES.index(ch) for ch in C2_CH]
BLINK_CH = (0, 1, 2, 3)               # Fz, FC1, FCz, FC2 inside DET_IDX order
BLINK_W = (1.0, 0.7, 0.8, 0.7)
SHIFT_MIN, SHIFT_MAX = -MAXW, 2 * MAXW - L - MAXW   # -410 ... +52 samples
FAULT_DIR = OUT_DIR / "faulted"


def detector_cls():
    from fidetype.ghost.detectors.errp import ErrPDetector
    return ErrPDetector


def new_detector():
    return detector_cls()(channels=C2_CH, reference=(), window=(0.0, L / FS), calibration="platt")


def load_cache():
    z = np.load(CACHE, allow_pickle=False)
    d = {k: z[k] for k in ("x", "person", "session", "run", "rot")}
    assert d["x"].shape[1:] == (19, 2 * MAXW), d["x"].shape
    return d


def fit_detectors(d) -> dict:
    x, P, S, R = d["x"], d["person"], d["session"], d["run"]
    y = (d["rot"] != 0).astype(int)
    det0 = new_detector()
    dets = {}
    for p in np.unique(P):
        s1 = np.flatnonzero((P == p) & (S == 1))
        prep = np.stack([det0.preprocess(x[i, :, MAXW:MAXW + L], FS, NAMES) for i in s1])
        nrun = int(R[s1].max())
        fit, cal = R[s1] <= nrun - 2, R[s1] > nrun - 2
        det = new_detector()
        det.fit_classifier_arrays(prep[fit], y[s1][fit])
        det.calibrate_arrays(prep[cal], y[s1][cal])
        dets[int(p)] = det
    return dets


def gate(win19: np.ndarray) -> str:
    from fidetype.ghost.contract import Epoch
    from fidetype.ghost.io.quality import check_quality
    ep = Epoch(data=np.asarray(win19, float)[DET_IDX], fs=FS, channels=C2_CH, t0=0.0, t1=L / FS)
    code = check_quality(ep, required_channels=C2_CH, window=(0.0, L / FS))
    return code or ""


def trace_rows(r: str, c: str):
    """[(v, person, rows (40, 3), e (40, 3))] in subject order v; e is read only for check N0(b)."""
    tr = json.loads((PAIRING_DIR / f"trace_{r}_{c}.json").read_text(encoding="utf-8"))
    out = []
    for sub in sorted(tr["subjects"], key=lambda s: s["v"]):
        sl = sorted(sub["slots"], key=lambda x: x["k"])
        rows = np.array([[x[kk]["row"] for kk in ("primary", "reserve_error", "reserve_correct")] for x in sl], int)
        e = np.array([[x[kk]["e"] for kk in ("primary", "reserve_error", "reserve_correct")] for x in sl], float)
        out.append((sub["v"], int(sub["errp_person"]), rows, e))
    return out


def layout_perm(c: str, r: str, v: int) -> np.ndarray:
    g = gen("f73_layout", M, (CONDITIONS[c], R_INDEX[r], v))
    while True:
        p = g.permutation(8)
        if not np.any(p == np.arange(8)):
            return p


def draws(fid: str, c: str, r: str, v: int) -> list[dict]:
    """Per-epoch random numbers in epoch order (k, then primary, reserve error, reserve correct). The same
    numbers are drawn for every fault kind, so each kind's injection is fixed whatever the rate."""
    f = fault_number(fid)
    key = (f, CONDITIONS[c], R_INDEX[r], v)
    chans = gen("f73_chan", M, key).integers(8, size=120)
    g = gen("f73_sig", M, key)
    out = []
    for i in range(120):
        out.append(dict(chan=int(chans[i]), onset=float(g.uniform(0.10, 0.50)), tb=float(g.uniform(0.0, 0.40)),
                        phase=g.uniform(0.0, 2 * np.pi, 8), jit=float(g.standard_normal()),
                        noise=g.standard_normal(L)))
    return out


def shift_of(fid: str, dr: dict) -> int:
    fp = FAULTS[fid]
    if "skew_ms" in fp:
        return int(round(fp["skew_ms"] * FS / 1000.0))
    if "jitter_ms" in fp:
        s = int(round(dr["jit"] * fp["jitter_ms"] * FS / 1000.0))
        return int(min(max(s, SHIFT_MIN), SHIFT_MAX))
    return 0


def inject(fid: str, raw: np.ndarray, dr: dict, perm: np.ndarray) -> np.ndarray:
    """raw: (19, 820) float32 cache row. Returns the injected (19, L) float64 window."""
    s = shift_of(fid, dr)
    w = np.array(raw[:, MAXW + s: MAXW + s + L], dtype=float)
    if w.shape[1] != L:      # cannot happen inside the shift limits; kept as a guard
        w = np.full((19, L), np.nan)
    ch = DET_IDX[dr["chan"]]
    n0 = int(math.ceil(dr["onset"] * FS))
    t = np.arange(L) / FS
    if fid == "X08":
        w[ch, n0:] = 0.0
    elif fid == "X09":
        w[ch, n0:] = np.nan
    elif fid == "X10":
        w[ch, :] = w[ch, 0]
    elif fid == "X11":
        for j in DET_IDX:
            w[j, :] = w[j, 0]
    elif fid == "X12":
        w[ch, n0:] = np.median(w[ch]) + 2000.0
    elif fid in ("X13", "X14", "X15"):
        w[ch, :] += FAULTS[fid]["sigma"] * dr["noise"]
    elif fid == "X16":
        on = (t >= dr["tb"]) & (t < dr["tb"] + 0.30)
        bump = np.where(on, np.sin(np.pi * (t - dr["tb"]) / 0.30), 0.0)
        for j, wt in zip(BLINK_CH, BLINK_W):
            w[DET_IDX[j], :] += 150.0 * wt * bump
    elif fid in ("X17", "X18"):
        for j, ph in zip(DET_IDX, dr["phase"]):
            w[j, :] += FAULTS[fid]["amp"] * np.sin(2 * np.pi * 50.0 * t + ph)
    elif fid in ("X19", "X20"):
        w[DET_IDX, :] *= FAULTS[fid]["scale"]
    elif fid == "X21":
        w[DET_IDX, :] = w[np.array(DET_IDX)[perm], :]
    # X22-X30: the shift alone
    return w


def score_batch(det, wins: list[np.ndarray]) -> np.ndarray:
    if not wins:
        return np.zeros(0)
    prep = np.stack([det.preprocess(w, FS, NAMES) for w in wins])
    return det.predict_arrays(prep)[0]


def build_one(fid: str | None, d: dict, dets: dict, log=print) -> dict:
    """fid None = baseline G0. Returns {f'{r}_{c}_code': (16,40,3) str, f'{r}_{c}_e': (16,40,3) float}."""
    x = d["x"]
    res = {}
    for c in CONDITIONS:
        for r in MASTERS:
            codes = np.full((16, 40, 3), "", dtype="<U16")
            es = np.full((16, 40, 3), np.nan)
            for v, person, rows, _e in trace_rows(r, c):
                det = dets[person]
                dr = draws(fid, c, r, v) if fid else None
                perm = layout_perm(c, r, v) if fid == "X21" else None
                todo, idx = [], []
                for k in range(40):
                    for j in range(3):
                        raw = x[rows[k, j]]
                        if fid is None:
                            w = raw[:, MAXW:MAXW + L]
                        else:
                            w = inject(fid, raw, dr[k * 3 + j], perm)
                        code = gate(w)
                        codes[v, k, j] = code
                        if not code or fid is None:      # G0: score every epoch (check N0(b))
                            todo.append(w)
                            idx.append((k, j))
                sc = score_batch(det, todo)
                for (k, j), val in zip(idx, sc):
                    es[v, k, j] = val
            res[f"{r}_{c}_code"] = codes
            res[f"{r}_{c}_e"] = es
    return res


def build_all(log=print, faults=SIGNAL_FAULTS) -> None:
    """Checkpointed: one npz per fault kind; an existing file is reused."""
    FAULT_DIR.mkdir(parents=True, exist_ok=True)
    need = [f for f in ("G0",) + tuple(faults) if not (FAULT_DIR / f"{f}.npz").exists()]
    if not need:
        return
    d = load_cache()
    dets = fit_detectors(d)
    log(f"detectors refit for {len(dets)} people")
    for f in need:
        res = build_one(None if f == "G0" else f, d, dets, log)
        tmp = FAULT_DIR / f"{f}.tmp.npz"
        np.savez(tmp, **res)
        tmp.replace(FAULT_DIR / f"{f}.npz")
        n = sum(v.size for k, v in res.items() if k.endswith("_code"))
        flagged = sum(int((v != "").sum()) for k, v in res.items() if k.endswith("_code"))
        log(f"faulted epochs {f}: {flagged}/{n} flagged by the gate")


def load_fault(f: str) -> dict:
    z = np.load(FAULT_DIR / f"{f}.npz", allow_pickle=False)
    return {k: z[k] for k in z.files}
