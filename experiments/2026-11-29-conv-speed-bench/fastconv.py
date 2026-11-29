"""Speed-up candidates for the F3 causal-conv trainer (f3s.py target runs). Our own code, Apache-2.0.

Nothing here edits f3s.py, e1.py or emgdec.py. Each candidate is opt-in and is applied to an object at run time:

* ``set_dw_mode(model, mode)``: the depthwise causal conv of every ``emgdec.CausalBlock``.
    - ``"torch"``  as now: transpose to (B, d, T), ``F.pad``, ``nn.Conv1d`` (MIOpen for dilation 1; PyTorch's own
      depthwise kernel for dilations 2, 4, 8, because MIOpen has no grouped + dilated conv), transpose back.
    - ``"shift"``  the existing ``conv_impl="shift"`` path of emgdec (P11-01 measured it slower: 0.435 vs 0.364 s/step).
    - ``"fast"``   :class:`CausalDWConvBTD`: the same function in the (B, T, d) layout, with no transposes and a
      hand-written backward (5 shifted multiply-adds; the weight gradient is 5 reductions over B x T). The same
      parameters (``dw.weight``, ``dw.bias``), the same state_dict, the same init and the same random numbers (no
      dropout sits on the conv output). Only the float summation order differs.
* ``host_batch`` / ``device_batch``: the target-run step of f3s.py split into a host part (sampler, collate and the
  CPU random numbers of ``e1.augment_w``, in the same order) and a device part (the same GPU ops in the same order).
  ``Prefetch`` runs the host part of the next steps in a thread. The maths and the random numbers are the same as
  f3s ``target_run.step_fn`` (bitwise equal on the CPU; tested).

Buffer lifetime (lesson of the GRU bench "no-sync" feed race): a host batch keeps its (pinned) tensors alive until a
CUDA event recorded after its copies has completed (:class:`HostHold`). We never free or reuse a pinned buffer that
a non-blocking copy may still read.
"""

from __future__ import annotations

import queue
import threading
import types
from collections import deque

import numpy as np
import torch
import torch.nn.functional as F

# ---------------------------------------------------------------------------------------------------------------------
# depthwise causal conv in the (B, T, d) layout
# ---------------------------------------------------------------------------------------------------------------------


class CausalDWConvBTD(torch.autograd.Function):
    """y[b, t, c] = bias[c] + sum_i w[c, i] * x[b, t - (k - 1 - i) * dil, c] (x = 0 before t = 0).

    Equals ``nn.Conv1d(d, d, k, dilation=dil, groups=d)`` on ``F.pad(x.transpose(1, 2), ((k - 1) * dil, 0))``."""

    @staticmethod
    def forward(ctx, x, w, b, dil: int):  # x (B, T, d), w (d, k), b (d,)
        B, T, d = x.shape
        k = w.shape[1]
        pad = (k - 1) * dil
        xp = x.new_zeros(B, T + pad, d)
        xp[:, pad:] = x
        out = torch.addcmul(b, xp[:, 0:T], w[:, 0])
        for i in range(1, k):
            out.addcmul_(xp[:, i * dil:i * dil + T], w[:, i])
        ctx.save_for_backward(xp, w)
        ctx.dil = dil
        return out

    @staticmethod
    def backward(ctx, g):
        xp, w = ctx.saved_tensors
        dil = ctx.dil
        k = w.shape[1]
        T = g.shape[1]
        pad = xp.shape[1] - T
        g = g.contiguous()
        gx = gw = gb = None
        if ctx.needs_input_grad[0]:
            gxp = torch.zeros_like(xp)
            for i in range(k):
                gxp[:, i * dil:i * dil + T].addcmul_(g, w[:, i])
            gx = gxp[:, pad:]
        if ctx.needs_input_grad[1]:
            gw = torch.stack([(g * xp[:, i * dil:i * dil + T]).sum((0, 1)) for i in range(k)], 1)
        if ctx.needs_input_grad[2]:
            gb = g.sum((0, 1))
        return gx, gw, gb, None


def dw_conv_btd(x: torch.Tensor, conv: torch.nn.Conv1d, dil: int) -> torch.Tensor:
    return CausalDWConvBTD.apply(x, conv.weight[:, 0, :], conv.bias, dil)


def fast_block_forward(self, x: torch.Tensor) -> torch.Tensor:
    """emgdec.CausalBlock.forward with the conv in the (B, T, d) layout (same maths, same dropout calls)."""
    h = dw_conv_btd(self.norm(x), self.dw, self.dil)
    return x + self.drop(self.ff(F.gelu(h)))


def blocks_of(model) -> list:
    return [m for m in model.modules() if type(m).__name__ == "CausalBlock"]


def set_dw_mode(model, mode: str) -> None:
    """Switch every CausalBlock of ``model`` to ``mode`` ('torch', 'shift', 'fast'). Reversible; no parameter change."""
    bl = blocks_of(model)
    if not bl:
        raise ValueError("no CausalBlock in the model")
    for b in bl:
        if "forward" in b.__dict__:
            del b.forward
        if mode in ("torch", "shift"):
            b.impl = mode
        elif mode == "fast":
            b.impl = "torch"
            b.forward = types.MethodType(fast_block_forward, b)
        else:
            raise ValueError(mode)


