"""F7.2.21 reader of the EMG-EPN-107 testing part (prereg 0.3, 4.6, 7 G-E, 12). Our own code, Apache-2.0.

The training part is read by the F7.2.16 reader (e7_read.read_person, hash-pinned, unchanged). This module reads
only the testing part, and only (a) after G-OP (GATE["open"] is set by run.py once operating_points.json is
written and hashed) and (b) from a file in the training-group folder (the testing-group labels are hidden).

Whitelist. From a userData.mat it takes only userData.testing (per repetition: the emg array, the gestureName label
and whether a groundTruth field exists; no groundTruth value). The parse is whole-file (scipy.io.loadmat cannot
skip a field); the whitelist is enforced on access, and run.py checks this source with pfl_core.reader_check
before the first file is opened. Labels are decoded with the pinned F7.2.16 structure/meta.py parser. Only the
classes of the F7.2.16 vocabulary are returned.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

GATE = {"open": False}


def read_part(path: Path, meta, vocab: dict, shapes_only: bool = False) -> dict:
    """One training-group file, testing part. Returns per repetition (stored order) the label name, whether a
    groundTruth field exists, and the emg array (n, 8) float64 of the vocabulary classes only. shapes_only (smoke):
    the array shape in place of the array (no EMG value is kept)."""
    if not GATE["open"]:
        raise SystemExit("G-F: the testing part is opened only after G-OP")
    if Path(path).parent.parent.name != "training":
        raise SystemExit("G-E: the testing part of a testing-group file is never read")
    m, cells = meta.load_cells(str(path))
    _ver, names, cls, objs, t1, t2 = meta.parse(cells[0].ravel())
    u = m["userData"][0, 0]
    part = u["testing"].ravel()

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
        if lab not in vocab:
            emg.append(None)
        else:
            emg.append(tuple(a.shape) if shapes_only else np.ascontiguousarray(a))
    del m, u, part, cells
    return dict(labels=labels, has_gt=has_gt, emg=emg, n_ch=sorted(n_ch), n_part=len(labels))
