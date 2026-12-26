"""P15-67 sections 4 and 6. Generated CPU target checkpoints between steps.

The caller authenticates the frozen code, initialization, pool, latest pin,
pending slot and history. Keep inputs exclusive. Clock, storage and admission
are external. The next pack reseeds from pending and step. Gradients are
cleared by target_step before backward, so they are not checkpoint state.
"""

from copy import deepcopy
import math

import torch

from .session_recovery import rng_state
from .session_state import _groups, _keys, _snapshot, _tensor
from .session_step import _progress
from .source_admission import digest
from .target_step import _slot, _STEPS


def _position(progress, controls):
    _keys(progress, ("pending", "draw", "step", "losses"))
    p, draw = progress["pending"], progress["draw"]
    if not _slot(p):
        raise ValueError("invalid target attempt")
    b, j = p["budget"], p["j"]
    expected = list(range(5*b)) if j is None else controls.assignment(b, p["seed"], j)
    if (type(draw) is not list or any(type(i) is not int for i in draw) or draw != expected
            or sorted(draw) != list(range(5*b)) or j is not None and any(i == k for i, k in enumerate(draw))):
        raise ValueError("wrong target assignment")
    step, losses = progress["step"], progress["losses"]
    if (type(step) is not int or not 0 <= step <= _STEPS[b]
            or type(losses) is not list or len(losses) != step
            or any(x is not None and (type(x) is not float or not math.isfinite(x) or x < 0) for x in losses)):
        raise ValueError("invalid scheduled loss history")
    return step - losses.count(None)


def _layout(model):
    # Frozen Net modules store forward options (including GELU approximation,
    # dropout and convolution geometry) as public attributes. Each step resets
    # training mode. No per-instance hooks are part of the frozen recipe.
    for name, layer in model.named_modules(remove_duplicate=False):
        if layer._forward_hooks or layer._forward_pre_hooks or layer._backward_hooks or layer._backward_pre_hooks:
            raise ValueError("unexpected target hook")
        options = {k: v for k, v in vars(layer).items() if not k.startswith("_") and k != "training"}
        yield name, type(layer), options


def _recipe(model, progress, f3):
    if (torch.is_inference_mode_enabled() or torch.version.cuda or torch.version.hip
            or torch.get_default_device().type != "cpu" or torch.get_default_dtype() != torch.float32
            or type(model) is not f3.Net
            or any(not p.requires_grad or p.device.type != "cpu" or p.dtype != torch.float32
                   or p.is_inference() for p in model.parameters())):
        raise ValueError("expected trainable CPU H2 Net")
    # The injected trunk defines the dimensions. Build only a shape reference.
    with torch.device("meta"):
        ref = f3.Net(f3.e1.TrunkCfg(), {"h2": (192, 5)})
    if (list(_layout(model)) != list(_layout(ref))
            or [(k, p.shape) for k, p in model.named_parameters()] !=
               [(k, p.shape) for k, p in ref.named_parameters()]
            or any(True for _ in model.buffers())):
        raise ValueError("target layout or settings mismatch before digest verification")
    opt = f3.R8.make_optim(model, 0.01, 0.001)
    # The learning rate advances even if Adam has no state yet.
    k = progress["step"]
    if k:
        lr = f3.e1.lr_at(k - 1, _STEPS[progress["pending"]["budget"]], 0.001, 1e-6, 100)
        for group in opt.param_groups:
            group["lr"] = lr
    return opt


def _pin(state, model, reference, updates, *, loading=False):
    groups, weights, adam = state["groups"], state["model"], state["adam"]
    expected = _groups(model, reference)
    if type(groups) is not list or len(groups) != len(expected):
        raise ValueError("invalid optimizer groups")
    for group, ref in zip(groups, expected):
        _keys(group, ref)
        if any(type(group[k]) is not type(v) for k, v in ref.items()) or digest(group) != digest(ref):
            raise ValueError("target optimizer order or settings changed")
    layout, params = model.state_dict(), dict(model.named_parameters())
    _keys(weights, layout)
    _keys(adam, params if updates else ())
    spans = []

    def bind(t, shape):
        pin = _tensor(t, shape)
        if t.requires_grad or t.is_inference():
            raise ValueError("expected detached mutable state")
        storage = t.untyped_storage()
        start = storage.data_ptr()
        spans.append((start, start + storage.nbytes()))
        return pin

    tensors = {k: bind(weights[k], v.shape) for k, v in layout.items()}
    moments = {}
    for k, row in adam.items():
        _keys(row, ("step", "exp_avg", "exp_avg_sq"))
        moments[k] = {f: bind(t, () if f == "step" else params[k].shape) for f, t in row.items()}
        if row["step"].item() != updates or (row["exp_avg_sq"] < 0).any():
            raise ValueError("invalid AdamW progress")
    if loading:
        # The destination must not overwrite any supplied checkpoint storage.
        for t in layout.values():
            bind(t, t.shape)
    spans.sort()
    if any(end > start for (_, end), (start, _) in zip(spans, spans[1:])):
        raise ValueError("shared target storage")
    progress = state["progress"]
    p, k = progress["pending"], progress["step"]
    rng = rng_state(p, k) if k < _STEPS[p["budget"]] else None
    layout_pin = [(name, cls.__qualname__, options) for name, cls, options in _layout(model)]
    return digest(["target-v2", progress, rng, layout_pin, groups, tensors, moments])


def _live(model, opt, progress, reference, updates):
    _progress(opt, reference.param_groups, updates, reference.param_groups[0]["lr"])
    state = _snapshot(model, opt, updates)
    del state["step"]  # only progress.step counts scheduled steps
    state["progress"] = progress
    return state, _pin(state, model, reference, updates)


def capture(model, opt, progress, *, f3, controls):
    """Return an independent snapshot and its externally retainable SHA-256."""
    updates = _position(progress, controls)
    state, pin = _live(model, opt, progress, _recipe(model, progress, f3), updates)
    return deepcopy(state), pin


def restore(state, *, expected_sha256, pending, new_model, f3, controls):
    """Verify before copying, then recheck installed state on a fresh training Net."""
    _keys(state, ("progress", "model", "groups", "adam"))
    progress = state["progress"]
    updates = _position(progress, controls)
    if not _slot(pending) or pending != progress["pending"] or type(expected_sha256) is not str:
        raise ValueError("wrong pending attempt or pin")
    with torch.random.fork_rng(devices=[]):
        model = new_model()
    opt = _recipe(model, progress, f3)
    if _pin(state, model, opt, updates, loading=True) != expected_sha256:
        raise ValueError("target checkpoint digest mismatch")
    model.load_state_dict(state["model"], strict=True)
    params = dict(model.named_parameters())
    for k, row in state["adam"].items():
        opt.state[params[k]] = {f: t.clone() for f, t in row.items()}
    _, pin = _live(model, opt, progress, _recipe(model, progress, f3), updates)
    if pin != expected_sha256:
        raise ValueError("installed target state mismatch")
    return model.train(), opt, deepcopy(progress)
