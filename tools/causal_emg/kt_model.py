"""Generated KT source model for kt-plan.md. No trainer or checkpoint I/O.

Inject trusted P11-01 CausalBlock (ed) and E1a TrunkCfg (e1) at 10cfa34a.
The caller verifies channel order, timing and training-only normalization.
Use model.eval().canonical(x) for packet and batch comparisons. Raw forward
keeps E1a arithmetic for transfer. Changing its input length can change CPU
rounding (1.90735e-6 on a generated two-frame prefix), beyond the 1e-6 gate.
Only the 68 tensors from e1.trunk_state(model.state_dict()) transfer.
"""
from dataclasses import asdict

from tools.e1_c2 import kt_labels, kt_transfer

TILE = 32


def build(*, ed, e1):
    """Create a seed-0 float32 CPU model without advancing the caller's RNG."""
    import torch
    from torch import nn

    if (torch.version.cuda or torch.version.hip or torch.get_default_device().type != "cpu"
            or torch.get_default_dtype() != torch.float32 or torch.is_inference_mode_enabled()):
        raise ValueError("expected float32 CPU initialization")
    cfg = e1.TrunkCfg()
    kt_transfer._layout(asdict(cfg))

    def checked(x):
        if x.dtype != torch.float32 or not torch.isfinite(x).all():
            raise ValueError("invalid KT features or activations")
        return x

    def before_norm(h):
        # A finite LayerNorm output can hide overflow in float32 variance.
        # With |h| <= 1e16, even 512 * (2e16)**2 is below float32 max.
        if checked(h).abs().amax() > 1e16:
            raise ValueError("unsafe KT normalization range")
        return h

    class KT(nn.Module):
        rate_hz = 100
        tokens = kt_labels.VOCAB

        def __init__(self):
            super().__init__()
            self.cfg = cfg
            self.stem = nn.Linear(32 * 12, cfg.d)
            self.blocks = nn.ModuleList(
                ed.CausalBlock(cfg.d, cfg.kernel, dilation, cfg.ff_mult, cfg.dropout, cfg.conv_impl)
                for dilation in cfg.dilations
            )
            self.out_norm = nn.LayerNorm(cfg.d)
            self.head = nn.Linear(cfg.d, cfg.vocab)

        @staticmethod
        def _validate(x):
            if (type(x) is not torch.Tensor or x.device.type != "cpu" or x.layout != torch.strided
                    or x.dtype != torch.float32 or x.is_nested or x.ndim != 4
                    or x.shape[2:] != (32, 12) or not x.numel() or torch.is_autocast_enabled("cpu")):
                raise ValueError("expected nonempty dense KT features")

        def forward(self, x):
            """Raw E1a path from normalized (batch, time, channel, band) features."""
            self._validate(x)
            h = self.stem(checked(x).flatten(2))
            for block in self.blocks:
                h = block(before_norm(h))
            return checked(torch.log_softmax(self.head(self.out_norm(before_norm(h))), dim=-1))

        @torch.no_grad()
        def canonical(self, x):
            """Score one run from frame zero through any available prefix.

            Recompute the partial tile immediately. Its right padding cannot
            affect real causal outputs. Never synthesize history at run start.
            """
            self._validate(x)
            if x.size(0) != 1 or any(m.training for m in self.modules()):
                raise ValueError("expected one KT run in evaluation mode")
            outputs = []
            for start in range(0, x.size(1), TILE):
                context = min(start, 120)
                stop = min(start + TILE, x.size(1))
                tile = x[:, start - context:stop].contiguous()
                padding = start + TILE - stop
                if padding:
                    tile = torch.nn.functional.pad(tile, (0, 0, 0, 0, 0, padding))
                outputs.append(self(tile)[:, context:context + stop - start])
            return torch.cat(outputs, dim=1)

    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(0)
        return KT()
