"""Tiny EMG -> phoneme CTC sanity baseline on cached Gaddy features (P19-09 step 1). CPU only.

Not the front end of the plan: a check that the loader, features, targets and split work
end to end and that the signal carries phoneme information (dev PER well below 100%).

Resumable: a checkpoint is written after every epoch; a restart continues from it.
Usage:
    set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=4
    C:/venvs/fidetype-rocm/Scripts/python.exe -I experiments/2026-12-11-gaddy-emg-path/baseline_sanity.py \
        --cache <bci-data>/derived/gaddy-emg/feat-v1 --run <bci-data>/runs/gaddy-emg-sanity --minutes 35
Writes <run>/metrics.jsonl (numbers only), <run>/controls.json (with --controls) and <run>/ckpt.pt
(weights: never commit). <bci-data> is the local data folder (C:\\Users\\<user>\\bci-data).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

SYMBOLS = ["<blank>", " "] + list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLM")  # b2t25 SYMBOL_VOCAB
SYM_ID = {s: i for i, s in enumerate(SYMBOLS)}
N_CLASSES = len(SYMBOLS)  # 41


def edit_distance(a: list[int], b: list[int]) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


class Net(nn.Module):
    def __init__(self, d_in: int = 112, d: int = 256, h: int = 192, layers: int = 3, drop: float = 0.3):
        super().__init__()
        self.inp = nn.Linear(d_in, d)
        self.conv = nn.Conv1d(d, d, kernel_size=5, stride=2, padding=2)
        self.drop = nn.Dropout(drop)
        self.rnn = nn.GRU(d, h, num_layers=layers, batch_first=True, bidirectional=True, dropout=drop)
        self.out = nn.Linear(2 * h, N_CLASSES)

    @staticmethod
    def out_len(n: torch.Tensor) -> torch.Tensor:
        return (n + 2 * 2 - 5) // 2 + 1

    def forward(self, x: torch.Tensor, lens: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        y = self.drop(F.gelu(self.inp(x)))
        y = F.gelu(self.conv(y.transpose(1, 2))).transpose(1, 2)
        ol = self.out_len(lens)
        y = nn.utils.rnn.pack_padded_sequence(self.drop(y), ol.cpu(), batch_first=True, enforce_sorted=False)
        y, _ = self.rnn(y)
        y, _ = nn.utils.rnn.pad_packed_sequence(y, batch_first=True)
        return self.out(self.drop(y)).log_softmax(-1), ol


def load(cache: Path):
    rows = [json.loads(l) for l in open(cache / "manifest.jsonl", encoding="utf-8")]
    rows = [r for r in rows if r["symbols"] and r["n_frames"] >= 20]
    feats = {r["id"]: np.load(r["path"]) for r in rows}
    # per (group, session) normalisation from training recordings only (no labels used)
    acc = defaultdict(list)
    for r in rows:
        if r["split"] == "train":
            acc[(r["group"], r["session"])].append(feats[r["id"]])
    stats = {k: (np.concatenate(v).mean(0), np.concatenate(v).std(0) + 1e-3) for k, v in acc.items()}
    for r in rows:
        m, s = stats[(r["group"], r["session"])]
        feats[r["id"]] = ((feats[r["id"]] - m) / s).astype(np.float32)
    return rows, feats


def batches(items, max_frames: int, rng: np.random.Generator | None):
    items = sorted(items, key=lambda r: r["n_frames"])
    out, cur, longest = [], [], 0
    for r in items:
        longest2 = max(longest, r["n_frames"])
        if cur and longest2 * (len(cur) + 1) > max_frames:
            out.append(cur)
            cur, longest2 = [], r["n_frames"]
        cur.append(r)
        longest = longest2
    if cur:
        out.append(cur)
    if rng is not None:
        rng.shuffle(out)
    return out


def collate(b, feats):
    lens = torch.tensor([feats[r["id"]].shape[0] for r in b])
    x = torch.zeros(len(b), int(lens.max()), feats[b[0]["id"]].shape[1])
    for i, r in enumerate(b):
        x[i, : lens[i]] = torch.from_numpy(feats[r["id"]])
    tg = [torch.tensor([SYM_ID[c] for c in r["symbols"]]) for r in b]
    return x, lens, torch.cat(tg), torch.tensor([len(t) for t in tg])


@torch.no_grad()
def evaluate(model, items, feats, max_frames):
    model.eval()
    errs = toks = 0
    nb_errs = 0
    for b in batches(items, max_frames, None):
        x, lens, _, _ = collate(b, feats)
        lp, ol = model(x, lens)
        best = lp.argmax(-1)
        for i, r in enumerate(b):
            seq = best[i, : ol[i]].tolist()
            hyp = [s for j, s in enumerate(seq) if s != 0 and (j == 0 or s != seq[j - 1])]
            ref = [SYM_ID[c] for c in r["symbols"]]
            errs += edit_distance(hyp, ref)
            toks += len(ref)
            nb_errs += len(ref)  # empty output baseline
    model.train()
    return errs / toks, nb_errs / toks


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--max-frames", type=int, default=24000)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--eval-test", action="store_true", help="also report test PER (default: dev only)")
    ap.add_argument("--controls", action="store_true",
                    help="no training: load the checkpoint, report dev PER on real, time-shuffled and zeroed input")
    a = ap.parse_args()
    assert os.environ.get("HIP_VISIBLE_DEVICES") == "-1" and os.environ.get("CUDA_VISIBLE_DEVICES") == "-1", "CPU only"
    torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    run = Path(a.run)
    run.mkdir(parents=True, exist_ok=True)
    rows, feats = load(Path(a.cache))
    split = defaultdict(list)
    for r in rows:
        split[r["split"]].append(r)
    model = Net()
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=1e-2)
    ctc = nn.CTCLoss(blank=0, zero_infinity=True)
    ck = run / "ckpt.pt"
    epoch, used_s = 0, 0.0
    if ck.exists():
        st = torch.load(ck, map_location="cpu", weights_only=True)
        model.load_state_dict(st["model"])
        opt.load_state_dict(st["opt"])
        epoch, used_s = int(st["epoch"]), float(st["used_s"])
        print(f"resumed at epoch {epoch}, {used_s:.0f}s used", flush=True)
    rng = np.random.default_rng(a.seed + epoch)
    if a.controls:
        crng = np.random.default_rng(1234)
        out = {"epoch": epoch}
        out["dev_per_real"], out["dev_per_empty_output"] = evaluate(model, split["dev"], feats, a.max_frames)
        ids = [r["id"] for r in split["dev"]]
        real = {i: feats[i] for i in ids}
        feats.update({i: real[i][crng.permutation(real[i].shape[0])] for i in ids})
        out["dev_per_time_shuffled"] = evaluate(model, split["dev"], feats, a.max_frames)[0]
        feats.update({i: np.zeros_like(real[i]) for i in ids})
        out["dev_per_zeroed"] = evaluate(model, split["dev"], feats, a.max_frames)[0]
        out = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in out.items()}
        with open(run / "controls.json", "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
        print(out, flush=True)
        return
    log = open(run / "metrics.jsonl", "a", encoding="utf-8")
    n_par = sum(p.numel() for p in model.parameters())
    print(f"train {len(split['train'])} dev {len(split['dev'])} test {len(split['test'])} params {n_par}", flush=True)
    from fidetype.data.gaddy_emg import count_ctc_infeasible, ctc_min_frames
    for k in ("train", "dev"):
        tl = [ctc_min_frames([SYM_ID[c] for c in r["symbols"]]) for r in split[k]]
        ol = Net.out_len(torch.tensor([r["n_frames"] for r in split[k]])).tolist()
        print(f"{k}: {count_ctc_infeasible(tl, ol)} items with a CTC target longer than the output", flush=True)
    while used_s < a.minutes * 60:
        t0 = time.time()
        tot, nb = 0.0, 0
        for b in batches(split["train"], a.max_frames, rng):
            x, lens, tg, tl = collate(b, feats)
            lp, ol = model(x, lens)
            loss = ctc(lp.transpose(0, 1), tg, ol, tl)
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            tot += float(loss.detach())
            nb += 1
        epoch += 1
        used_s += time.time() - t0
        dev_per, dev_empty = evaluate(model, split["dev"], feats, a.max_frames)
        rec = {"epoch": epoch, "train_ctc": round(tot / nb, 4), "dev_per_greedy": round(dev_per, 4),
               "dev_per_empty_output": round(dev_empty, 4), "minutes": round(used_s / 60, 2), "params": n_par}
        log.write(json.dumps(rec) + "\n")
        log.flush()
        print(rec, flush=True)
        tmp = run / "ckpt.tmp.pt"
        torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "epoch": epoch, "used_s": used_s}, tmp)
        os.replace(tmp, ck)
    if a.eval_test:
        test_per, _ = evaluate(model, split["test"], feats, a.max_frames)
        rec = {"final_epoch": epoch, "test_per_greedy": round(test_per, 4), "n_test_scored": len(split["test"])}
        log.write(json.dumps(rec) + "\n")
        print(rec, flush=True)


if __name__ == "__main__":
    main()
