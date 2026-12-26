"""Generated only. Exercise the frozen NumPy definitions without importing Torch."""
from __future__ import annotations

import ast
from itertools import product
from pathlib import Path
import sys
from types import CellType, FunctionType, SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.f3_outcomes import target_batch as tb  # noqa: E402
from tools.f3_outcomes.test_h2_admission import change, controls, forbidden, h, metadata  # noqa: E402


def frozen(path, *names):
    tree = ast.parse((ROOT / "experiments" / path).read_text("utf8"))
    tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name in names]
    env = dict(np=np)
    exec(compile(tree, path, "exec"), env)
    return SimpleNamespace(**{k: env[k] for k in names})


e1 = frozen("2026-11-19-p15-08-e1-cross-body/e1.py", "pack_batch", "collate", "derangement")
f3 = frozen("2026-11-25-f3-small-data-falcon/f3s.py", "norm_stats", "target_run")
slot = dict(arm="R", budget=3, seed=60, j=None, attempt=0)


def fixture(b, widths=(6, 5, 4)):
    sessions = []
    cues, bins, spans = {}, {}, {}
    for i, s in enumerate(metadata()):
        ns = [widths[t.key.row % len(widths)] for t in s.trials]
        offsets = np.cumsum([0] + ns)
        ts = np.arange(offsets[-1] + 1) * 0.02
        trials = []
        for k, trial in enumerate(s.trials):
            lo, hi = offsets[k:k+2]
            trials.append(h.Trial(trial.key, ts[lo], ts[hi]))
            if k < b:
                cues[trial.key] = ">" + chr(65 + k) + "~" + str(i)
                x = np.full((ns[k], 192), i, np.uint8)
                x[:, 1] = k
                x[:, 2] = np.arange(ns[k])
                bins[trial.key], spans[trial.key] = x, (lo, hi)
        sessions.append(h.Session(s.date, ts, tuple(trials)))
    return tuple(sessions), cues, bins, spans


def prepare(b, data, **overrides):
    sessions, cues, bins, spans = data
    seen = []

    def read(key, lo, hi):
        assert (lo, hi) == spans[key]
        seen.append(key)
        return key, bins[key]

    kwargs = dict(metadata_sha256=h.metadata_digest(sessions),
                  prefix_sha256=h.reference_digest(tuple(cues.items())), f3=f3,
                  read_train=lambda k: (k, cues[k]), read_bins=read)
    pool = tb.prepare(sessions, b, **(kwargs | overrides))
    assert seen == list(cues)
    return pool


def pack(pool, pending=slot, step=0):
    return tb.pack(pool, pending, step, e1=e1, controls=controls)


