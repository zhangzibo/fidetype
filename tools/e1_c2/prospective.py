"""Prospective, in-memory P15-46 check for the plan's full E+ recipe.

Before outcomes independently freeze the intended assignments and ordered
test roster ((session, original trial), reference characters). The producer
must separately record the actual ordered training subset and label-source
positions, including identity for normal runs, and each final greedy test
item in saved split order. Never fill missing observations from intentions.

Use independently retained SHA-256 pins over compact ASCII JSON arrays:
["e1-c2-plan-v1", salt, intended, roster] before training, then
["e1-c2-observed-v1", plan_sha256, runs] in the same seed-major readout
order. Named tuples encode in field order. Each receipt identifies a
distinct authenticated run. The caller verifies custody, last-block split,
model and final greedy CTC provenance. Equality cannot prove execution.
No registration, retrospective change or new measurement.
"""
from hashlib import sha256
import json
import re
from typing import NamedTuple

from . import supplement as s


Item = tuple[int, int]


class Assignment(NamedTuple):
    seed: int
    label: str
    order: tuple[Item, ...]
    permutation: tuple[int, ...]  # position i receives order[permutation[i]]

    def __repr__(self):
        return "<private assignment>"


class Run(NamedTuple):
    receipt_sha256: str
    observed: Assignment
    status: str
    arm: str
    budget: str
    lr: float
    steps: int
    skipped: int
    minutes: float
    label_shuffle: bool
    test: tuple[tuple[Item, int, int], ...]  # identity, reference length, final edits
    test_cer_final: float

    def __repr__(self):
        return "<private readout>"


def _item(x):
    return type(x) is tuple and len(x) == 2 and all(type(i) is int and i >= 0 for i in x)


def _digest(values):
    return sha256(json.dumps(values, separators=(",", ":"), allow_nan=False).encode("ascii")).hexdigest()


def assignments(pool, *, salt):
    """Reconstruct E1a full-pool order and P15-50 positions before training."""
    s.require(type(salt) is str and salt and type(pool) is tuple and len(pool) == s.POOL
              and all(map(_item, pool)) and len(set(pool)) == s.POOL)
    planned = []
    for seed in s.SEEDS:
        def rank(item, seed=seed):
            return sha256(f"{salt}|budget|{seed}|{item[0]}|{item[1]}".encode()).digest()

        order = tuple(sorted(pool, key=rank))
        draws = tuple(s.assignment(seed, j) for j in range(3))
        s.require(len(set(draws)) == 3)
        for label, perm in zip(s.LABELS, (tuple(range(s.POOL)), *draws), strict=True):
            planned.append(Assignment(seed, label, order, perm))
    return tuple(planned)


def _match(a, expected):
    # Exact comparison with reconstructed positions enforces both bijection
    # and zero fixed points for every deranged run. Reject bool/int aliases.
    s.require(type(a) is Assignment and type(a.seed) is int and type(a.label) is str
              and type(a.order) is tuple and all(map(_item, a.order))
              and type(a.permutation) is tuple and all(type(i) is int for i in a.permutation)
              and a == expected)


def readout(intended, runs, *, salt, roster, plan_sha256, observed_sha256):
    """Check all evidence before scoring. Invalid evidence raises without a verdict."""
    s.require(type(intended) is tuple and type(runs) is tuple and len(intended) == len(runs) == 20
              and type(intended[0]) is Assignment and type(plan_sha256) is str and type(observed_sha256) is str)
    expected = assignments(intended[0].order, salt=salt)
    for a, key in zip(intended, expected, strict=True):
        _match(a, key)
    s.require(type(roster) is tuple and len(roster) == s.SENTENCES
              and all(type(p) is tuple and len(p) == 2 and _item(p[0])
                      and type(p[1]) is int and p[1] > 0 for p in roster))
    ids, lengths = zip(*roster)
    # make_splits gathers test positions in session and original trial order.
    s.require(ids == tuple(sorted(set(ids))) and set(ids).isdisjoint(expected[0].order)
              and sum(lengths) == s.CHARACTERS
              and _digest(["e1-c2-plan-v1", salt, intended, roster]) == plan_sha256)

    evidence, seen = [], set()
    for a, run in zip(intended, runs, strict=True):
        s.require(type(run) is Run and type(run.receipt_sha256) is str
                  and re.fullmatch("[a-f0-9]{64}", run.receipt_sha256) and run.receipt_sha256 not in seen)
        seen.add(run.receipt_sha256)
        _match(run.observed, a)
        s.require(type(run.status) is str and run.status == "done"
                  and type(run.arm) is str and run.arm == "E" and type(run.budget) is str and run.budget == "all"
                  and type(run.lr) is float and run.lr == .001 and type(run.steps) is int and run.steps == 6000
                  and type(run.skipped) is int and run.skipped == 0 and type(run.minutes) is float
                  and run.minutes == 506.027 and run.label_shuffle is (a.label != "normal"))
        s.require(type(run.test) is tuple and len(run.test) == s.SENTENCES)
        edits = []
        for row, ref in zip(run.test, roster, strict=True):
            s.require(type(row) is tuple and len(row) == 3 and _item(row[0]) and type(row[1]) is int
                      and row[:2] == ref and type(row[2]) is int and row[2] >= 0)
            edits.append(row[2])
        # Keep integer edit totals exactly representable by the float64 scorer.
        total = sum(edits)
        s.require(total <= 2**53 and type(run.test_cer_final) is float
                  and run.test_cer_final == total / s.CHARACTERS)
        evidence.append(dict(seed=a.seed, run=a.label, sentence_ids=[f"{i}:{j}" for i, j in ids],
                             test_ref=list(lengths), test_edits_final=edits))
    s.require(_digest(["e1-c2-observed-v1", plan_sha256, runs]) == observed_sha256)
    result = s.scorer()(dict(seeds=list(s.SEEDS), derangements=list(s.LABELS[1:]),
                             bootstrap_n=10000, bootstrap_seed=0, runs=evidence))
    rows = [s.decision(row) for row in result["per_seed"]]
    s.require([row["seed"] for row in rows] == list(s.SEEDS))
    return dict(result, per_seed=rows, ref_chars=s.CHARACTERS,
                original_pass=all(row["original_pass"] for row in rows),
                supplement_pass=all(row["supplement_pass"] for row in rows))
