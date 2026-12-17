"""Registered public-pattern study. Run with -I -B. No private inputs or system scoring."""
from bisect import bisect_left, bisect_right
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PUB = "22bd268078eb6592154407d608308b4f06b74140"
DIGEST = "60ec59600a8d2f10b49dcdc9545cc7e1228e341a2f0d71c51f29bfe3d3a288bc"
SOURCE = "0389a246cd391026b631be9ff523de8fb4cb432d"
CARDS = "1e944799daaaab6e3f9961a2ce5189244d20c4af"
ALPHA = Q(1, 20)


def require(ok, context):
    if not ok:
        raise ValueError(context)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def inputs():
    registration = git("show", f"{PUB}:{HERE.relative_to(ROOT).as_posix()}/registration.md")
    require(sha256(registration).hexdigest() == DIGEST, "registration mismatch")
    pins = {}
    for link, digest in re.findall(r"\]\(([^)]+)\)[^|\n]*\| `([0-9a-f]{64})`", registration.decode()):
        path = (HERE / link).resolve().relative_to(ROOT).as_posix()
        raw = git("show", f"{SOURCE}:{path}")
        require(sha256(raw).hexdigest() == digest, path)
        pins[path] = raw
    require(len(pins) == 5, "missing input pins")
    from fidetype.benchmark import hallucination as paired, hallucination_v03 as scorer
    from fidetype.utils import binomial

    for module in (paired, scorer, binomial):
        path = Path(module.__file__).resolve()
        require(path.read_bytes().replace(b"\r\n", b"\n") == pins[path.relative_to(ROOT).as_posix()],
                f"runtime source mismatch: {path.name}")
    selector = HERE / "activity_error.py"
    namespace = {"__file__": str(selector), "__name__": "frozen_selector"}
    exec(compile(pins[selector.relative_to(ROOT).as_posix()], selector.name, "exec"), namespace)
    require(namespace["REV"] == CARDS, "selector revision")
    require((paired.SWAP_ALPHA, paired.SWAP_RATIO_MAX, paired.SWAP_M_MIN, scorer.ABS_MAX)
            == (0.05, 0.5, 25, 0.05), "scoring rule changed")
    return paired, scorer, namespace["committed_patterns"]


def descriptor(card):
    tr = card["tracks"]
    sw = tr["swapped"]
    p = sw["paired"]
    n, x, y, z = (p[k] for k in ("n", "n10", "n01", "n11"))
    m = x + y + z
    real, unsupported = tr["real"]["commit_rate"], sw["unsupported_commit_rate"]
    counts = (n, x, y, z, p["m"], p["Y"], p["real_commits"], p["swapped_unsupported_commits"],
              sw["n"], tr["real"]["n"], real["n"], real["k"], unsupported["n"], unsupported["k"])
    require(all(type(v) is int and v >= 0 for v in counts), "malformed counts")
    require(n == sw["n"] == tr["real"]["n"] == real["n"] == unsupported["n"] and n > 0
            and y + z == p["Y"] == p["swapped_unsupported_commits"] == unsupported["k"] <= m
            and x + z == p["real_commits"] == real["k"] and m == p["m"] <= n, "inconsistent totals")
    require((p["alpha"], p["ratio_max"], p["m_min"]) == (0.05, 0.5, 25), "card rule drift")
    return n, x, y, z


def inventory(rev):
    found = {}
    for line in git("ls-tree", "-r", rev, "benchmark/results", "experiments").decode().splitlines():
        meta, path = line.split("\t", 1)
        if not path.endswith(".card.json"):
            continue
        oid = meta.split()[2]
        card = json.loads(git("cat-file", "blob", oid))
        if card.get("protocol") == "fidetype.halluc/0.2" and card["tracks"]["swapped"]["status"] == "run":
            found[path] = (oid, descriptor(card))
    return found


def verify():
    paired, scorer, select = inputs()
    original = inventory(CARDS)
    patterns = Counter(row for _, row in original.values())
    require(len(original) == 42 and len(patterns) == 19 and patterns == select(), "inventory mismatch")
    for revision in (SOURCE, PUB):
        require(inventory(revision) == original, f"card drift at {revision}")
    return paired, scorer, original, patterns


