"""Generated GRU check for a supervised worker. See recovery.md."""

import json
import math
from pathlib import Path
import sys

CONFIG = Path(__file__).resolve().parents[2] / "experiments/2026-11-28-training-speed-bench/config.json"
SHAPE = (2, 8, 32)


def _require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def _tolerances():
    check = json.loads(CONFIG.read_text(encoding="utf-8"))["grad_check"]
    limits = check["out_rel_tol"], check["grad_rel_tol"]
    _require(limits == (1e-4, 1e-3), "speed bench tolerances changed")
    return limits


def _relative(ref, got):
    value = float((ref - got).norm() / ref.norm().clamp_min(1e-12))
    _require(math.isfinite(value), "nonfinite relative error")
    return value


def _snapshot(tensor, shape, dtype):
    _require(tensor is not None and tensor.shape == shape and tensor.dtype == dtype,
             "missing or invalid tensor")
    # The next replay overwrites graph-owned output and backward buffers.
    value = tensor.detach().cpu()
    _require(math.isfinite(float(value.norm())), "nonfinite tensor")
    return value


def _pair(layer, signals, replay=None):
    results = []
    graph_node = None
    for signal in signals:
        layer.zero_grad(set_to_none=True)
        _require(layer.training and (replay is None or layer.forward is replay), "unexpected GRU route")
        # A fresh leaf per pass. GRU supplies the zero initial state when hx is omitted.
        output, _ = layer(signal.detach().requires_grad_())
        if replay is not None:
            # The pinned make_graphed_callables creates one autograd class per
            # capture. A wrapper falling back to eager must not count as replay.
            node = type(output.grad_fn)
            _require(node.__name__ == "GraphedBackward" and (graph_node is None or node is graph_node),
                     "expected the same captured GRU")
            graph_node = node
        loss = output.square().mean()
        _require(math.isfinite(float(loss.detach())), "nonfinite loss")
        loss.backward()
        grads = {name: _snapshot(p.grad, p.shape, signal.dtype)
                 for name, p in layer.named_parameters() if p.requires_grad}
        _require(len(grads) == 4, "expected both GRU weights and both biases")
        results.append((_snapshot(output, SHAPE, signal.dtype), grads))
    return results


def _compare(eager, replay, out_tol, grad_tol):
    for pair in (eager, replay):
        _require(len(pair) == 2 and _relative(pair[0][0], pair[1][0]) > out_tol,
                 "input change did not change output")
    for (ref, grads), (got, actual) in zip(eager, replay):
        _require(_relative(ref, got) <= out_tol, "output mismatch")
        _require(grads.keys() == actual.keys(), "gradient set mismatch")
        for name, grad in grads.items():
            _require(_relative(grad, actual[name]) <= grad_tol, "gradient mismatch")


def run(stage):
    """Run once in a fresh admitted worker. The caller owns stage receipts and limits."""
    with stage("import"):
        import torch

        limits = _tolerances()

    with stage("device"):
        _require(sys.platform == "win32" and str(torch.__version__) == "2.9.1+rocm7.2.1"
                 and torch.version.hip, "requires the pinned Windows ROCm build")
        torch.backends.cudnn.enabled = False
        cuda = torch.cuda
        _require(not torch.backends.cudnn.enabled and cuda.is_available() and cuda.current_device() == 0,
                 "requires device zero with MIOpen disabled")
        arch = getattr(cuda.get_device_properties(0), "gcnArchName", None)
        _require(isinstance(arch, str) and arch.partition(":")[0] == "gfx1101", "unexpected architecture")
        _require(callable(getattr(cuda, "make_graphed_callables", None)), "missing graph API")
        cuda.synchronize()

    with stage("eager"):
        torch.manual_seed(0)
        layer = torch.nn.GRU(32, 32, batch_first=True, dtype=torch.float32, device="cuda")
        x = torch.randn(SHAPE, dtype=torch.float32, device="cuda")
        signals = (x, -x)
        eager = _pair(layer, signals)
        cuda.synchronize()

    with stage("capture"):
        layer.zero_grad(set_to_none=True)
        original = layer.forward
        sample = x.new_zeros(SHAPE, requires_grad=True)
        cuda.make_graphed_callables(layer, (sample,), num_warmup_iters=3)
        replay = layer.forward
        _require(layer.training and replay != original, "capture left eager forward installed")
        cuda.synchronize()

    with stage("replay"):
        captured = _pair(layer, signals, replay)
        cuda.synchronize()

    with stage("comparison"):
        _compare(eager, captured, *limits)
        cuda.synchronize()
    return True
