"""Generated small Toronto shapes only. No training inputs or weight files."""
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import model


def examples():
    rng = np.random.default_rng(51)
    return [(rng.random((5, 16)), (1, 1, 27)), (rng.random((3, 16)), (2,))]


def original(batch, steps, seed):
    # Update order and arithmetic from model.py blob 602dfc6d, same local NumPy.
    rng = np.random.default_rng(seed)
    params = (rng.normal(0, 48**-0.5, (48, 32)), np.zeros(32),
              rng.normal(0, .01, (32, 28)), np.zeros(28))
    kernel, bias, head, offset = params
    offset[0] = -1.
    m = [np.zeros_like(p) for p in params]
    v = [np.zeros_like(p) for p in params]
    for step in range(1, steps + 1):
        grads = [np.zeros_like(p) for p in params]
        for x, labels in batch:
            w = model._windows(x, 16)
            h = np.tanh(w @ kernel + bias)
            _, dz = model.ctc_loss_grad(h @ head + offset, labels)
            dh = (dz @ head.T) * (1 - h**2)
            for g, contribution in zip(grads, (w.T @ dh, dh.sum(0), h.T @ dz, dz.sum(0))):
                g += contribution
        for i, (p, g) in enumerate(zip(params, grads)):
            g /= sum(len(x) for x, _ in batch)
            m[i] = .9 * m[i] + .1 * g
            v[i] = .999 * v[i] + .001 * g**2
            rms = np.sqrt(v[i] / (1 - .999**step))
            p -= .03 * (m[i] / (1 - .9**step)) / (rms + 1e-8)
    return params


@pytest.mark.parametrize("steps,seed", [(1, 0), (3, 17), (20, 0)])
def test_exact_original_updates(steps, seed):
    batch = examples()
    expected = original(batch, steps, seed)
    fitted = model.fit(batch, channels=16, classes=28, steps=steps, seed=seed)
    actual = fitted.kernel, fitted.bias, fitted.head, fitted.offset
    assert all(a.tobytes() == b.tobytes() for a, b in zip(actual, expected, strict=True))


def reject():
    with np.errstate(all="ignore"):
        before = np.geterr()
        with pytest.raises(ValueError, match="nonfinite"):
            model.fit(examples(), channels=16, classes=28, steps=1)
        assert np.geterr() == before


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
@pytest.mark.parametrize("target", ["loss", "gradient"])
def test_ctc_fault_stops_before_second_example(monkeypatch, target, bad):
    calls = 0

    def broken(z, labels):
        nonlocal calls
        calls += 1
        return (bad, np.zeros_like(z)) if target == "loss" else (0., np.full_like(z, bad))

    monkeypatch.setattr(model, "ctc_loss_grad", broken)
    reject()
    assert calls == 1


@pytest.mark.parametrize("index", [0, 1])
def test_hidden_or_logits_before_loss(monkeypatch, index):
    forward = model.ConvCTC._forward

    def broken(self, windows):
        values = forward(self, windows)
        values[index][0, 0] = np.inf
        return values

    monkeypatch.setattr(model.ConvCTC, "_forward", broken)
    monkeypatch.setattr(model, "ctc_loss_grad", lambda *_: pytest.fail("invalid forward reached CTC"))
    reject()


# The large finite second moment overflows only after bias correction.
@pytest.mark.parametrize("index,value", [(0, np.inf), (4, np.inf), (4, 1e307), (8, np.nan)])
def test_corrupt_moments_or_accumulator(monkeypatch, index, value):
    zeros = np.zeros_like
    calls = 0

    def corrupt(x):
        nonlocal calls
        a = zeros(x)
        if calls == index:
            a.flat[0] = value
        calls += 1
        return a

    monkeypatch.setattr(np, "zeros_like", corrupt)
    reject()


def test_finite_gradient_square_overflows(monkeypatch):
    # Without a check, infinite second moments can silently give a zero update.
    monkeypatch.setattr(model, "ctc_loss_grad", lambda z, _: (1., np.full_like(z, 1e155)))
    reject()


def test_infinite_rms_would_hide_update(monkeypatch):
    monkeypatch.setattr(np, "sqrt", lambda x: np.full_like(x, np.inf))
    reject()


@pytest.mark.parametrize("fault", ["initial", "saturation", "last_update"])
def test_parameter_faults(monkeypatch, fault):
    original_net = model.ConvCTC
    injected = False

    class CorruptOnSubtract(np.ndarray):
        def __isub__(self, update):
            nonlocal injected
            super().__isub__(update)
            if self.shape == (28,):  # Last parameter of the final step.
                self[-1] = np.nan
                injected = True
            return self

    def broken(*args):
        net = original_net(*args)
        if fault == "last_update":
            net.offset = net.offset.view(CorruptOnSubtract)
        else:
            # A preactivation overflow can be hidden by tanh saturation.
            net.kernel.fill(np.inf if fault == "initial" else np.finfo(float).max)
        return net

    monkeypatch.setattr(model, "ConvCTC", broken)
    reject()
    assert injected == (fault == "last_update")


def test_failed_adam_does_not_publish_completion(monkeypatch):
    saved = []
    cfg = dict(channels=16, classes=28, steps=1, identity_sha256="f"*64,
               checkpoint=lambda *args: saved.append(args))
    monkeypatch.setattr(np, "sqrt", lambda x: np.full_like(x, np.inf))
    with pytest.raises(ValueError, match="nonfinite"):
        model.fit(examples(), **cfg)
    assert [s[:2] for s in saved] == [(0, 1), (0, 2)]
    raw, pin = saved[-1][2:]
    with pytest.raises(ValueError, match="nonfinite"):
        model.fit(examples(), resume=raw, expected_sha256=pin, **cfg)
    assert len(saved) == 2
