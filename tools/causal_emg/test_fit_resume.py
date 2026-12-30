"""Tiny generated batches and in-memory checkpoints only."""
from hashlib import sha256
from pathlib import Path
import sys
import traceback

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import fit_state, model

CFG = dict(classes=28, steps=3, seed=17, identity_sha256="a"*64)


def batch(channels):
    rng = np.random.default_rng(19)
    return [(rng.random((4, channels)), (1, 1)),
            (rng.random((4, channels)), (2, 27)),
            (rng.random((3, channels), dtype=np.float32), (3,))]


def weights(net):
    return tuple(x.tobytes() for x in (net.kernel, net.bias, net.head, net.offset))


Pause = model.FitInterrupted


@pytest.mark.parametrize("channels", [16, 32])
def test_interrupt_at_every_boundary(channels, monkeypatch):
    data = batch(channels)
    cfg = dict(CFG, channels=channels)
    default = model.fit(data, channels=channels, classes=28, steps=3, seed=17)
    full = []
    result = model.fit(data, **cfg, checkpoint=lambda *args: full.append(args))
    assert weights(default) == weights(result)
    positions = [(i, j) for i in range(3) for j in (1, 2, 3)] + [(i, 0) for i in (1, 2, 3)]
    assert [row[:2] for row in full] == sorted(positions)
    assert all(type(raw) is bytes and sha256(raw).hexdigest() == pin for _, _, raw, pin in full)

    # One pause after every recording and Adam step, then resume the final snapshot.
    parts = []
    visits = []
    forward = model.ConvCTC._forward

    def observed(net, x):
        visits.append(len(x))
        return forward(net, x)

    def stop(*args):
        parts.append(args)
        raise Pause

    monkeypatch.setattr(model.ConvCTC, "_forward", observed)
    resume = {}
    for expected in full:
        with pytest.raises(Pause):
            model.fit(data, **cfg, checkpoint=stop, **resume)
        assert parts[-1] == expected
        resume = dict(resume=parts[-1][2], expected_sha256=expected[3])
        monkeypatch.setattr(model, "_initial", forbidden)
    final = model.fit(data, **cfg, checkpoint=forbidden, **resume)
    assert visits == [4, 4, 3] * 3
    assert weights(final) == weights(default)
    assert parts == full


def forbidden(*args, **kwargs):
    pytest.fail("unexpected fit or checkpoint work")


def test_default_and_selective_capture(monkeypatch):
    data = batch(16)
    capture = fit_state.capture
    monkeypatch.setattr(fit_state, "capture", forbidden)
    with monkeypatch.context() as m:
        m.setattr(model, "_bound_examples", forbidden)
        plain = model.fit(data, channels=16, classes=28, steps=3, seed=17)
    assert weights(model.fit(data, channels=16, **CFG, checkpoint=forbidden,
                             checkpoint_due=lambda *_: False)) == weights(plain)

    monkeypatch.setattr(fit_state, "capture", capture)
    saved = []

    def store(*args):
        saved.append(args)
        data[1][0].fill(np.nan)
        data.reverse()

    selected = model.fit(data, channels=16, **CFG, checkpoint=store,
                         checkpoint_due=lambda i, j: (i, j) in ((0, 1), (3, 0)))
    assert [s[:2] for s in saved] == [(0, 1), (3, 0)]
    restored = model.fit(batch(16), channels=16, **CFG, resume=saved[0][2], expected_sha256=saved[0][3])
    assert weights(plain) == weights(selected) == weights(restored)


@pytest.fixture(scope="module")
def checkpoints():
    saved = []
    model.fit(batch(16), channels=16, **CFG, checkpoint=lambda *args: saved.append(args))
    return saved


