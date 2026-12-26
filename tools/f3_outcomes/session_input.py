"""P15-67 section 3, source model only. No trainer, data reader or execution grant.

Seed Torch with 0, build the unmodified P11-01 generic CRT with admitted
generic moments, then wrap it in SessionCRT(crt, emgdec=E). Pass the sampler's
x, session_index and zero-based step together. The caller owns roster and
moment authentication, CTC feasibility and the frozen training loop, including
lr_at on the 150000-step horizon, clipping, finite checks and the 30000 stop.
"""

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


class SessionInput(nn.Module):
    """One dense electrode transform per recording, shared over time and bands."""

    def __init__(self, *, device=None):
        super().__init__()
        eye = torch.eye(32, dtype=torch.float32, device=device)
        self.weight = nn.Parameter(eye.repeat(1036, 1, 1))
        self.bias = nn.Parameter(eye.new_zeros(1036, 32))
        self.before = nn.Dropout(0.1)
        self.after = nn.Dropout(0.1)

    def forward(self, x, session_index):
        if (x.ndim != 4 or x.shape[2:] != (32, 12) or not x.numel()
                or x.dtype != torch.float32 or x.device != self.weight.device):
            raise ValueError("expected float32 batch, time, 32 electrodes, 12 bands")
        if (not isinstance(session_index, torch.Tensor) or session_index.dtype != torch.long
                or session_index.shape != (len(x),) or session_index.device != x.device
                or not ((session_index >= 0) & (session_index < len(self.weight))).all()):
            raise ValueError("invalid session indices")
        w = self.weight.index_select(0, session_index)
        b = self.bias.index_select(0, session_index)
        # Each column is one (frame, band) vector in original electrode order.
        columns = self.before(x).transpose(1, 2).flatten(2)
        y = torch.bmm(w, columns) + b.unsqueeze(-1)
        y = y.view(len(x), 32, x.size(1), 12).transpose(1, 2).contiguous()
        return self.after(F.softsign(y))


class SessionCRT(nn.Module):
    def __init__(self, crt, *, emgdec):
        super().__init__()
        if (type(crt) is not emgdec.CRT or crt.cfg != emgdec.ModelCfg()
                or any(p.dtype != torch.float32 or not p.requires_grad for p in crt.parameters())):
            raise ValueError("expected trainable float32 generic CRT")
        self.crt = crt
        self.session = SessionInput(device=crt.mean.device)
        self._augment = emgdec.augment
        self._aug = emgdec.AugCfg()
        self.train(crt.training)

    def forward(self, x, session_index, *, step=None):
        if (not isinstance(x, torch.Tensor) or x.ndim != 4 or x.shape[2:] != (32, 12)
                or not x.numel() or x.dtype not in (torch.float16, torch.float32)):
            raise ValueError("expected P11-01 windows")
        x = self.crt.normalise(x)
        if self.training:
            if type(step) not in (int, np.int64) or not 0 <= step < 30_000:
                raise ValueError("expected registered source step")
            # P11-01 train_stage: seed * 1_000_003 + step, source seed 0.
            torch.manual_seed(int(step))
            gen = torch.Generator().manual_seed(int(step))
            x = self._augment(x, self._aug, gen)
        return self.crt(self.session(x, session_index), normalised=True)


def make_optim(model: SessionCRT):
    """Frozen P11-01 AdamW groups with the stacked bias explicitly exempt."""
    decay, no_decay = [], []
    for name, p in model.named_parameters():
        exempt = p is model.session.bias or p.ndim < 2 or "norm" in name
        (no_decay if exempt else decay).append(p)
    return torch.optim.AdamW([{"params": decay, "weight_decay": 0.01},
                              {"params": no_decay, "weight_decay": 0.0}], lr=0.001)