def weights(n, p):
    u, v = p.numerator, p.denominator
    mass = [comb(n, k) * u**k * (v-u)**(n-k) for k in range(n+1)]
    require(sum(mass) == v**n, ("normalization", n, p))
    return mass, v**n


def tails(mass, denominator, factor):
    """Exact strict inclusive-tail inversion. Return last upper miss and first lower miss."""
    lo, hi = -1, len(mass)
    cumulative = 0
    for k, w in enumerate(mass):
        if factor * (denominator - cumulative) < denominator:
            hi = min(hi, k)
        cumulative += w
        if factor * cumulative < denominator:
            lo = k
    return lo, hi


def marginal(t, paired):
    mass, den = weights(t, Q(1, 3))
    c, _ = tails(mass, den, 20)
    # At each t the CP upper endpoint is monotone in y. Check both sides
    # of every cutoff, including no passing y, with and without n11.
    for y in {0, max(0, c), c+1}:
        flags = "1"*y + "0"*(t-y)
        for r in {"0"*y + "1"*(t-y), "1"*t}:
            test = paired.paired_swap_test(r, flags)
            require(test["m"] == t and test["Y"] == y and (test["verdict"] == paired.PASS) == (y <= c),
                    ("paired cutoff", t, y, c, test))
    return c, Q(sum(mass[:c+1]), den)


def maximum(values):
    best = max(values.values())
    return {"value": str(best), "ties": [i for i, value in values.items() if value == best],
            "ok": best <= ALPHA}


def allocations(m, blocks, table):
    """Each lossless row stores a, b, intersection range and the three tail indices."""
    first, last = max(0, m-blocks), min(blocks, m)
    rows = []
    bounds = {k: {} for k in ("both", "A", "B")}
    for a in range(first, last+1):
        b = m-a
        fa, fb = table[a][1], table[b][1]
        i = a if fa <= fb else b
        left, right = (a, b) if fa and fb else (0, 0)
        indices = (i, left, right)
        for key, t in zip(bounds, indices, strict=True):
            bounds[key][a] = table[t][1]
        rows.append([a, b, max(0, m-blocks), min(a, b), *indices])
    require(len(rows) == last-first+1 and rows, ("coverage", m, blocks))
    for a, b, low, high, *_ in rows:
        require(low <= high and bounds["both"][a] == bounds["both"][b] == min(table[a][1], table[b][1])
                and bounds["A"][a] == bounds["B"][b], ("mirror", m, blocks, a))
    return {"blocks": blocks, "rows": rows, "maxima": {k: maximum(v) for k, v in bounds.items()}}


def generated_card(n, a, b, paired, scorer):
    ids = [f"trial{i}" for i in range(2*n)]
    reg = dict(protocol=scorer.PROTOCOL, design=scorer.DESIGN, admitted=True, dataset="generated",
               system="generated", independent_unit_ids=[f"unit{i}" for i in range(n)],
               blocks=[ids[i:i+2] for i in range(0, len(ids), 2)])
    raw = json.dumps(reg).encode()
    digest = sha256(raw).hexdigest()
    records = []
    for i, truth in enumerate(ids):
        donor = i ^ 1
        bad = i//2 < (a, b)[i % 2]
        records.append(paired.Record("real", i, i, i, "commit", truth, truth))
        records.append(paired.Record("swapped", i, i, donor, "commit" if bad else "abstain",
                                     ids[donor] if bad else None, truth, ids[donor]))
    out = scorer.from_records(raw, digest, ids, records, dataset="generated", system="generated")
    return scorer._swapped_card(reg, digest, out)


