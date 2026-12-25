"""Draft U1 and U2 source datasets. Bind one role in memory without scanning a cache.

Pass KeySentences.segments and either signal(block) for raw or
pooled(item, timing=...) returning the corresponding study.pooled_keys array.
U1 retains caller-side verification. U2 requires an independent role receipt.
Raw timing accepts neither source. No loaders, fitting, scoring or U2 adaptation.
"""

from copy import copy
from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from fidetype.benchmark.timing_only import noise_samples
from fidetype.decoders.sentence_context import (
    KeyAugmentConfig, KeySentences, SentenceContextDecoder, SentenceModelConfig, collate_sentences,
    cut_windows,
)

from . import release, study
from .study import check

_FULL_R1 = (Path(__file__).resolve().parents[2] / "experiments" /
            "2026-11-09-m1-15-sentence-context" / "config-full-r1.json")


class _NoiseBlock:
    """Serve only the contiguous slice requested by the SDK after key jitter."""

    def __init__(self, item):
        self.ordinal = item.ordinal
        self.shape = (study.CHANNELS, item.block.n_times)

    def __getitem__(self, index):
        channels, times = index
        check(channels == slice(None) and times.step is None)
        return noise_samples(self.ordinal, times.start, times.stop, self.shape[0], seed=0).T


def _check_inputs(arm, signal, pooled):
    check(arm in ("raw", "raw_timing", "ubm", "ubm_timing"))
    check(callable(signal) if arm == "raw" else signal is None)
    check(callable(pooled) if arm.startswith("ubm") else pooled is None)


class _Sentences(KeySentences):
    """Use the manifest order for the sampler, returned indices and SDK augmentation RNG."""

    def __init__(self, items, people, role, segments, arm, signal, pooled):
        self.ubm = arm in ("ubm", "ubm_timing")
        self.timing = arm in ("raw_timing", "ubm_timing")
        self.items, self.segments = items, segments
        self.subject_map = {p: i for i, p in enumerate(people)}

        cfg = json.loads(_FULL_R1.read_bytes())
        self.model_config = SentenceModelConfig.from_dict({
            **cfg["model"], "n_subjects": len(people),
            **(dict(n_channels=2 * study.WIDTH, window_samples=2, time_bins=2) if self.ubm else {}),
        })
        self.window_s = tuple(cfg["data"]["window_s"])
        self.seed, self.epoch = cfg["train"]["seed"], 0
        self.augment = None
        if role == "train" and not self.ubm:
            self.augment = KeyAugmentConfig.from_dict(cfg["data"]["augment"])
        self._signal, self._pooled = signal, pooled
        for item, seg in zip(self.items, self.segments, strict=True):
            check(item.trial.split == role and item.person in self.subject_map)
            check(len(seg.key_labels) == len(seg.key_abs) > 0)
            check(all(type(k) is int and 0 <= k < self.model_config.n_classes for k in seg.key_labels))

    def _block(self, item):
        if self.timing:
            return _NoiseBlock(item)
        x = self._signal(item.block)
        check(x.shape == (study.CHANNELS, item.block.n_times))
        check(x.dtype in (np.float16, np.float32))
        return x

    def window_samples(self, sfreq=100.0):
        return 2 if self.ubm else super().window_samples(sfreq)

    def _raw(self, i):
        return super().__getitem__(i)

    def _features(self, i):
        return self._pooled(self.items[i], timing=self.timing)

    def __getitem__(self, i):
        if not self.ubm:
            row = self._raw(i)
            check(torch.isfinite(row["x"]).all())
            return row
        seg = self.segments[i]
        x, _ = study.decoder_input(self._features(i))
        check(len(x) == len(seg.key_abs))
        return dict(x=torch.from_numpy(x), key_label=torch.tensor(seg.key_labels, dtype=torch.long),
                    key_time=torch.tensor((np.asarray(seg.key_abs) - seg.start) / 100, dtype=torch.float64),
                    subject=self.subject_map[seg.participant], subject_id=seg.subject,
                    participant=seg.participant, target_text=seg.target_text, typed_text=seg.typed_text,
                    index=i)


