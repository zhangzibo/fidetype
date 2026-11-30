"""NumPy runtime of the Toronto sEMG key-press CNN (runtime ``key-cnn``). Our own code (Apache-2.0).

The model is the ``ConvNet`` of ``experiments/2026-11-11-emg-toronto/train.py`` in evaluation mode:

1. four blocks ``Conv1d(k, stride 2, padding k // 2, no bias) -> BatchNorm1d (running statistics)
   -> GELU (exact)``, channels 16 -> 64 -> 96 -> 128 -> 128, kernels 7, 5, 5, 3;
2. pooling over time: the mean and the max of each channel, concatenated (256 values);
3. a linear head to 27 classes (``a`` .. ``z``, space). Dropout is off in evaluation.

Input: one window per key press, (16, 500): the centre 0.5 s of a 0.7 s window around the key
time, 1 kHz, filtered and scaled per session (:func:`fidetype.pretrained.readers.read_toronto_session`).

Weights file keys (the PyTorch ``state_dict`` names): ``body.{0,3,6,9}.weight`` (conv),
``body.{1,4,7,10}.{weight,bias,running_mean,running_var}`` (batch norm), ``head.weight``,
``head.bias``.
"""

from __future__ import annotations

from typing import Mapping, Sequence

import numpy as np

from fidetype.pretrained._crt import gelu

__all__ = ["N_CH", "N_CLASSES", "CHANNELS", "KERNELS", "STRIDE", "BN_EPS", "required_keys", "conv1d",
           "cnn_logits", "log_softmax"]

N_CH = 16
N_CLASSES = 27
CHANNELS = (16, 64, 96, 128, 128)
KERNELS = (7, 5, 5, 3)
STRIDE = 2
BN_EPS = 1e-5


def required_keys(n_blocks: int = 4) -> list[str]:
    keys = []
    for i in range(n_blocks):
        keys.append(f"body.{3 * i}.weight")
        keys += [f"body.{3 * i + 1}.{k}" for k in ("weight", "bias", "running_mean", "running_var")]
    return keys + ["head.weight", "head.bias"]


def conv1d(x: np.ndarray, w: np.ndarray, stride: int, pad: int) -> np.ndarray:
    """``torch.nn.functional.conv1d`` without bias. ``x`` (B, C_in, T), ``w`` (C_out, C_in, K)."""
    b, c, t = x.shape
    k = w.shape[2]
    xp = np.pad(x, ((0, 0), (0, 0), (pad, pad)))
    n_out = (t + 2 * pad - k) // stride + 1
    if n_out < 1:
        raise ValueError(f"input too short for the convolution: {t} samples")
    idx = stride * np.arange(n_out)[:, None] + np.arange(k)[None, :]
    cols = xp[:, :, idx]  # (B, C_in, T_out, K)
    return np.einsum("bctk,ock->bot", cols, w, optimize=True).astype(np.float32)


def cnn_logits(p: Mapping[str, np.ndarray], x: np.ndarray, *, kernels: Sequence[int] = KERNELS,
               stride: int = STRIDE, eps: float = BN_EPS) -> np.ndarray:
    """``x`` (B, 16, T) -> logits (B, 27)."""
    h = np.asarray(x, dtype=np.float32)
    if h.ndim != 3:
        raise ValueError(f"expected (B, C, T), got {h.shape}")
    for i, k in enumerate(kernels):
        w = p[f"body.{3 * i}.weight"]
        if h.shape[1] != w.shape[1]:
            raise ValueError(f"block {i}: input has {h.shape[1]} channels, the weights need {w.shape[1]}")
        h = conv1d(h, w, stride, int(k) // 2)
        bn = f"body.{3 * i + 1}"
        inv = (1.0 / np.sqrt(p[f"{bn}.running_var"].astype(np.float32) + np.float32(eps))).astype(np.float32)
        h = (h - p[f"{bn}.running_mean"][None, :, None]) * inv[None, :, None]
        h = h * p[f"{bn}.weight"][None, :, None] + p[f"{bn}.bias"][None, :, None]
        h = gelu(h.astype(np.float32))
    pooled = np.concatenate([h.mean(axis=2), h.max(axis=2)], axis=1).astype(np.float32)
    return (pooled @ p["head.weight"].T + p["head.bias"]).astype(np.float32)


def log_softmax(z: np.ndarray) -> np.ndarray:
    z = np.asarray(z, dtype=np.float64)
    m = z.max(axis=-1, keepdims=True)
    return (z - m - np.log(np.exp(z - m).sum(axis=-1, keepdims=True))).astype(np.float32)
