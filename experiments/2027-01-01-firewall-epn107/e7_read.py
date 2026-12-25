"""F7.2.16 EMG-EPN-107 reader (prereg 0.3, 3, 7 G-E, 12). Our own code, Apache-2.0.

Whitelist. The reader takes from a userData.mat only: userData.training (per repetition: the emg array, the
gestureName label and whether a groundTruth field exists; no groundTruth value), userData.deviceInfo.DeviceType,
userData.deviceInfo.emgSamplingRate and userData.userGroup, plus the MATLAB class workspace that holds the
gestureName categories (decoded with the pinned structure/meta.py parser). It never takes userInfo, the device
name, extraInfo, the second part of the file, the sync part or any image.

The parse is whole-file: scipy.io.loadmat parses the complete file (every field of userData) into memory; it cannot
skip a field. The whitelist is enforced on access: this code indexes a parsed struct only with whitelisted constant
keys, never uses the other fields, and drops the parsed struct before it returns. run.py checks this source with
e7_core.reader_check (G-E code check, which also flags any non-constant struct subscript) before the first file is
opened.

Labels are decoded for the training part only, and only the classes of the vocabulary (prereg 1) are returned.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

import e7_core as K

LIMIT_PART = 180          # repetitions in the training part (G-E)


def read_person(path: Path, meta) -> dict:
    """One file. Returns device, rate, group, n_ch, per repetition (stored order) the label name, whether a
    groundTruth field exists, and the emg array (n, 8) float64 of the vocabulary classes only."""
    m, cells = meta.load_cells(str(path))
    _ver, names, cls, objs, t1, t2 = meta.parse(cells[0].ravel())
    u = m["userData"][0, 0]
    dev = u["deviceInfo"][0, 0]
    device = str(np.asarray(dev["DeviceType"]).ravel()[0])
    fs = float(np.asarray(dev["emgSamplingRate"]).ravel()[0])
    group = str(np.asarray(u["userGroup"]).ravel()[0])
    part = u["training"].ravel()

    def props(oid):
        cid, _a, _b, i1, i2, _dep = objs[oid]
        blk = t2[i2 - 1] if i2 else t1[i1 - 1]
        return {names[p[0] - 1]: (p[1], p[2]) for p in blk}, names[cls[cid][1] - 1]

    labels, has_gt, emg, n_ch = [], [], [], set()
    for x in part:
        rep = x[0, 0]
        fields = rep.dtype.names
        lab = None
        if "gestureName" in fields:
            oid = int(np.asarray(rep["gestureName"][0]["_ObjectMetadata"]).ravel()[4])
            pr, cn = props(oid)
            if cn != "categorical":
                raise SystemExit("G-E: a label object is not categorical")
            t, vi = pr["codes"]
            code = int(np.asarray(cells[vi + 2]).ravel()[0])
            t2_, vc = pr["categoryNames"]
            cats = [str(np.asarray(c).ravel()[0]) if np.asarray(c).size else ""
                    for c in np.asarray(cells[vc + 2]).ravel()]
            if t != 1 or t2_ != 1 or not all(c.isalpha() and len(c) <= 20 for c in cats):
                raise SystemExit("G-E: label workspace has an unexpected form")
            lab = cats[code - 1] if 0 < code <= len(cats) else None
        labels.append(lab)
        has_gt.append("groundTruth" in fields)
        a = np.asarray(rep["emg"], dtype=np.float64)
        n_ch.add(int(a.shape[1]) if a.ndim == 2 else -1)
        emg.append(np.ascontiguousarray(a) if lab in K.CLASS_OF else None)
    del m, u, dev, part, cells
    return dict(device=device, fs=fs, group=group, n_ch=sorted(n_ch), labels=labels, has_gt=has_gt, emg=emg,
                n_part=len(labels))


def structure_ok(rp: dict) -> dict:
    """G-E (per file): 180 training repetitions, 8 channels, 15 of each of the 12 classes in blocks of 15, a
    groundTruth field on the 165 gesture repetitions and on no relax repetition."""
    labs = rp["labels"]
    blocks = [labs[i:i + K.N_REP] for i in range(0, len(labs), K.N_REP)]
    uniq = [set(b) for b in blocks]
    counts = {}
    for x in labs:
        counts[x] = counts.get(x, 0) + 1
    gt = np.asarray(rp["has_gt"], bool)
    rest = np.array([x == "relax" for x in labs])
    return dict(n_part=rp["n_part"] == LIMIT_PART, channels=rp["n_ch"] == [8],
                classes=len(counts) == 12 and all(c == K.N_REP for c in counts.values()) and None not in counts,
                blocks=all(len(s) == 1 for s in uniq) and len(blocks) == 12,
                vocabulary=all(c in counts for c in K.CLASS_OF),
                gt_presence=bool(gt[~rest].all() and not gt[rest].any() and int((~rest).sum()) == 165))


def used(rp: dict) -> tuple[np.ndarray, np.ndarray, list[np.ndarray]]:
    """Vocabulary repetitions in stored order: label id (prereg 1), rank within the class, emg (n, 8)."""
    lab, rank, xs, seen = [], [], [], {}
    for name, x in zip(rp["labels"], rp["emg"]):
        if name not in K.CLASS_OF:
            continue
        c = K.CLASS_OF[name]
        lab.append(c)
        rank.append(seen.get(c, 0))
        seen[c] = seen.get(c, 0) + 1
        xs.append(x)
    return np.array(lab, int), np.array(rank, int), xs