class U1Sentences(_Sentences):
    def __init__(self, fold, role, segments, arm, *, signal=None, pooled=None):
        check(not fold.target_train and role in ("train", "val", "test"))
        _check_inputs(arm, signal, pooled)
        items = getattr(fold, role)
        order = study.bind_role(items, segments)
        people = sorted({item.person for item in fold.train})
        check(len(people) == 19)
        super().__init__(items, people, role, tuple(segments[i] for i in order), arm, signal, pooled)
        if not self.ubm:
            by_block = {x.block.npz: x for x in items}
            self.base = SimpleNamespace(_array=lambda name: self._block(by_block[name]),
                                        _sfreq=dict.fromkeys(by_block, 100.0))


class U2SourceSentences(_Sentences):
    """Only the requested held-out fold's source train or source val release.

    Pin C-order bytes per item via FeatureRef, also for timing controls. UBM
    uses float16 pooled_keys. Raw uses float32 key windows with recording-edge
    repetition, before augmentation: [-22, 32) train (all possible jitter),
    [-20, 30) val. An unjittered 50-sample pin cannot admit source training.
    Pass the train and val scopes and training subject_map to adapt.Source.
    """

    def __init__(self, inventory, role, segments, arm, *, target, features, expected, signal=None, pooled=None):
        check(type(inventory) is release.Inventory and target is not None and role in ("train", "val"))
        _check_inputs(arm, signal, pooled)
        check(segments is not None and features is not None)
        train = inventory.fit("train", arm, target=target)
        requested = train if role == "train" else inventory.fit("val", arm, target=target)
        people = sorted({item.person for item in train.items})
        check(len(people) == 18 and target not in people)
        check(all(x.person in people and x.trial.split == role for x in requested.items))
        data = requested.open(segments, features, expected=expected)
        self.scope, self._refs = requested.scope, data.features
        super().__init__(data.items, people, role, data.segments, arm, signal, pooled)

    def _features(self, i):
        x = super()._features(i)
        check(isinstance(x, np.ndarray) and x.dtype == np.float16
              and x.shape == (len(self.segments[i].key_abs), 4 * study.WIDTH))
        x = x.copy(order="C")
        self._refs[i].verify(x)
        check(np.isfinite(x).all())
        return x

    def _raw(self, i):
        # Freeze the SDK's contiguous read before verification. Use a local
        # sample origin so the SDK never refetches from a mutable callback.
        seg = self.segments[i]
        block = self._block(self.items[i])
        jitter = study.TRAIN_JITTER if self.augment else 0
        check(self.window_s == (-.2, .3) and (not self.augment or round(self.augment.key_jitter_s * 100) == jitter))
        left, right = study.RAW_BEGIN - jitter, study.RAW_END + jitter
        lo = max(0, min(seg.key_abs) + left)
        hi = min(block.shape[1], max(seg.key_abs) + right)
        part = np.array(block[:, lo:hi], dtype=np.float32, copy=True)
        keys = tuple(k - lo for k in seg.key_abs)
        context = cut_windows(part, np.asarray(keys), left, right - left)
        self._refs[i].verify(context)
        check(np.isfinite(context).all())
        view = copy(self)
        view.base = SimpleNamespace(_array=lambda _: part, _sfreq={seg.npz: 100.0})
        view.segments = {i: replace(seg, key_abs=keys, start=seg.start - lo)}
        return KeySentences.__getitem__(view, i)


def batch_forward(dataset: _Sentences, indices, model: SentenceContextDecoder):
    """Run the SDK's two heads. Use key_mask to exclude undefined padded logits."""
    check(model.cfg == dataset.model_config)
    rows = [dataset[i] for i in indices]
    check(rows)
    batch = collate_sentences(rows)
    output = model(batch["x"], batch["key_mask"], batch["subjects"], batch["key_times"])
    return batch, output
