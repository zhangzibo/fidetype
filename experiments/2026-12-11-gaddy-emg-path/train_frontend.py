r"""Train the F1c CPU front end (frontend.py) on Gaddy train recordings; select on dev (P19-09 step 2). CPU only.

Pre-registered in preregistration.md (budget, schedule, selection). Dev greedy PER after each epoch; the
epoch with the lowest dev PER is the selected model (``best.pt``). The test split is never loaded here.

Resumable and exact: ``ckpt.pt`` (model, optimiser, scheduler, epoch, used seconds, numpy and torch RNG
states) is written after every epoch (a few minutes) by an atomic replace. A restart continues from it.
A wall-clock cap (``--cap-hours``, training + dev evaluation time, summed over restarts) stops training.

Usage (repo root):
    set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=10
    C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\train_frontend.py ^
        --targets <bci-data>\derived\gaddy-emg\targets-v2.jsonl --run <bci-data>\runs\gaddy-emg-f1c
Writes <run>/metrics.jsonl and <run>/train.log (numbers only), <run>/ckpt.pt and <run>/best.pt (weights:
never commit).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from frontend import SYM_ID, FrontEnd, edit_distance, greedy, load_rows, norm_stats, session_key  # noqa: E402

from fidetype.data.gaddy_emg import count_ctc_infeasible, ctc_min_frames  # noqa: E402


def log(run: Path, msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(run / "train.log", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def batches(items: list[dict], max_frames: int, rng: np.random.Generator | None) -> list[list[dict]]:
    items = sorted(items, key=lambda r: (r["n_frames"], r["id"]))
    out, cur, longest = [], [], 0
    for r in items:
        l2 = max(longest, r["n_frames"])
        if cur and l2 * (len(cur) + 1) > max_frames:
            out.append(cur)
            cur, l2 = [], r["n_frames"]
        cur.append(r)
        longest = l2
    if cur:
        out.append(cur)
    if rng is not None:
        rng.shuffle(out)
    return out


def collate(b, feats, sess_index, rng: np.random.Generator | None = None, n_masks: int = 2, max_mask: float = 0.1):
    lens = torch.tensor([feats[r["id"]].shape[0] for r in b])
    x = torch.zeros(len(b), int(lens.max()), feats[b[0]["id"]].shape[1])
    for i, r in enumerate(b):
        f = torch.from_numpy(feats[r["id"]])
        if rng is not None:  # time masking: n_masks spans of up to max_mask of the length, set to 0 (the mean)
            f = f.clone()
            n = f.shape[0]
            for _ in range(n_masks):
                w = int(rng.integers(0, max(1, int(max_mask * n)) + 1))
                s = int(rng.integers(0, max(1, n - w) + 1))
                f[s:s + w] = 0
        x[i, : lens[i]] = f
    sess = torch.tensor([sess_index[session_key(r)] for r in b])
    mode = torch.tensor([1 if r["mode"] == "voiced" else 0 for r in b])
    tg = [torch.tensor([SYM_ID[c] for c in r["symbols"]]) for r in b]
    return x, lens, sess, mode, torch.cat(tg), torch.tensor([len(t) for t in tg])


@torch.no_grad()
def evaluate(model, items, feats, sess_index, max_frames) -> float:
    model.eval()
    errs = toks = 0
    for b in batches(items, max_frames, None):
        x, lens, sess, mode, _, _ = collate(b, feats, sess_index)
        lp, ol = model(x, lens, sess, mode)
        for i, r in enumerate(b):
            ref = [SYM_ID[c] for c in r["symbols"]]
            errs += edit_distance(greedy(lp[i, : ol[i]].numpy()), ref)
            toks += len(ref)
    model.train()
    return errs / toks


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--epochs", type=int, default=50, help="planned epochs (cosine schedule length)")
    ap.add_argument("--cap-hours", type=float, default=6.0)
    ap.add_argument("--threads", type=int, default=10)
    ap.add_argument("--max-frames", type=int, default=32000)
    ap.add_argument("--lr", type=float, default=1.5e-3)
    ap.add_argument("--warmup-epochs", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--time-batches", type=int, default=0, help="only time N training batches, then exit")
    a = ap.parse_args()
    assert os.environ.get("HIP_VISIBLE_DEVICES") == "-1" and os.environ.get("CUDA_VISIBLE_DEVICES") == "-1", "CPU only"
    torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    run = Path(a.run)
    run.mkdir(parents=True, exist_ok=True)
    rows = [r for r in load_rows(Path(a.targets)) if r["split"] in ("train", "dev") and r["symbols"]]
    feats = {r["id"]: np.load(r["path"]) for r in rows}
    stats = norm_stats(rows, feats)
    for r in rows:
        m, s = stats[session_key(r)]
        feats[r["id"]] = ((feats[r["id"]] - m) / s).astype(np.float32)
    train = [r for r in rows if r["split"] == "train"]
    dev = [r for r in rows if r["split"] == "dev"]
    sessions = sorted({session_key(r) for r in rows})
    model = FrontEnd(sessions)
    sess_index = model.sess_index
    n_par = sum(p.numel() for p in model.parameters())
    for name, items in (("train", train), ("dev", dev)):
        tl = [ctc_min_frames([SYM_ID[c] for c in r["symbols"]]) for r in items]
        ol = FrontEnd.out_len(torch.tensor([r["n_frames"] for r in items])).tolist()
        log(run, f"{name}: {len(items)} items, {count_ctc_infeasible(tl, ol)} with a CTC target longer than the output")
    log(run, f"params {n_par}, sessions {len(sessions)}, threads {a.threads}")
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=1e-2)
    steps_per_epoch = len(batches(train, a.max_frames, None))
    total = a.epochs * steps_per_epoch
    warm = int(a.warmup_epochs * steps_per_epoch)
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: min(1.0, (s + 1) / max(1, warm)) * 0.5 * (1 + math.cos(math.pi * min(1.0, s / total))))
    ctc = nn.CTCLoss(blank=0, zero_infinity=True)
    ck, best_p = run / "ckpt.pt", run / "best.pt"
    epoch, used_s, best = 0, 0.0, (math.inf, -1)
    rng = np.random.default_rng(a.seed)
    if ck.exists():
        st = torch.load(ck, map_location="cpu", weights_only=False)
        model.load_state_dict(st["model"])
        opt.load_state_dict(st["opt"])
        sched.load_state_dict(st["sched"])
        epoch, used_s, best = int(st["epoch"]), float(st["used_s"]), tuple(st["best"])
        rng.bit_generator.state = st["np_rng"]
        torch.set_rng_state(st["torch_rng"])
        log(run, f"resumed after epoch {epoch}, {used_s / 3600:.2f} h used, best dev PER {best[0]:.4f} (epoch {best[1]})")
    if a.time_batches:
        t0 = time.time()
        for k, b in enumerate(batches(train, a.max_frames, np.random.default_rng(123))[: a.time_batches]):
            x, lens, sess, mode, tg, tl = collate(b, feats, sess_index, rng)
            lp, ol = model(x, lens, sess, mode)
            loss = ctc(lp.transpose(0, 1), tg, ol, tl)
            opt.zero_grad()
            loss.backward()
            opt.step()
        dt = (time.time() - t0) / a.time_batches
        log(run, f"timing: {dt:.2f} s per batch, {steps_per_epoch} batches per epoch -> {dt * steps_per_epoch / 60:.1f} min")
        return
    mlog = open(run / "metrics.jsonl", "a", encoding="utf-8")
    while epoch < a.epochs:
        if used_s >= a.cap_hours * 3600:
            log(run, f"cap reached: {used_s / 3600:.2f} h >= {a.cap_hours} h; stop after epoch {epoch}")
            break
        t0 = time.time()
        tot, nb = 0.0, 0
        for b in batches(train, a.max_frames, rng):
            x, lens, sess, mode, tg, tl = collate(b, feats, sess_index, rng)
            lp, ol = model(x, lens, sess, mode)
            loss = ctc(lp.transpose(0, 1), tg, ol, tl)
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            tot += float(loss.detach())
            nb += 1
        epoch += 1
        dev_per = evaluate(model, dev, feats, sess_index, a.max_frames)
        used_s += time.time() - t0
        if dev_per < best[0]:
            best = (dev_per, epoch)
            tmp = run / "best.tmp.pt"
            torch.save({"model": model.state_dict(), "sessions": sessions, "epoch": epoch, "dev_per": dev_per,
                        "norm_stats": {k: (v[0].tolist(), v[1].tolist()) for k, v in stats.items()}}, tmp)
            os.replace(tmp, best_p)
        rec = {"epoch": epoch, "train_ctc": round(tot / nb, 4), "dev_per_greedy": round(dev_per, 4),
               "lr": round(sched.get_last_lr()[0], 6), "hours": round(used_s / 3600, 3), "best_epoch": best[1]}
        mlog.write(json.dumps(rec) + "\n")
        mlog.flush()
        log(run, json.dumps(rec))
        tmp = run / "ckpt.tmp.pt"
        torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(), "epoch": epoch,
                    "used_s": used_s, "best": list(best), "np_rng": rng.bit_generator.state,
                    "torch_rng": torch.get_rng_state()}, tmp)
        os.replace(tmp, ck)
    log(run, f"done: {epoch} epochs, {used_s / 3600:.2f} h, selected epoch {best[1]} (dev PER {best[0]:.4f})")
    (run / "DONE").write_text(json.dumps({"epochs": epoch, "hours": used_s / 3600, "best_epoch": best[1],
                                          "best_dev_per": best[0]}), encoding="utf-8")


if __name__ == "__main__":
    main()