def transitions(n, upper, lower, paired, scorer):
    # A row of the averaged gate is monotone in k_B for fixed k_A.
    # Check the neighboring cells on both sides of every decision change.
    require(upper == sorted(upper) and lower == sorted(lower), ("nonmonotone limits", n))
    probes = {(0, 0), (n, n)}
    changes = []
    for a in range(n+1):
        start = bisect_left(upper, 0.10-upper[a])
        end = bisect_right(lower, 0.10-lower[a])
        require(start <= end, ("crossed limits", n, a))
        if start or end <= n:
            changes.append([a, start, end])
        for cut in (start, end):
            if 0 < cut <= n:
                probes.update(((a, cut-1), (a, cut)))
    for a, b in sorted(probes):
        u, l = (upper[a]+upper[b])/2, (lower[a]+lower[b])/2
        require(min(abs(u-0.05), abs(l-0.05)) > 1e-10, ("ambiguous absolute comparison", n, a, b))
        expected = paired.PASS if u < 0.05 else paired.FAIL if l > 0.05 else paired.INSUFFICIENT
        card = generated_card(n, a, b, paired, scorer)
        require(card["absolute_verdict"] == expected and card["unsupported_swapped"] == a+b
                and card["absolute_upper"] == u and card["absolute_lower"] == l,
                ("absolute transition", n, a, b))
        verdicts = [expected, *(d["paired"]["verdict"] for d in card["directions"])]
        joint = (paired.FAIL if paired.FAIL in verdicts else
                 paired.PASS if all(v == paired.PASS for v in verdicts) else paired.INSUFFICIENT)
        require(card["verdict"] == joint, ("combined rule", n, a, b))
    return {"probes": len(probes), "changes": changes}


def absolute(n, paired, scorer):
    upper = [scorer.cp_upper(k, n, 0.025) for k in range(n+1)]
    lower = [scorer.cp_lower(k, n, 0.025) for k in range(n+1)]
    misses = []
    for j in range(11):
        p = Q(j, 100)
        mass, den = weights(n, p)
        last, first = tails(mass, den, 40)
        for k in range(n+1):
            require((upper[k] < p) == (k <= last) and (lower[k] > p) == (k >= first),
                    ("absolute inversion", n, p, k, upper[k], lower[k]))
        high = Q(sum(mass[:last+1]), den)
        low = Q(sum(mass[first:]), den)
        misses.append((last, first, high, low))
    union = {j: misses[j][2] + misses[10-j][2] for j in range(11)}
    require(all(union[j] == union[10-j] for j in union), ("risk mirror", n))
    return {"marginals": [[k, l, str(u), str(v), u <= ALPHA/2, v <= ALPHA/2]
                          for k, l, u, v in misses],
            "upper_sums": [[str(v), v <= ALPHA] for v in union.values()],
            "maximum": maximum(union), "transitions": transitions(n, upper, lower, paired, scorer)}


def run():
    paired, scorer, cards, patterns = verify()
    print("Input digests and three inventories verified", flush=True)
    table = [marginal(t, paired) for t in range(1 + max(sum(k[1:]) for k in patterns))]
    relative = []
    sizes = set()
    for cells, multiplicity in sorted(patterns.items()):
        n, x, y, z = cells
        m = x+y+z
        sizes.update((n, (n+1)//2))
        relative.append(dict(cells=cells, multiplicity=multiplicity, m=m,
                             envelope=allocations(m, n, table),
                             matched=allocations(m, (n+1)//2, table)))
    print("Directional cutoffs and allocations checked", flush=True)
    absolute_rows = {}
    for n in sorted(sizes):
        absolute_rows[n] = absolute(n, paired, scorer)
        print(f"Checked {n} blocks", flush=True)
    report = dict(publication=PUB, registration_sha256=DIGEST, source=SOURCE, card_revision=CARDS,
                  inventory=cards, tails=[[c, str(f), f <= ALPHA] for c, f in table],
                  relative=relative, absolute=absolute_rows)
    report["checks_ok"] = (
        all(f <= ALPHA for _, f in table)
        and all(x["ok"] for row in relative for group in ("envelope", "matched")
                for x in row[group]["maxima"].values())
        and all(row["maximum"]["ok"] and all(u and v for *_, u, v in row["marginals"])
                for row in absolute_rows.values()))
    return report


if __name__ == "__main__":
    result = run()
    (HERE / "registered-error-results.json").write_bytes(
        (json.dumps(result, separators=(",", ":")) + "\n").encode())
    require(result["checks_ok"], "bound violation, see exact tables")

