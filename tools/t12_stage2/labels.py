"""T12 replay label selection. No signals, serialized trials, optimization or gate decisions.

One ReplayLabels per registered run, after independent admission and stage2.layout.
Pass observations for A before proposing a day update and B+C only after live scoring.
A Fit includes both sides of every effective shuffled pair for training provenance.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

if __package__:
    from . import s7, stage2 as s
else:
    import s7
    import stage2 as s


@dataclass(frozen=True, repr=False)
class Observation:
    key: s.Item
    bins: int
    feedback: str | None
    top1: str | None
    oracle: tuple[int, ...] | None = None


@dataclass(frozen=True, repr=False)
class Example:
    key: s.Item
    bins: int
    source: s.Item
    phones: tuple[int, ...]


@dataclass(frozen=True, repr=False)
class Fit:
    examples: tuple[Example, ...]
    validation: tuple[Example, ...]

    @property
    def trained_on(self):
        return frozenset(k for x in self.examples for k in (x.key, x.source))


def _fits(x):
    return (x.bins - 3 - 32) // 4 + 1 >= len(x.phones)


def _shuffle(rows, seed):
    order = np.random.default_rng(seed).permutation(len(rows))
    pairs = (Example(x.key, x.bins, rows[j].source, rows[j].phones)
             for x, j in zip(rows, order, strict=True))
    return tuple(x for x in pairs if _fits(x))


class ReplayLabels:
    def __init__(self, arm, seed, cmu):
        s.require(arm in ("F", "OR", "FB", "ST", "SH", "FBX", "CR")
                  and type(seed) is int and seed in (0, 1), "unregistered replay")
        self.arm, self.seed, self.cmu = arm, seed, cmu
        self.day_index = 8
        self._pending = None
        self._pool = self._held = ()

    def _select(self, records, expected, offset):
        records = tuple(records)
        s.require(tuple(r.key for r in records) == expected, "incomplete or reordered observations")
        rows, held = [], []
        for j, r in enumerate(records, offset):
            s.require(type(r.bins) is int and r.bins >= 32, "invalid window")
            if self.arm == "F":
                continue
            if self.arm == "OR":
                ph = r.oracle
                s.require(isinstance(ph, tuple) and ph and all(type(i) is int and 1 <= i <= 40
                                                             for i in ph), "invalid oracle phones")
            else:
                text = r.top1 if self.arm == "ST" else r.feedback
                s.require(text is None or isinstance(text, str), "invalid simulated label")
                ph = s7._phones(text or "", self.cmu)
                if not ph:
                    continue
            entry = Example(r.key, r.bins, r.key, ph)
            if self.arm == "CR" and np.random.default_rng([self.seed, self.day_index, j, 33]).random() < .33:
                if _fits(entry):
                    held.append(entry)
            else:
                rows.append(entry)
        return tuple(rows), tuple(held)

    def begin(self, row: s.Session, phase_a):
        """Supply exactly the 24 offer observations. No B or C labels may enter."""
        d = self.day_index
        s.require(self._pending is None and d < 24, "day already started or replay complete")
        stream = s.items(d, row)
        s.require(len(stream) >= 70 and len(set(stream)) == len(stream), "invalid session")
        a, held = self._select(phase_a, stream[:24], 0)
        # Day SH swaps all pronounceable labels BEFORE the length filter.
        usable = tuple(x for x in a if _fits(x))
        fit = Fit(_shuffle(a, [self.seed, d, 0, 31]) if self.arm == "SH" else usable,
                  self._held + held)
        s.check_fit(d, "day", fit.trained_on, stream, set(),
                    set(stream[24:69]) | {x.key for x in fit.validation})
        self._pending = stream, usable, fit.validation
        return fit

    def finish(self, phase_bc):
        """Append this day's original eligible examples once, then draw the nightly fit."""
        s.require(self._pending is not None, "missing day")
        stream, a, held = self._pending
        bc, extra = self._select(phase_bc, stream[24:], 24)
        d = self.day_index
        # Night SH starts with unpermuted, length-filtered FB labels on every night.
        pool = self._pool + a + tuple(x for x in bc if _fits(x))
        fit = Fit(_shuffle(pool, [self.seed, d, 0, 32]) if self.arm == "SH" else pool,
                  held + extra)
        s.check_fit(d, "nightly", fit.trained_on, stream, {x.key for x in self._pool},
                    {x.key for x in fit.validation})
        self._pool, self._held = pool, fit.validation
        self.day_index += 1
        self._pending = None
        return fit