@pytest.mark.parametrize("fault", [
    "seed", "steps", "identity", "model", "order", "seen", "unseen", "dtype", "length",
    "labels", "bool_label", "bytes", "stale", "missing_pin", "missing_payload", "terminal",
])
def test_refuse_before_work(checkpoints, fault, monkeypatch):
    data = batch(16)
    _, _, payload, pin = checkpoints[-1 if fault == "terminal" else 0]
    args = dict(CFG, channels=16, resume=payload, expected_sha256=pin, checkpoint=forbidden)
    if fault in ("seed", "steps"):
        args[fault] += 1
    elif fault == "identity":
        args["identity_sha256"] = "b"*64
    elif fault == "model":
        args["channels"] = 32
        data = batch(32)
    elif fault == "order":
        data[0], data[1] = data[1], data[0]
    elif fault in ("seen", "unseen", "terminal"):
        data[0 if fault == "seen" else -1][0].flat[0] += .5
    elif fault == "dtype":
        data[-1] = data[-1][0].astype(np.float64), data[-1][1]
    elif fault == "length":
        data[-1] = data[-1][0][:-1], data[-1][1]
    elif fault in ("labels", "bool_label"):
        data[0] = data[0][0], (1, True if fault == "bool_label" else 2)
    elif fault == "bytes":
        args["resume"] = payload[:-1] + bytes([payload[-1] ^ 1])
    elif fault == "stale":
        args["expected_sha256"] = checkpoints[1][3]
    elif fault == "missing_pin":
        del args["expected_sha256"]
    else:
        del args["resume"]
    monkeypatch.setattr(model, "_initial", forbidden)
    monkeypatch.setattr(model.ConvCTC, "_forward", forbidden)
    with pytest.raises(ValueError):
        model.fit(data, **args)


@pytest.mark.parametrize("kwargs", [
    dict(checkpoint=forbidden), dict(checkpoint=forbidden, identity_sha256="not a pin"),
    dict(checkpoint=True, identity_sha256="a"*64), dict(checkpoint_due=forbidden),
    dict(checkpoint_due=1, identity_sha256="a"*64, checkpoint=forbidden),
])
def test_invalid_configuration(kwargs, monkeypatch):
    monkeypatch.setattr(model, "_initial", forbidden)
    with pytest.raises(ValueError):
        model.fit(batch(16), channels=16, classes=28, **kwargs)


@pytest.mark.parametrize("fault", ["nonfinite", "negative", "infeasible"])
def test_bad_last_example_before_first_snapshot(monkeypatch, fault):
    data = batch(16)
    if fault == "infeasible":
        data[-1] = data[-1][0], (1, 1, 1)
    else:
        data[-1][0][0, 0] = np.nan if fault == "nonfinite" else -1
    monkeypatch.setattr(model, "_initial", forbidden)
    with pytest.raises(ValueError):
        model.fit(data, channels=16, **CFG, checkpoint=forbidden)


def test_invalid_save_decision():
    with pytest.raises(ValueError, match="decision"):
        model.fit(batch(16), channels=16, **CFG, checkpoint=forbidden, checkpoint_due=lambda *_: 1)


@pytest.mark.parametrize("hook", ["checkpoint", "checkpoint_due"])
@pytest.mark.parametrize("error", [OSError, FloatingPointError, Pause])
@pytest.mark.parametrize("final", [False, True])
def test_callback_errors_are_private(checkpoints, hook, error, final):
    marker = "private-callback-marker"
    calls = []

    def fail(done, cursor, *args):
        calls.append((done, cursor))
        try:
            raise RuntimeError(marker)
        except RuntimeError as cause:
            raise error(marker) from cause

    options = dict(checkpoint=forbidden)
    options[hook] = fail
    if final:
        # Resume just before the last Adam update.
        _, _, payload, pin = checkpoints[-2]
        options.update(resume=payload, expected_sha256=pin)
    expected = Pause if error is Pause else ValueError
    with pytest.raises(expected) as caught:
        model.fit(batch(16), channels=16, **CFG, **options)
    assert calls == ([(3, 0)] if final else [(0, 1)])
    exc = caught.value
    assert str(exc) == ("fit interrupted" if error is Pause else "checkpoint callback failed")
    assert exc.__cause__ is exc.__context__ is None
    assert marker not in "".join(traceback.format_exception(exc))
