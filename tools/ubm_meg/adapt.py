"""Draft U2 decoder adaptation only. No loader, source fit or scoring.

The caller authenticates Source as a unit, including its SDK row map and both
Inventory.fit scopes. The Inventory supplies the independently pinned folds.
For k > 0 provide only the target_train(k) release and its independent receipt.
FeatureRef pins C-order bytes per item: unaugmented float32 raw windows or
the fixed float16 pooled_keys array, including for the respective timing arms.
"""
from dataclasses import dataclass, replace
from hashlib import sha1
import json

import numpy as np
import torch

from fidetype.decoders.dataset import BucketBatchSampler
from . import decoder, release, study
from .study import check


@dataclass(frozen=True, repr=False)
class Source:
    model: decoder.SentenceContextDecoder
    subject_map: dict[str, int]
    train_scope: str
    val_scope: str


def _extend(source, cfg, ubm):
    expected = decoder.SentenceModelConfig.from_dict({
        **cfg["model"], "n_subjects": 18,
        **(dict(n_channels=2 * study.WIDTH, window_samples=2, time_bins=2) if ubm else {}),
    })
    check(type(source) is decoder.SentenceContextDecoder and source.cfg == expected)
    # Construct afresh so no gradients, hooks, optimizer state or RNG history carry over.
    model = decoder.SentenceContextDecoder(replace(expected, n_subjects=19))
    state = source.state_dict()
    layout = model.state_dict()
    check(state.keys() == layout.keys())
    for name, value in state.items():
        template = layout[name]
        affine = name in ("subj_w", "subj_b")
        check(value.device.type == "cpu" and value.dtype == template.dtype
              and value.shape == (template[:-1] if affine else template).shape
              and torch.isfinite(value).all())
        if affine:
            # The SDK initializes every new row to identity and zero bias.
            state[name] = torch.cat((value, template[-1:]))
    model.load_state_dict(state, strict=True)
    return model


def _prefix(data, arm, signal, pooled):
    ubm, timing = arm.startswith("ubm"), arm.endswith("timing")
    check(callable(signal) if arm == "raw" else signal is None)
    check(callable(pooled) if ubm else pooled is None)
    rows = []
    for i, (item, seg, ref) in enumerate(zip(data.items, data.segments, data.features, strict=True)):
        if ubm:
            features = pooled(item, timing=timing)
            check(isinstance(features, np.ndarray) and features.dtype == np.float16
                  and features.shape == (len(seg.key_abs), 4 * study.WIDTH) and np.isfinite(features).all())
            features = features.copy(order="C")
            ref.verify(features)
            x, _ = study.decoder_input(features)
        else:
            x = study.raw_windows(item, timing=timing, signal=None if timing else signal(item.block))
            ref.verify(x)
        rows.append(dict(x=torch.from_numpy(x), key_label=torch.tensor(seg.key_labels, dtype=torch.long),
                         key_time=torch.tensor((np.asarray(seg.key_abs) - seg.start) / 100, dtype=torch.float64),
                         subject=18, subject_id=seg.subject, participant=seg.participant,
                         target_text=seg.target_text, typed_text=seg.typed_text, index=i))
    return rows


def _fit(model, source, rows, cfg):
    settings = cfg["optim"]
    sampler = BucketBatchSampler([len(r["x"]) for r in rows], cfg["data"]["batch_size"],
                                 seed=cfg["train"]["seed"])
    opt = torch.optim.AdamW(model.parameters(), lr=3e-5, betas=tuple(settings["betas"]),
                            weight_decay=settings["weight_decay"])
    model.train()
    for epoch in range(10):
        sampler.set_epoch(epoch)
        for indices in sampler:
            b = decoder.collate_sentences([rows[i] for i in indices])
            opt.zero_grad(set_to_none=True)
            out = model(b["x"], b["key_mask"], b["subjects"], b["key_times"])
            loss = model.loss(out, b["key_labels"])["loss"]
            check(torch.isfinite(loss))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), settings["grad_clip"], error_if_nonfinite=True)
            opt.step()
            # Target-only indexing gives zero source gradients, but AdamW still decays them.
            with torch.no_grad():
                model.subj_w[:-1].copy_(source.subj_w)
                model.subj_b[:-1].copy_(source.subj_b)
    model.zero_grad(set_to_none=True)
    check(all(torch.isfinite(p).all() for p in model.parameters()))


def adapt(source: Source, inventory: release.Inventory, *, target, arm, k,
          segments=None, features=None, expected=None, signal=None, pooled=None):
    """Return an independent CPU decoder in eval mode and its extended SDK subject_map.

    signal(block) and pooled(item, timing=...) follow decoder.py. Zero budget
    requires no target payload. This routine never requests a scoring role.
    """
    check(type(source) is Source and type(inventory) is release.Inventory and target is not None)
    role = inventory.fit("target_train", arm, target=target, k=k)
    train = inventory.fit("train", arm, target=target)
    val = inventory.fit("val", arm, target=target)
    check((source.train_scope, source.val_scope) == (train.scope, val.scope))
    people = sorted({x.person for x in train.items})
    check(len(people) == 18 and target not in people and all(x.person in people for x in val.items))
    mapping = {person: i for i, person in enumerate(people)}
    check(source.subject_map == mapping and all(type(v) is int for v in source.subject_map.values()))
    check(len(role.items) == k and all(x.person == target and x.trial.split == "train" for x in role.items))

    raw = decoder._FULL_R1.read_bytes().replace(b"\r\n", b"\n")
    check(sha1(b"blob %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest()
          == "0374cd22f1b15e48e3ee74b0a4930d0de609af75")
    cfg = json.loads(raw)
    with torch.random.fork_rng(devices=[]):
        model = _extend(source.model, cfg, arm.startswith("ubm"))
        if k:
            check(segments is not None and features is not None)
            data = role.open(segments, features, expected=expected)
            rows = _prefix(data, arm, signal, pooled)
            torch.random.default_generator.manual_seed(cfg["train"]["seed"])
            _fit(model, source.model, rows, cfg)
    return model.eval(), {**mapping, target: 18}
