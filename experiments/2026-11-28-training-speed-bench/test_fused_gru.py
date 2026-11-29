r"""CPU tests of fused_gru.py (fp32). Run (any folder):
  C:\venvs\fidetype-rocm\Scripts\python.exe -I test_fused_gru.py        (or pytest on this file)
The GPU stays hidden (HIP/CUDA_VISIBLE_DEVICES=-1), 1 thread, below-normal priority."""

from __future__ import annotations

import ctypes
import json
import os
import sys
from pathlib import Path

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
if sys.platform == "win32":
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "experiments" / "2026-11-15-m4-13-long-train"))

import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402

import fused_gru as FG  # noqa: E402

torch.set_num_threads(1)
OUT_TOL, GRAD_TOL = 1e-5, 1e-4
WORST: dict = {}


def rel(a, b) -> float:
    return float((a - b).norm() / a.norm().clamp_min(1e-30))


def check(name, a, b, tol):
    r, m = rel(a, b), float((a - b).abs().max())
    kind = "out" if tol == OUT_TOL else "grad"
    w = WORST.setdefault(kind, {"rel": 0.0, "abs": 0.0, "at": None})
    if r > w["rel"]:
        w.update(rel=r, at=name)
    w["abs"] = max(w["abs"], m)
    assert r <= tol, f"{name}: rel {r:.3e} > {tol} (max abs {m:.3e})"


# ---------------------------------------------------------------------------------------------------------------------


def test_ref_cell_backward_matches_autograd():
    torch.manual_seed(0)
    for B, H in ((1, 3), (4, 16), (7, 33)):
        gi, gh = torch.randn(B, 3 * H, requires_grad=True), torch.randn(B, 3 * H, requires_grad=True)
        hx = torch.randn(B, H, requires_grad=True)
        bi, bh = torch.randn(3 * H, requires_grad=True), torch.randn(3 * H, requires_grad=True)
        hy, ws = FG.ref_cell(gi, gh, hx, bi, bh)
        g = torch.randn(B, H)
        a = torch.autograd.grad(hy, (gi, gh, hx, bi, bh), g)
        d_gi, d_gh, d_hx, d_bi, d_bh = FG.ref_cell_backward(g, ws.detach(), True)
        # d hx of the kernel is the direct part only; the full one adds d_gh W (here gh is a leaf: no W)
        for n, x, y in zip(("gi", "gh", "hx", "b_ih", "b_hh"), a, (d_gi, d_gh, d_hx, d_bi, d_bh)):
            check(f"cell B{B} H{H} {n}", x, y, GRAD_TOL)


def _layer_case(B, K, I, H, h0_given, frozen, mode, seed):
    torch.manual_seed(seed)
    g = nn.GRU(I, H, 1, batch_first=True)
    for p in g.parameters():
        nn.init.uniform_(p, -0.4, 0.4)
    for n in frozen:
        getattr(g, n).requires_grad_(False)
    x = torch.randn(B, K, I, requires_grad=True)
    h0 = torch.randn(1, B, H, requires_grad=True) if h0_given else None
    wo, wh = torch.randn(B, K, H), torch.randn(1, B, H)
    res = {}
    for impl in ("native", "fused", "hybrid"):
        g.train() if mode == "train" else g.eval()
        for p in g.parameters():
            p.grad = None
        x.grad = None
        if h0 is not None:
            h0.grad = None
        if impl == "native":
            o, hn = nn.GRU.forward(g, x, h0)
        elif impl == "fused":
            o, hn = FG.fused_gru_forward(g, x, h0)
        else:
            o, hn = FG.hybrid_gru_forward(g, x, h0)
        ((o * wo).sum() + (hn * wh).sum()).backward()
        grads = {"x": x.grad.clone()}
        if h0 is not None:
            grads["h0"] = h0.grad.clone()
        for n, p in g.named_parameters():
            grads[n] = None if p.grad is None else p.grad.clone()
        res[impl] = (o.detach(), hn.detach(), grads, o.stride())
    a = res["native"]
    tag = f"B{B} K{K} I{I} H{H} h0={h0_given} frozen={frozen} {mode}"
    for impl in ("fused", "hybrid"):
        b = res[impl]
        check(f"{impl} out {tag}", a[0], b[0], OUT_TOL)
        check(f"{impl} h_n {tag}", a[1], b[1], OUT_TOL)
        assert a[3] == b[3] or B == 1 or K == 1, f"{impl} {tag}: output strides {b[3]} != native {a[3]}"
        for n, ga in a[2].items():
            gb = b[2][n]
            if ga is None:
                assert gb is None, f"{impl} {tag}: frozen {n} got a gradient"
                continue
            check(f"{impl} d{n} {tag}", ga, gb, GRAD_TOL)


