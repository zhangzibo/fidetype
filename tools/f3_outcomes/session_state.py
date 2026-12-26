"""P15-67 sections 3 and 6. In-memory, generated CPU source checkpoints only.

Call between updates. The completed count k also selects batch_at(k) and
SessionCRT(..., step=k), which reseed all draws. At 30000 there is no next
update. Bind the frozen lr_at to the generic 150000-step configuration.
Supply a fresh, verified SessionCRT factory and an independent latest digest
and step. The caller authenticates code, roster, moments and admission, holds
inputs fixed during each call, and handles clock, loss history and storage.
Require contiguous tensors with separate backing storage, as in the source recipe.
"""

from copy import deepcopy
import math

import torch

from .session_input import SessionCRT, make_optim
from .session_target import _digest
from .source_admission import digest


def _recipe(model, step, lr_at):
    if type(step) is not int or not 0 <= step <= 30_000:
        raise ValueError("invalid completed source step")
    if (type(model) is not SessionCRT or any(not p.requires_grad for p in model.parameters())
            or any(t.device.type != "cpu" or t.dtype != torch.float32 for t in model.state_dict().values())):
        raise ValueError("expected trainable CPU float32 SessionCRT")
    if (model.session.weight.shape != (1036, 32, 32) or model.session.bias.shape != (1036, 32)
            or model.crt.mean.shape != (1, 1, 32, 12) or model.crt.std.shape != (1, 1, 32, 12)):
        raise ValueError("wrong source layout")
    opt = make_optim(model)
    if step:
        lr = lr_at(step - 1)
        if type(lr) is not float or not math.isfinite(lr) or lr <= 0:
            raise ValueError("invalid scheduled rate")
        for group in opt.param_groups:
            group["lr"] = lr
    return opt


def _groups(model, opt):
    names = {id(p): k for k, p in model.named_parameters()}
    try:
        return [dict(g, params=[names[id(p)] for p in g["params"]]) for g in opt.param_groups]
    except KeyError as exc:
        raise ValueError("unbound optimizer parameter") from exc


def _keys(obj, expected):
    if type(obj) is not dict or any(type(k) is not str for k in obj) or obj.keys() != set(expected):
        raise ValueError("wrong checkpoint keys")


def _tensor(t, shape):
    if (type(t) is not torch.Tensor or t.layout != torch.strided or t.device.type != "cpu"
            or t.dtype != torch.float32 or t.shape != shape or not t.is_contiguous()
            or not torch.isfinite(t).all()):
        raise ValueError("invalid source tensor")
    return [list(shape), _digest(t)]


def _verify(state, model, reference, step):
    _keys(state, ("step", "groups", "model", "adam"))
    if type(state["step"]) is not int or state["step"] != step:
        raise ValueError("wrong source step")
    groups = state["groups"]
    expected = _groups(model, reference)
    if type(groups) is not list or len(groups) != len(expected):
        raise ValueError("wrong optimizer groups")
    for group, ref in zip(groups, expected):
        _keys(group, ref)
        if any(type(group[k]) is not type(v) for k, v in ref.items()) or digest(group) != digest(ref):
            raise ValueError("wrong optimizer order or settings")

    layout = model.state_dict()
    params = dict(model.named_parameters())
    weights, adam = state["model"], state["adam"]
    _keys(weights, layout)
    _keys(adam, params if step else ())
    tensors = {k: _tensor(weights[k], t.shape) for k, t in layout.items()}
    if (weights["crt.std"] <= 0).any():
        raise ValueError("invalid normalization scale")
    moments = {}
    for k, row in adam.items():
        _keys(row, ("step", "exp_avg", "exp_avg_sq"))
        moments[k] = {f: _tensor(t, () if f == "step" else params[k].shape) for f, t in row.items()}
        if row["step"].item() != step or (row["exp_avg_sq"] < 0).any():
            raise ValueError("inconsistent AdamW state")
    # Hashes bind values, but not sharing. Check whole backing ranges, including
    # views with different offsets and separate wrappers over overlapping bytes.
    spans = []
    for t in [*weights.values(), *(v for row in adam.values() for v in row.values())]:
        storage = t.untyped_storage()
        start = storage.data_ptr()
        spans.append((start, start + storage.nbytes()))
    spans.sort()
    if any(end > start for (_, end), (start, _) in zip(spans, spans[1:])):
        raise ValueError("shared source tensor storage")
    return digest(dict(step=step, groups=groups, model=tensors, adam=moments))


def _snapshot(model, opt, step):
    params = dict(model.named_parameters())
    if (type(opt) is not torch.optim.AdamW
            or {id(p) for p in opt.state} != ({id(p) for p in params.values()} if step else set())):
        raise ValueError("wrong AdamW coverage")
    return dict(step=step, groups=_groups(model, opt), model=dict(model.state_dict()),
                adam={k: opt.state[p] for k, p in params.items()} if step else {})


def capture(model, opt, step, *, lr_at):
    """Return detached snapshot and SHA-256 over metadata and all named tensor hashes."""
    reference = _recipe(model, step, lr_at)
    state = _snapshot(model, opt, step)
    pin = _verify(state, model, reference, step)
    return deepcopy(state), pin


def restore(state, *, new_model, expected_step, expected_sha256, lr_at):
    """Return a fresh training model and AdamW only after checking installed bytes."""
    if torch.is_inference_mode_enabled():
        raise ValueError("restore requires trainable tensors")
    with torch.random.fork_rng(devices=[]):
        model = new_model().train()
    opt = _recipe(model, expected_step, lr_at)
    if (type(expected_sha256) is not str
            or _verify(state, model, opt, expected_step) != expected_sha256):
        raise ValueError("source checkpoint digest mismatch")
    model.load_state_dict(state["model"], strict=True)
    params = dict(model.named_parameters())
    for k, row in state["adam"].items():
        opt.state[params[k]] = {f: t.detach().clone() for f, t in row.items()}
    installed = _snapshot(model, opt, expected_step)
    if _verify(installed, model, opt, expected_step) != expected_sha256:
        raise ValueError("source restore mismatch")
    return model, opt
