r"""P19-05 precondition C2: build the Fix 2 "drop" commit score file (preregistration.md section 7c).

Our own code, Apache-2.0. CPU only, NumPy only (no torch). Ported from the P19-06 ``drop_score()``
(experiments/2026-12-11-per-person-input-layer/pil.py) and the scratch ``fix2.py`` (variant ``drop``).

Recipe (section 7c, exact):
  - rows: the prefix feature rows (``PREFIX_FEATURES``) of the 544 T15 calibration items in ``t15_rows_a.json``;
  - order: ``numpy.random.default_rng(0).permutation(544)``; the first 340 items are fitted (labels ``right_raw``),
    the other 204 are the LTT items;
  - the frames_per_char column is set to the constant 0 before the fit (so the fit cannot use it) and the name is
    listed in ``dropped``;
  - ``LearnedCommitScore.fit(X, y, l2=1.0, unit="prefix")``;
  - LTT: ``ltt_prefix_threshold`` on ``monotone_prefix_scores`` of the 204 items (an item blocked by the frozen
    commit gate, or with no prefix row, never commits), loss = ``prefix_right`` (field ``right``), alpha 0.05,
    delta 0.1, ``DEFAULT_LTT_GRID``. The result goes into ``threshold`` and ``certification`` (reported only);
  - file bytes: ``json.dumps(model.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"``.

Usage (repo root)::

    .venv\Scripts\python.exe -I experiments/2026-12-11-multi-person-decoder/make_drop_score.py [--rows R] [--out F]

Default rows: ``<bci-data>/derived/2026-12-11-multi-person-decoder/inputs/t15_rows_a.json`` (a byte copy of the
P19-06 file; the copy is made by ``--copy-rows`` from the P19-06 derived folder, read only).
Default out: ``<bci-data>/derived/2026-12-11-multi-person-decoder/drop_score.json``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import sys
from dataclasses import replace
from pathlib import Path
from runpy import run_path as _run_path

import numpy as np

N_ITEMS = 544
N_FIT = 340
ALPHA = 0.05
DELTA = 0.1
DROP = "frames_per_char"


_replace = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["replace"]  # Windows retry


def bci_data() -> Path:
    return Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))


def out_dir() -> Path:
    return bci_data() / "derived" / "2026-12-11-multi-person-decoder"


def p19_06_rows() -> Path:
    return bci_data() / "derived" / "2026-12-11-per-person-input-layer" / "inputs" / "t15_rows_a.json"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def build(rows: dict):
    """Return (model, info). ``rows`` = the parsed t15_rows_a.json."""
    from fidetype.trust.commit_score import (PREFIX_FEATURES, RISK_PREFIX, LearnedCommitScore,
                                             ltt_prefix_threshold, monotone_prefix_scores)
    from fidetype.trust.risk_control import DEFAULT_LTT_GRID

    feats = list(rows["features"])
    if tuple(feats) != tuple(PREFIX_FEATURES):
        raise ValueError("t15_rows_a.json features differ from PREFIX_FEATURES")
    J = feats.index(DROP)
    items = rows["fit"]
    if len(items) != N_ITEMS:
        raise ValueError(f"expected {N_ITEMS} calibration items, got {len(items)}")
    order = np.random.default_rng(0).permutation(N_ITEMS)
    Xs, ys = [], []
    for i in order[:N_FIT]:
        it = items[int(i)]
        if it["rows"]:
            X = np.array(it["rows"], np.float64)
            X[:, J] = 0.0
            Xs.append(X)
            ys += list(it["right_raw"])
    X = np.vstack(Xs)
    model = LearnedCommitScore.fit(X, np.array(ys, bool), l2=1.0, unit="prefix")
    if DROP not in model.dropped:
        model = replace(model, dropped=tuple(model.dropped) + (DROP,))
    s_ltt, r_ltt = [], []
    for i in order[N_FIT:]:
        it = items[int(i)]
        ok = bool(it["gate"]) and len(it["rows"]) > 0
        if ok:
            R = np.array(it["rows"], np.float64)
            R[:, J] = 0.0
            s_ltt.append(monotone_prefix_scores(model.scores(R)))
        else:
            s_ltt.append(np.zeros(0))
        r_ltt.append(np.array(it["right"], bool))
    res = ltt_prefix_threshold(s_ltt, r_ltt, alpha=ALPHA, delta=DELTA, grid=DEFAULT_LTT_GRID)
    cert = {"method": "ltt-binomial (prefix loss)", "alpha": ALPHA, "delta": DELTA, "n": int(res["n"]),
            "feasible": bool(res["feasible"]),
            "empirical_risk": None if math.isnan(res["empirical_risk"]) else float(res["empirical_risk"]),
            "p_value": None if math.isnan(res["p_value"]) else float(res["p_value"]),
            "ltt_commit_rate": float(res["commit_rate"]), "grid": "1.00 -> 0.00 step 0.01", "risk": RISK_PREFIX,
            "note": "P19-05 Fix 2 drop score: reported only, not a floor (preregistration.md section 7a)"}
    model = model.with_threshold(res["threshold"], cert)
    info = {"n_fit_rows": int(X.shape[0]), "n_fit_positive_rows": int(np.sum(ys)), "n_ltt": len(s_ltt),
            "threshold": res["threshold"], "commit_rate": res["commit_rate"], "dropped": list(model.dropped)}
    return model, info


def dump(model) -> bytes:
    return (json.dumps(model.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rows", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--copy-rows", action="store_true", help="copy t15_rows_a.json from the P19-06 folder first")
    a = ap.parse_args(argv)
    rows_p = a.rows or (out_dir() / "inputs" / "t15_rows_a.json")
    out_p = a.out or (out_dir() / "drop_score.json")
    if a.copy_rows:
        rows_p.parent.mkdir(parents=True, exist_ok=True)
        if not rows_p.exists():
            shutil.copyfile(p19_06_rows(), rows_p)
        if sha256(rows_p) != sha256(p19_06_rows()):
            raise SystemExit("rows copy differs from the P19-06 file")
    rows = json.loads(rows_p.read_text(encoding="utf-8"))
    model, info = build(rows)
    b = dump(model)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_p.with_suffix(".tmp")
    tmp.write_bytes(b)
    _replace(tmp, out_p)
    print(json.dumps({"out": str(out_p), "sha256": hashlib.sha256(b).hexdigest(), "rows": str(rows_p),
                      "rows_sha256": sha256(rows_p), **info}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