# ---------------------------------------------------------------------------------------------------------------------
# split feed: host part (thread) + device part, same maths and random numbers as f3s target_run.step_fn
# ---------------------------------------------------------------------------------------------------------------------


def host_batch(step: int, rng_key: list, pool: list, h2, tgt: dict, sess_of: dict, max_frames: int, aug, e1,
               pin: bool = False) -> dict:
    """Everything of f3s step_fn that runs on the host, in the same order of random-number calls:
    rng -> generator seed -> torch seed -> pack_batch -> collate -> augment_w's CPU draws (offset, noise, masks)."""
    rng = np.random.default_rng(rng_key + [step])
    gseed = int(rng.integers(2 ** 62))
    tseed = int(rng.integers(2 ** 62))
    bi = e1.pack_batch(pool, h2.length, max_frames, rng)
    b = e1.collate([(h2.frames(i), tgt[i], sess_of[i]) for i in bi])
    gen = torch.Generator().manual_seed(gseed)
    B, T, C = b["x"].shape
    out = {"tseed": tseed, "x": torch.from_numpy(b["x"]), "sess": torch.from_numpy(b["sess"]),
           "targets": torch.from_numpy(b["targets"]), "lengths": torch.from_numpy(b["lengths"]),
           "target_lengths": torch.from_numpy(b["target_lengths"]), "n": int(B), "frames": int(B * T)}
    # e1.augment_w, CPU part (same calls, same order, same generator)
    if aug.offset_sd > 0:
        out["off"] = torch.randn((B, 1, C), generator=gen)
    if aug.noise_sd > 0:
        out["noise"] = torch.randn((B, T, C), generator=gen)
    if aug.time_masks:
        m = torch.ones((B, T, 1))
        lengths = out["lengths"]
        for k in range(B):
            L = int(lengths[k])
            for _ in range(aug.time_masks):
                w = int(torch.randint(0, aug.time_mask_max + 1, (1,), generator=gen))
                s = int(torch.randint(0, max(L - w, 1), (1,), generator=gen))
                m[k, s:s + w] = 0
        out["mask"] = m
    if pin:
        for k in ("x", "sess", "targets", "off", "noise", "mask"):
            if k in out:
                out[k] = out[k].pin_memory()
    return out


def device_batch(h: dict, dev: str, mean_t, std_t, aug, normalise) -> tuple:
    """The device part: torch seed, copies, f3s.normalise, then augment_w's device ops in the same order."""
    nb = dev != "cpu"
    torch.manual_seed(h["tseed"])
    sess = h["sess"].to(dev, non_blocking=nb)
    x = normalise(h["x"].to(dev, non_blocking=nb), sess, mean_t, std_t)
    if "off" in h:
        x = x + aug.offset_sd * h["off"].to(dev, non_blocking=nb)
    if "noise" in h:
        x = x + aug.noise_sd * h["noise"].to(dev, non_blocking=nb)
    if "mask" in h:
        x = x * h["mask"].to(dev, non_blocking=nb)
    return x, sess, h["targets"].to(dev, non_blocking=nb)


class HostHold:
    """Keeps host batches alive until the copies that read them have finished (CUDA event per batch)."""

    def __init__(self, dev: str):
        self.dev = dev
        self.q: deque = deque()

    def add(self, h: dict) -> None:
        ev = None
        if self.dev != "cpu":
            ev = torch.cuda.Event()
            ev.record()
        self.q.append((ev, h))
        self.release()

    def release(self, wait: bool = False) -> None:
        while self.q:
            ev = self.q[0][0]
            if ev is not None and not ev.query():
                if not wait:
                    return
                ev.synchronize()
            self.q.popleft()

    def __len__(self) -> int:
        return len(self.q)


class Prefetch:
    """Builds host batches of steps [start, stop) in one thread (bounded queue). ``get()`` returns them in order."""

    def __init__(self, fn, start: int, stop: int, depth: int = 3):
        self.q: queue.Queue = queue.Queue(maxsize=depth)
        self.err = None
        self.halt = threading.Event()

        def put(item) -> bool:
            while not self.halt.is_set():
                try:
                    self.q.put(item, timeout=0.2)
                    return True
                except queue.Full:
                    continue
            return False

        def run():
            try:
                for s in range(start, stop):
                    if self.halt.is_set() or not put((s, fn(s))):
                        return
            except BaseException as ex:  # noqa: BLE001
                self.err = ex
                put(None)

        self.t = threading.Thread(target=run, daemon=True)
        self.t.start()

    def get(self, step: int) -> dict:
        r = self.q.get()
        if r is None:
            raise RuntimeError(f"prefetch failed: {self.err!r}")
        s, h = r
        if s != step:
            raise RuntimeError(f"prefetch order: got step {s}, want {step}")
        return h

    def close(self) -> None:
        self.halt.set()
        self.t.join(timeout=30)
