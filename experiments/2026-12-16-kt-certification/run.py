"""Read-only feasibility check on the KT-sEMG v0.2 LDA guard. Aggregate stdout only."""
from __future__ import annotations

import ast
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys

import numpy as np

from fidetype.adapters import kt_semg
from fidetype.benchmark import tracks
from fidetype.trust import dropin
from fidetype.trust.risk_control import crc_threshold, ltt_threshold

ROOT = Path(__file__).resolve().parents[2]
SCORER = ROOT / "experiments/2026-11-16-p6-02-scorer"
CARD = ROOT / "benchmark/results/v0.2/kt-semg__lda-oracle__guard.json"
TRACK = "kt-semg"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def key_transform():
    # Reuse the producer's pure transform without executing setup or any raw loader.
    path = SCORER / "run.py"
    tree = ast.parse(path.read_bytes())
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "key_ctc"]
    env = {"np": np, "math": math}
    exec(compile(tree, str(path), "exec"), env)
    return env["key_ctc"]


def calibration(cache, entries):
    """Reconstruct the official segment order from derived times only."""
    runs = {e["h"] for e in entries if e["s"] == "cal" and e["u"] == "run"}
    bursts = [e for e in entries if e["s"] == "cal" and e["u"] == "segment"]
    require(len(runs) == 3 and len(bursts) == 89, "unexpected calibration split")
    spans = {}
    for path in cache.glob("run*.npz"):
        if not re.fullmatch(r"run[0-9]+", path.stem) or tracks.id_hash(TRACK, path.stem) not in runs:
            continue
        with np.load(path, allow_pickle=False) as z:
            times = z["t"]
        require(times.ndim == 1 and np.all(np.isfinite(times)), "invalid timestamps")
        pieces = kt_semg.segment_events(times, max_gap_s=tracks.KT_MAX_GAP_S, min_len=tracks.KT_MIN_KEYS)
        for j, (a, b) in enumerate(pieces):
            h = tracks.id_hash(TRACK, f"{path.stem}#{j}")
            spans[h] = (path, a, b)
    require(len(spans) == len(bursts) and set(spans) == {e["h"] for e in bursts}, "burst IDs differ")
    rows = [spans[e["h"]] for e in bursts]
    require(all(tracks.group_hash(TRACK, row[0].stem) == e["g"] for row, e in zip(rows, bursts)),
            "burst group mismatch")
    return rows


def audit(risks, cap):
    """Require zero eligibility before examining label-independent loss curves."""
    n = len(risks)
    require(n == 34 and all(math.isfinite(v) and cap < v <= 1 for v in risks), "risk veto not universal")
    # With no eligible items these two extreme label assignments give identical curves.
    scores = [-math.inf] * n
    for loss in (0, 1):
        crc = crc_threshold(scores, [loss] * n, alpha=.05)
        ltt = ltt_threshold(scores, [loss] * n, alpha=.05, delta=.10)
        require(crc.feasible and crc.threshold == math.inf and crc.commit_rate == 0
                and math.isclose(crc.bound, 1 / (n + 1)), "unexpected CRC result")
        require(not ltt.feasible and ltt.commit_rate == 0, "unexpected LTT result")
    return dict(n=n, risk_cap=cap, min_risk=min(risks), max_risk=max(risks), eligible=0,
                ltt_best_p=.95**n, crc_bound=crc.bound, crc_threshold="infinity")


def run(folder):
    split = tracks.load_split(TRACK)
    card = json.loads(CARD.read_bytes())
    require(tracks.entries_digest(split["entries"]) == split["digest"] == card["track_info"]["split_digest"],
            "split mismatch")
    guard = dropin.load(SCORER / "results/guard-kt.json")
    sheet = guard.sheet
    require(guard.config_id == card["rerun"]["policy"]["config_id"] and guard.config.use_guard
            and not guard.config.policy["offer_words"] and guard.commit_score is None, "unexpected guard")
    require((sheet.n_fit, sheet.n_policy, sheet.n_ltt) == dropin._split(89) == (22, 33, 34)
            and (sheet.seed, sheet.alpha, sheet.delta) == (0, .05, .1), "unexpected allocation")
    weights = folder / "kt-lda.npz"
    require(hashlib.sha256(weights.read_bytes()).hexdigest()[:12] == card["decoder"]["version"],
            "decoder version mismatch")
    dec = kt_semg.LdaKeyDecoder.load(weights)
    rows = calibration(folder / "kt-cache", split["entries"])
    order = np.random.default_rng(sheet.seed).permutation(len(rows))
    transform = key_transform()
    probe = dropin.TrustGuard(guard.config.with_policy(commit_p=0.0), guard._codec, None, None, False)
    risks = []
    for index in order[sheet.n_fit + sheet.n_policy:]:
        path, a, b = rows[index]
        with np.load(path, allow_pickle=False) as z:
            features = z["X"][a:b]
        require(len(features) == b - a, "truncated feature array")
        decision = probe._decide_quiet(transform(dec.predict_log_proba(features)))
        require(decision.action == "offer", "unexpected probe action")
        risks.append(decision.guard_risk)
    return audit(risks, guard.config.policy["commit_max_risk"])


if __name__ == "__main__":
    if any(os.environ.get(k) != v for k, v in (("OMP_NUM_THREADS", "1"), ("HIP_VISIBLE_DEVICES", "-1"),
                                                ("CUDA_VISIBLE_DEVICES", "-1"))):
        raise SystemExit("Use one thread and CPU masks")
    root = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
    try:
        print(json.dumps(run(root / "derived/p6-02-scorer"), allow_nan=False))
    except Exception as exc:
        print("Calibration check failed:", type(exc).__name__, file=sys.stderr)
        sys.exit(1)
