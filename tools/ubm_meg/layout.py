"""Offline, weight-free MEG token layout fixture for the P19-10 draft."""

import os
from importlib.metadata import version

import numpy as np

from . import study
from .base import LIMITS


def _tokens(x, positions):
    """Leave tokenization, sequence packing/unpacking and wrapper flattening to the SDK."""
    if any(os.environ.get(k) != v for k, v in {**LIMITS, "HF_HUB_OFFLINE": "1"}.items()):
        raise RuntimeError("require offline mode, CPU masks and single-thread limits")
    if (version("torch"), version("universal-brain"), version("neuraltrain")) != (
            "2.16.0+cpu", "0.1.1", "0.5.0"):
        raise RuntimeError("unexpected layout dependencies")

    import torch

    if (torch.version.cuda or torch.version.hip or torch.get_num_threads() != 1
            or torch.get_num_interop_threads() != 1):
        raise RuntimeError("require single-thread CPU Torch")

    # Import Universal Brain first for its own optional-kernel compatibility.
    from universal_brain.checkpoints import on_device
    from neuralset.extractors import MegChannelPositions
    from neuraltrain.pretrain.encoder import PretrainedEncoder
    from neuraltrain.pretrain.model import PretrainedModule
    from neuraltrain.pretrain.patching import NonOverlapping
    from neuraltrain.pretrain.tokenizer import TokenizerModule

    class Markers(torch.nn.Module):
        def forward(self, x, **kwargs):
            # Project only the within-patch sample axis. Never rearrange tokens.
            return x[:, [0, 1, -1]].repeat(1, 256, 1, 1)

    class Tokenizer(TokenizerModule):
        def __init__(self):
            torch.nn.Module.__init__(self)  # omit all learned modules
            self.modality = "meg"
            self.patchifiers = {
                "space": NonOverlapping(dim=1, num_patches="all", num_sampled_patches=64,
                                        pos_embed=None, position_extractor=MegChannelPositions()),
                "time": NonOverlapping(dim=-1, patch_size=100, pos_embed=None),
            }
            self.feature_encoder = None
            self.input_proj = Markers()
            self.encoder_pos_embeds = torch.nn.ModuleDict()
            self.modality_embedding = False

    class Identity(torch.nn.Module):
        def forward(self, sequence, mask):
            return sequence

    class LayoutOnly(PretrainedModule):
        def __init__(self):
            from types import SimpleNamespace

            torch.nn.Module.__init__(self)
            self.tokenizers = torch.nn.ModuleDict({"meg": Tokenizer()})
            self.config = SimpleNamespace(tokenizers=self.tokenizers, tied_modalities=())
            self.register_tokens = None
            self.encoder = Identity()
            # on_device obtains its device from the first parameter.
            self.anchor = torch.nn.Parameter(torch.empty(0), requires_grad=False)

    wrapper = on_device(PretrainedEncoder(LayoutOnly(), modality="meg"), progress=False).eval()
    encode = study.frozen_encoder(wrapper, torch)
    return encode(x=x, channel_positions=positions).numpy()


def _verify(tokens, mag):
    # Independent oracle for all physical channels and all time slots.
    sensor, patch = np.divmod(np.arange(4896), 16)
    expected = np.stack((sensor + 1, patch + 1, 100 * patch + 99), axis=1)
    if tokens.shape != (1, 4896, 768) or not np.all(tokens[0].reshape(4896, 256, 3) == expected[:, None]):
        raise ValueError("unexpected MEG token order or shape")

    patches = list(range(15))
    features = study._pool(tokens, mag, patches)
    x, config = study.decoder_input(features)
    study.check(config == dict(n_channels=1536, window_samples=2, time_bins=2))
    study.check(features.dtype == np.float16 and x.dtype == np.float32 and x.shape == (15, 1536, 2))
    for coil, select in enumerate((mag, ~mag)):
        mean_sensor = (np.flatnonzero(select) + 1).mean()
        for offset in range(2):
            t = np.arange(15) + offset
            markers = np.stack((np.full(15, mean_sensor), t + 1, 100 * t + 99), axis=1)
            part = x[:, coil * 768:(coil + 1) * 768, offset]
            if not np.all(part.reshape(15, 256, 3) == markers[:, None]):
                raise ValueError("unexpected pooled MEG or decoder order")


def verify():
    """Check a single generated 200 Hz window. No weights, processor or recording."""
    mag = np.arange(306) % 3 == 0
    positions = np.zeros((1, 306, 8), dtype=np.float32)
    positions[0, :, 6:] = np.stack((mag, ~mag), axis=1)
    x = np.zeros((1, 306, 1600), dtype=np.float32)
    x[0, :, ::100] = np.arange(1, 307)[:, None]
    x[0, :, 1::100] = np.arange(1, 17)
    x[0, :, 99::100] = np.arange(99, 1600, 100)
    _verify(_tokens(x, positions), mag)
