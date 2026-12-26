"""Pinned target_run, train_loop and evaluate with synthetic store and inert tensor doubles."""
import json
import math
from pathlib import Path
import sys
import time
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.blank_bias import capture, evidence  # noqa: E402
from tools.blank_bias.test_loader import controls, definitions, export  # noqa: E402,F401


def noop(*args, **kwargs):
    pass


class Loss(float):
    def detach(self):
        return self

    def backward(self):
        assert math.isfinite(self)


class Model:
    train = eval = parameters = state_dict = noop

    def __call__(self, x, ds, sess):
        return NS(transpose=noop, cpu=lambda: NS(numpy=lambda: np.zeros((30, 4, 2))))


@pytest.fixture
def tmp_path():
    with TemporaryDirectory() as scratch:
        yield Path(scratch)


@pytest.fixture
def case(tmp_path, export):
    for r in export.rows[-10:]:
        r["text"] = "a"
    export.files["meta.json"] = json.dumps(export.rows).encode()
    env = NS(out=tmp_path, h2=export.load(), roles=dict(controls.DATES, test_last=10),
             cfg=json.loads((controls.BASE / "config.json").read_text(encoding="utf8")),
             stop_requested=lambda: False, clock=None, device="cpu", max_frames=lambda: 24000, log=noop)
    c = NS(env=env, slot=next(controls.schedule("bias")), writes={}, calls=0, greedy=0)

    def loss(*args, **kwargs):
        c.calls += 1
        return {1: None, 499: Loss(math.inf), 500: Loss(math.nan)}.get(c.calls, Loss(c.calls / 100))

    def greedy(lp):
        c.greedy += 1
        return [1]

    torch = NS(no_grad=lambda: lambda fn: fn, manual_seed=noop, Generator=lambda: NS(manual_seed=noop),
               from_numpy=lambda x: NS(to=noop), isfinite=math.isfinite, nn=NS(utils=NS(clip_grad_norm_=noop)))
    e1 = NS(BLANK=0, augment_w=noop, lr_at=noop, pack_batch=lambda pool, *_: pool[:1],
            collate=lambda rows: dict.fromkeys(("sess", "x", "targets", "lengths", "target_lengths")),
            save_json=lambda obj, path: c.writes.update({path.name: obj}),
            decode=lambda seq: "a", pooled_cer=lambda edits, refs: sum(edits) / sum(refs))
    opt = NS(param_groups=[{}], zero_grad=noop, step=noop)
    c.f3 = definitions(
        controls.BASE / "f3s.py",
        {"target_run", "train_loop", "evaluate", "attempt_seed", "attempt_dir", "trained_rule", "blank_bias"},
        Env=object, Net=Model, Path=Path, nn=NS(Module=Model), torch=torch, time=time, math=math, np=np,
        e1=e1, ED=NS(greedy=greedy, levenshtein=lambda ref, hyp: abs(len(ref) - len(hyp))),
        F=NS(ctc_loss=loss), R8=NS(make_optim=lambda *_: opt, atomic_save=noop),
        norm_stats=lambda *_: (None, None), init_target=lambda *_: Model(), prior_loss=lambda *_: 1.,
        aug_cfg=noop, licence=noop, normalise=noop)
    c.run = lambda: capture.capture(env, c.slot, f3=c.f3, controls=controls)
    return c


@pytest.mark.parametrize("index", [0, 21, 59])
def test_pinned_capture(case, index):
    c = case
    c.slot = list(controls.schedule("bias"))[index]
    n = c.slot["steps"]
    originals = c.f3.target_run.__globals__.copy()
    item = c.run()
    assert c.f3.target_run.__globals__ == originals
    assert item.run == c.slot["dir"] and item.result is c.writes["result.json"]
    assert item.result["blank_bias"] == (9.6 if c.slot["bias_on"] else None)
    assert c.calls == n and c.greedy == 30 and item.result["skipped"] == 3
    assert item.steps == tuple((i, None if i in (1, 499, 500) else i / 100) for i in range(1, n + 1))
    held = [i for end in (48, 84, 132) for i in range(end - 10, end)]
    assert item.validation == tuple((i, int(i < 84), 2 if i < 84 else 1) for i in held)
    assert item.result["val_cer_final"] == .4 and item.result["val_falcon_cer_mean"] == 1 / 3
    evidence._window(item, n, 1.)
    evidence._cer(item, held, c.env.h2)


