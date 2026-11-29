r"""Fused GRU backend for the M4-13 look-ahead GRU (speed bench / E2). Our own code.

Same parameters and the same maths as ``nn.GRU`` (gate order r, z, n); only the order of float operations changes.

GRU backend "fused" (one single-layer, batch-first ``nn.GRU`` of ``model.grus``):
  forward   gi = x W_ih^T for all K steps (one GEMM, outside the custom function, so autograd gives dx and dW_ih
            as one GEMM each); per step gh = h W_hh^T (one GEMM) + ``aten::_thnn_fused_gru_cell`` (one kernel).
  backward  a custom autograd function: per step ``aten::_thnn_fused_gru_cell_backward`` (has_bias False) + one
            ``addmm`` (dh_prev = dhx + dgh W_hh) + one add (the output gradient). dW_hh, db_ih and db_hh are each ONE
            GEMM / reduction over all K steps at the end (the autograd graph of "hybrid" does a GEMM, two bias
            reductions and three gradient accumulations per step). Frozen weights (requires_grad False) skip them.
  The real kernels exist only for CUDA/HIP tensors (torch 2.9.1: no CPU or Meta kernel). On CPU the function uses
  ``ref_cell`` / ``ref_cell_backward``: the same maths and the same 5H workspace layout as ATen RNN.cu
  (r, z, n, hx, hn), written with torch ops. So a CPU test checks the loop, the gradient chain and the deferred
  weight gradients; the real kernel pair can only be checked on the GPU (bench grad check).
  Under autocast the backend falls back to "hybrid" (the custom function is fp32 / input-dtype only).
  Dropout: none inside (single-layer GRUs); the model applies its dropout between layers, as with nn.GRU.
  The output is stored time-major and returned as a batch-first view (the same strides as the native nn.GRU
  output), so a dropout mask that follows is the same for the same random numbers.

"""

from __future__ import annotations

import types

import torch
import torch.nn.functional as F

# ---------------------------------------------------------------------------------------------------------------------
# the fused GRU cell: real kernels (CUDA/HIP) or the reference (CPU)
# ---------------------------------------------------------------------------------------------------------------------


def ref_cell(gi, gh, hx, b_ih=None, b_hh=None):
    """CPU stand-in of ``aten::_thnn_fused_gru_cell``: returns (hy, workspace (B, 5H) = [r, z, n, hx, hn])."""
    if b_ih is not None:
        gi = gi + b_ih
        gh = gh + b_hh
    i_r, i_z, i_n = gi.chunk(3, -1)
    h_r, h_z, h_n = gh.chunk(3, -1)
    r = torch.sigmoid(i_r + h_r)
    z = torch.sigmoid(i_z + h_z)
    n = torch.tanh(i_n + r * h_n)
    hy = n + z * (hx - n)
    return hy, torch.cat([r, z, n, hx, h_n], -1)


def ref_cell_backward(grad_hy, ws, has_bias: bool):
    """CPU stand-in of ``aten::_thnn_fused_gru_cell_backward``: returns (d input gates, d hidden gates, d hx (direct
    part only), d b_ih, d b_hh) as the ATen kernel."""
    r, z, n, hx, hn = ws.chunk(5, -1)
    go = grad_hy
    g_z = go * (hx - n) * (1 - z) * z
    g_hx = go * z
    g_in = go * (1 - z) * (1 - n * n)
    g_hn = g_in * r
    g_r = g_in * hn * (1 - r) * r
    d_gi = torch.cat([g_r, g_z, g_in], -1)
    d_gh = torch.cat([g_r, g_z, g_hn], -1)
    if has_bias:
        return d_gi, d_gh, g_hx, d_gi.sum(0), d_gh.sum(0)
    return d_gi, d_gh, g_hx, None, None


def cell_ops(t: torch.Tensor, force_ref: bool = False):
    """(forward, backward) of the fused cell for the device of ``t``."""
    if t.is_cuda and not force_ref:
        return torch.ops.aten._thnn_fused_gru_cell, torch.ops.aten._thnn_fused_gru_cell_backward
    return ref_cell, ref_cell_backward


