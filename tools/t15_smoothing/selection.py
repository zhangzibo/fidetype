"""P14-27 validation-only selection, then binding to the paired endpoints.

The caller independently authenticates the curves before decoding, including
the actual complete greedy counts at L=0, ordered val_select identities and
references, and the checkpoint bytes. The M4-13 curve gives pooled ratios
without denominators, individual membership or intermediate model hashes.
Do not infer counts from rounded rates. Supply the separately retained
evidence pin, never a digest taken from the proposal as its own authority.
The provenance and execution requirements of paired.py still apply.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import math

import numpy as np

from . import paired
from .comparison import require

STEPS = range(5750, 115001, 5750)
# M4-13 results/val_select_curve.jsonl (step, PER, loss) and best.pt
# identity from results/eval.json. Only the tests read public aggregates.
_HISTORY = "64dea8019cc8a4de8752f8bfd4331abff0c669a94303d0902b41a5725bd29dd2"
_BEST = "8fafe9160616815296a27cab00b16a795dbcbc56dcc52fa75c1c68e82482ac72"


def _digest(value):
    raw = json.dumps(value, default=vars, allow_nan=False, separators=(",", ":"), sort_keys=True)
    return sha256(raw.encode()).hexdigest()


@dataclass(frozen=True, repr=False)
class Validation:
    units: tuple[str, ...]  # opaque unit hashes in P14-05 pre-shuffle order
    references_sha256: str  # ordered phoneme and word reference evidence
    phones: int

    def digest(self):
        return _digest(["val_select", self])


@dataclass(frozen=True, repr=False)
class Point:
    smoothing: str
    step: int
    lookahead_bins: int  # explicit branch, independent of the smoothing kernel
    val_select_sha256: str
    trials: int
    phones: int
    edits: int
    per: float  # unrounded greedy PER at explicit lookahead zero
    loss: float
    checkpoint_sha256: str | None  # historical nonwinners may lack hashes


@dataclass(frozen=True, repr=False)
class Evidence:
    validation: Validation
    causal: tuple[Point, ...]
    centered: tuple[Point, ...]

    def digest(self):
        return _digest(["P14-27-selection-v1", self])


def select(evidence, *, expected_sha256):
    """Return both private winning points. No endpoint data enters selection."""
    require(type(evidence) is Evidence and paired._is_digest(expected_sha256))
    v = evidence.validation
    require(type(v) is Validation and type(v.units) is tuple and len(v.units) == 722
            and all(map(paired._is_digest, v.units)) and len(set(v.units)) == 722
            and paired._is_digest(v.references_sha256) and type(v.phones) is int and v.phones >= 722)
    identity = v.digest()
    seen = set()
    for name, curve in (("causal", evidence.causal), ("centered", evidence.centered)):
        require(type(curve) is tuple and len(curve) == len(STEPS))
        for step, p in zip(STEPS, curve):
            require(type(p) is Point and p.smoothing == name and p.val_select_sha256 == identity)
            require(all(map(paired._integer, (p.step, p.lookahead_bins, p.trials, p.phones, p.edits)))
                    and (p.step, p.lookahead_bins, p.trials, p.phones) == (step, 0, 722, v.phones))
            require(type(p.loss) is float and math.isfinite(p.loss) and p.loss >= 0
                    and type(p.per) is float and math.isfinite(p.per) and p.per == p.edits / p.phones)
            pin = p.checkpoint_sha256
            if pin is None and name == "causal" and step != 115000:
                continue
            require(paired._is_digest(pin) and pin not in seen)
            seen.add(pin)
    require(evidence.digest() == expected_sha256)
    require(_digest([(p.step, p.per, p.loss) for p in evidence.causal]) == _HISTORY)
    # Common denominator and chronological order make min stable on exact ties.
    a = min(evidence.causal, key=lambda p: p.edits)
    b = min(evidence.centered, key=lambda p: p.edits)
    require(a.step == 115000 and a.checkpoint_sha256 == _BEST)
    return a, b


def compare(causal, centered, *, evidence, expected_sha256, roster):
    """Verify decoder and calibration bindings before paired.compare opens evaluation."""
    winners = select(evidence, expected_sha256=expected_sha256)
    units = evidence.validation.units
    order = tuple(units[i] for i in np.random.default_rng(0).permutation(722))
    split = order[:180], order[180:451], order[451:]
    summary = {}
    for arm, point in zip((causal, centered), winners):
        require(type(arm) is paired.Arm and arm.smoothing == point.smoothing and arm.split == split
                and arm.checkpoint_sha256 == arm.calibrated_checkpoint_sha256 == point.checkpoint_sha256)
        summary[point.smoothing] = dict(step=point.step, trials=point.trials, phones=point.phones,
                                        edits=point.edits, per=point.per)
    # paired also checks that no calibration unit occurs in the evaluation roster.
    return dict(paired.compare(causal, centered, roster=roster), selection=summary)
