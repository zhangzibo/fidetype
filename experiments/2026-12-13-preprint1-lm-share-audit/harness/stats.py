"""Statistics of the preprint 1 audit (prereg.md section 8): pure functions on per-item edit counts, no text.

One dataset is a dict ``tier -> condition -> edits`` with ``edits`` of shape (seeds, items), one shared vector of
reference lengths, the edits of the deranged references (the floor) and one cluster label per item.

score s(c)  = 1 - sum(mean over seeds of edits) / sum(reference chars)
share(c)    = (s(c) - floor) / (s(real) - floor)
lm_share    = max of share over zeroed, noise and lengthswap (the headline of ``fidetype audit no-brain``)
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np

SIGNAL_FREE = ("zeroed", "noise", "lengthswap")
EPS = 1e-12


def cluster_draws(clusters: Sequence[Any], n_boot: int, seed: int = 0,
                  second: Sequence[Any] | None = None) -> np.ndarray:
    """(n_boot, items) item weights: clusters drawn with replacement, every item of a drawn cluster enters.

    ``second``: labels of a crossed factor (the sentence, for D-SB, where participants typed the same sentences). Its
    levels are drawn on their own and the weights multiply (two-way "pigeonhole" bootstrap).
    """
    if second is not None:
        return cluster_draws(clusters, n_boot, seed) * cluster_draws(second, n_boot, seed + 1)
    _, inv = np.unique(np.asarray([str(c) for c in clusters]), return_inverse=True)
    k = int(inv.max()) + 1
    rng = np.random.default_rng([seed, 211])
    w = rng.multinomial(k, np.full(k, 1.0 / k), size=int(n_boot))
    return w[:, inv].astype(np.float64)


def scores(edits: np.ndarray, ref_len: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Character accuracy per weight row. ``edits``: (seeds, items)."""
    e = np.atleast_2d(np.asarray(edits, dtype=np.float64)).mean(0)
    return 1.0 - (weights @ e) / (weights @ np.asarray(ref_len, dtype=np.float64))


def lm_share(tier: Mapping[str, np.ndarray], floor_edits: np.ndarray, ref_len: np.ndarray,
             weights: np.ndarray, blank_floor: bool = False) -> dict[str, np.ndarray]:
    """Shares per weight row: every signal-free condition, ``lm_share`` and the gap G (NaN share when G <= 0).

    ``blank_floor`` (sensitivity): a floor below 0 is raised to 0, the score of a blank output.
    """
    fl = scores(floor_edits, ref_len, weights)
    if blank_floor:
        fl = np.maximum(fl, 0.0)
    gap = scores(tier["real"], ref_len, weights) - fl
    ok = gap > EPS
    out: dict[str, np.ndarray] = {"gap": gap}
    for c in SIGNAL_FREE:
        out[c] = np.where(ok, (scores(tier[c], ref_len, weights) - fl) / np.where(ok, gap, 1.0), np.nan)
    out["lm_share"] = np.max(np.stack([out[c] for c in SIGNAL_FREE]), axis=0)
    return out


