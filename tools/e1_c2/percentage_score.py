"""Aggregate-only scoring for the unregistered matched percentage draft.

score(rows, roster, runs) takes percentage.Trial metadata, an independently
verified ordered test tuple of ((session, trial), character count), and one
Run per scheduled fit, in order. Use None for missing fits. A done Run's
observed Fit records actual assignments, writing frames and completed updates.
Failed runs must identify the same assignment and scheduled step budget.
Each output carries its own ordered (key, reference length, greedy edits,
blocked-LM edits) tuples. Report every condition, including shuffled inputs.

Before scoring, independently verify private evidence custody, distinct runs,
model/source and LM pins, paired random streams, control generation, finite
unskipped updates, prediction sealing before reference access and edit counts.
Never reconstruct observations from intentions. This checks consistency only.
"""
from dataclasses import dataclass

import numpy as np

from tools.f3_outcomes.f3_outcomes import Scope, outcome
from . import percentage as p
from .prospective import _item
from .supplement import CHARACTERS, SENTENCES


_CELLS = tuple((a, b) for a in p._ARMS for b, _ in p._BUDGETS)
_TESTS = (("E", 10), ("E", 25), ("K", 10), ("K", 25))
CORE = ALL = Scope(("E", "K"), tuple(f"{a}{b}" for a, b in _TESTS),
                   tuple(f"{a}{b}" for a, b in _CELLS))


@dataclass(frozen=True, repr=False)
class Output:
    kind: str
    items: tuple


@dataclass(frozen=True, repr=False)
class Run:
    observed: p.Fit
    status: str  # done, missing, invalid, cap or unstable
    outputs: tuple[Output, ...] = ()


def _matches(x, fit):
    return (type(x) is p.Fit and type(x.seed) is type(x.percent) is type(x.steps) is int
            and type(x.arm) is type(x.condition) is str
            and type(x.order) is tuple and all(map(_item, x.order))
            and all(type(seq) is tuple and all(type(i) is int for i in seq)
                    for seq in (x.permutation, x.frames)) and x == fit)


def _paired(output, kind, roster, frames):
    # Both CTC readouts can emit at most one token per writing frame.
    return (type(output) is Output and type(output.kind) is str and output.kind == kind
            and type(output.items) is tuple and len(output.items) == SENTENCES
            and all(type(row) is tuple and len(row) == 4 and _item(row[0])
                    and type(row[1]) is int and row[:2] == ref
                    and all(type(n) is int and max(0, row[1]-t) <= n <= max(t, row[1])
                            for n in row[2:])
                    for row, ref, t in zip(output.items, roster, frames, strict=True)))


def _intervals(ref, contrasts):
    # One common stream equals resetting seed 0 for every paired comparison.
    # Numerators are exact integer sums. Divide once by the repeat or seed
    # count and resampled reference total. Batch the index matrix.
    numerator = np.column_stack([x for x, _ in contrasts.values()]).astype(float)
    scale = np.array([n for _, n in contrasts.values()])
    rng = np.random.default_rng(0)
    samples = np.empty((10000, len(contrasts)))
    for start in range(0, len(samples), 250):
        idx = rng.integers(0, SENTENCES, size=(250, SENTENCES))
        weights = np.zeros(idx.shape)
        np.add.at(weights, (np.arange(len(idx))[:, None], idx), 1)
        samples[start:start+250] = (weights @ numerator) / ((weights @ ref)[:, None] * scale)
    bounds = np.percentile(samples, [2.5, 97.5], axis=0)
    return dict(zip(contrasts, bounds.T.tolist(), strict=True))


