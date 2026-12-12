r"""P19-09 stall check, part 2: do the feature frames carry a sentence-specific time course? (train items only)

Not pre-registered (diagnostic). The data set records each parallel sentence twice: silent and voiced, on the same
day. For each silent TRAIN recording we take its voiced twin (same day, same phoneme target) and a voiced
"non-twin" of the same day with the nearest length and another sentence. We align the session-normalised feature
frames by DTW (Sakoe-Chiba band) and compare the mean path cost. A third pair, the twin reversed in time, keeps
the twin's frame statistics but not its order. If the frames carry the sentence's time course,
the twin cost is lower than the non-twin cost for most items. No text is written; numbers only.

Usage (repo root):
    set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=1
    .venv\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\twin_dtw_check.py ^
        --targets <bci-data>\derived\gaddy-emg\targets-v2.jsonl --out <bci-data>\derived\2026-12-11-gaddy-emg-path\stall-check\twin-dtw.json
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np


def dtw_cost(a: np.ndarray, b: np.ndarray, band: float = 0.2) -> float:
    """Mean Euclidean frame distance along the best DTW path, with a Sakoe-Chiba band (share of the longer length)."""
    n, m = len(a), len(b)
    d = np.sqrt(((a[:, None, :] - b[None, :, :]) ** 2).sum(-1))
    w = max(int(band * max(n, m)), abs(n - m) + 1)
    inf = np.inf
    acc = np.full((n + 1, m + 1), inf)
    steps = np.zeros((n + 1, m + 1))
    acc[0, 0] = 0.0
    for i in range(1, n + 1):
        lo, hi = max(1, int(i * m / n) - w), min(m, int(i * m / n) + w)
        for j in range(lo, hi + 1):
            cands = (acc[i - 1, j - 1], acc[i - 1, j], acc[i, j - 1])
            k = int(np.argmin(cands))
            prev = ((i - 1, j - 1), (i - 1, j), (i, j - 1))[k]
            acc[i, j] = cands[k] + d[i - 1, j - 1]
            steps[i, j] = steps[prev] + 1
    return float(acc[n, m] / steps[n, m])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--max-frames", type=int, default=500)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(a.targets, encoding="utf-8")]
    rows = [r for r in rows if r["split"] == "train" and r["symbols"] and r["group"] in ("silent_parallel", "voiced_parallel")]
    day = lambda r: r["session"].removesuffix("_silent")  # noqa: E731
    voiced = defaultdict(list)
    for r in rows:
        if r["group"] == "voiced_parallel":
            voiced[day(r)].append(r)
    feats_cache: dict[str, np.ndarray] = {}
    sess_rows = defaultdict(list)
    for r in rows:
        sess_rows[(r["group"], r["session"])].append(r)

    stats = {}
    for k, rs in sess_rows.items():
        cat = np.concatenate([np.load(r["path"]) for r in rs]).astype(np.float64)
        stats[k] = (cat.mean(0), cat.std(0) + 1e-3)

    def feat(r: dict, cols: slice) -> np.ndarray:
        if r["id"] not in feats_cache:
            m, s = stats[(r["group"], r["session"])]
            feats_cache[r["id"]] = ((np.load(r["path"]) - m) / s).astype(np.float32)
        x = feats_cache[r["id"]][:, cols]
        # 3-frame moving average, then every 2nd frame (50 Hz) to keep DTW cheap
        k = np.ones(3) / 3
        x = np.stack([np.convolve(x[:, c], k, mode="same") for c in range(x.shape[1])], 1)
        return x[::2]

    rng = np.random.default_rng(a.seed)
    sil = [r for r in rows if r["group"] == "silent_parallel" and r["n_frames"] <= a.max_frames]
    rng.shuffle(sil)
    res = {"td40": [], "all112": [], "stft72": []}
    used = 0
    for s in sil:
        vs = voiced.get(day(s), [])
        tw = [v for v in vs if v["symbols"] == s["symbols"]]
        others = [v for v in vs if v["symbols"] != s["symbols"]]
        if not tw or not others:
            continue
        t = tw[0]
        o = min(others, key=lambda v: abs(v["n_frames"] - t["n_frames"]))
        for name, cols in (("td40", slice(0, 40)), ("all112", slice(0, 112)), ("stft72", slice(40, 112))):
            a_ = feat(s, cols)
            ft = feat(t, cols)
            res[name].append((dtw_cost(a_, ft), dtw_cost(a_, feat(o, cols)), dtw_cost(a_, ft[::-1])))
        used += 1
        if used >= a.n:
            break
    out = {"n_pairs": used, "note": "silent train item vs its voiced twin and a same-day, length-matched voiced non-twin"}
    for name, pairs in res.items():
        p = np.array(pairs)
        out[name] = {"twin_lower_share": round(float((p[:, 0] < p[:, 1]).mean()), 3),
                     "twin_cost_mean": round(float(p[:, 0].mean()), 4), "nontwin_cost_mean": round(float(p[:, 1].mean()), 4),
                     "mean_rel_diff": round(float(((p[:, 1] - p[:, 0]) / p[:, 1]).mean()), 4),
                     "twin_lower_than_reversed_twin_share": round(float((p[:, 0] < p[:, 2]).mean()), 3),
                     "reversed_twin_cost_mean": round(float(p[:, 2].mean()), 4)}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
