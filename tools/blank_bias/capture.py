"""Private, single-slot capture for a separately admitted P15-69 worker.

The worker supplies the pinned F3 and controls modules, authenticated config
and trunk, loader.load_validation store, and exclusive private output root.
F3 retains its normal writes. Only resume.Pins from an authenticated pause permit continuation.
Only evidence.project can reconcile the full grid. No admission or CLI here.
"""
from copy import copy
import math
import os
from types import FunctionType

from . import resume
from .evidence import Evidence
from .loader import _plain, _require


def _prepare(env, slot, controls, prior):
    # Always use the canonical spec, never caller-supplied path or overrides.
    expected = next((s for s in controls.schedule("bias") if s == slot), None)
    _require(type(slot) is dict and expected is not None
             and all(type(slot[k]) is type(v) for k, v in expected.items()), "invalid bias slot")
    dates = expected["sessions"]
    _require(env.roles.get("val") == dates and env.roles.get("test") == controls.DATES["test"]
             and not set(dates).intersection(env.roles["test"]) and env.roles.get("test_last") == 10,
             "expected validation roles")
    st = env.cfg["stability"]
    _require(env.cfg["target"]["steps"][str(expected["budget"])] == expected["steps"]
             and env.max_frames() == 24000 and st["blank_bias"] == 9.6
             and st["trained_window"] == 100 and st["trained_margin"] == 1, "changed bias recipe")
    root = env.out
    _require(root.is_absolute() and not root.drive.startswith("\\") and ".." not in root.parts,
             "expected private local output")
    for directory in [*reversed(root.parents), root]:
        _plain(directory, directory=True)
    dest = root / expected["dir"]
    if os.path.lexists(dest.parent):
        _plain(dest.parent, directory=True)
        if prior is None:
            _require(not os.path.lexists(dest), "bias slot already exists")
    steps = [] if prior is None else resume.check_directory(dest, prior)
    if env.stop_requested():
        raise InterruptedError("bias capture stopped")

    h = env.h2
    _require(h.hold == 2 and h.crop is None and list(h.by_date) == dates, "expected isolated validation")
    pool, held, roster = [], [], []
    for date in dates:
        ids = list(range(len(roster), len(roster) + controls.COUNTS[date]))
        _require(h.by_date[date] == ids, "unexpected validation order")
        roster.extend((date, k, k) for k in range(len(ids)))
        pool.extend(ids[:expected["budget"]])
        held.extend(ids[-10:])
    _require([(r["date"], r["trial"], r["row"]) for r in h.meta] == roster
             and h.split(dates, expected["budget"], 10) == (pool, held),
             "validation split drift")
    if prior is None:
        dest.parent.mkdir(exist_ok=True)
        _plain(dest.parent, directory=True)
        dest.mkdir()  # exclusive reservation before F3's DONE and latest.pt checks
    return controls.target_spec(expected, 0), dest, pool, held, steps


def capture(env, slot, *, f3, controls, identity=None, publish=None, resume_from=None) -> Evidence:
    """Fresh by default. For externally pinned cooperative pauses see resume.py."""
    continuing = resume_from is not None
    if continuing or identity is not None or publish is not None:
        resume.check_request(identity, publish, resume_from)
    spec, dest, pool, held, steps = _prepare(env, slot, controls, resume_from)
    validation = []
    if identity is not None:
        binding = resume.bind(identity, env, slot, pool + held)
        if continuing:
            checkpoint = resume.read(dest, resume_from, binding, spec, f3, env.cfg, steps)

    # F3 splits again just before normalization. Check that call and hand
    # back independent lists built from the roster, never mutable store lists.
    split = env.h2.split

    def checked_split(dates, budget, test_last):
        _require(dates == spec["sessions"] and budget == spec["budget"] and test_last == 10,
                 "unexpected split request")
        actual, validation_ids = split(dates, budget, test_last)
        _require(actual == pool, "unexpected training pool")
        _require(validation_ids == held, "expected final validation only")
        return pool.copy(), held.copy()

    env = copy(env)
    env.h2 = copy(env.h2)
    env.h2.split = checked_split

    def train(e, d, tag, model, opt, total, lr, lr_min, warmup, clip, ckpt_minutes, step_fn,
              max_steps=None, stop_at=None):
        _require(e is env and d == dest and tag == spec["dir"] and total == spec["steps"]
                 and len(steps) == (resume_from.step if continuing else 0)
                 and max_steps is stop_at is None and os.path.lexists(d / "latest.pt") == continuing,
                 "expected fresh full schedule or verified continuation")

        def observe(step):
            _require(step == len(steps) < total, "out-of-order bias step")
            loss = step_fn(step)
            value = float(loss.detach()) if loss is not None else None
            # Mirror F3's skipped branch, without replacing the loss used for backward.
            if value is not None and not math.isfinite(value):
                value = None
            _require(value is None or value >= 0, "negative CTC loss")
            steps.append((step + 1, value))
            return loss

        args = (e, d, tag, model, opt, total, lr, lr_min, warmup, clip, ckpt_minutes, observe)
        if identity is None:
            return f3.train_loop(*args)
        loop = f3.train_loop
        if continuing:
            loop = resume.restore(f3, checkpoint, model, opt, spec, e.cfg["target"], d, resume_from)
        loop, submitted = resume.bind_saves(f3, loop, d, steps)
        try:
            return loop(*args)
        except f3.R8.Paused:
            if 0 < len(steps) < total:
                resume.publish_pause(d, binding, steps, publish, resume_from, submitted)
            raise

    def evaluate(e, model, idx, sess_of, mean, std, shuffle_seed=None):
        _require(e is env and idx == held and not validation and shuffle_seed is None
                 and len(steps) == spec["steps"], "expected final validation only")
        metrics = f3.evaluate(e, model, idx, sess_of, mean, std)
        validation.extend(zip(idx, metrics["edits"], metrics["ref"], strict=True))
        return metrics

    # Only this invocation sees the two hooks, even when the trainer raises.
    fn = f3.target_run
    namespace = dict(fn.__globals__, train_loop=train, evaluate=evaluate)
    target = FunctionType(fn.__code__, namespace, fn.__name__, fn.__defaults__, fn.__closure__)
    result = target(env, spec)
    _require(not result.get("partial") and len(validation) == 30 and result["run"] == spec["dir"],
             "incomplete bias capture")
    return Evidence(spec["dir"], result, tuple(steps), tuple(validation))
