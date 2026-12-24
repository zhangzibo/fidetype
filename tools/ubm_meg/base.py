"""Offline Base MEG processor for a separately admitted CPU sizing pilot.

No encoder, recordings or network. Use the private folder in base-source.md.
Apply the resource override before NeuralSet builds either extractor.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path

REVISION = "821039809dcd3560e2524cf76dc14017cc3c4e32"
CONFIG_SHA256 = "e60b67f7346927e7e781cdba48a7d1071793f8095f23703b0cd9bbc25a21b8fb"
LIMITS = {"OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
          "HIP_VISIBLE_DEVICES": "-1", "CUDA_VISIBLE_DEVICES": "-1"}


def _tokenizer(config):
    # Processor.from_tokenizer binds the position extractor to the configured
    # signal extractor and ignores the saved copy under position_extractor.
    token = deepcopy(config["brain_model_config"]["tokenizers"]["meg"])
    extractor = token["extractor"]
    if (extractor["name"] != "MegExtractor" or extractor["event_types"] != "Meg"
            or extractor["frequency"] != 200 or extractor["mne_cpus"] not in (-1, 1)):
        raise ValueError("unexpected MEG configuration")
    extractor["mne_cpus"] = 1
    position = token["patchifiers"]["space"]["position_extractor"]
    position.pop("neuro", None)
    return token


def _read_config(folder):
    raw = (Path(folder) / "config.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != CONFIG_SHA256:
        raise ValueError("unexpected Base configuration")
    return json.loads(raw)


def load_meg_processor(folder):
    """Return the official processor with serial notch, filter and resample calls."""
    if any(os.environ.get(k) != v for k, v in LIMITS.items()):
        raise RuntimeError("require single-thread limits and both GPU masks before launch")
    config = _read_config(folder)
    import torch
    from neuraltrain.pretrain.encoder import upgrade_config
    from universal_brain.processor import Processor

    if torch.version.cuda or torch.version.hip or torch.get_num_threads() != 1:
        raise RuntimeError("require single-thread CPU PyTorch")
    processor = Processor.from_tokenizer(_tokenizer(upgrade_config(config)))
    if processor.neuro.mne_cpus != 1 or processor.positions is None:
        raise RuntimeError("MEG processor did not retain serial extraction and geometry")
    return processor
