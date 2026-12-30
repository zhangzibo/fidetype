"""Opaque generated metadata. Compare only pure E1a helpers, without importing a trainer."""
from __future__ import annotations

import ast
from collections import Counter
from dataclasses import replace
import hashlib
from itertools import product
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.e1_c2 import percentage as p  # noqa: E402

SALT = "fidetype-p15-08-2026-11-19"
ARMS = ("R", "T", "E", "K")
CONDITIONS = ("normal", "timing-only", "d0", "d1", "d2")
BUDGETS = {10: (78, 1500), 25: (195, 2000), 50: (390, 2500), 100: (781, 3000)}


def reference():
    path = ROOT / "experiments/2026-11-19-p15-08-e1-cross-body/e1.py"
    names = ("salted_rank", "make_splits", "budget_subset", "derangement", "pack_batch")
    source = path.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(source).hexdigest() == "a49264d8ed4e30131d5c28eb854289b4906d10b839ab459b127ff467eca64615"
    tree = ast.parse(source)
    tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name in names]
    env = dict(hashlib=hashlib, np=np)
    exec(compile(tree, "e1.py", "exec"), env)
    return SimpleNamespace(**{k: env[k] for k in names})


e1 = reference()


def generated():
    rows = []
    for s in range(10):
        val = min((1, 2), key=lambda b: e1.salted_rank(SALT, "val", s, b))
        for i in range(100):
            if i < 3 + (s < 3):
                row = p.Trial(s, i, 4, "excluded")
            elif i < 13 + (s < 3) + (s < 6):
                row = p.Trial(s, i, val, "val")
            elif i < 92:
                row = p.Trial(s, i, 3-val, "pool", 1200 + (331*i + s) % 4700, 80, 3)
            else:
                row = p.Trial(s, i, 3, "test", 80 + s + i)
            rows.append(row)
    return tuple(rows)


ROWS = generated()


@pytest.fixture(scope="module")
def fits():
    return p.schedule(ROWS)


def test_complete_order_cost_and_privacy(fits):
    assert [(f.seed, f.percent, f.arm, f.condition) for f in fits] == list(
        product((0, 1), BUDGETS, ARMS, CONDITIONS))
    assert len(fits) == 160 and sum(f.steps for f in fits) == 360000
    assert Counter(f.condition for f in fits) == dict.fromkeys(CONDITIONS, 32)
    assert Counter(x for f in fits for x in f.test_inputs) == {
        "signal": 128, "timing-only": 32, "shuffled": 32}
    assert all(("shuffled" in f.test_inputs) == (f.condition == "normal") for f in fits)
    assert "frames=" not in repr(ROWS[20]) and "order=" not in repr(fits[0])
    with pytest.raises(AttributeError):
        fits[0].order = ()


@pytest.mark.parametrize("seed", [0, 1])
def test_every_prefix_and_label_assignment_vs_e1a(fits, seed):
    meta = [dict(session=r.session, trial=r.trial, block=r.block, ok=r.role != "excluded")
            for r in ROWS]
    split = e1.make_splits(meta, SALT)
    for role in ("pool", "val", "test"):
        assert split[role] == [i for i, r in enumerate(ROWS) if r.role == role]
    indices = e1.budget_subset(meta, split["pool"], None, SALT, seed)
    previous = ()
    for percent, (n, steps) in BUDGETS.items():
        subset = [ROWS[i] for i in indices[:n]]
        keys = tuple((r.session, r.trial) for r in subset)
        assert n*100 <= 781*percent < (n+1)*100
        assert keys[:len(previous)] == previous and len(set(keys)) == n
        previous = keys
        expected = [tuple(range(n))]*2
        for j in range(3):
            draw = tuple(e1.derangement(n, np.random.default_rng([seed, 77+j])))
            assert sorted(draw) == list(range(n)) and all(i != k for i, k in enumerate(draw))
            expected.append(draw)
        assert len(set(expected[2:])) == 3
        group = [f for f in fits if (f.seed, f.percent) == (seed, percent)]
        for f in group:
            assert f.steps == steps and f.order == keys
            assert f.frames == tuple(r.frames for r in subset)
            assert f.minutes == sum(r.frames for r in subset)/6000
            assert f.permutation == expected[CONDITIONS.index(f.condition)]


def test_random_stream_and_packing_reset(fits):
    for f in fits:
        for step in (0, 1, f.steps-1):
            rng = np.random.default_rng([f.seed, f.percent, 0, step])
            seeds = tuple(int(rng.integers(2**62)) for _ in range(2))
            batch = e1.pack_batch(range(len(f.order)), f.frames, 24000, rng)
            assert f.batch(step) == (*seeds, tuple(batch))
            assert len(batch)*max(f.frames[i] for i in batch) <= 24000
        for step in (-1, True, 1., f.steps):
            with pytest.raises(ValueError):
                f.batch(step)


def test_timing_and_c1_reset_in_split_order():
    held = [r for r in ROWS if r.role == "test"]
    for _ in range(2):
        rng = np.random.default_rng(12345)
        for (key, perm), r in zip(p.shuffled_frames(ROWS), held, strict=True):
            assert key == (r.session, r.trial)
            np.testing.assert_array_equal(perm, rng.permutation(r.frames))
    clock = p.timing_only(107)
    assert clock.shape == (107, 192)
    assert (clock == np.array([i/100 for i in range(107)], np.float32)[:, None]).all()
    for n in (True, 0, 1., 24001):
        with pytest.raises(ValueError):
            p.timing_only(n)


def change(i, **changes):
    return ROWS[:i] + (replace(ROWS[i], **changes),) + ROWS[i+1:]


@pytest.mark.parametrize("rows", [
    ROWS[:-1], ROWS + ROWS[:1], list(ROWS), ROWS[100:] + ROWS[:100],
    change(20, trial=21), change(20, trial=92), change(20, trial=0), change(20, session=True),
    change(20, block=True), change(20, role="private"), change(20, role=np.str_("pool")),
    change(20, role="excluded", frames=0, characters=0, repeats=0),
    change(20, block=3), change(92, block=1), change(5, block=3), change(5, characters=1),
    change(92, characters=1), change(92, frames=0), change(20, frames=24001),
    change(20, frames=82), change(20, characters=0), change(20, repeats=80),
    change(20, frames=True), change(20, repeats=-1), change(20, repeats=1.),
])
def test_invalid_roster_counts_roles_and_aliases(rows):
    with pytest.raises(ValueError, match="^invalid percentage schedule metadata$"):
        p.schedule(rows)


def test_ctc_repeat_feasibility_checked_even_on_deranged_targets(fits):
    # Only one label needs 84 frames. Its own item is long enough.
    f = fits[2]
    i, k = (100*s+t for s, t in (f.order[0], f.order[f.permutation[0]]))
    rows = list(change(i, frames=83))
    rows[k] = replace(rows[k], characters=81)
    with pytest.raises(ValueError):
        p.schedule(tuple(rows))
    rows[i] = replace(rows[i], frames=84)
    assert len(p.schedule(tuple(rows))) == 160


@pytest.mark.parametrize("fault", ["duplicate", "fixed", "nonbijective"])
def test_bad_draw_refused(monkeypatch, fault):
    draw = p._draw

    def bad(seed, j, n):
        if j != 2:
            return draw(seed, j, n)
        if fault == "duplicate":
            return draw(seed, 0, n)
        return tuple(range(n)) if fault == "fixed" else (1, 0) + (1,)*(n-2)

    monkeypatch.setattr(p, "_draw", bad)
    with pytest.raises(ValueError):
        p.schedule(ROWS)