def contrast(data: Mapping[str, Mapping[str, np.ndarray]], floor_edits: np.ndarray, ref_len: np.ndarray,
             clusters: Sequence[Any], hi: str, lo: str, n_boot: int = 10_000, seed: int = 0,
             clip: bool = True, second: Sequence[Any] | None = None, blank_floor: bool = False) -> dict[str, Any]:
    """``lm_share(hi) - lm_share(lo)`` with the same cluster draws for both tiers.

    ``clip`` (the registered rule, prereg.md section 5a) counts a share below 0 (a null output that scores worse than unrelated text, for example a blank)
    as 0. Without it a decoder that prints nothing without signal gets a positive contrast as soon as the LM
    improves the real output: the negative share shrinks when the gap G grows.
    """
    n = len(ref_len)
    w = cluster_draws(clusters, n_boot, seed, second)
    w = w[w.sum(1) > 0]  # a two-way draw can be empty
    one = np.ones((1, n))
    p = {t: lm_share(data[t], floor_edits, ref_len, one, blank_floor) for t in (hi, lo)}
    b = {t: lm_share(data[t], floor_edits, ref_len, w, blank_floor) for t in (hi, lo)}
    if clip:
        for r in (*p.values(), *b.values()):
            r["lm_share"] = np.maximum(r["lm_share"], 0.0)  # NaN stays NaN
    d = b[hi]["lm_share"] - b[lo]["lm_share"]
    good = d[np.isfinite(d)]
    gap_ok = all(np.percentile(b[t]["gap"], 2.5) > EPS for t in (hi, lo))
    out = {"hi": hi, "lo": lo, "delta": float(p[hi]["lm_share"][0] - p[lo]["lm_share"][0]),
           "dropped_draws": float(1 - len(good) / len(d)), "stable": bool(gap_ok),
           "clusters": len(set(map(str, clusters))), "items": n}
    if len(good):
        out |= {"se": float(good.std(ddof=1)), "lower95_one_sided": float(np.percentile(good, 5)),
                "ci95": [float(np.percentile(good, 2.5)), float(np.percentile(good, 97.5))],
                "p_one_sided": float((1 + np.sum(good <= 0)) / (1 + len(good)))}
    return out


def share_intervals(tier: Mapping[str, np.ndarray], floor_edits: np.ndarray, ref_len: np.ndarray,
                    clusters: Sequence[Any], n_boot: int = 10_000, seed: int = 0,
                    second: Sequence[Any] | None = None) -> dict[str, dict[str, Any]]:
    """Value and unadjusted percentile 95 % interval of every share of one tier, unclipped (the floor is resampled too)."""
    w = cluster_draws(clusters, n_boot, seed, second)
    w = w[w.sum(1) > 0]

    def all_of(weights: np.ndarray) -> dict[str, np.ndarray]:
        sh = lm_share(tier, floor_edits, ref_len, weights)
        null = np.max(np.stack([scores(tier[c], ref_len, weights) for c in SIGNAL_FREE]), axis=0)
        return {**sh, "duration_share": sh["noise"] - sh["lengthswap"],
                "signal_uplift": scores(tier["real"], ref_len, weights) - null}

    p, b = all_of(np.ones((1, len(ref_len)))), all_of(w)
    # The bound of the section 9 rows: the floor held at its full-sample value (with 7 to 10 clusters a resampled
    # floor makes the interval too wide for the 0.10 rule to be reachable; re-review M1).
    fixed = np.full(len(w), float(scores(floor_edits, ref_len, np.ones((1, len(ref_len))))[0]))
    gap = scores(tier["real"], ref_len, w) - fixed
    ok = gap > EPS
    b["lm_share_fixed_floor"] = np.where(ok, (np.max(np.stack([scores(tier[c], ref_len, w) for c in SIGNAL_FREE]), 0)
                                              - fixed) / np.where(ok, gap, 1.0), np.nan)
    p["lm_share_fixed_floor"] = p["lm_share"]
    out = {}
    for k, v in b.items():
        good = v[np.isfinite(v)]
        out[k] = {"value": float(p[k][0]),
                  "ci95": [float(np.percentile(good, 2.5)), float(np.percentile(good, 97.5))] if len(good) else None}
    return out


def holm(p: Mapping[str, float]) -> dict[str, float]:
    """Holm-adjusted p-values."""
    out, run = {}, 0.0
    for i, (k, v) in enumerate(sorted(p.items(), key=lambda kv: kv[1])):
        run = max(run, min(1.0, (len(p) - i) * v))
        out[k] = run
    return out


