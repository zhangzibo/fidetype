"""NumPy causal ConvCTC on non-overlapping 20 ms RMS frames (40 samples at 2 kHz)."""

from dataclasses import dataclass
from math import fsum
from string import ascii_lowercase

import numpy as np
from numpy.typing import NDArray

TOKENS = ("<blank>", *ascii_lowercase, " ")
Matrix = NDArray[np.float64]
Target = tuple[int, ...]


def _integer(value: object) -> bool:
    return isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.timedelta64))


def _matrix(x: Matrix) -> Matrix:
    a = np.asarray(x)
    if a.ndim != 2 or not a.size or a.dtype.kind not in "fiu":
        raise ValueError("expected a nonempty real matrix")
    a = np.asarray(a, dtype=np.float64)
    if not np.isfinite(a).all():
        raise ValueError("nonfinite input")
    return a


def ctc_loss_grad(logits: Matrix, labels: Target) -> tuple[float, Matrix]:
    """Negative log likelihood and derivative wrt logits for one example, blank 0."""
    z = _matrix(logits)
    frames, classes = z.shape
    if not isinstance(labels, tuple) or any(
        not _integer(k) or not 0 < k < classes for k in labels
    ):
        raise ValueError("expected a tuple of nonblank class IDs")
    if frames < len(labels) + sum(a == b for a, b in zip(labels, labels[1:])):
        raise ValueError("impossible CTC alignment")

    logp = z - z.max(axis=1, keepdims=True)
    logp -= np.logaddexp.reduce(logp, axis=1, keepdims=True)
    states = np.zeros(2 * len(labels) + 1, dtype=np.intp)
    states[1::2] = labels
    # A two-state jump skips a blank only between different labels.
    skip = states[2:] != states[:-2]
    alpha = np.full((frames, len(states)), -np.inf)
    alpha[0, :2] = logp[0, states[:2]]
    for t in range(1, frames):
        prev, row = alpha[t - 1], alpha[t]
        row[0] = prev[0]
        row[1:] = np.logaddexp(prev[1:], prev[:-1])
        np.logaddexp(row[2:], prev[:-2], out=row[2:], where=skip)
        row += logp[t, states]
    loss = -float(np.logaddexp.reduce(alpha[-1, -2:]))
    if not np.isfinite(loss):
        raise ValueError("CTC loss outside float64 range")

    grad = np.exp(logp)
    # At large log costs even the log(2) from two tied paths can round away.
    # Require float64 resolution of 1e-9 log units for the posterior recurrence.
    if loss * np.finfo(np.float64).eps > 1e-9:
        if frames == 2 and len(labels) == 1:
            # The only paths are blank-k, k-blank and k-k. Score relative to
            # k-k so no merged log mass has to be added to a large path cost.
            k = labels[0]
            odds = np.zeros(3)
            for t in range(2):
                a, b = float(z[t, 0]), float(z[t, k])
                odds[t] = a - b
                # A rounded difference can create a false tie before max shifting.
                if not np.isfinite(odds[t]) or fsum((a, -b, -odds[t])) != 0:
                    raise ValueError("insufficient float64 precision for CTC path odds")
            weights = np.exp(odds - odds.max())
            blank = weights[:2] / weights.sum()
            grad[:, 0] -= blank
            grad[:, k] -= 1 - blank
            return loss, grad
        raise ValueError("insufficient float64 precision for CTC path multiplicities")

    # beta excludes the current emission. Accumulate all states for each token.
    beta = np.full(len(states), -np.inf)
    beta[-2:] = 0
    for t in reversed(range(frames)):
        joint = alpha[t] + beta
        posterior = np.exp(joint - joint.max())
        posterior /= posterior.sum()
        np.subtract.at(grad[t], states, posterior)
        suffix = beta + logp[t, states]
        beta[-1] = suffix[-1]
        beta[:-1] = np.logaddexp(suffix[:-1], suffix[1:])
        np.logaddexp(beta[:-2], suffix[2:], out=beta[:-2], where=skip)
    return loss, grad


def _windows(x: Matrix, channels: int) -> Matrix:
    x = _matrix(x)
    if x.shape[1] != channels or (x < 0).any():
        raise ValueError("expected nonnegative RMS frames with the fitted channel count")
    # Each convolution sees t-2, t-1 and t. Reset the left padding per example.
    padded = np.pad(np.log1p(x), ((2, 0), (0, 0)))
    return np.concatenate([padded[i : i + len(x)] for i in range(3)], axis=1)


@dataclass
class ConvCTC:
    channels: int
    kernel: Matrix
    bias: Matrix
    head: Matrix
    offset: Matrix

    def _forward(self, windows: Matrix) -> tuple[Matrix, Matrix]:
        hidden = np.tanh(windows @ self.kernel + self.bias)
        return hidden, hidden @ self.head + self.offset

    def logits(self, x: Matrix) -> Matrix:
        """Return one float64 row per frame in TOKENS order, with no carried state."""
        return self._forward(_windows(x, self.channels))[1]

    def logits_for_vocab(self, x: Matrix, vocab: tuple[str, ...]) -> Matrix:
        """Reorder output columns by token for an SDK stream vocabulary."""
        if len(vocab) != len(TOKENS) or set(vocab) != set(TOKENS):
            raise ValueError("incompatible stream vocabulary")
        return self.logits(x)[:, [TOKENS.index(token) for token in vocab]]


def fit(
    examples: list[tuple[Matrix, Target]],
    *,
    channels: int,
    classes: int,
    steps: int = 20,
    seed: int = 0,
) -> ConvCTC:
    """Train the three-frame convolution and pointwise head by full-batch Adam."""
    if not all(_integer(n) for n in (channels, classes, steps, seed)):
        raise ValueError("expected integer dimensions, step count and seed")
    channels, classes, steps, seed = map(int, (channels, classes, steps, seed))
    if channels not in (16, 32) or classes != len(TOKENS):
        raise ValueError("expected 16 or 32 channels and 28 classes")
    if not isinstance(examples, (list, tuple)) or not examples or steps < 1 or seed < 0:
        raise ValueError("need examples, positive steps and a nonnegative seed")

    rng = np.random.default_rng(seed)
    width = 32
    model = ConvCTC(
        channels,
        rng.normal(0, (3 * channels) ** -0.5, (3 * channels, width)),
        np.zeros(width),
        rng.normal(0, 0.01, (width, classes)),
        np.zeros(classes),
    )
    # Start blank slightly lower to discourage all-blank greedy paths on short fits.
    model.offset[0] = -1.0
    params = (model.kernel, model.bias, model.head, model.offset)
    m = [np.zeros_like(p) for p in params]
    v = [np.zeros_like(p) for p in params]
    for step in range(1, steps + 1):
        total_frames = 0
        grads = [np.zeros_like(p) for p in params]
        for x, labels in examples:
            windows = _windows(x, channels)
            total_frames += len(windows)
            hidden, z = model._forward(windows)
            _, dz = ctc_loss_grad(z, labels)
            dh = (dz @ model.head.T) * (1 - hidden**2)
            grads[0] += windows.T @ dh
            grads[1] += dh.sum(axis=0)
            grads[2] += hidden.T @ dz
            grads[3] += dz.sum(axis=0)
        for i, (p, g) in enumerate(zip(params, grads)):
            g /= total_frames
            m[i] = 0.9 * m[i] + 0.1 * g
            v[i] = 0.999 * v[i] + 0.001 * g**2
            rms = np.sqrt(v[i] / (1 - 0.999**step))
            p -= 0.03 * (m[i] / (1 - 0.9**step)) / (rms + 1e-8)
    return model
