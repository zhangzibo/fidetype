"""Prospective R/S library routing and paired E1 test CER summaries. No training."""
import argparse
import json
from pathlib import Path

import numpy as np


def integer(x, minimum=0):
    if type(x) is not int or x < minimum:
        raise ValueError(f"expected integer >= {minimum}")
    return x


def unique(values):
    if (not isinstance(values, list) or not values
            or any(type(x) not in (int, str) or x == "" for x in values)
            or len(set(values)) != len(values)):
        raise ValueError("expected a nonempty list of distinct IDs")
    return values


def choose_alignment(stats, *, min_lag, max_lag):
    """Input is the forced candidate's P35 library.stats. Bounds are inclusive."""
    if stats["align"] != "forced" or integer(min_lag) > integer(max_lag):
        raise ValueError("need forced stats and ordered lag bounds")
    lag = integer(stats["lag"])
    return "forced" if min_lag <= lag <= max_lag else "uniform"


def select_library(load, *, min_lag, max_lag):
    """Bind load(align) to ONE R/S library context, including the label permutation."""
    candidate = load("forced")
    mode = choose_alignment(candidate.stats, min_lag=min_lag, max_lag=max_lag)
    selected = candidate if mode == "forced" else load(mode)
    if selected.stats["align"] != mode:
        raise ValueError("loaded library does not match requested cut")
    return selected, candidate.stats["lag"]


def route(data):
    rows = data["libraries"]
    unique([r["library_id"] for r in rows])
    result = []
    for row in rows:
        if row["arm"] not in ("R", "S"):
            raise ValueError("only R/S libraries")
        mode = choose_alignment(row, min_lag=data["min_lag"], max_lag=data["max_lag"])
        result.append({"library_id": row["library_id"], "arm": row["arm"],
                       "forced_lag": row["lag"], "align": mode})
    return result


def paired(normal, repeats, ref, draws, rng_seed):
    """E1 bootstrap_delta with mean repeated edits and bounded index batches."""
    rng = np.random.default_rng(rng_seed)
    mean = repeats.mean(axis=0)
    samples = np.empty(draws)
    for start in range(0, draws, 256):
        batch = samples[start:start + 256]
        idx = rng.integers(0, len(ref), size=(len(batch), len(ref)))
        batch[:] = (mean[idx].sum(1) - normal[idx].sum(1)) / ref[idx].sum(1)
    total = ref.sum()
    return {"normal_cer": float(normal.sum() / total),
            "deranged_cers": (repeats.sum(1) / total).tolist(),
            "mean_deranged_cer": float(mean.sum() / total),
            "gap": float((mean.sum() - normal.sum()) / total),
            "ci95": np.percentile(samples, [2.5, 97.5]).tolist()}


def c2(data):
    """One arm, recipe and budget. Require every planned seed x run before reporting."""
    seeds = unique(data["seeds"])
    labels = unique(data["derangements"])
    if len(labels) < 2 or any(type(x) is not str or not x or x == "normal" for x in labels):
        raise ValueError("need multiple distinct derangement names")
    draws = integer(data["bootstrap_n"], 2)
    rng_seed = integer(data["bootstrap_seed"])
    expected = {(integer(s), name) for s in seeds for name in ["normal", *labels]}
    edits = {}
    ids = ref = None
    for run in data["runs"]:
        key = integer(run["seed"]), run["run"]
        if key not in expected or key in edits:
            raise ValueError("unexpected or duplicate seed/run")
        order = unique(run["sentence_ids"])
        lengths = [integer(x, 1) for x in run["test_ref"]]
        counts = [integer(x) for x in run["test_edits_final"]]
        if not len(order) == len(lengths) == len(counts):
            raise ValueError("incomplete sentence vectors")
        if ids is None:
            ids, ref = order, lengths
        if order != ids or ref != lengths:
            raise ValueError("test sentence order or reference lengths differ")
        edits[key] = np.asarray(counts, dtype=float)
    if edits.keys() != expected:
        raise ValueError("missing planned run")
    return {"derangements": labels, "bootstrap_n": draws, "bootstrap_seed": rng_seed,
            "n_sentences": len(ids), "per_seed": [
                {"seed": s, **paired(edits[s, "normal"], np.stack([edits[s, j] for j in labels]),
                                     np.asarray(ref, dtype=float), draws, rng_seed)}
                for s in seeds]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["route", "c2"])
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
        result = route(data) if args.mode == "route" else c2(data)
        print(json.dumps(result, allow_nan=False, indent=2))
    except (KeyError, ValueError, TypeError, OverflowError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
