"""Private generated CPU bridge from fit.Result and adapt.adapt to infer.scores.

An independent observer must retain Evidence at selection time and supply its
release._digest(["ubm-selected-v1", evidence]) separately. Record the actual
validation typed CERs, winning epoch and decoder digest, then the exact U2
prefix scope, completed epoch/step counts and final digest if applicable.
Decoder digest format is in _snapshot. Scopes bind inventory, role, arm,
target and budget. Never derive trusted evidence from an inference request.

The caller authenticates code, fixed inventory, earlier role releases, run
completion and independent starts from the same selected source, and keeps
inputs immutable. Digests cannot establish execution or authorize test access.
Feature and logit receipts remain independent and mandatory in infer.scores.
"""
from dataclasses import dataclass
from hashlib import sha256
import math

import torch

from . import adapt, decoder, fit, infer, readout, release, study
from .study import check


@dataclass(frozen=True, repr=False)
class Evidence:
    train_scope: str
    val_scope: str
    typed_cer: tuple[float, ...]
    best_epoch: int
    best_sha256: str
    prefix_scope: str | None = None
    adapt_epochs: int | None = None
    adapt_steps: int | None = None
    adapted_sha256: str | None = None


def _selection(result, evidence, cfg, n):
    # Replay validation arithmetic only. The unsmoothed best selects weights.
    oc, tc = cfg["optim"], cfg["train"]
    check(type(result) is fit.Result and type(evidence.typed_cer) is tuple
          and all(type(v) is int for v in (result.epochs, result.steps, result.best_epoch,
                                          result.lr_reductions, evidence.best_epoch))
          and 0 < result.epochs == len(evidence.typed_cer) <= oc["epochs"]
          and result.steps == result.epochs * math.ceil(n / cfg["data"]["batch_size"]))
    trend = fit.sdk.plateau_init_state()
    best, winner = math.inf, -1
    for epoch, metric in enumerate(evidence.typed_cer):
        check(type(metric) is float and math.isfinite(metric) and metric >= 0)
        if metric < best - 1e-4:
            best, winner = metric, epoch
        stop = fit.sdk.plateau_update(trend, metric, oc, tc)["stop"]
        check(not stop or epoch + 1 == result.epochs)
    check(type(result.stop_reason) is str and (stop or result.epochs == oc["epochs"])
          and result.stop_reason == ("early_stop" if stop else "epochs_done")
          and result.lr_reductions == trend["lr_reductions"]
          and type(result.best) is float and result.best == best
          and result.best_epoch == winner == evidence.best_epoch)


def _mapping(actual, expected):
    check(type(actual) is dict and actual == expected and all(type(i) is int for i in actual.values()))


def _snapshot(model, clean, mapping, expected, *, unchanged=False):
    """Copy only named CPU parameters into a fresh pinned SDK architecture."""
    check(type(model) is decoder.SentenceContextDecoder and type(model.cfg) is decoder.SentenceModelConfig
          and release._digest(model.cfg) == release._digest(clean.cfg)
          and type(expected) is str and not list(model.buffers()))
    layout = dict(clean.named_modules())
    modules = dict(model.named_modules())
    check(modules.keys() == layout.keys())
    for name, m in modules.items():
        ref = layout[name]
        check(type(m) is type(ref) and not m.training and "forward" not in vars(m)
              and not m._forward_hooks and not m._forward_pre_hooks)
        # Public module settings include padding, stride, dropout and head count.
        check({k: v for k, v in vars(m).items() if not k.startswith("_")} ==
              {k: v for k, v in vars(ref).items() if not k.startswith("_")})
    params = dict(model.named_parameters())
    template = clean.state_dict()
    check(params.keys() == template.keys())
    hashes = {}
    for name, p in params.items():
        check(type(p) is torch.nn.Parameter and p.device.type == "cpu" and p.dtype == torch.float32
              and p.layout == torch.strided and p.shape == template[name].shape and torch.isfinite(p).all())
        check(not unchanged or torch.equal(p, template[name]))
        template[name].copy_(p.detach())
        raw = template[name].numpy().astype("<f4", copy=False)
        hashes[name] = [tuple(p.shape), sha256(raw.tobytes(order="C")).hexdigest()]
    check(release._digest(["ubm-decoder-v1", clean.cfg, mapping, hashes]) == expected)
    return clean


def scores(inventory, arm, *, result, evidence, expected_sha256, inputs, reader, logit_refs,
           expected_logits, target=None, k=None, adapted=None):
    """U1 uses result alone. U2 also requires the returned (model, map) pair, even at k=0."""
    check(type(inventory) is release.Inventory and type(evidence) is Evidence
          and type(expected_sha256) is str and type(arm) is str
          and (target is None or type(target) is str))
    check(release._digest(["ubm-selected-v1", evidence]) == expected_sha256)
    check(torch.get_default_device().type == "cpu" and torch.get_default_dtype() == torch.float32)
    train = inventory.fit("train", arm, target=target)
    val = inventory.fit("val", arm, target=target)
    check((train.scope, val.scope) == (evidence.train_scope, evidence.val_scope))
    cfg = fit._recipe()
    _selection(result, evidence, cfg, len(train.items))
    mapping = readout._mapping(inventory, arm, target)
    source_map = {p: i for p, i in mapping.items() if p != target}
    _mapping(result.subject_map, source_map)
    ubm = arm.startswith("ubm")
    settings = decoder.SentenceModelConfig.from_dict({
        **cfg["model"], "n_subjects": len(source_map),
        **(dict(n_channels=2 * study.WIDTH, window_samples=2, time_bins=2) if ubm else {}),
    })
    with torch.random.fork_rng(devices=[]):
        clean = decoder.SentenceContextDecoder(settings).eval()
        model = _snapshot(result.model, clean, source_map, evidence.best_sha256)
        if target is None:
            check(result.source is None and k is None and adapted is None and evidence.prefix_scope is None
                  and evidence.adapt_epochs is evidence.adapt_steps is evidence.adapted_sha256 is None)
        else:
            src = result.source
            check(type(src) is adapt.Source and src.model is result.model
                  and (src.train_scope, src.val_scope) == (train.scope, val.scope))
            _mapping(src.subject_map, source_map)
            role = inventory.fit("target_train", arm, target=target, k=k)
            check(role.scope == evidence.prefix_scope and len(role.items) == k
                  and type(evidence.adapt_epochs) is type(evidence.adapt_steps) is int
                  and evidence.adapt_epochs == (10 if k else 0)
                  and evidence.adapt_steps == 10 * math.ceil(k / cfg["data"]["batch_size"])
                  and type(adapted) is tuple and len(adapted) == 2)
            _mapping(adapted[1], mapping)
            extended = adapt._extend(model, cfg, ubm).eval()
            model = _snapshot(adapted[0], extended, mapping, evidence.adapted_sha256, unchanged=k == 0)
            check(torch.equal(model.subj_w[:-1], clean.subj_w)
                  and torch.equal(model.subj_b[:-1], clean.subj_b))
    return infer.scores(inventory, arm, target=target, k=k, model=model, subject_map=mapping,
                        inputs=inputs, reader=reader, logit_refs=logit_refs, expected_logits=expected_logits)
