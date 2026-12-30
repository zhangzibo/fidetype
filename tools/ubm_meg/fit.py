"""In-memory full-r1 CPU reference for one draft P19-10 arm. No runner or persistence.

Give fit() two independently receipted batches of SDK rows and FeatureRefs.
Use decoder.U2SourceSentences' byte layout for both studies, including raw
jitter support. Omit target for U1. For U2, authenticate the resulting Source
as a unit before adaptation. Sizing, admission and the study clock are external.
"""
from collections.abc import Callable, Sequence
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha1, sha256
import json
import math
import random

import numpy as np
import torch

from fidetype.decoders import train_sentence as sdk
from . import adapt, decoder, release
from .study import check


@dataclass(frozen=True, repr=False)
class Inputs:
    segments: Sequence
    features: Sequence[release.FeatureRef]
    expected: release.Receipt
    signal: Callable | None = None
    pooled: Callable | None = None


@dataclass(frozen=True, repr=False)
class Result:
    model: decoder.SentenceContextDecoder
    subject_map: dict[str, int]
    source: adapt.Source | None
    stop_reason: str
    epochs: int
    steps: int
    best_epoch: int
    best: float
    lr_reductions: int


@dataclass(frozen=True, slots=True, repr=False)
class Trace:
    arm: str
    train_scope: str
    val_scope: str
    typed_cer: tuple[float, ...]
    best_epoch: int
    best_sha256: str
    stop_reason: str
    steps: int


def _trace(result, arm, train, val, history, cfg):
    check(0 < result.epochs == len(history) <= cfg["optim"]["epochs"]
          and (result.stop_reason == "early_stop" or
               result.stop_reason == "epochs_done" and result.epochs == cfg["optim"]["epochs"])
          and result.steps == result.epochs * math.ceil(len(train) / cfg["data"]["batch_size"])
          and 0 <= result.best_epoch < result.epochs and history[result.best_epoch] == result.best)
    # Same private decoder identity as selected._snapshot, after best-weight restoration.
    hashes = {name: [tuple(p.shape), sha256(p.detach().numpy().astype("<f4", copy=False).tobytes()).hexdigest()]
              for name, p in result.model.named_parameters()}
    pin = release._digest(["ubm-decoder-v1", result.model.cfg, result.subject_map, hashes])
    return Trace(arm, train.scope, val.scope, tuple(history), result.best_epoch, pin,
                 result.stop_reason, result.steps)