@pytest.mark.parametrize("changes", [
    dict(arm="E"), dict(stage="s2"), dict(sessions=controls.DATES["test"]), dict(j=0), dict(attempt=1),
    dict(dir="../other"), dict(stop_at=400), dict(steps=400), dict(bias_on=1), dict(seed=20.0),
])
def test_slot_before_store(case, changes):
    case.slot.update(changes)
    case.env.h2 = None
    with pytest.raises(ValueError, match="bias slot"):
        case.run()
    assert not list(case.env.out.iterdir())


@pytest.mark.parametrize("name", ["latest.pt", "DONE.json", "other", None])
def test_no_reuse(case, name):
    d = case.env.out / case.slot["dir"]
    d.mkdir(parents=True)
    if name:
        (d / name).touch()
    case.env.h2 = None
    with pytest.raises(ValueError, match="already exists"):
        case.run()
    assert not case.writes


def test_role_and_split_before_fit(case):
    case.env.roles["test"] = case.slot["sessions"]
    with pytest.raises(ValueError, match="roles"):
        case.run()
    case.env.roles["test"] = controls.DATES["test"]
    case.env.h2.by_date[case.slot["sessions"][1]].reverse()
    with pytest.raises(ValueError, match="order"):
        case.run()
    assert case.calls == case.greedy == 0 and not case.writes


def test_abort_is_local_and_not_resumable(case):
    c = case
    originals = c.f3.target_run.__globals__.copy()

    def stop():
        assert c.f3.target_run.__globals__ == originals
        if c.calls == 4:
            raise InterruptedError

    c.env.stop_requested = stop
    with pytest.raises(InterruptedError):
        c.run()
    assert c.f3.target_run.__globals__ == originals and c.greedy == 0
    assert "DONE.json" not in c.writes
    with pytest.raises(ValueError, match="already exists"):
        c.run()
    assert c.calls == 4


def test_wrong_validation_before_greedy(case):
    original = case.env.h2.split
    calls = 0

    def changed(*args):
        nonlocal calls
        calls += 1
        pool, held = original(*args)
        return pool, held if calls == 1 else held[::-1]

    case.env.h2.split = changed
    with pytest.raises(ValueError, match="final validation"):
        case.run()
    assert case.greedy == 0 and "DONE.json" not in case.writes


def test_checkpoint_appearing_before_loop(case):
    def inject(_):
        (case.env.out / case.slot["dir"] / "latest.pt").touch()

    case.env.log = inject
    with pytest.raises(ValueError, match="fresh full schedule"):
        case.run()
    assert case.calls == case.greedy == 0 and "DONE.json" not in case.writes


@pytest.mark.parametrize("fault", ["held", "middle", "reordered"])
def test_consumed_pool_checked_before_normalization(case, fault):
    store = case.env.h2
    original = store.split
    calls = 0

    def changed(*args):
        nonlocal calls
        calls += 1
        pool, held = original(*args)
        if calls == 2:
            if fault == "held":
                pool = held[:len(pool)]
            elif fault == "middle":
                pool[0] = 30
            else:
                pool.reverse()
        return pool, held

    class Unreadable(dict):
        def __getitem__(self, key):
            pytest.fail("signal accessed before split verification")

    store.x20 = Unreadable()
    store.split = changed
    with pytest.raises(ValueError, match="training pool"):
        case.run()
    assert calls == 2 and case.env.h2 is store and store.split is changed
    assert case.calls == case.greedy == 0 and not case.writes
    with pytest.raises(ValueError, match="already exists"):
        case.run()


@pytest.mark.parametrize("value", [-100., -1e-12])
def test_negative_ctc_stops_before_backward(case, value):
    class Negative(Loss):
        def backward(self):
            pytest.fail("invalid loss reached backward")

    case.f3.F.ctc_loss = lambda *args, **kwargs: Negative(value)
    with pytest.raises(ValueError, match="negative CTC"):
        case.run()
    assert case.greedy == 0 and "result.json" not in case.writes and "DONE.json" not in case.writes
    with pytest.raises(ValueError, match="already exists"):
        case.run()