def test_layer_vs_nn_gru():
    s = 0
    for B, K in ((1, 1), (2, 5), (5, 17), (8, 40), (3, 120)):
        for I, H in ((12, 10), (40, 24)):
            for h0_given in (False, True):
                for mode in ("train", "eval"):
                    s += 1
                    _layer_case(B, K, I, H, h0_given, (), mode, s)


def test_layer_frozen_weights():
    s = 100
    for frozen in (("weight_ih_l0", "weight_hh_l0", "bias_ih_l0", "bias_hh_l0"), ("weight_hh_l0",),
                   ("bias_ih_l0", "bias_hh_l0"), ("weight_ih_l0", "bias_ih_l0")):
        for B, K in ((2, 6), (6, 31)):
            s += 1
            _layer_case(B, K, 20, 16, True, frozen, "train", s)


# --- whole model (M4-13 patch_model: init + input dropout), native vs fused ------------------------------------------


def _model_pair(n_sessions=4, seed=3):
    import train as M  # M4-13 trainer (sets 4 threads + priority on import: reset below)
    torch.set_num_threads(1)
    from fidetype.decoders.lookahead_gru import LookaheadGRUConfig, build_torch_model
    cfg = LookaheadGRUConfig(n_in=16, n_out=7, n_sessions=n_sessions, hidden=24, layers=3, patch=4, stride=2,
                             la_max=3, la_proj=5, dropout=0.4)
    old = M.TC.get("fast_gru", True)
    M.TC["fast_gru"] = False  # nn.GRU stays (as the bench)
    try:
        ms = []
        for _ in range(2):
            torch.manual_seed(seed)
            m = build_torch_model(cfg)
            M.patch_model(m)
            ms.append(m)
    finally:
        M.TC["fast_gru"] = old
    with torch.no_grad():  # random day layers (not identity)
        g = torch.Generator().manual_seed(seed + 1)
        W = torch.eye(16).repeat(n_sessions, 1, 1) + 0.2 * torch.randn(n_sessions, 16, 16, generator=g)
        b = 0.1 * torch.randn(n_sessions, 16, generator=g)
        for m in ms:
            m.day_W.copy_(W)
            m.day_b.copy_(b)
    nat, fus = ms
    FG.set_fused(fus)
    return nat, fus, cfg


def _model_case(sessions, T, mode, train_set, seed):
    nat, fus, cfg = _model_pair()
    B = len(sessions)
    torch.manual_seed(seed)
    x = torch.randn(B, T, 16)
    sess = torch.tensor(sessions)
    lens = torch.tensor([T - (i % 3) for i in range(B)])
    res = {}
    for name, m in (("native", nat), ("fused", fus)):
        for p in m.parameters():
            p.grad = None
            p.requires_grad_(True)
        if train_set == "day":  # E2 "day": only the day layer trains (all GRU weights frozen)
            keep = {"day_W", "day_b"}
        elif train_set == "nightly":  # E2 "nightly": + last GRU layer + output layer
            keep = {"day_W", "day_b", "out.weight", "out.bias"} | {f"grus.{cfg.layers - 1}.{n}" for n, _ in
                                                                  m.grus[-1].named_parameters()}
        else:
            keep = None
        if keep is not None:
            for n, p in m.named_parameters():
                p.requires_grad_(n in keep)
        m.train() if mode == "train" else m.eval()
        torch.manual_seed(seed + 7)  # same dropout masks
        y = m(x, sess, 2, lens)
        w = torch.randn(y.shape, generator=torch.Generator().manual_seed(seed + 9))
        (y * w).sum().backward()
        res[name] = (y.detach(), {n: (None if p.grad is None else p.grad.clone()) for n, p in m.named_parameters()})
    tag = f"model sess={sessions} T{T} {mode} train={train_set}"
    check(f"out {tag}", res["native"][0], res["fused"][0], OUT_TOL)
    for n, ga in res["native"][1].items():
        gb = res["fused"][1][n]
        if ga is None:
            assert gb is None, f"{tag}: {n} should have no gradient"
            continue
        check(f"d{n} {tag}", ga, gb, GRAD_TOL)


def test_model_native_vs_fused():
    s = 200
    for sessions in ([0], [2, 2, 2], [0, 1, 2, 3], [3, 1, 3, 0, 1], [1] * 6):
        for T in (9, 40):
            for mode in ("train", "eval"):
                for train_set in ("all", "day", "nightly"):
                    s += 1
                    _model_case(sessions, T, mode, train_set, s)


def test_fused_kernel_is_gpu_only():
    """torch 2.9.1: aten::_thnn_fused_gru_cell has no CPU kernel (so the CPU path must use the reference)."""
    t = torch.zeros(2, 6)
    try:
        torch.ops.aten._thnn_fused_gru_cell(t, t, torch.zeros(2, 2), None, None)
        cpu_ok = True
    except NotImplementedError:
        cpu_ok = False
    WORST["cpu_kernel_available"] = cpu_ok
    assert FG.cell_ops(t)[0] is FG.ref_cell


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print(json.dumps(WORST, indent=1))
