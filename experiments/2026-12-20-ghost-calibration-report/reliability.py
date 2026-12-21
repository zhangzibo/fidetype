"""Card C7 (P21-12), post-hoc reporting addition: per-bin reliability data for the ghost detectors.

Reads the per-trial predictions that each experiment saved OUTSIDE the repo, in
<bci-data>/derived/<experiment>/ (data root: FIDETYPE_BCI_DATA, else ~/bci-data),
and writes ONLY derived numbers (10 equal-width bins of the calibrated p) into a
new key "reliability_bins" of each committed results JSON. No per-trial data go
into the repo.

This is not a new analysis and is not in any prereg. It fits nothing and
changes no existing number. Each experiment keeps its own ECE bin rule, and the
script stops if the ECE recomputed from the per-trial data does not equal the
committed ECE exactly.

Run from the repo root, after the experiment scripts:

    .venv/Scripts/python.exe -I experiments/2026-12-20-ghost-calibration-report/reliability.py

Note: rerunning an experiment's run.py rewrites its results JSON without this
key. Run this script again after such a rerun.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
N_BINS = 10
NOTE = ("Post-hoc reporting addition (2026-12-20, card C7), not in the prereg and not a new analysis: "
        "10 equal-width bins of the calibrated p over the {what}, from the per-trial predictions saved in "
        "<bci-data>/derived/{folder}/ (outside the repo). Bin rule: {rule}. Fits nothing and changes no other number. "
        "Written by experiments/2026-12-20-ghost-calibration-report/reliability.py.")


def bins_floor(p: np.ndarray) -> np.ndarray:
    """Bin rule of the P300, EMG and workload scripts: min(floor(10 p), 9)."""
    return np.minimum((p * N_BINS).astype(int), N_BINS - 1)


def bins_digitize(p: np.ndarray) -> np.ndarray:
    """Bin rule of the ErrP script: np.digitize on the inner edges."""
    edges = np.linspace(0.0, 1.0, N_BINS + 1)
    return np.clip(np.digitize(p, edges[1:-1]), 0, N_BINS - 1)


def ece_from_index(p: np.ndarray, y: np.ndarray, idx: np.ndarray) -> float:
    """Same arithmetic as the experiment scripts (weight n_k / N, summed bin by bin from 0.0)."""
    y = np.asarray(y, float)
    e = 0.0
    for k in range(N_BINS):
        m = idx == k
        if m.any():
            e += m.sum() / len(p) * abs(y[m].mean() - p[m].mean())
    return float(e)


def table(p: np.ndarray, y: np.ndarray, idx: np.ndarray) -> list[dict]:
    y = np.asarray(y, float)
    out = []
    for k in range(N_BINS):
        m = idx == k
        n = int(m.sum())
        out.append({"lo": k / N_BINS, "hi": (k + 1) / N_BINS, "n": n, "n_pos": int(y[m].sum()),
                    "mean_p": float(p[m].mean()) if n else None, "observed_rate": float(y[m].mean()) if n else None})
    return out


def check(name: str, got: float, want: float) -> None:
    if got != want:
        raise SystemExit(f"{name}: recomputed ECE {got!r} != committed {want!r}; stop")
    print(f"  {name}: ECE {got:.6f} matches the committed value exactly")


def block(what: str, folder: str, rule: str, p, y, idx, ece_reported: float, ece_kind: str, extra: dict | None = None) -> dict:
    b = {"note": NOTE.format(what=what, folder=folder, rule=rule), "n_bins": N_BINS, "n": int(len(p)),
         "n_pos": int(np.asarray(y, float).sum()), "bins": table(p, y, idx),
         "ece_pooled_from_bins": ece_from_index(p, y, idx),
         "ece_reported": ece_reported, "ece_reported_kind": ece_kind}
    b.update(extra or {})
    return b


def rewrite(path: Path, indent: int, key_value: dict) -> None:
    raw = path.read_text(encoding="utf-8")
    obj = json.loads(raw)
    if json.dumps(obj, indent=indent) != raw:  # round trip of the file as it stands (with or without the key)
        raise SystemExit(f"{path}: cannot reproduce the file bytes before writing the key; stop")
    obj.pop("reliability_bins", None)
    obj["reliability_bins"] = key_value
    path.write_text(json.dumps(obj, indent=indent), encoding="utf-8")
    print(f"  wrote reliability_bins to {path.relative_to(ROOT)}")


def errp() -> None:
    path = ROOT / "experiments/2026-12-19-ghost-errp/results/summary.json"
    obj = json.loads(path.read_text(encoding="utf-8"))
    obj.pop("reliability_bins", None)
    z = np.load(DATA / "derived/2026-12-19-ghost-errp/per_trial_predictions.npz")
    p, y = z["subject_specific__detector_xdawn_ts__p"], z["subject_specific__y"].astype(int)
    idx = bins_digitize(p)
    want = obj["splits"]["subject_specific"]["detector_xdawn_ts"]["ece"]
    check("errp", ece_from_index(p, y, idx), want)
    rewrite(path, 1, block("primary evaluation (subject-specific cross-session split, detector_xdawn_ts, all test epochs pooled)",
                           "2026-12-19-ghost-errp", "np.digitize on edges 0.1 ... 0.9 (as in run.py ece())",
                           p, y, idx, want, "pooled over all test epochs (same as ece_pooled_from_bins)"))


def per_person_mean_ece(p, y, g) -> float:
    return float(np.nanmean([ece_from_index(p[g == q], y[g == q], bins_floor(p[g == q])) for q in np.unique(g)]))


def p300() -> None:
    path = ROOT / "experiments/2026-12-19-ghost-p300/results/aggregate.json"
    obj = json.loads(path.read_text(encoding="utf-8"))
    obj.pop("reliability_bins", None)
    z = np.load(DATA / "derived/2026-12-19-ghost-p300/per_trial_predictions.npz")
    p, y, g = z["within_full__p"], z["within_full__y"].astype(int), z["within_full__subject"]
    want = obj["within_subject"]["full"]["ece"]["mean"]
    per = [ece_from_index(p[g == q], y[g == q], bins_floor(p[g == q])) for q in np.unique(g)]
    check("p300 per-person min", float(np.nanmin(per)), obj["within_subject"]["full"]["ece"]["min"])  # only min / max are stored
    check("p300 per-person max", float(np.nanmax(per)), obj["within_subject"]["full"]["ece"]["max"])
    check("p300", per_person_mean_ece(p, y, g), want)
    rewrite(path, 2, block("primary evaluation (within subject, single trial, 32 channels; test flashes of all people pooled)",
                           "2026-12-19-ghost-p300", "min(floor(10 p), 9) (as in run.py ece())",
                           p, y, bins_floor(p), want,
                           "mean over people of the per-person ECE (differs from ece_pooled_from_bins)",
                           {"n_people": int(len(np.unique(g)))}))


def emg() -> None:
    path = ROOT / "experiments/2026-12-19-ghost-emg-confirm/results/aggregate.json"
    obj = json.loads(path.read_text(encoding="utf-8"))
    obj.pop("reliability_bins", None)
    z = np.load(DATA / "derived/2026-12-19-ghost-emg-confirm/per_trial_predictions.npz")
    p, y, g = z["real__p"], z["real__y"].astype(int), z["real__person"]
    for q in np.unique(g):  # per-person ECE must also match the committed per_person values
        m = g == q
        check(f"emg person {obj['people'][q]}", ece_from_index(p[m], y[m], bins_floor(p[m])), obj["per_person"]["real"][q]["ece"])
    want = obj["results"]["real"]["ece"]["mean"]
    check("emg", per_person_mean_ece(p, y, g), want)
    rewrite(path, 1, block("primary evaluation (real windows of held-out people; space vs letter + rest; all people pooled)",
                           "2026-12-19-ghost-emg-confirm", "min(floor(10 p), 9) (as in run.py ece())",
                           p, y, bins_floor(p), want,
                           "mean over people of the per-person ECE (differs from ece_pooled_from_bins)",
                           {"n_people": int(len(np.unique(g)))}))


def workload() -> None:
    path = ROOT / "experiments/2026-12-20-ghost-workload/results/aggregate.json"
    obj = json.loads(path.read_text(encoding="utf-8"))
    obj.pop("reliability_bins", None)
    z = np.load(DATA / "derived/ghost-workload/per_window_predictions.npz")
    p, y = z["AE__p"], z["y"].astype(int)
    if not np.isfinite(p).all():
        raise SystemExit("workload: non-finite p in per_window_predictions.npz; stop")
    want = obj["primary_fit_split_norm"]["AE"]["ece"]
    check("workload", ece_from_index(p, y, bins_floor(p)), want)
    rewrite(path, 1, block("primary evaluation (fit-split normalisation, model AE, held-out people, all test windows pooled)",
                           "ghost-workload", "min(floor(10 p), 9) (as in run.py ece())",
                           p, y, bins_floor(p), want, "pooled over all test windows (same as ece_pooled_from_bins)"))


def main() -> int:
    for f in (errp, p300, emg, workload):
        print(f.__name__)
        f()
    return 0


if __name__ == "__main__":
    sys.exit(main())