def pooled(delta: Sequence[float], se: Sequence[float], alpha: float = 0.05, min_se: float = 0.01) -> dict[str, float]:
    """Random-effects mean: DerSimonian-Laird tau^2, Hartung-Knapp-Sidik-Jonkman standard error, t(k - 1).

    The HKSJ factor is floored at 1 (the modified form), so the interval is never narrower than the plain
    random-effects interval with the t quantile. ``min_se`` raises smaller standard errors to that value: a clipped
    contrast of a decoder that prints nothing without signal is exactly 0 with a standard error of 0.
    """
    from scipy.stats import t as tdist

    y, v = np.asarray(delta, dtype=float), np.maximum(np.asarray(se, dtype=float), min_se) ** 2
    k = len(y)
    if k < 2 or np.any(v <= 0):
        raise ValueError("the pooled test needs 2 or more datasets with a positive variance")
    w = 1 / v
    fixed = float((w * y).sum() / w.sum())
    q = float((w * (y - fixed) ** 2).sum())
    tau2 = max(0.0, (q - (k - 1)) / float(w.sum() - (w**2).sum() / w.sum()))
    ws = 1 / (v + tau2)
    mean = float((ws * y).sum() / ws.sum())
    factor = max(1.0, float((ws * (y - mean) ** 2).sum()) / (k - 1))
    s = float(np.sqrt(factor / ws.sum()))
    t1, t2 = float(tdist.ppf(1 - alpha, k - 1)), float(tdist.ppf(1 - alpha / 2, k - 1))
    return {"k": k, "mean": mean, "se": s, "tau2": tau2, "lower_one_sided": mean - t1 * s,
            "ci_low": mean - t2 * s, "ci_high": mean + t2 * s, "fixed_mean": fixed}


def family(reports: Mapping[str, Mapping[str, Any]], expected: Sequence[str], *, key: str = "contrasts",
           min_items: int = 50, alpha: float = 0.05, item_set: str = "primary") -> dict[str, Any]:
    """H1, H2 and the reading of prereg.md section 9 from the per-dataset reports. ``key``: which contrast list."""
    out: dict[str, Any] = {"excluded": {}, "datasets": {}}
    for ds in expected:
        r = reports.get(ds)
        if r is None:
            out["excluded"][ds] = "not completed"
            continue
        c = next(x for x in r[key] if (x["hi"], x["lo"]) == ("L3", "L0"))
        if r.get("item_sets", {}).get(item_set, r["primary_items"]) < min_items:
            out["excluded"][ds] = f"fewer than {min_items} items"
        elif not c["stable"] or "se" not in c:
            out["excluded"][ds] = "the interval of real minus floor reaches 0"
        else:
            out["datasets"][ds] = {k: c[k] for k in ("delta", "se", "lower95_one_sided", "ci95", "p_one_sided")}
    d = out["datasets"]
    if len(d) < 2:
        return {**out, "reading": "no pooled test: fewer than 2 datasets"}
    for ds, p in holm({k: v["p_one_sided"] for k, v in d.items()}).items():
        d[ds] |= {"p_holm": p, "h2": p < alpha}
    out["h1"] = pooled([v["delta"] for v in d.values()], [v["se"] for v in d.values()], alpha)
    out["h1"]["pass"] = out["h1"]["lower_one_sided"] > 0
    share = {ds: reports[ds]["intervals"]["L3"]["lm_share_fixed_floor"]["ci95"] for ds in d}
    out["material"] = sorted(ds for ds, ci in share.items() if ci[0] > 0.10)
    small = all(ci[1] < 0.10 for ci in share.values())
    if out["h1"]["pass"]:
        out["reading"] = "H1 passes"
    elif out["h1"]["ci_high"] < 0:
        out["reading"] = "the LM stages lower the share"
    elif small and all(v["ci95"][0] <= 0 for v in d.values()):
        out["reading"] = "claim false: no contrast and every share below 0.10"
    elif out["material"]:
        out["reading"] = "H1 not shown; a material share without signal in the datasets listed under material"
    else:
        out["reading"] = "inconclusive"
    return out