def reference_step(data, pending, step):
    # Use the original target_run.step_fn bytecode. Stop at collate, before any tensors.
    _, cues, bins, _ = data
    ids = list(bins)
    seed, j, a = (pending[k] for k in ("seed", "j", "attempt"))
    order = range(len(ids)) if j is None else e1.derangement(len(ids), np.random.default_rng([seed, 77+j]))
    labels = {k: [h.VOCAB.index(c) for c in v.replace(">", " ").replace("~", ".")] for k, v in cues.items()}
    store = SimpleNamespace(length={k: 2*len(v) for k, v in bins.items()},
                            frames=lambda k: bins[k].repeat(2, axis=0))
    seeds = []
    stub = SimpleNamespace(Generator=lambda: SimpleNamespace(manual_seed=seeds.append),
                           manual_seed=seeds.append)
    result = {}

    class Packed(Exception):
        pass

    def collate(items):
        result.update(e1.collate(items))
        raise Packed

    b = pending["budget"]
    step_code = next(c for c in f3.target_run.__code__.co_consts if getattr(c, "co_name", "") == "step_fn")
    scope = dict(pool=ids, rng_key=[seed, b, 0 if j is None else j+1, 2] + ([a] if a else []),
                 env=SimpleNamespace(h2=store, max_frames=lambda: 24_000),
                 sess_of={k: i // b for i, k in enumerate(ids)},
                 tgt={k: labels[ids[ix]] for k, ix in zip(ids, order)})
    globs = dict(np=np, torch=stub, e1=SimpleNamespace(pack_batch=e1.pack_batch, collate=collate))
    fn = FunctionType(step_code, globs, closure=tuple(CellType(scope.get(k)) for k in step_code.co_freevars))
    with pytest.raises(Packed):
        fn(step)
    return dict(result, aug_seed=seeds[0], drop_seed=seeds[1])


@pytest.mark.parametrize("b", [3, 12, 24])
def test_frozen_batches_and_moments(b):
    data = fixture(b)
    pool = prepare(b, data)
    expected = f3.norm_stats([(i // b, x) for i, x in enumerate(data[2].values())], 5, 192, 0.1)
    for seed, j, attempt in product(range(60, 65), (None, 0, 1, 2), range(3)):
        step = (0, 137, controls.STEPS[b]-1)[attempt]
        p = dict(slot, budget=b, seed=seed, j=j, attempt=attempt)
        ref = reference_step(data, p, step)
        for arm in controls.ARMS:
            p["arm"] = arm
            batch = pack(pool, p, step)
            assert batch.keys() == ref.keys() | {"mean", "std", "pending", "step"}
            assert batch["pending"] == p and batch["pending"] is not p and batch["step"] == step
            for k in ("aug_seed", "drop_seed"):
                assert type(batch[k]) is int and batch[k] == ref[k]
            for k in ("x", "sess", "lengths", "target_lengths", "targets"):
                np.testing.assert_array_equal(batch[k], ref[k], strict=True)
            for k, x in zip(("mean", "std"), expected):
                np.testing.assert_array_equal(batch[k], x, strict=True)
    np.testing.assert_array_equal(pool.mean[:, 0], np.arange(5))
    assert np.all(pool.std[:, 0] == np.float32(0.1))


@pytest.mark.parametrize("widths,n", [((100,), 120), ((101, 100, 99), 118)])
def test_padded_cap(widths, n):
    width = max(widths)
    batch = pack(prepare(24, fixture(24, widths)), dict(slot, budget=24))
    assert batch["x"].shape == (n, width*2, 192)
    assert max(batch["lengths"]) == width*2
    if width == 101:
        assert min(batch["lengths"]) == 198 and sum(batch["lengths"]) + 202 <= 24_000


def test_prefix_isolation():
    data = fixture(3)
    pool = prepare(3, data)
    batch = pack(pool)
    for x in data[2].values():
        x.fill(255)
    batch["mean"].fill(-1)
    batch["x"].fill(-1)
    again = pack(pool)
    assert again["x"].min() == 0 and again["x"].max() == 5 and again["mean"].min() == 0


@pytest.mark.parametrize("bad", [dict(arm="X"), dict(seed=True), dict(seed=59), dict(attempt=3),
                                 dict(j=True), dict(j=3), dict(budget=12), dict(extra=1)])
def test_bad_slot(bad):
    with pytest.raises(ValueError):
        pack(prepare(3, fixture(3)), slot | bad)


def test_reject_before_bins():
    data = fixture(3)
    for bad in (dict(metadata_sha256="0"*64, read_train=forbidden), dict(prefix_sha256="0"*64),
                dict(read_train=lambda k: (k._replace(uid=999), "X"))):
        with pytest.raises(ValueError):
            prepare(3, data, read_bins=forbidden, **bad)
    sessions = change(data[0], 0, 2, stop=float(data[0][0].trials[3].stop))
    with pytest.raises(ValueError, match="overlapping"):
        prepare(3, (sessions, *data[1:]), read_bins=forbidden, read_train=forbidden)


def test_bad_bins_and_infeasible_repeats():
    data = fixture(3)
    for read in (lambda k, *_: (k._replace(uid=999), data[2][k]),
                 lambda k, *_: (k, data[2][k][:, :-1]), lambda k, *_: (k, data[2][k].astype(float))):
        with pytest.raises(ValueError):
            prepare(3, data, read_bins=read)
    data[1][list(data[1])[2]] = "A"*5
    with pytest.raises(ValueError, match="infeasible"):
        pack(prepare(3, data, read_bins=forbidden))


def test_step_boundaries():
    pool = prepare(3, fixture(3))
    for step in (-1, 500, False):
        with pytest.raises(ValueError, match="step"):
            pack(pool, step=step)


def test_deranged_label_must_fit_destination():
    data = fixture(3)
    # Destination 2 holds eight frames. Its deranged source has at least ten.
    source = controls.assignment(3, 60, 2)[2]
    assert source == 12
    data[1][list(data[1])[source]] = "A"*5
    pool = prepare(3, data)
    pack(pool)
    with pytest.raises(ValueError, match="infeasible"):
        pack(pool, dict(slot, j=2, attempt=2))
