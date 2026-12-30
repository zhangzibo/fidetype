"""Private assignment plan for the P15-08 draft. No fit, scoring or data access.

Pass schedule() an independently verified tuple of Trial metadata in E1a
session and original trial order, both zero based, including excluded rows.
Supply writing frame counts only for pool and test, character and adjacent
repeat counts only for pool. Never supply text. Authenticate the split, cuts,
counts, source lineage and permissions upstream. Keep assignments private
and verify observed assignments and the test references separately.
"""
from dataclasses import dataclass
from hashlib import sha256

import numpy as np


_SALT = "fidetype-p15-08-2026-11-19"
_BUDGETS = ((10, 1500), (25, 2000), (50, 2500), (100, 3000))
_ARMS = ("R", "T", "E", "K")
_CONDITIONS = ("normal", "timing-only", "d0", "d1", "d2")


def _require(ok):
    if not ok:
        raise ValueError("invalid percentage schedule metadata")


@dataclass(frozen=True, repr=False, slots=True)
class Trial:
    session: int
    trial: int
    block: int
    role: str
    frames: int = 0
    characters: int = 0
    repeats: int = 0


def _rank(*parts):
    return sha256("|".join([_SALT, *map(str, parts)]).encode()).digest()


def _split(rows):
    _require(type(rows) is tuple and len(rows) == 1000)
    blocks = [set() for _ in range(10)]
    session, trial = -1, 0
    for r in rows:
        _require(type(r) is Trial and type(r.role) is str and
                 all(type(i) is int and i >= 0 for i in
                     (r.session, r.trial, r.block, r.frames, r.characters, r.repeats)))
        if r.session != session:
            _require(r.session == session + 1 and r.session < 10)
            session, trial = r.session, 0
        _require(r.trial == trial)
        trial += 1
        if r.role != "excluded":
            blocks[session].add(r.block)
        if r.role in ("pool", "test"):
            _require(0 < r.frames <= 24000)
        else:
            _require(r.frames == 0)
        if r.role == "pool":
            _require(r.repeats < r.characters and r.characters + r.repeats <= r.frames)
        else:
            _require(r.characters == r.repeats == 0)

    # E1a make_splits uses only blocks containing eligible sentences.
    _require(all(blocks))
    test = [max(b) for b in blocks]
    val = [min(b - {test[s]}, key=lambda k: _rank("val", s, k), default=None)
           for s, b in enumerate(blocks)]
    for r in rows:
        if r.role != "excluded":
            expected = ("test" if r.block == test[r.session] else
                        "val" if r.block == val[r.session] else "pool")
            _require(r.role == expected)
    pool = tuple(r for r in rows if r.role == "pool")
    held = tuple(r for r in rows if r.role == "test")
    _require(len(pool) == 781 and len(held) == 80 and sum(r.role == "val" for r in rows) == 106)
    return pool, held


@dataclass(frozen=True, repr=False, slots=True)
class Fit:
    """Input order[i] receives the label of order[permutation[i]]."""
    seed: int
    percent: int
    arm: str
    condition: str
    steps: int
    order: tuple[tuple[int, int], ...]
    permutation: tuple[int, ...]
    frames: tuple[int, ...]

    @property
    def minutes(self):
        return sum(self.frames) / 6000

    @property
    def test_inputs(self):
        """C1 replays each normal fit. Deranged fits use ordinary test inputs."""
        if self.condition == "normal":
            return ("signal", "shuffled")
        return ("timing-only",) if self.condition == "timing-only" else ("signal",)

    def batch(self, step):
        """Augmentation seed, dropout seed, then E1a packed input positions."""
        _require(type(step) is int and 0 <= step < self.steps)
        rng = np.random.default_rng([self.seed, self.percent, 0, step])
        aug, drop = int(rng.integers(2**62)), int(rng.integers(2**62))
        positions = []
        longest = 0
        for i in rng.permutation(len(self.order)):
            longest = max(longest, self.frames[i])
            if longest * (len(positions) + 1) > 24000:
                break
            positions.append(int(i))
        return aug, drop, tuple(positions)


def _draw(seed, j, n):
    rng = np.random.default_rng([seed, 77 + j])
    positions = np.arange(n)
    while True:
        p = rng.permutation(n)
        if np.all(p != positions):
            return tuple(map(int, p))


def schedule(rows):
    """Return all 160 private fits only after every assignment is feasible."""
    pool, _ = _split(rows)
    fits = []
    for seed in (0, 1):
        ranked = sorted(pool, key=lambda r: _rank("budget", seed, r.session, r.trial))
        for percent, steps in _BUDGETS:
            n = len(pool) * percent // 100
            subset = ranked[:n]
            order = tuple((r.session, r.trial) for r in subset)
            frames = tuple(r.frames for r in subset)
            identity = tuple(range(n))
            draws = tuple(_draw(seed, j, n) for j in range(3))
            _require(len(set(draws)) == 3)
            for p in draws:
                _require(len(p) == n and set(p) == set(identity))
                _require(all(i != k and subset[k].characters + subset[k].repeats <= frames[i]
                             for i, k in enumerate(p)))
            for arm in _ARMS:
                for condition, p in zip(_CONDITIONS, (identity, identity, *draws), strict=True):
                    fits.append(Fit(seed, percent, arm, condition, steps, order, p, frames))
    return tuple(fits)


def shuffled_frames(rows):
    """Call once per normal fit for C1. Yield test key and whole-frame indices."""
    _, held = _split(rows)
    rng = np.random.default_rng(12345)
    for r in held:
        yield (r.session, r.trial), rng.permutation(r.frames)


def timing_only(frames):
    """Replace normalized input before augmentation, also at test without augmentation."""
    _require(type(frames) is int and 0 < frames <= 24000)
    return np.broadcast_to(np.arange(frames, dtype=np.float32)[:, None] / 100, (frames, 192))
