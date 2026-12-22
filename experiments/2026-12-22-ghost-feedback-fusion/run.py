"""Offline Study H selection replay. Only aggregate output leaves memory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import sys
from collections import Counter, defaultdict
from types import SimpleNamespace

import numpy as np
import scipy
from scipy.special import logsumexp
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
from fidetype.adapters import bigp3bci as p3, edf
from fidetype.ghost.detectors import errp

FREEZE = "8dc9347bcd71c93420e7ca4effc38dda614afc91ad9480215fbadc6a1246f980"
AMENDMENT_1 = "a7fb0eefb466483b25e6b9f2d696413e88a03c16f370705ef25cba81068dfaac"
SITES = "F3 Fz F4 T7 C3 Cz C4 T8 CP3 CP4 P3 Pz P4 PO7 PO8 Oz".split()
SINGLES = "MGE"
BLOCKS = "MGEOP"
STACKS = ("MG", "MGE", "MGO", "MGP", "MGOE")
ARMS = (*BLOCKS, *STACKS, "chosen", "constant")


class Invalid(ValueError):
    """Only fixed gate names may be included in the failure report."""


def require(condition, gate):
    if not condition:
        raise Invalid(gate)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def source(path):
    return digest(path.read_bytes().replace(b"\r\n", b"\n"))


def pins():
    lock = HERE / "freeze.json"
    require(source(lock) == FREEZE, "lock")
    spec = json.loads(lock.read_bytes())
    for path, value in spec["sha256_lf"].items():
        require(source(REPO / path) == value, "source")
    require(spec["data"]["eeg_sites"] == SITES, "montage")
    return spec


def amendment_pins():
    lock = HERE / "amendment-1.json"
    require(source(lock) == AMENDMENT_1, "amendment lock")
    amendment = json.loads(lock.read_bytes())
    for path, value in amendment["sha256_lf"].items():
        require(source(HERE / path) == value, "amendment source")
    require(amendment["file_start_interval_samples"] == [0, 8], "amendment interval")
    return amendment


def inventory(root, d):
    root = root.resolve(strict=True)
    manifest = root / d["manifest"]
    require(manifest.resolve(strict=True) == manifest, "manifest location")
    b = manifest.read_bytes()
    require(len(b) == d["manifest_bytes"] and digest(b) == d["manifest_sha256"], "manifest")
    records, seen, counts = {}, set(), Counter()
    groups = defaultdict(lambda: defaultdict(list))
    for line in b.decode("ascii").splitlines():
        h, name = line.split(maxsplit=1)
        if not name.startswith(d["prefix"]):
            continue
        match = re.fullmatch(r"bigP3BCI-data/StudyH/(H_\d\d)/SE001/(Train|Test)/(\w+)/"
                             r"\1_SE001_\3_\2\d\d\.edf", name)
        require(match and name not in records and h not in seen
                and re.fullmatch("[0-9a-f]{64}", h), "inventory entry")
        person, role, mode = match.groups()
        require(mode in d[role.lower()], "role")
        path = root / name
        require(path.resolve(strict=True) == path and path.is_file(), "file location")
        records[name] = h
        seen.add(h)
        counts[mode] += 1
        groups[person][role].append((path, h))
    canonical = "".join(f"{records[k]}  {k}\n" for k in sorted(records)).encode("ascii")
    require(digest(canonical) == d["inventory_sha256"] and len(records) == d["edf_count"]
            and counts == {**d["train"], **d["test"]} and len(groups) == d["people"], "inventory")
    paths = {root / k for k in records}
    require({p for p in (root / d["prefix"]).rglob("*") if p.suffix.lower() == ".edf"} == paths
            and sum(p.stat().st_size for p in paths) == d["total_bytes"], "file set")
    roster = []
    for who in sorted(groups):
        train, test = (sorted(groups[who][role], key=lambda row: row[0].as_posix())
                       for role in ("Train", "Test"))
        require(train and {p.parent.name for p, _ in test} == set(d["test"]), "coverage")
        roster.append((train, test))
    for name, h in records.items():
        require(digest((root / name).read_bytes()) == h, "file digest")
    return roster


def read(path, h):
    b = path.read_bytes()
    require(digest(b) == h and b[:8].strip() == b"0" and not b[192:].startswith(b"EDF+D"), "EDF")
    n, size, records = int(b[252:256]), int(b[184:192]), int(b[236:244])
    require(n > 0 and size == 256 * (n + 1) and records > 0, "EDF records")
    offset = 256 + 216 * n
    samples = [int(b[pos:pos + 8]) for pos in range(offset, offset + 8*n, 8)]
    require(min(samples) > 0 and len(b) == size + records * 2 * sum(samples), "EDF length")
    r = edf.read_edf(path)
    require(digest(path.read_bytes()) == h, "changed EDF")
    labels = r["labels"]
    require(r["sample_rate"] == 256 and np.isfinite(r["signal"]).all(), "rate or data")
    by_site = {k[4:]: u for k, u in zip(labels, r["units"]) if k.startswith("EEG_")}
    require(set(by_site) == set(SITES) and set(by_site.values()) <= {"uV", "µV"}, "EEG units")
    require(len(labels) == len(set(labels)), "duplicate signal")
    return dict(zip(labels, r["signal"].astype(float).T))


def rises(x):
    on = x > .5
    return np.flatnonzero(on & ~np.r_[False, on[:-1]])


def events(sig, train, timing=None):
    phase = np.rint(sig["PhaseInSequence"]) == 2
    a = rises(phase)
    b = np.flatnonzero(phase & ~np.r_[phase[1:], False]) + 1
    display = sig["DisplayResults"] > .5
    o = rises(display)
    if timing is not None:
        # Amendment 1 changes only phase enumeration. Keep file-relative samples.
        omit = bool(len(a) and a[0] == 0 and b[0] == 8 and not display[:9].any()
                    and not (sig["StimulusBegin"][:8] > .5).any())
        timing.update(files=1, raw_phases=len(a), omitted=int(omit),
                      phases=len(a)-int(omit), displays=len(o))
        if omit:
            a, b = a[1:], b[1:]
    require(len(a) and (not len(o) if train else np.array_equal(b, o)), "phase alignment")
    if train:
        return a, b, None
    selected = np.rint(sig["SelectedTarget"])
    changes = np.flatnonzero(np.diff(selected)) + 1
    nxt = np.searchsorted(changes, o, side="right")
    t = o + 176
    require(np.all(nxt < len(changes)) and np.array_equal(changes[nxt], t), "choice lag")
    require(t[0] >= 256 and t[-1]+205 <= len(display) and np.all(np.diff(t) >= 205), "windows")
    for start, stop in zip(o, t + 205):
        require(display[start:stop].all() and not np.rint(sig["FakeFeedback"][start:stop]).any(),
                "display integrity")
    choice = selected[t].astype(int)
    require(np.all((choice >= 1) & (choice <= 72)), "choice")
    return a, b, choice - 1


def outcomes(sig, b, choice):
    target = np.rint(sig["CurrentTarget"][b - 1])
    require(np.all((target >= 1) & (target <= 72)), "target")
    return (choice + 1 != target).astype(int)


def eyes(sig):
    gaze, pupil = [], []
    for side in ("ETLeft", "ETRight"):
        valid = sig[side + "EyeValid"] > .5
        xy = np.column_stack([sig[side + "EyeGaze" + coord] for coord in "XY"])
        ok = valid & (xy > -.05).all(axis=1)
        gaze.append(np.where(ok[:, None], xy, np.nan))
        p = sig[side + "PupilSize"]
        pupil.append(np.where(valid & (p > 0), p, np.nan))

    def available(pair):
        n = np.isfinite(pair).sum(axis=0)
        return np.nansum(pair, axis=0) / np.where(n, n, np.nan)

    return available(gaze), available(pupil)


def signals(sig, a, b, counts):
    # Expose no labels, key text, selection states or truth channels to the adapter.
    items = sorted((int(m[1]), int(m[2]), k) for k in sig
                   if (m := re.fullmatch(r".+_(\d+)_(\d+)", k)))
    require([(r, c) for r, c, _ in items] == [(i//8+1, i%8+1) for i in range(72)], "grid")
    on = rises(sig["StimulusBegin"])
    groups = []
    for start, stop in zip(a, b):
        ix = on[(on >= start) & (on < stop)]
        keep = ix[ix + 205 <= stop]
        require(len(keep), "no complete flash")
        counts.update(retained=len(keep), truncated=len(ix)-len(keep))
        groups.append(keep)
    s = np.concatenate(groups)
    eeg = np.column_stack([sig["EEG_" + k] for k in SITES])
    x = p3.flash_features(SimpleNamespace(eeg=eeg, flash_samples=s, sample_rate=256))
    lit = np.column_stack([sig[k][s] > .5 for _, _, k in items])
    gaze, pupil = eyes(sig)
    return SimpleNamespace(x=x, s=s, lit=lit, eeg=eeg, gaze=gaze, pupil=pupil)


def personal(train, counts, timing=None):
    parts, rows = [], []
    for path, h in train:
        sig = read(path, h)
        a, b, _ = events(sig, True, timing)
        z = signals(sig, a, b, counts)
        parts.append((z.x, np.rint(sig["StimulusType"][z.s])))
        for lo, hi in zip(a, b):
            tgt = np.rint(sig["CurrentTarget"][lo:hi]).astype(int)
            tgt = tgt[tgt > 0]
            g = z.gaze[lo:hi]
            g = g[np.isfinite(g[:, 0])]
            if len(tgt) and len(g) >= 10:
                require(tgt.max() <= 72, "training key")
                k = np.bincount(tgt).argmax() - 1
                rows.append([1, k % 8, k // 8, *np.median(g, axis=0)])
    require(len(rows) >= 3, "gaze support")
    r = np.asarray(rows)
    coef, _, rank, _ = np.linalg.lstsq(r[:, :3], r[:, 3:], rcond=None)
    require(rank == 3 and np.linalg.matrix_rank(coef[1:]) == 2, "gaze map")
    x, y = map(np.concatenate, zip(*parts))
    folds = np.concatenate([np.full(len(v), j % 2) for j, (_, v) in enumerate(parts)])
    scores = np.empty(len(y))
    for i in (0, 1):
        m = folds == i
        require(np.array_equal(np.unique(y[m]), [0, 1]), "flash classes")
        scores[m] = p3.FlashLda.fit(x[~m], y[~m]).score(x[m])
    lda = p3.FlashLda.fit(x, y).fit_scores(scores, y)
    require(np.isfinite(scores).all(), "flash scores")
    return lda, coef[0], np.linalg.inv(coef[1:])


def epoch(eeg, t, sites):
    x = eeg[t-51:t+205, [SITES.index(k) for k in sites]]
    edges = np.rint(np.arange(9) * 25.6).astype(int) + 51
    return (np.array([x[i:j].mean(axis=0) for i, j in zip(edges, edges[1:])])
            - x[:51].mean(axis=0)).T.ravel()


def eye_summary(g, spread=False):
    good = g[np.isfinite(g[:, 0])]
    if not len(good):
        return np.nan if spread else np.full(2, np.nan)
    if spread:
        return np.diff(np.quantile(good, [.25, .75], axis=0), axis=0).mean()
    return np.median(good, axis=0)


def blocks(z, a, b, choice, model):
    lda, origin, inv = model
    gaze = (z.gaze - origin) @ inv
    llr = lda.llr(lda.score(z.x))
    require(np.isfinite(llr).all(), "machine score")
    out = defaultdict(list)
    for start, stop, key in zip(a, b, choice):
        mask = (z.s >= start) & (z.s < stop)
        w = np.r_[z.lit[mask].T.astype(float) @ llr[mask] + np.log(.5/72), np.log(.5)]
        lp = w - logsumexp(w)
        top = np.sort(lp[:72])[-2:]
        out["M"].append([lp[key], top[1], top[1]-top[0], lp[:72].argmax() == key, lp[-1]])
        g = gaze[start:stop]
        xy = eye_summary(g)
        nearest = np.clip(np.rint(xy), 0, [7, 8])
        agree = float(nearest @ [1, 8] == key) if np.isfinite(xy).all() else np.nan
        out["G"].append([np.linalg.norm(xy - [key % 8, key // 8]), agree,
                         eye_summary(g[-512:], True), np.isnan(g[:, 0]).mean()])
        t = stop + 176
        sites = ("Fz", "Cz", "C3", "C4", "CP3", "CP4", "Pz")
        out["E"].append(epoch(z.eeg, t, sites))
        out["P"].append(epoch(z.eeg, t-205, sites))
        pre, post = slice(t-128, t), slice(t, t+205)
        shift = np.linalg.norm(eye_summary(gaze[post]) - eye_summary(gaze[pre]))
        pupils = [p[np.isfinite(p)] for p in (z.pupil[pre], z.pupil[post])]
        delta = pupils[1].mean()-pupils[0].mean() if all(map(len, pupils)) else np.nan
        out["O"].append([*epoch(z.eeg, t, ("F3", "F4", "T7", "T8")),
                         shift, delta, np.isnan(gaze[post, 0]).mean()])
    return {k: np.asarray(out[k], float) for k in BLOCKS}


def check_counts(mode, y, spec):
    no = mode == "CBGazeNo"
    require((len(y), y.sum(), no.sum(), y[no].sum()) ==
            tuple(spec[k] for k in ("selections", "errors", "CBGazeNo_selections", "CBGazeNo_errors")),
            "selection counts")


def extract(roster, spec, timing=None):
    flashes = {k: Counter() for k in ("CB", *spec["data"]["test"])}
    chunks = []
    for i, (train, test) in enumerate(roster):
        model = personal(train, flashes["CB"], timing["train"] if timing is not None else None)
        for path, h in test:
            mode = path.parent.name
            sig = read(path, h)
            a, b, choice = events(sig, False, timing["test"] if timing is not None else None)
            z = signals(sig, a, b, flashes[mode])
            x = blocks(z, a, b, choice, model)
            y = outcomes(sig, b, choice)
            chunks.append(dict(**x, y=y, person=np.full(len(y), i), mode=np.repeat(mode, len(y)),
                               file=np.full(len(y), len(chunks))))
    data = {k: np.concatenate([c[k] for c in chunks]) for k in chunks[0]}
    check_counts(data["mode"], data["y"], spec["event"])
    return data, flashes


def amended_extract(roster, spec, amendment):
    timing = {"train": Counter(), "test": Counter()}
    data, flashes = extract(roster, spec, timing)
    for mode, counts in flashes.items():
        timing["train" if mode == "CB" else "test"].update(counts)
    require(timing == amendment["timing"], "amendment timing")
    return data, flashes, timing


def standard_fit(x, y, missing=False):
    require(np.array_equal(np.unique(y), [0, 1]), "fit classes")
    require(not np.isinf(x).any() and (missing or np.isfinite(x).all()), "features")
    if missing:
        fill = np.nansum(x, axis=0) / np.maximum(1, np.isfinite(x).sum(axis=0))

    def design(rows):
        if missing:
            absent = np.isnan(rows)
            return np.column_stack((np.where(absent, fill, rows), absent))
        return rows

    train = design(x)
    mean, sd = train.mean(axis=0), train.std(axis=0)
    sd[np.ptp(train, axis=0) == 0] = 0

    def transform(rows):
        a = design(rows)
        return np.divide(a - mean, sd, out=np.zeros_like(a, dtype=float), where=sd > 0)

    w, b = errp.logistic_fit(transform(x), y, lam=.1, balanced=True)
    require(np.isfinite(w).all() and np.isfinite(b), "logistic fit")

    def score(rows):
        # Same reduction for original and shuffled rows, including ties.
        v = (transform(rows) * w).sum(axis=-1) + b
        require(np.isfinite(v).all(), "logit")
        return v

    return score


def auc(y, q):
    pos = y == 1
    k = int(pos.sum())
    require(0 < k < len(y) and np.isfinite(q).all(), "AUROC")
    ranks = rankdata(q, axis=-1, method="average")
    return (ranks[..., pos].sum(axis=-1) - k*(k+1)/2) / (k*(len(y)-k))


def roles(person, i):
    distance = (person - i) % 16
    return distance > 4, (distance > 0) & (distance <= 4), distance == 0


def fold(data, i):
    p, y = data["person"], data["y"]
    fit, cal, test = roles(p, i)
    require([len(np.unique(p[m])) for m in (fit, cal, test)] == [11, 4, 1], "roles")
    require(np.array_equal(np.unique(y[cal]), [0, 1]), "calibration classes")
    logits = {}
    for k in BLOCKS:
        x = data[k]
        v = np.full(len(y), np.nan)
        for j in np.unique(p[fit]):
            valid = p == j
            train = fit & ~valid
            v[valid] = standard_fit(x[train], y[train], k in "GO")(x[valid])
        v[~fit] = standard_fit(x[fit], y[fit], k in "GO")(x[~fit])
        logits[k] = v
    q, selection = {}, {}
    for k in (*BLOCKS, *STACKS):
        if k in STACKS:
            x = np.column_stack([logits[s] for s in k])
            stack = standard_fit(x[fit], y[fit])
            raw = stack(x)
        else:
            raw = logits[k]
        ab = errp.platt_fit(raw[cal], y[cal], lam=.001)
        require(np.isfinite(ab).all(), "Platt")
        probs = errp.platt_apply(raw, *ab)
        require(np.all((0 <= probs) & (probs <= 1)), "probabilities")
        q[k] = probs[test]
        if k in SINGLES:
            selection[k] = np.mean([auc(y[p == j], probs[p == j]) for j in np.unique(p[cal])])
        if k == "MGE":
            replay = (x[test], stack, ab)
    best = max(SINGLES, key=selection.get)
    q["chosen"] = q[best]
    q["constant"] = np.full(test.sum(), y[cal].mean())
    return q, best, replay


def matched_groups(files, mg):
    for f in np.unique(files):
        rows = np.flatnonzero(files == f)
        ordered = rows[np.argsort(mg[rows], kind="stable")]
        while len(ordered) > 3:
            yield ordered[:2]
            ordered = ordered[2:]
        yield ordered


def mean_gain(deltas):
    # Keep the same contiguous person axis for one observation and every draw.
    return np.ascontiguousarray(np.stack(deltas, axis=-1)).mean(axis=-1)


def alignment(data, q, replays, observed, draws=999):
    groups = [g for g in matched_groups(data["file"], q["MG"]) if len(g) > 1]
    rng = np.random.default_rng(712)
    idx = np.tile(np.arange(len(data["y"])), (draws, 1))
    for row in idx:
        for group in groups:
            row[group] = rng.permutation(group)
    null = []
    for i, (x, stack, ab) in enumerate(replays):
        rows = np.flatnonzero(data["person"] == i)
        local = idx[:, rows] - rows[0]
        require(local.min() >= 0 and local.max() < len(rows), "alignment group")
        shuffled = np.broadcast_to(x, (*local.shape, 3)).copy()
        shuffled[:, :, 2] = x[local, 2]
        prob = errp.platt_apply(stack(shuffled), *ab)
        y = data["y"][rows]
        null.append(auc(y, prob) - auc(y, q["MG"][rows]))
    gain = mean_gain(null)
    return dict(draws=draws, movable_rows=sum(map(len, groups)), null_mean=float(gain.mean()),
                observed=observed, p=float((1 + (gain >= observed).sum()) / (1 + draws)))


def interval(value, draws):
    lo, hi = np.quantile(draws, [.025, .975])
    return dict(estimate=float(value), lower=float(lo), upper=float(hi))


def contrasts(means):
    a = means["MGE"]
    gains = {"MGE-" + k: a - means[k] for k in ("chosen", "M", "G", "E", "MG", "MGO", "MGP")}
    gains["MGE-best_fixed"] = a - np.maximum.reduce([means[k] for k in SINGLES])
    gains["MGOE-MGO"] = means["MGOE"] - means["MGO"]
    gains["E-chance"] = means["E"] - .5
    return gains


def discrimination(p, y, q, draws=None):
    eligible = [i for i in np.unique(p) if len(np.unique(y[p == i])) == 2]
    mask = np.isin(p, eligible)
    if draws is not None:
        require(len(eligible) == 16, "whole-person classes")
    result = dict(contributors=len(eligible), selections=int(mask.sum()), errors=int(y[mask].sum()))
    if len(eligible) < 3:
        return dict(contributors=len(eligible), suppressed=True)
    values = {k: np.array([auc(y[p == i], v[p == i]) for i in eligible]) for k, v in q.items()}
    means = {k: float(v.mean()) for k, v in values.items()}
    gains = contrasts(means)
    if draws is not None:
        boot = {k: v[draws].mean(axis=1) for k, v in values.items()}
        diff = contrasts(boot)
        means = {k: interval(v, boot[k]) for k, v in means.items()}
        gains = {k: interval(v, diff[k]) for k, v in gains.items()}
    return dict(**result, mean_auc=means, contrasts=gains,
                pooled_auc={k: float(auc(y[mask], v[mask])) for k, v in q.items()})


def mode_reports(p, y, mode, q):
    # All-row totals may already be known or reconstructed from the other modes.
    # Suppress the eligible side and never emit a cross-mode eligible subtotal.
    modes = {}
    for name in np.unique(mode):
        m = mode == name
        people = len(np.unique(p[m]))
        if people < 3:
            raise Invalid("mode coverage")
        stats = discrimination(p[m], y[m], {k: v[m] for k, v in q.items()})
        if stats["contributors"] < 3:
            stats = dict(suppressed=True)
        elif 0 < people - stats["contributors"] < 3:
            stats = dict(counts_suppressed=True, mean_auc=stats["mean_auc"],
                         contrasts=stats["contrasts"])
        modes[str(name)] = dict(rows=int(m.sum()), errors=int(y[m].sum()), discrimination=stats)
    return modes


def calibration(p, y, q, weights):
    bins = np.searchsorted(np.arange(1, 10)/10, q, side="right")
    counts = np.zeros((16, 10), int)
    np.add.at(counts, (p, bins), 1)
    residual = np.zeros_like(counts, float)
    np.add.at(residual, (p, bins), y-q)
    loss = np.bincount(p, weights=(y-q)**2, minlength=16)
    n = weights @ counts.sum(axis=1)
    ece = np.abs(weights @ residual).sum(axis=1) / n
    brier = weights @ loss / n
    contributors = np.count_nonzero(counts, axis=0)
    suppress = np.any((contributors > 0) & (contributors < 3))
    cells = []
    for j in range(10):
        m = bins == j
        if suppress:
            cells.append(dict(suppressed=True))
        else:
            cells.append(dict(rows=int(m.sum()), errors=int(y[m].sum()),
                              mean_q=float(q[m].mean()) if m.any() else None,
                              rate=float(y[m].mean()) if m.any() else None))
    return dict(prevalence=float(y.mean()), bins=cells,
                ece=interval(np.abs(residual.sum(axis=0)).sum()/len(y), ece),
                brier=interval(loss.sum()/len(y), brier))


def decisions(gains, match, cal):
    def positive(*keys):
        return all(gains[k]["lower"] > 0 for k in keys)

    fusion = (positive("MGE-chosen", "MGE-best_fixed", "MGE-M", "MGE-MG")
              and match["movable_rows"] > 0 and match["p"] <= .05)
    robust = fusion and positive("MGE-MGO", "MGE-MGP", "MGOE-MGO")
    ok = (cal["MGE"]["ece"]["estimate"] <= .05 and
          cal["MGE"]["brier"]["estimate"] < cal["constant"]["brier"]["estimate"])
    return dict(fusion=fusion, robust_to_controls=robust, calibration=ok)


def analyse(data):
    p, y, mode, files = (data[k] for k in ("person", "y", "mode", "file"))
    require(np.array_equal(np.unique(p), np.arange(16)) and (np.diff(p) >= 0).all()
            and (np.diff(files) >= 0).all() and np.isin(y, [0, 1]).all(), "row order")
    require((np.diff(files)[(np.diff(p) != 0) | (mode[1:] != mode[:-1])] > 0).all(), "file split")
    q = {k: np.full(len(y), np.nan) for k in ARMS}
    selected, replays = Counter(), []
    for i in range(16):
        scores, best, replay = fold(data, i)
        selected[best] += 1
        replays.append(replay)
        for k in ARMS:
            q[k][p == i] = scores[k]
    require(all(np.isfinite(v).all() for v in q.values()), "missing predictions")
    draws = np.random.default_rng(711).integers(0, 16, size=(10000, 16))
    weights = np.eye(16)[draws].sum(axis=1)
    summary = discrimination(p, y, q, draws)
    gains = summary["contrasts"]
    observed = float(mean_gain([auc(y[p == i], q["MGE"][p == i]) - auc(y[p == i], q["MG"][p == i])
                                for i in range(16)]))
    match = alignment(data, q, replays, observed)
    cal = {k: calibration(p, y, v, weights) for k, v in q.items()}
    modes = mode_reports(p, y, mode, q)
    totals = {k: dict(people_per_fold=n, selections_across_folds=n*len(y), errors_across_folds=n*int(y.sum()))
              for k, n in (("fit", 11), ("calibration", 4), ("evaluation", 1))}
    missing = {k: np.isnan(data[k]).sum(axis=0).tolist() for k in "GO"}
    return dict(roles=totals, modes=modes, missing_by_column=missing, chosen_counts=selected,
                discrimination=summary, alignment=match, calibration=cal,
                verdicts=decisions(gains, match, cal))


def output_dir(base, name):
    require(re.fullmatch("[a-z][a-z0-9-]{0,47}", name), "output name")
    base = base.resolve(strict=True)
    path = base / "derived" / HERE.name / name
    require(path.resolve() == path and not path.exists() and not path.is_relative_to(REPO),
            "private new output")
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--output", required=True, help="fresh private derived directory name")
    parser.add_argument("--amendment-1", action="store_true", help="apply the pinned file-start phase rule")
    args = parser.parse_args(argv)
    try:
        for key in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES", "OMP_NUM_THREADS",
                    "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            require(os.getenv(key) == ("-1" if "DEVICES" in key else "1"), "CPU mask")
        spec = pins()
        amendment = amendment_pins() if args.amendment_1 else None
        code = source(HERE / "run.py")
        root = Path(os.environ.get("FIDETYPE_BCI_DATA", Path.home() / "bci-data")).resolve(strict=True)
        out = output_dir(root, args.output)
        raw = root / "raw" / "bigp3bci"
        require(raw.resolve(strict=True) == raw, "input location")
        roster = inventory(raw, spec["data"])
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            if amendment is None:
                data, flashes = extract(roster, spec)
            else:
                data, flashes, timing = amended_extract(roster, spec, amendment)
            result = analyse(data)
        require(pins() == spec and source(HERE / "run.py") == code, "source changed")
        if amendment is not None:
            require(amendment_pins() == amendment, "amendment changed")
            result.update(amendment=1, amendment_sha256_lf=AMENDMENT_1, timing=timing)
        result.update(gates="valid", flashes=flashes, python=platform.python_version(),
                      numpy=np.__version__, scipy=scipy.__version__, code_sha256_lf=code,
                      freeze_sha256_lf=FREEZE, inventory_sha256=spec["data"]["inventory_sha256"])
        payload = json.dumps(result, allow_nan=False, sort_keys=True, indent=2)
        with (out / "aggregate.json").open("x", encoding="utf-8", newline="\n") as f:
            f.write(payload + "\n")
        print(json.dumps(result["verdicts"]))
        return 0
    except Exception as exc:
        gate = str(exc) if isinstance(exc, Invalid) else "input or computation"
        print(json.dumps(dict(gates="invalid", reason=gate)))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
