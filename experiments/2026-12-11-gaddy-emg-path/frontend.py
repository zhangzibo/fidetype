"""F1c: the CPU front end of P19-09 (EMG feature frames -> phoneme CTC log-probs). Our own code (Apache-2.0).

Architecture (pre-registered in preregistration.md):

    112 features at 100 Hz (fidetype.data.gaddy_emg.emg_features, normalised per session)
      -> per-session affine 112 -> 112 (identity at start; the electrode-shift idea of Gaddy & Klein)
      -> linear 112 -> C, + mode embedding (silent / voiced), GELU
      -> conv k=5 stride 2 (50 Hz), GELU -> conv k=5 stride 2 (25 Hz), GELU
      -> 8 residual blocks: LayerNorm, conv k=5 with dilation 1, 2, 4, 8, 1, 2, 4, 8, GELU, dropout, conv 1x1
      -> LayerNorm, linear C -> 41 (blank, word boundary, 39 phonemes), log-softmax

No recurrence, so it is fast on a CPU. Receptive field: 121 output frames (4.8 s).
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

SYMBOLS = ["<blank>", " "] + list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLM")  # b2t25 SYMBOL_VOCAB
SYM_ID = {s: i for i, s in enumerate(SYMBOLS)}
N_CLASSES = len(SYMBOLS)  # 41
D_IN = 112
DILATIONS = (1, 2, 4, 8, 1, 2, 4, 8)


class Block(nn.Module):
    def __init__(self, c: int, dilation: int, drop: float) -> None:
        super().__init__()
        self.norm = nn.LayerNorm(c)
        self.conv = nn.Conv1d(c, c, 5, padding=2 * dilation, dilation=dilation)
        self.pw = nn.Conv1d(c, c, 1)
        self.drop = nn.Dropout(drop)

    def forward(self, x: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:  # x (B, C, T), mask (B, 1, T)
        y = self.norm(x.transpose(1, 2)).transpose(1, 2) * mask
        y = self.pw(self.drop(F.gelu(self.conv(y))))
        return (x + y) * mask


class FrontEnd(nn.Module):
    def __init__(self, sessions: list[str], c: int = 256, drop: float = 0.2) -> None:
        super().__init__()
        self.sessions = list(sessions)
        self.sess_index = {s: i for i, s in enumerate(self.sessions)}
        S = len(self.sessions)
        self.sess_w = nn.Parameter(torch.eye(D_IN).repeat(S, 1, 1))
        self.sess_b = nn.Parameter(torch.zeros(S, D_IN))
        self.inp = nn.Linear(D_IN, c)
        self.mode = nn.Embedding(2, c)
        self.down1 = nn.Conv1d(c, c, 5, stride=2, padding=2)
        self.down2 = nn.Conv1d(c, c, 5, stride=2, padding=2)
        self.blocks = nn.ModuleList(Block(c, d, drop) for d in DILATIONS)
        self.norm = nn.LayerNorm(c)
        self.out = nn.Linear(c, N_CLASSES)
        self.drop = nn.Dropout(drop)

    @staticmethod
    def out_len(n: torch.Tensor) -> torch.Tensor:
        n = (n + 4 - 5) // 2 + 1
        return (n + 4 - 5) // 2 + 1

    def forward(self, x: torch.Tensor, lens: torch.Tensor, sess: torch.Tensor, mode: torch.Tensor
                ) -> tuple[torch.Tensor, torch.Tensor]:
        """x (B, T, 112) at 100 Hz; sess, mode (B,) int. Returns log-probs (B, T', 41) at 25 Hz and T'."""
        x = torch.einsum("btd,bde->bte", x, self.sess_w[sess].transpose(1, 2)) + self.sess_b[sess][:, None, :]
        y = F.gelu(self.inp(x) + self.mode(mode)[:, None, :])
        y = self.drop(y).transpose(1, 2)
        y = F.gelu(self.down1(y))
        y = F.gelu(self.down2(y))
        ol = self.out_len(lens)
        mask = (torch.arange(y.shape[2])[None, :] < ol[:, None]).to(y.dtype)[:, None, :]
        y = y * mask
        for b in self.blocks:
            y = b(y, mask)
        y = self.norm(y.transpose(1, 2))
        return self.out(self.drop(y)).log_softmax(-1), ol


def load_rows(targets: Path, min_frames: int = 20) -> list[dict]:
    rows = [json.loads(l) for l in open(targets, encoding="utf-8")]
    return [r for r in rows if r["n_frames"] >= min_frames]


def session_key(r: dict) -> str:
    return f"{r['group']}/{r['session']}"


def norm_stats(rows: list[dict], feats: dict[str, np.ndarray]) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Per (group, session) feature mean and std from TRAINING recordings only (no labels used)."""
    acc: dict[str, list[np.ndarray]] = defaultdict(list)
    for r in rows:
        if r["split"] == "train":
            acc[session_key(r)].append(feats[r["id"]])
    out = {}
    for k, v in acc.items():
        cat = np.concatenate(v).astype(np.float64)
        out[k] = (cat.mean(0).astype(np.float32), (cat.std(0) + 1e-3).astype(np.float32))
    return out


def greedy(lp: np.ndarray) -> list[int]:
    seq = lp.argmax(-1).tolist()
    return [s for j, s in enumerate(seq) if s != 0 and (j == 0 or s != seq[j - 1])]


def edit_distance(a, b) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]