def _recipe():
    raw = decoder._FULL_R1.read_bytes().replace(b"\r\n", b"\n")
    check(sha1(b"blob %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest()
          == "0374cd22f1b15e48e3ee74b0a4930d0de609af75")
    return json.loads(raw)


class _Pooled(decoder.U2SourceSentences):
    """Use the reviewed raw and pooled receipt checks on the 19-person U1 roster."""

    def __init__(self, inventory, role, arm, inputs):
        check(role in ("train", "val"))
        decoder._check_inputs(arm, inputs.signal, inputs.pooled)
        train = inventory.fit("train", arm)
        requested = train if role == "train" else inventory.fit("val", arm)
        people = sorted({x.person for x in train.items})
        check(len(people) == 19 and all(x.person in people and x.trial.split == role for x in requested.items))
        data = requested.open(inputs.segments, inputs.features, expected=inputs.expected)
        self.scope, self._refs = requested.scope, data.features
        # Same shared SDK setup as U1, with the verified accessors inherited above.
        decoder._Sentences.__init__(self, data.items, people, role, data.segments, arm, inputs.signal, inputs.pooled)


def _datasets(inventory, arm, target, train, val):
    check(type(inventory) is release.Inventory)
    datasets = []
    for role, inputs in (("train", train), ("val", val)):
        check(type(inputs) is Inputs and inputs.segments is not None and inputs.features is not None)
        if target is None:
            ds = _Pooled(inventory, role, arm, inputs)
        else:
            ds = decoder.U2SourceSentences(inventory, role, arm=arm, target=target, **vars(inputs))
        check(len(ds) and target not in ds.subject_map)
        datasets.append(ds)
    tr, va = datasets
    check(tr.model_config == va.model_config and tr.subject_map == va.subject_map)
    return tr, va


def _train(train, val, cfg, *, history=None):
    """Fresh synchronous train_sentence._train loop (4dd073b9), CPU float32."""
    oc, tc = cfg["optim"], cfg["train"]
    device = torch.device("cpu")
    model = decoder.SentenceContextDecoder(train.model_config).train()
    opt = torch.optim.AdamW(model.parameters(), lr=oc["lr"], betas=tuple(oc["betas"]),
                            weight_decay=oc["weight_decay"])
    sampler = sdk.BucketBatchSampler(train.lengths(), cfg["data"]["batch_size"], seed=tc["seed"])
    trend = sdk.plateau_init_state()
    sched = torch.optim.lr_scheduler.LambdaLR(opt, sdk.plateau_lr_lambda(oc["warmup_steps"], trend))
    timer = sdk.ActiveTimer(max_gap_s=sdk.SUSPEND_GAP_S)
    best, best_epoch, weights = math.inf, -1, None
    epochs = steps = 0
    reason = "epochs_done"
    for ep in range(oc["epochs"]):
        train.set_epoch(ep)
        sampler.set_epoch(ep)
        loader = sdk.DataLoader(train, batch_sampler=sampler, collate_fn=decoder.collate_sentences,
                                num_workers=0, generator=torch.Generator().manual_seed(tc["seed"] * 100003 + ep))
        for batch in loader:
            out = model(*sdk.to_device(batch, device))
            loss = model.loss(out, batch["key_labels"])["loss"]
            check(torch.isfinite(loss))
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), oc["grad_clip"], error_if_nonfinite=True)
            opt.step()
            sched.step()
            steps += 1
            timer.tick()
            if timer.exceeded(tc["max_minutes"]):
                reason = "max_minutes"
                break
        if reason == "max_minutes":
            break
        epochs += 1
        # The unsmoothed participant mean selects the model. Only the trend
        # controls LR and stopping. LambdaLR sees reductions on the next step.
        scores = sdk.evaluate(model, val, cfg, device, False)
        metric = scores[tc["early_stop_metric"]]
        check(math.isfinite(metric) and metric >= 0)
        if metric < best - 1e-4:
            best, best_epoch, weights = metric, ep, deepcopy(model.state_dict())
        update = sdk.plateau_update(trend, metric, oc, tc)
        timer.tick()
        if history is not None:
            check(type(metric) is float and type(scores.get("n")) is int and scores["n"] == len(val))
            history.append(metric)
        if update["stop"]:
            reason = "early_stop"
            break

    if weights is not None:
        model.load_state_dict(weights)
    model.zero_grad(set_to_none=True)
    check(all(torch.isfinite(p).all() for p in model.parameters()))
    return model.eval(), reason, epochs, steps, best_epoch, best, trend["lr_reductions"]


def fit(inventory: release.Inventory, *, arm, train: Inputs, val: Inputs, target=None,
        observe: Callable[[Trace], None] | None = None):
    """Fit a new model. A time stop is incomplete and never produces an adaptation source.

    Epochs are completed epochs, best_epoch is zero-based. As in the SDK, a
    cap before any evaluation leaves the current model and best_epoch = -1.

    observe(trace) runs once after a complete fit, outside the timed loop.
    A cap or interrupted fit publishes nothing. Observer errors propagate.
    Independently retain the trace for selected.Evidence, adding U2 adaptation
    evidence separately. A trace alone proves neither custody nor authorization.
    """
    check(observe is None or (callable(observe) and type(arm) is str))
    check(torch.get_default_device().type == "cpu" and torch.get_default_dtype() == torch.float32)
    cfg = _recipe()
    tr, va = _datasets(inventory, arm, target, train, val)
    py_state, np_state = random.getstate(), np.random.get_state()
    try:
        # A caller's CPU autocast policy must not change this float32 reference.
        with torch.random.fork_rng(devices=[]), torch.autocast("cpu", enabled=False):
            seed = cfg["train"]["seed"]
            random.seed(seed)
            np.random.seed(seed)
            torch.random.default_generator.manual_seed(seed)
            history = [] if observe is not None else None
            model, reason, *stats = _train(tr, va, cfg, history=history)
            source = None
            if target is not None and reason != "max_minutes":
                source = adapt.Source(model, tr.subject_map.copy(), tr.scope, va.scope)
            result = Result(model, tr.subject_map.copy(), source, reason, *stats)
            if observe is not None and reason != "max_minutes":
                observe(_trace(result, arm, tr, va, history, cfg))
            return result
    finally:
        random.setstate(py_state)
        np.random.set_state(np_state)
