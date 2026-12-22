"""Read the four historical score archives. Never invoke a parent CLI."""
import importlib.util
import json
from pathlib import Path

import numpy as np

from shift_stats import Rows, bins, ece, near, require, same, validate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ORIGINAL = "2026-12-19-ghost-errp"
RECAL = "2026-12-20-ghost-errp-recal"
FLASH = "2026-12-19-ghost-p300"
TYPING = "2026-12-19-ghost-emg-confirm"
TASK = "2026-12-20-ghost-workload"


def module(study, file="run"):
    path = HERE.parent / study / (file + ".py")
    spec = importlib.util.spec_from_file_location("_shift_" + study + file, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def aggregate(study):
    name = "summary" if study == RECAL else "aggregate"
    return json.loads((HERE.parent / study / "results" / (name + ".json")).read_bytes())


def anchors(rows, ref, arm):
    p, y, ab, person, _ = validate(rows)
    if arm in (1, 5):
        idx = np.digitize(p, np.linspace(0., 1., 11)[1:-1])
    elif arm in (2, 3, 4):
        idx = np.minimum((p * 10).astype(int), 9)
        rel = ref["reliability_bins"]
        require((len(p), int(y.sum())) == (rel["n"], rel["n_pos"]))
        near(ece(p, y, idx), rel["ece_pooled_from_bins"])
        if arm in (2, 3):
            masks = [person == i for i in np.unique(person)]
            means = [ece(p[m], y[m], idx[m]) for m in masks]
            original = ref["within_subject"]["full"] if arm == 2 else ref["results"]["real"]
            near(np.mean(means), original["ece"]["mean"])
            near(np.mean([ab[m].mean() for m in masks]), original["abstain_rate"]["mean"])
            return
        ref = ref["primary_fit_split_norm"]["AE"]
    else:
        idx = bins(p)
    if arm == 5:
        require(len(p) == ref["n_rows"] == 1458)
        near(y.mean(), ref["base_rate"])
    if arm in (6, 7):
        require(len(p) == ref["rows"])
        near(y.mean(), ref["prevalence"])
        ref = ref["E" if arm == 6 else "E+S"]
    near(ece(p, y, idx), ref["ece"])
    near(np.mean((p - y) ** 2), ref["brier"])
    near(ab.mean(), ref["abstention" if arm >= 6 else "abstain_rate"])


def archive(ctx, study):
    return ctx.npz("derived/" + study + "/per_trial_predictions.npz")


def check_folds(folds, roster):
    for fold in folds:
        same(np.sort(np.concatenate([fold[k] for k in ("fit", "cal", "test")])), roster)
    same(np.sort(np.concatenate([f["test"] for f in folds])), roster)


def error(ctx):
    with ctx.npz(f"derived/{ORIGINAL}/epochs_cache.npz") as src:
        d = {k: src[k] for k in ("subject", "session", "run", "y")}
    n = len(d["y"])
    require(all(a.shape == (n,) and a.dtype.kind in "iu" for a in d.values()))
    same(np.unique(d["subject"]), np.arange(1, 7))
    same(np.unique(d["session"]), [1, 2])
    folds = module(ORIGINAL).splits(d)["loso"]
    check_folds(folds, np.arange(n))
    for k, f in enumerate(folds, 1):
        same(np.unique(d["subject"][f["test"]]), [k])
        same(np.unique(d["subject"][f["cal"]]), [k % 6 + 1])
    idx = np.concatenate([f["test"] for f in folds])
    with archive(ctx, RECAL) as z, archive(ctx, ORIGINAL) as old:
        require(z["loso__index"].dtype.kind in "iu")
        same(z["loso__index"], idx)
        for key in ("subject", "y"):
            same(z["loso__" + key], d[key][idx])
            same(old["loso__" + key], d[key][idx])
        near(z["loso__M0_platt__p"], old["loso__detector_xdawn_ts__p"], 1e-9)
        rows = Rows(z["loso__M1_beta__p"], z["loso__y"], z["loso__M1_beta__abstain"],
                    z["loso__subject"], d["session"][idx])
    anchors(rows, aggregate(RECAL)["splits"]["loso"]["maps"]["M1_beta"], 1)
    return rows


def surprise(ctx):
    ref = aggregate(FLASH)
    with archive(ctx, FLASH) as z:
        roster = z["subjects"]
        same(roster, np.unique(roster))
        require(len(roster) == ref["subjects"] == 13 and ref["channels_full"] == 32)
        rows = Rows(*(z["within_full__" + k] for k in ("p", "y", "abstain", "subject")))
    # The producer saves ordinal people, not run keys. Each has 36 test characters.
    same(rows.person, np.repeat(np.arange(13), 36 * 7 * 17))
    same(rows.y.reshape(-1, 119).sum(1), np.full(13 * 36, 14))
    anchors(rows, ref, 2)
    return rows


def workload(ctx):
    ref = aggregate(TASK)
    folds = module(TASK).folds()
    check_folds(folds, np.arange(1, 49))
    for fold, recorded in zip(folds, ref["folds"], strict=True):
        for role in ("fit", "cal", "test"):
            same(fold[role], recorded[role])
    with ctx.npz("derived/ghost-workload/features_cache.npz") as cache:
        keep = cache["finite"]
        require(keep.dtype == bool and keep.shape == (48 * 74,))
        same(cache["subject"], np.repeat(np.arange(1, 49), 74))
        same(cache["y"], np.tile(np.repeat([0, 1], 37), 48))
        same(cache["window"], np.tile(np.arange(37), 96))
        with ctx.npz("derived/ghost-workload/per_window_predictions.npz") as z:
            for key in ("subject", "y", "window"):
                same(z[key], cache[key][keep])
            rows = Rows(z["AE__p"], z["y"], z["AE__abstain"], z["subject"])
    anchors(rows, ref, 4)
    return rows


def confirm(ctx):
    src = module(TYPING)
    ref = aggregate(TYPING)
    base = "cache/ghost-emg-confirm/v1/"
    sessions = json.loads(ctx.file(base + "sessions.json").read_bytes())
    pairs = [(s["participant"], s["session"]) for s in sessions]
    roster = sorted({q for q, _ in pairs}, key=lambda q: int(q[1:]))
    require(len(roster) == 19 and len(set(pairs)) == len(pairs) == 38)
    same(roster, ref["people"])
    same([q for q, _ in pairs], np.repeat(roster, 2))
    require(pairs == sorted(pairs, key=lambda pair: (int(pair[0][1:]), pair[1])))
    with ctx.npz(base + "features.npz") as z:
        kind, visit = z["kind"], z["session"]
        require(kind.ndim == 1 and kind.dtype.kind in "iu" and np.isin(kind, np.arange(6)).all())
        require(visit.shape == kind.shape and visit.dtype.kind in "iu")
        same(np.unique(visit), np.arange(38))
        require((visit[1:] >= visit[:-1]).all())
        pid = np.array([roster.index(q) for q, _ in pairs])[visit]

        def model():
            return src.EmgConfirmDetector(src.CH, src.FS, window=(src.W0, src.W1), needs_baseline=True)

        width = model().n_sub
        features = src.shift_features(z["F"], np.zeros(len(src.CH)), width)
        baseline = z["log_baseline"]
        require(baseline.shape == (38, len(src.CH)) and len(features) == len(kind))
        features -= np.repeat(baseline, 3 * width, axis=1)[visit]
    folds = src.make_folds(19)
    check_folds(folds, np.arange(19))
    order, prob, flags = [], [], []
    for f, original in zip(folds, ref["folds"], strict=True):
        for role in ("fit", "cal", "test"):
            same([roster[i] for i in f[role]], original[role])
        fit, cal = [np.isin(pid, f[k]) & (kind <= 2) for k in ("fit", "cal")]
        det = model()
        det.fit_lda(features[fit], kind[fit] == 0)
        det.calibrate(features[cal], kind[cal] == 0)
        for i in f["test"]:
            ix = np.flatnonzero((pid == i) & (kind <= 2))
            order.append(ix)
            prob.append(det.proba_features(features[ix]))
            flags.append(det.abstains(prob[-1]))
    ix = np.concatenate(order)
    with archive(ctx, TYPING) as z:
        same(z["people"], roster)
        rows = Rows(z["real__p"], z["real__y"], z["real__abstain"], z["real__person"], visit[ix])
        same(rows.person, pid[ix])
        same(z["real__kind"], kind[ix])
        same(rows.y, kind[ix] == 0)
        near(rows.p, np.concatenate(prob), 1e-9)
        same(rows.abstain, np.concatenate(flags))
    anchors(rows, ref, 3)
    return rows