def _controls(totals, ci):
    normal, shuffled, timing, *repeat = totals
    applicable = 10*normal <= 7*CHARACTERS
    # Threshold in tenths of an edit. Compare both mean and counts exactly.
    threshold = max(30*CHARACTERS // 4, 10*normal + CHARACTERS)
    passes = sum(10*x >= threshold for x in repeat)
    mean_ok = 10*sum(repeat) >= 3*threshold
    return dict(applicable=applicable,
                c1=20*shuffled >= 17*CHARACTERS if applicable else None,
                timing=normal < timing if applicable else None,
                needed=threshold/(10*CHARACTERS), individual_passes=passes,
                mean_deranged=sum(repeat)/(3*CHARACTERS), mean_pass=mean_ok,
                gap=(sum(repeat)-3*normal)/(3*CHARACTERS), ci95=ci,
                c2=mean_ok and passes >= 2 and ci[0] >= .10)


def _aggregate(fits, runs, roster):
    # Input order within each group is normal, shuffled, timing, d0/d1/d2.
    edits, totals, contrasts, cells = {}, {}, {}, {}
    labels = ("normal", "shuffled", *p._CONDITIONS[1:])
    for i in range(0, len(fits), 5):
        f = fits[i]
        name = f"{f.arm}{f.percent}"
        key = (name, f.seed)
        vectors = [np.array([row[2:] for row in out.items], dtype=np.int64)
                   for run in runs[i:i+5] for out in run.outputs]
        normal, _, _, *deranged = [v[:, 0] for v in vectors]
        edits[key] = normal
        contrasts[key] = (sum(deranged) - 3*normal, 3)
        totals[key] = [int(v[:, 0].sum()) for v in vectors]
        cells.setdefault(name, []).append(dict(
            seed=f.seed, sentences=len(f.order), minutes=f.minutes,
            greedy=dict(zip(labels, (n/CHARACTERS for n in totals[key]))),
            lm=dict(zip(labels, (int(v[:, 1].sum())/CHARACTERS for v in vectors)))))
    for arm, b in _TESTS:
        name = f"{arm}{b}"
        contrasts[name] = (sum(edits[f"T{b}", s] - edits[name, s] for s in (0, 1)), 2)
    ci = _intervals(np.array([n for _, n in roster]), contrasts)

    failures, passed, means = [], set(), {}
    applicable = 0
    for name, seeds in cells.items():
        for row in seeds:
            key = (name, row["seed"])
            c = _controls(totals[key], ci[key])
            row["controls"] = c
            applicable += c["applicable"]
            for check in ("c1", "timing", "c2"):
                if c[check] is False:
                    failures.append(f"{name} seed {row['seed']} {check}")
        if all(r["controls"]["c2"] for r in seeds):
            passed.add(name)
        means[name] = {kind: sum(r[kind]["normal"] for r in seeds)/2 for kind in ("greedy", "lm")}

    hits, neg, comparisons = set(), set(), {}
    for arm, b in _TESTS:
        name = f"{arm}{b}"
        t, a = ([totals[k, s][0] for s in (0, 1)] for k in (f"T{b}", name))
        delta = sum(t) - sum(a)
        spread = 2*max(abs(t[0]-t[1]), abs(a[0]-a[1]))
        if delta > spread:
            hits.add(name)
        if delta < -spread:
            neg.add(arm)
        comparisons[name] = dict(delta=delta/(2*CHARACTERS), spread=spread/(2*CHARACTERS),
                                 hit=delta > spread, reverse=delta < -spread, ci95=ci[name])
    if min(sum(totals[f"{a}100", s][0] for s in (0, 1)) for a in p._ARMS) > CHARACTERS:
        failures.append("full-budget CER")
    if not applicable:
        failures.append("no applicable C1")
    coverage = outcome(CORE, ALL, hits, neg, passed)
    scratch = {f"{a}{b}": means[f"R{b}"]["greedy"] - means[f"{a}{b}"]["greedy"]
               for a, b in _CELLS if a in CORE.arms}
    return dict(status="complete", raw_hit=bool(hits), reasons=failures,
                verdict="inconclusive" if failures else ("hit" if hits else "null"),
                cells=cells, mean_normal=means, scratch_minus_transfer=scratch,
                comparisons=comparisons, negative=sorted(neg), applicable=applicable,
                coverage=coverage.label, d_core=coverage.d_core, d_all=coverage.d_all)


def score(rows, roster, runs):
    """Withhold all metrics and decisions if any required evidence is invalid."""
    try:
        fits = p.schedule(rows)
    except ValueError:
        return dict(status="incomplete", reasons=["invalid schedule"])
    held = tuple(r for r in rows if r.role == "test")
    keys = tuple((r.session, r.trial) for r in held)
    frames = tuple(r.frames for r in held)
    if not (type(roster) is tuple and len(roster) == SENTENCES
            and all(type(x) is tuple and len(x) == 2 and _item(x[0]) and x[0] == k
                    and type(x[1]) is int and x[1] > 0 for x, k in zip(roster, keys))
            and sum(x[1] for x in roster) == CHARACTERS):
        return dict(status="incomplete", reasons=["invalid test roster"])
    if type(runs) is not tuple:
        return dict(status="incomplete", reasons=["invalid grid"])
    gaps = ["extra runs"] if len(runs) > len(fits) else []
    unstable = []
    for i, f in enumerate(fits):
        label = f"{f.arm}{f.percent} seed {f.seed} {f.condition}"
        run = runs[i] if i < len(runs) else None
        if run is None:
            gaps.append(label + " missing")
        elif type(run) is not Run or type(run.status) is not str or not _matches(run.observed, f):
            gaps.append(label + " invalid")
        elif run.status == "unstable":
            unstable.append(label + " unstable")
        elif run.status in ("missing", "cap", "invalid"):
            gaps.append(label + " " + run.status)
        elif (run.status != "done"
              or type(run.outputs) is not tuple or len(run.outputs) != len(f.test_inputs)
              or not all(_paired(o, k, roster, frames) for o, k in zip(run.outputs, f.test_inputs))):
            gaps.append(label + " invalid")
    if gaps or unstable:
        return dict(status="incomplete" if gaps else "unstable", reasons=gaps + unstable)
    return _aggregate(fits, runs, roster)
