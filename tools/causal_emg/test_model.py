"""Small generated arrays only. Enumerate alignments independently of the trainer."""

import sys
from itertools import groupby, product
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from tools.causal_emg.model import TOKENS, ctc_loss_grad, fit
finally:
    sys.path.pop(0)


def _exhaustive(z, target):
    p = np.exp(z)
    p /= p.sum(axis=1, keepdims=True)
    mass = sum(
        np.prod(p[np.arange(len(z)), path])
        for path in product(range(z.shape[1]), repeat=len(z))
        if tuple(k for k, _ in groupby(path) if k) == target
    )
    return -np.log(mass)


@pytest.mark.parametrize("target", [(), (1,), (1, 2), (2, 2), (2, 1, 1)])
def test_loss_and_gradient(target):
    z = np.random.default_rng(8).normal(size=(4, 3))
    loss, grad = ctc_loss_grad(z, target)
    assert loss == pytest.approx(_exhaustive(z, target), abs=1e-12)
    numerical = np.empty_like(z)
    for index in np.ndindex(z.shape):
        h = np.zeros_like(z)
        h[index] = 1e-5
        numerical[index] = (_exhaustive(z + h, target) - _exhaustive(z - h, target)) / 2e-5
    np.testing.assert_allclose(grad, numerical, atol=1e-9, rtol=0)


def test_low_probability_repeat_requires_blank():
    z = np.array([[1000, -1000], [-1000, 1000], [1000, -1000]])
    loss, grad = ctc_loss_grad(z, (1, 1))
    assert loss == pytest.approx(6000)
    np.testing.assert_array_equal(grad, [[1, -1], [-1, 1], [1, -1]])


def test_extreme_tied_paths_keep_normalized_posteriors():
    loss, grad = ctc_loss_grad(np.array([[0, -1e16], [0, -1e16]]), (1,))
    assert np.isfinite(loss)
    np.testing.assert_array_equal(grad, [[0.5, -0.5], [0.5, -0.5]])


@pytest.mark.parametrize(
    "z",
    [
        [[1, -1e16], [0, -1e16]],
        [[1e16, 0], [1e16, -1]],
    ],
)
def test_extreme_two_frame_odds_reject_rounded_false_tie(z):
    with pytest.raises(ValueError, match="precision"):
        ctc_loss_grad(np.array(z), (1,))


def test_three_tied_paths_reject_loss_of_multiplicity():
    # Three single-emission paths tie. The log(2) of a merged pair disappears at 1e16.
    with pytest.raises(ValueError, match="precision"):
        ctc_loss_grad(np.tile([0.0, -1e16], (3, 1)), (1,))
    _, grad = ctc_loss_grad(np.tile([0.0, -1000.0], (3, 1)), (1,))
    np.testing.assert_allclose(grad, np.tile([1 / 3, -1 / 3], (3, 1)), atol=1e-12, rtol=0)


def test_two_frames_keep_all_three_alignments_when_other_class_dominates():
    _, grad = ctc_loss_grad(np.tile([0.0, 0.0, 1e16], (2, 1)), (1,))
    np.testing.assert_allclose(grad, np.tile([-1 / 3, -2 / 3, 1], (2, 1)), atol=1e-15, rtol=0)


@pytest.mark.parametrize("channels", [16, 32])
def test_temporal_scalars_are_not_class_ids(channels):
    with pytest.raises(ValueError, match="nonblank"):
        fit([(np.ones((2, channels)), (np.timedelta64(1, "ns"),))], channels=channels, classes=28)


@pytest.mark.parametrize("target", [(1, 1), (1, 2, 3)])
def test_impossible_alignment(target):
    with pytest.raises(ValueError, match="impossible"):
        fit([(np.ones((2, 16)), target)], channels=16, classes=28)


@pytest.mark.parametrize("target", [(0,), (-1,), (28,), (True,), (1.1,)])
def test_invalid_labels(target):
    with pytest.raises(ValueError):
        ctc_loss_grad(np.ones((4, 28)), target)


def _examples(channels):
    rng = np.random.default_rng(7)
    examples = []
    for k in (1, 27):
        x = rng.uniform(0, 0.05, size=(6, channels)).astype(np.float32)
        x[:, k % channels] += 2
        examples.append((x, (k,)))
    return examples


@pytest.mark.parametrize("channels", [16, 32])
@pytest.mark.parametrize("paired", [False, True])
def test_learning_and_repeatability(channels, paired):
    examples = _examples(channels)
    if paired:
        (x, a), (y, b) = examples
        examples = [(np.vstack((x, y)), a + b), (np.vstack((y, x)), b + a)]
    steps = 60 if paired else 20
    original = [(x.copy(), target) for x, target in examples]
    before = fit(examples, channels=channels, classes=28, steps=1)
    after = fit(examples, channels=channels, classes=28, steps=steps)
    again = fit(original, channels=channels, classes=28, steps=steps)
    assert not np.array_equal(before.kernel, after.kernel)
    for x, target in examples:
        z = after.logits(x)
        assert z.shape == (len(x), 28) and z.dtype == np.float64
        np.testing.assert_array_equal(z, again.logits(x))
        initial_loss = ctc_loss_grad(before.logits(x), target)[0]
        assert ctc_loss_grad(z, target)[0] < 0.1 * initial_loss
        assert tuple(i for i, _ in groupby(z.argmax(axis=1)) if i) == target


def test_prefix_equivalence_locality_and_reset():
    model = fit(_examples(16), channels=16, classes=28, steps=2)
    x = np.random.default_rng(0).random((9, 16))
    z = model.logits(x)
    for t in range(1, len(x)):
        np.testing.assert_allclose(model.logits(x[:t]), z[:t], atol=1e-12, rtol=0)
    changed = x.copy()
    changed[3] += 2
    diff = np.max(abs(model.logits(changed) - z), axis=1)
    np.testing.assert_array_equal(np.flatnonzero(diff > 1e-12), [3, 4, 5])
    np.testing.assert_array_equal(model.logits(x), z)


def test_remap_by_token():
    model = fit(_examples(16), channels=16, classes=28, steps=1)
    x = np.ones((2, 16))
    vocab = tuple(reversed(TOKENS))
    np.testing.assert_array_equal(model.logits_for_vocab(x, vocab), model.logits(x)[:, ::-1])
    with pytest.raises(ValueError):
        model.logits_for_vocab(x, vocab[:-1] + (vocab[0],))


@pytest.mark.parametrize("bad", [-1, np.nan, np.inf])
def test_invalid_rms_in_fit_and_inference(bad):
    model = fit(_examples(16), channels=16, classes=28, steps=1)
    for x in (np.full((2, 16), bad), np.zeros((0, 16)), np.ones((2, 32)), np.ones(16)):
        with pytest.raises(ValueError):
            model.logits(x)
        with pytest.raises(ValueError):
            fit([(x, (1,))], channels=16, classes=28)


def test_one_shot_iterator_cannot_silently_exhaust():
    with pytest.raises(ValueError):
        fit(iter(_examples(16)), channels=16, classes=28, steps=2)


def test_invalid_configuration():
    with pytest.raises(ValueError):
        fit([], channels=16, classes=28)
    for override in (dict(classes=27), dict(channels=8), dict(steps=0), dict(seed=True)):
        with pytest.raises(ValueError):
            fit(_examples(16), **({"channels": 16, "classes": 28} | override))