class FusedGRULayer(torch.autograd.Function):
    """Recurrence of one GRU layer. Inputs: gi (K, B, 3H) = x W_ih^T (no bias), h0 (B, H), W_hh, b_ih, b_hh.
    Output: all hidden states (K, B, H), time-major."""

    @staticmethod
    def forward(ctx, gi, h0, W_hh, b_ih, b_hh, force_ref: bool = False):
        fwd, _ = cell_ops(gi, force_ref)
        h, hs, ws = h0, [], []
        for gik in gi.unbind(0):
            h, w = fwd(gik, F.linear(h, W_hh), h, b_ih, b_hh)
            hs.append(h)
            ws.append(w)
        out = torch.stack(hs, 0)
        ctx.ws = ws  # internal workspaces (not inputs or outputs of the function)
        ctx.force_ref = force_ref
        ctx.save_for_backward(h0, W_hh, out)
        return out

    @staticmethod
    def backward(ctx, dout):
        h0, W_hh, out = ctx.saved_tensors
        _, bwd = cell_ops(out, ctx.force_ref)
        need_gi, need_h0, need_W, need_bi, need_bh = ctx.needs_input_grad[:5]
        keep_gh = need_W or need_bh
        K = out.shape[0]
        dgis, dghs = [None] * K, ([None] * K if keep_gh else None)
        dh = None
        for k in range(K - 1, -1, -1):
            g = dout[k].contiguous() if dh is None else dout[k] + dh
            dgi, dgh, dhx, _, _ = bwd(g, ctx.ws[k], False)
            ctx.ws[k] = None  # free the workspace as soon as it is used
            dgis[k] = dgi
            if keep_gh:
                dghs[k] = dgh
            dh = torch.addmm(dhx, dgh, W_hh)  # dh_prev = dhx + dgh W_hh   (gh = h W_hh^T)
        ctx.ws = None
        dGI = torch.stack(dgis, 0)
        dW = dbi = dbh = None
        if keep_gh:
            dGH = torch.stack(dghs, 0)
            H3 = dGH.shape[-1]
            if need_W:
                h_prev = torch.cat([h0.unsqueeze(0), out[:-1]], 0)  # (K, B, H): the h each step read
                dW = dGH.reshape(-1, H3).t().mm(h_prev.reshape(-1, h_prev.shape[-1]))
            if need_bh:
                dbh = dGH.sum((0, 1))
        if need_bi:
            dbi = dGI.sum((0, 1))
        return (dGI if need_gi else None), (dh if need_h0 else None), dW, dbi, dbh, None


def hybrid_gru_forward(self, x, h0=None):
    """The "hybrid" backend of the speed bench (bench.py, unchanged copy): autograd through the per-step ops."""
    W_ih, W_hh, b_ih, b_hh = self.weight_ih_l0, self.weight_hh_l0, self.bias_ih_l0, self.bias_hh_l0
    B = x.shape[0]
    gi = F.linear(x.transpose(0, 1), W_ih)
    h = x.new_zeros(B, W_hh.shape[1]) if h0 is None else h0[0]
    fwd, _ = cell_ops(x)
    outs = []
    for gik in gi.unbind(0):
        h = fwd(gik, F.linear(h, W_hh), h, b_ih, b_hh)[0]
        outs.append(h)
    return torch.stack(outs, 0).transpose(0, 1), h.unsqueeze(0)


def fused_gru_forward(self, x, h0=None, force_ref: bool = False):
    """Single-layer batch-first GRU, same parameters and maths as nn.GRU (see the module docstring)."""
    if torch.is_autocast_enabled() or torch.is_autocast_enabled("cpu"):
        return hybrid_gru_forward(self, x, h0)
    W_ih, W_hh, b_ih, b_hh = self.weight_ih_l0, self.weight_hh_l0, self.bias_ih_l0, self.bias_hh_l0
    B = x.shape[0]
    gi = F.linear(x.transpose(0, 1), W_ih)  # (K, B, 3H): one GEMM for all steps
    h = x.new_zeros(B, W_hh.shape[1]) if h0 is None else h0[0]
    out = FusedGRULayer.apply(gi, h, W_hh, b_ih, b_hh, force_ref)
    return out.transpose(0, 1), out[-1].unsqueeze(0)


def set_fused(model, force_ref: bool = False) -> None:
    """Every GRU of ``model.grus`` runs with the fused backend (``del g.forward`` restores nn.GRU)."""
    for g in model.grus:
        if "forward" in g.__dict__:
            del g.forward
        if force_ref:
            g.forward = types.MethodType(lambda self, x, h0=None: fused_gru_forward(self, x, h0, True), g)
        else:
            g.forward = types.MethodType(fused_gru_forward, g)
