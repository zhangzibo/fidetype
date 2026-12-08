"""Fixed-block FBX power simulation. No recording, model or replay inputs."""

import csv
import sys

import numpy as np
from scipy.stats import beta

from fidetype.trust.bandit_risk import ipw_slack


SIZES = (45, 90, 135, 180, 360, 720)
REGIMES = {
    "small": (.05, .05, .7),
    "slight": (.03, .15, .7),
    "better": (.02, .30, .7),
    "large": (0, .60, .7),
    "large-distinct": (0, .60, 0),
    "harm": (.30, .02, .7),
}
NAMES = (*REGIMES, "session-mixture", "joint-null")
REPLICATES = 20_000
SEED = 20261207


def decisions(n, different, worse_seen, better_seen):
    """Return branch flags with exactly the arithmetic of E2 at registered pi=0.5."""
    # Only N+1 distinct variance proxies occur, even in a large simulation.
    counts = np.arange(n + 1)
    absolute = 2 * worse_seen + ipw_slack(counts, 1, .025)[different] < .1 * n
    contrast = .6 * (2 * better_seen) - .4 * (2 * worse_seen)
    noninferior = contrast - ipw_slack(counts * (.6 ** 2), 1, .025)[different] > 0
    return different == 0, noninferior, absolute


def item_counts(rng, n, replicates, regime):
    """Return W, B, and differing top-1 counts for each independent proposal."""
    if regime == "joint-null":
        w = np.full(replicates, (n + 9) // 10)
        b = 2 * w // 3
        return w, b, w + b
    if regime == "session-mixture":
        harmful = rng.random(replicates) < .5
        counts = np.empty((3, replicates), dtype=np.int64)
        for mask, name in ((harmful, "harm"), (~harmful, "better")):
            counts[:, mask] = item_counts(rng, n, int(mask.sum()), name)
        return counts
    a, b, shared = REGIMES[regime]
    probabilities = [.7 * a, .3 * b, .3 * (1 - b) * (1 - shared)]
    w, b, both_wrong_different, _ = rng.multinomial(n, [*probabilities, 1 - sum(probabilities)], replicates).T
    return w, b, w + b + both_wrong_different


def interval(hits, total):
    """Two-sided exact 95% limits for a Monte Carlo frequency."""
    if not total:
        return None, None
    lower = beta.ppf(.025, hits, total - hits + 1) if hits else 0.
    upper = beta.ppf(.975, hits + 1, total - hits) if hits != total else 1.
    return float(lower), float(upper)


def simulate(n, regime, replicates=REPLICATES):
    rng = np.random.Generator(np.random.PCG64([SEED, NAMES.index(regime), n]))
    w, b, different = item_counts(rng, n, replicates, regime)
    identical, ni, absolute = decisions(n, different, rng.binomial(w, .5), rng.binomial(b, .5))
    passed = identical | ni | absolute
    unsafe = (10 * w >= n) & (2 * w >= 3 * b)
    row = {"regime": regime, "checks": n, "identical": int(identical.sum()),
           "noninferior": int((~identical & ni).sum()), "absolute": int((~identical & ~ni & absolute).sum())}
    for name, mask in (("all", np.ones(replicates, bool)), ("safe", ~unsafe), ("unsafe", unsafe)):
        total, hits = int(mask.sum()), int(passed[mask].sum())
        low, high = interval(hits, total)
        row.update({f"{name}_n": total, f"{name}_pass": hits, f"{name}_rate": hits / total if total else None,
                    f"{name}_low": low, f"{name}_high": high})
    return row


def select_size(rows):
    cells = {(r["checks"], r["regime"]): r for r in rows}
    for n in SIZES:
        upper = [cells[n, regime]["unsafe_high"] for regime in ("harm", "joint-null")]
        if cells[n, "better"]["all_low"] >= .80 and all(x is not None and x <= .05 for x in upper):
            return n
    return None


def main():
    rows = [simulate(n, name) for name in NAMES for n in SIZES]
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    print(f"Selected fixed block: {select_size(rows)} checks", file=sys.stderr)


if __name__ == "__main__":
    main()
