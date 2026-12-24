"""Draft U1 only. Bind one released role in memory, without scanning a cache.

Pass KeySentences.segments and either signal(block) for raw or
pooled(item, timing=...) returning the corresponding study.pooled_keys array.
The caller authenticates the released role and feature provenance separately.
Raw timing accepts neither source. No loaders, fitting, scoring or U2 adaptation.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from fidetype.benchmark.timing_only import noise_samples
from fidetype.decoders.sentence_context import (
    KeyAugmentConfig, KeySentences, SentenceContextDecoder, SentenceModelConfig, collate_sentences,
)

from . import study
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


class U1Sentences(KeySentences):
    """Use the manifest order for the sampler, returned indices and SDK augmentation RNG."""

    def __init__(self, fold, role, segments, arm, *, signal=None, pooled=None):
        check(not fold.target_train and role in ("train", "val", "test"))
        check(arm in ("raw", "raw_timing", "ubm", "ubm_timing"))
        self.ubm = arm in ("ubm", "ubm_timing")
        self.timing = arm in ("raw_timing", "ubm_timing")
        check(callable(signal) if arm == "raw" else signal is None)
        check(callable(pooled) if self.ubm else pooled is None)
        self.items = getattr(fold, role)
        order = study.bind_role(self.items, segments)
        self.segments = tuple(segments[i] for i in order)
        people = sorted({item.person for item in fold.train})
        check(len(people) == 19)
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
        self._pooled = pooled
        for item, seg in zip(self.items, self.segments, strict=True):
            check(item.trial.split == role and item.person in self.subject_map)
            check(len(seg.key_labels) == len(seg.key_abs) > 0)
            check(all(type(k) is int and 0 <= k < self.model_config.n_classes for k in seg.key_labels))

        if not self.ubm:
            by_block = {item.block.npz: item for item in self.items}

            def array(name):
                item = by_block[name]
                if arm == "raw_timing":
                    return _NoiseBlock(item)
                x = signal(item.block)
                check(x.shape == (study.CHANNELS, item.block.n_times))
                check(x.dtype in (np.float16, np.float32))
                return x

            self.base = SimpleNamespace(_array=array, _sfreq=dict.fromkeys(by_block, 100.0))

    def window_samples(self, sfreq=100.0):
        return 2 if self.ubm else super().window_samples(sfreq)

    def __getitem__(self, i):
        if not self.ubm:
            row = super().__getitem__(i)
            check(torch.isfinite(row["x"]).all())
            return row
        seg = self.segments[i]
        x, _ = study.decoder_input(self._pooled(self.items[i], timing=self.timing))
        check(len(x) == len(seg.key_abs))
        return dict(x=torch.from_numpy(x), key_label=torch.tensor(seg.key_labels, dtype=torch.long),
                    key_time=torch.tensor((np.asarray(seg.key_abs) - seg.start) / 100, dtype=torch.float64),
                    subject=self.subject_map[seg.participant], subject_id=seg.subject,
                    participant=seg.participant, target_text=seg.target_text, typed_text=seg.typed_text,
                    index=i)


def batch_forward(dataset: U1Sentences, indices, model: SentenceContextDecoder):
    """Run the SDK's two heads. Use key_mask to exclude undefined padded logits."""
    check(model.cfg == dataset.model_config)
    rows = [dataset[i] for i in indices]
    check(rows)
    batch = collate_sentences(rows)
    output = model(batch["x"], batch["key_mask"], batch["subjects"], batch["key_times"])
    return batch, output
