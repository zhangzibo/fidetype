"""P15-67 section 5. One generated comparison, retained normal rows only.

Inject frozen Plan B emg_seeds_rules as rules. Supply an independently
verified ordered roster of 50 (opaque global trial ID, reference length)
pairs and two seed-major row sequences, with plain integer counts and indices
0..49. Upstream verifies admission, hashes, trial and edit provenance, retained
attempts and agreement with saved CERs. Controls, instability, missing evidence
and all study decisions belong to the separate evidence and verdict layers.
"""

from typing import NamedTuple

import numpy as np


_SEEDS = range(60, 65)
_TRIALS = 50
_DRAWS = 10_000
# A bootstrap draw can repeat the largest count in all 50 positions.
_MAX_COUNT = 2**53 // _TRIALS


class Row(NamedTuple):
    arm: str
    budget: int
    seed: int
    index: int
    uid: int
    ref: int
    edits: int
    attempt: int = 0
    control: str = "normal"
    draw: None = None


def _references(roster):
    if (type(roster) not in (list, tuple) or len(roster) != _TRIALS
            or any(type(r) is not tuple or len(r) != 2 or type(r[0]) is not int or r[0] < 0
                   or type(r[1]) is not int or not 1 <= r[1] <= _MAX_COUNT for r in roster)
            or len({uid for uid, _ in roster}) != _TRIALS):
        raise ValueError("invalid paired reference roster")
    return np.array([n for _, n in roster], dtype=np.float64)


def _edits(rows, arm, budget, roster):
    if type(rows) not in (list, tuple) or len(rows) != len(_SEEDS) * _TRIALS:
        raise ValueError("expected five complete seeds")
    result = np.empty((len(_SEEDS), _TRIALS), dtype=np.float64)
    for i, row in enumerate(rows):
        s, j = divmod(i, _TRIALS)
        if (type(row) is not Row or type(row.arm) is not str or row.arm != arm
                or type(row.control) is not str or row.control != "normal" or row.draw is not None
                or any(type(v) is not int for v in row[1:8])
                or (row.budget, row.seed, row.index) != (budget, _SEEDS[s], j)
                or (row.uid, row.ref) != roster[j] or not 0 <= row.edits <= _MAX_COUNT
                or not 0 <= row.attempt <= 2 or row.attempt != rows[i - j].attempt):
            raise ValueError("invalid or unpaired normal trial")
        result[s, j] = row.edits
    return result


def _per_seed(seed, a, r, ref):
    # E1 bootstrap_delta(R, A): reset the generator for each seed, pair rows.
    ii = np.random.default_rng(0).integers(0, len(ref), size=(_DRAWS, len(ref)))
    delta = (r[ii].sum(1) - a[ii].sum(1)) / ref[ii].sum(1)
    # f3s.win subtracts the two pooled CERs, unlike hier_ci's count difference.
    cer_a, cer_r = float(a.sum() / ref.sum()), float(r.sum() / ref.sum())
    return dict(seed=seed, cer_a=cer_a, cer_b=cer_r, d=cer_r - cer_a,
                ci95=np.percentile(delta, [2.5, 97.5]).tolist())


def compare(arm, budget, transfer, baseline, *, roster, rules):
    """Return aggregate Plan B statistics. Positive differences favor transfer."""
    if type(arm) is not str or arm not in ("E0", "E") or type(budget) is not int or budget not in (3, 12, 24):
        raise ValueError("invalid transfer comparison")
    ref = _references(roster)
    a = _edits(transfer, arm, budget, roster)
    r = _edits(baseline, "R", budget, roster)
    ci = rules.hier_ci(a, r, ref, n=_DRAWS, seed=0)
    ds, lo, hi = ci["d_seeds"], ci["lo"], ci["hi"]
    if (ci["n"] != _DRAWS or len(ds) != len(_SEEDS) or not np.isfinite([*ds, lo, hi, ci["mean"]]).all()
            or lo > hi):
        raise ValueError("invalid paired bootstrap result")
    verdict = rules.verdict(ds, lo, hi)
    per = [_per_seed(s, x, y, ref) for s, x, y in zip(_SEEDS, a, r, strict=True)]
    secondary = rules.p1554_rule([{"d": p["d"], "lo": p["ci95"][0]} for p in per])
    return dict(a=arm, b="R", budget=budget, verdict=verdict, mean_d=ci["mean"], ci95=[lo, hi],
                n_d_positive=sum(d > 0 for d in ds), n_d_negative=sum(d < 0 for d in ds),
                seeds_needed=rules.seeds_needed(len(ds)),
                d_seeds=ds, per_seed=per, secondary_p1554_rule=secondary)
