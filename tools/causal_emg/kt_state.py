"""Private in-memory KT boundaries after successful kt_step updates only.

Authenticate the frozen code/factory and recipe under study_sha256, and the
ordered role-specific inputs, labels and training moments under roster_sha256.
The caller must independently retain the latest digest and completed count,
keep inputs immutable during each call and supply a fresh model factory.
Neither a digest nor the declared role proves provenance or a successful fit.
Storage, metering, lost-work reconciliation and authorization are external.

Resume at batch_at(completed). The sampler and dropout reseed by index and
step clears gradients. At 30000 there is no next update. Never checkpoint
or continue a failed update. Discard the live objects on any fault.
"""
from copy import deepcopy
from dataclasses import asdict
import re

from tools.e1_c2 import kt_labels, kt_sampler
from tools.f3_outcomes.source_admission import digest
from . import kt_step


def _scope(role, study, roster, step):
    if (type(role) is not str or role not in ("signal", "noise")
            or type(step) is not int or not 1 <= step <= 30_000
            or any(type(v) is not str or not re.fullmatch("[0-9a-f]{64}", v) for v in (study, roster))):
        raise ValueError("invalid KT checkpoint scope")
    return dict(role=role, study_sha256=study, roster_sha256=roster, step=step)


def _verify(state, model, scope, *, loading=False):
    import torch
    from tools.f3_outcomes.session_state import _groups, _keys, _tensor
    from tools.f3_outcomes.target_state import _layout

    _keys(state, (*scope, "model", "groups", "adam"))
    if any(type(state[k]) is not type(v) or state[k] != v for k, v in scope.items()):
        raise ValueError("wrong KT checkpoint scope")
    if (torch.is_inference_mode_enabled() or torch.version.cuda or torch.version.hip
            or model.tokens != kt_labels.VOCAB or model.rate_hz != 100
            or any(not p.requires_grad or p.is_inference() for p in model.parameters())):
        raise ValueError("expected trainable KT model")
    layout = []
    for name, cls, options in _layout(model):
        if not name:
            options["cfg"] = asdict(model.cfg)
        layout.append((name, cls.__qualname__, options))

    step = scope["step"]
    opt = kt_step.make_optim(model)
    for group in opt.param_groups:
        group["lr"] = kt_step.lr_at(step - 1)
    expected = _groups(model, opt)
    groups = state["groups"]
    if type(groups) is not list or len(groups) != len(expected):
        raise ValueError("wrong KT optimizer groups")
    for g, ref in zip(groups, expected):
        _keys(g, ref)
        if any(type(g[k]) is not type(v) for k, v in ref.items()) or digest(g) != digest(ref):
            raise ValueError("wrong KT optimizer settings")

    spans = []

    def bind(t, shape):
        pin = _tensor(t, shape)
        if t.requires_grad or t.is_inference():
            raise ValueError("expected detached KT state")
        storage = t.untyped_storage()
        lo = storage.data_ptr()
        spans.append((lo, lo + storage.nbytes()))
        return pin

    weights, adam = state["model"], state["adam"]
    params, template = dict(model.named_parameters()), model.state_dict()
    _keys(weights, template)
    _keys(adam, params)
    tensors = {k: bind(weights[k], t.shape) for k, t in template.items()}
    moments = {}
    for k, p in params.items():
        row = adam[k]
        _keys(row, ("step", "exp_avg", "exp_avg_sq"))
        moments[k] = {f: bind(t, () if f == "step" else p.shape) for f, t in row.items()}
        if row["step"].item() != step or (row["exp_avg_sq"] < 0).any():
            raise ValueError("inconsistent KT optimizer progress")
    if loading:
        for t in template.values():
            bind(t, t.shape)
    spans.sort()
    if any(end > start for (_, end), (start, _) in zip(spans, spans[1:])):
        raise ValueError("shared KT checkpoint storage")
    pin = digest(["kt-state-v1", scope, kt_sampler.BATCH, kt_sampler.WINDOW,
                  model.tokens, model.rate_hz, layout, groups, tensors, moments])
    return pin, opt


def _live(model, opt, scope):
    from tools.f3_outcomes.session_state import _snapshot

    state = _snapshot(model, opt, scope["step"]) | scope
    return state, _verify(state, model, scope)[0]


def capture(model, opt, completed, *, role, study_sha256, roster_sha256):
    """Return detached state and a digest for independent custody."""
    scope = _scope(role, study_sha256, roster_sha256, completed)
    state, pin = _live(model, opt, scope)
    return deepcopy(state), pin


def restore(state, *, new_model, expected_step, expected_sha256, role, study_sha256, roster_sha256):
    """Return a separate training model and AdamW after verifying installed state."""
    import torch

    scope = _scope(role, study_sha256, roster_sha256, expected_step)
    if type(expected_sha256) is not str or not re.fullmatch("[0-9a-f]{64}", expected_sha256):
        raise ValueError("invalid KT checkpoint digest")
    with torch.random.fork_rng(devices=[]):
        model = new_model().train()
    pin, opt = _verify(state, model, scope, loading=True)
    if pin != expected_sha256:
        raise ValueError("KT checkpoint digest mismatch")
    model.load_state_dict(state["model"], strict=True)
    for name, p in model.named_parameters():
        opt.state[p] = {k: t.clone() for k, t in state["adam"][name].items()}
    if _live(model, opt, scope)[1] != expected_sha256:
        raise ValueError("KT restore mismatch")
    return model, opt
