"""Exact conditional relative-gate errors using committed public card counts only."""

from collections import Counter
from fractions import Fraction
from math import comb
from pathlib import Path
import json
import subprocess


REV = "1e944799daaaab6e3f9961a2ce5189244d20c4af"
ROOT = Path(__file__).resolve().parents[2]
ALPHA = Fraction(1, 20)


def masses(n):
    """Integer masses for Bin(n, 1/3), with common denominator 3**n."""
    return [comb(n, k) * 2 ** (n - k) for k in range(n + 1)]


def cutoff(m):
    """Largest Y with binomial lower-tail probability strictly below alpha."""
    cumulative = 0
    for y, mass in enumerate(masses(m)):
        cumulative += mass
        if cumulative * 20 >= 3**m:
            return y - 1
    raise ArithmeticError("binomial masses did not sum to one")


def errors(m):
    if type(m) is not int or m < 0:
        raise ValueError("activity must be a nonnegative integer")
    blocks, odd = divmod(m, 2)
    pooled_cut = cutoff(m)
    first_cut, reverse_cut = cutoff(blocks + odd), cutoff(blocks)
    iid = Fraction(sum(masses(m)[:pooled_cut + 1]), 3**m)
    pooled = both = 0
    for k, mass in enumerate(masses(blocks)):
        for extra, weight in enumerate(masses(odd)):
            if 2 * k + extra <= pooled_cut:
                pooled += mass * weight
            if k + extra <= first_cut and k <= reverse_cut:
                both += mass * weight
    denominator = 3 ** (blocks + odd)
    return pooled_cut, iid, Fraction(pooled, denominator), Fraction(both, denominator)


def committed_patterns():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    patterns = Counter()
    paths = git("ls-tree", "-r", "--name-only", REV, "benchmark/results", "experiments")
    for path in paths.decode().splitlines():
        if not path.endswith(".card.json"):
            continue
        card = json.loads(git("show", f"{REV}:{path}"))
        if card.get("protocol") != "fidetype.halluc/0.2":
            continue
        track = card["tracks"]["swapped"]
        if track["status"] != "run":
            continue
        p = track["paired"]
        n, a, b, c = (p[key] for key in ("n", "n10", "n01", "n11"))
        if not (0 <= a + b + c == p["m"] <= n and b + c == p["Y"]
                and min(a, b, c) >= 0 and p["ratio_max"] == 0.5 and p["alpha"] == 0.05):
            raise ValueError("unexpected paired counts or rule")
        patterns[n, a, b, c] += 1
    return patterns


def table(patterns):
    for (n, a, b, c), cards in sorted(patterns.items(), key=lambda row: (sum(row[0][1:]), row[0])):
        m = a + b + c
        cut, iid, pooled, both = errors(m)
        yield (f"| {n} | {a}/{b}/{c} | {cards} | {m} | {cut} | {float(iid):.6f} | "
               f"{float(pooled):.6f} | {float(both):.6f} | {'yes' if pooled > ALPHA else 'no'} |")


if __name__ == "__main__":
    print("\n".join(table(committed_patterns())))
