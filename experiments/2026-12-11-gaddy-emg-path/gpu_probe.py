r"""P19-09 step 3: short GPU timing and smoke probe of F1g (under 15 min; counted against the D-37 budget).

Not a training run: random-init weights, a few optimiser steps, nothing saved except numbers. Train and dev only.
Checks: no NaN / inf in loss, log-probs and gradients; eval-mode output (fast Transformer path) against the same
weights in train mode with every dropout set to 0 (slow path) and against the CPU; peak GPU memory; seconds per
training step on the longest batch and on random typical batches; dev evaluation time; the projected seconds per
epoch in the curriculum phase (epochs 1-10) and after it.

Run only when no other GPU job runs (check `gpu_queue.py status`), with the GPU visible:
    set OMP_NUM_THREADS=4
    C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\gpu_probe.py
Writes <bci-data>/derived/2026-12-11-gaddy-emg-path/gpu-probe.json.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gpu_frontend as G  # noqa: E402
from frontend import load_rows, norm_stats, session_key  # noqa: E402
from train_frontend import batches  # noqa: E402


def main() -> int:
    t_start = time.time()
    if not torch.cuda.is_available():
        print("no GPU", file=sys.stderr)
        return 2
    dev = torch.device("cuda")
    cfg = json.loads((HERE / "config-gpu.json").read_text(encoding="utf-8"))
    mc, tc = cfg["model"], cfg["train"]
    rows = [r for r in load_rows(G.DATA / cfg["targets"]) if r["split"] in ("train", "dev") and r["symbols"]]
    feats = {r["id"]: np.load(r["path"]) for r in rows}
    stats = norm_stats(rows, feats)
    for r in rows:
        m, s = stats[session_key(r)]
        feats[r["id"]] = ((feats[r["id"]] - m) / s).astype(np.float32)
    train = [r for r in rows if r["split"] == "train"]
    dv = [r for r in rows if r["split"] == "dev"]
    short = G.curriculum_items(train, tc["curriculum_max_frames"])
    sessions = sorted({session_key(r) for r in rows})
    torch.manual_seed(0)
    model = G.FrontEndG(sessions, **mc).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=tc["lr"], weight_decay=tc["weight_decay"])
    ctc = nn.CTCLoss(blank=0, zero_infinity=True)
    rng = np.random.default_rng(0)
    all_b = batches(train, tc["max_frames"], None)
    short_b = batches(short, tc["max_frames"], None)
    longest = max(all_b, key=lambda b: max(r["n_frames"] for r in b))
    finite = True

    def step(b, mask=True) -> float:
        nonlocal finite
        x, lens, sess, mode, tg, tl = G.collate(b, feats, model.sess_index, rng if mask else None,
                                                tc["mask_spans"], tc["mask_max_frac"])
        torch.cuda.synchronize()
        t0 = time.time()
        lp, ol = model(x.to(dev), lens.to(dev), sess.to(dev), mode.to(dev))
        loss = ctc(lp.transpose(0, 1).float(), tg.to(dev), ol, tl.to(dev))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        gn = nn.utils.clip_grad_norm_(model.parameters(), tc["grad_clip"])
        opt.step()
        torch.cuda.synchronize()
        finite = finite and bool(torch.isfinite(loss)) and bool(torch.isfinite(gn)) and bool(torch.isfinite(lp).all())
        return time.time() - t0

    model.train()
    warm = [step(all_b[i]) for i in range(3)]  # kernel selection / warm-up, not timed
    t_long = [step(longest) for _ in range(2)]
    pick = rng.choice(len(all_b), 20, replace=False)
    t_typ = [step(all_b[int(i)]) for i in pick]
    pick_s = rng.choice(len(short_b), 10, replace=False)
    t_short = [step(short_b[int(i)]) for i in pick_s]
    # projected epoch times: all batches timed would be the full epoch; use the mean of random batches
    sec_all = float(np.mean(t_typ)) * len(all_b)
    sec_short = float(np.mean(t_short)) * len(short_b)
    torch.cuda.synchronize()
    t0 = time.time()
    ev = G.evaluate(model, dv, feats, dev, tc["max_frames"])
    t_eval = time.time() - t0

    # eval (fast path) vs train mode with all dropout p = 0 (slow path) vs CPU, on the longest batch
    x, lens, sess, mode, _, _ = G.collate(longest, feats, model.sess_index)
    model.eval()
    with torch.no_grad():
        a, ol = model(x.to(dev), lens.to(dev), sess.to(dev), mode.to(dev))
        ps = {}
        for name, mod in model.named_modules():
            if isinstance(mod, nn.Dropout):
                ps[name] = mod.p
                mod.p = 0.0
        for layer in model.tf:
            layer.dropout.p = layer.dropout1.p = layer.dropout2.p = 0.0
        model.train()
        b_, _ = model(x.to(dev), lens.to(dev), sess.to(dev), mode.to(dev))
        model.eval()
        cpu = G.FrontEndG(sessions, **mc)
        cpu.load_state_dict({k: v.cpu() for k, v in model.state_dict().items()})
        cpu.eval()
        c_, _ = cpu(x, lens, sess, mode)
    valid = (torch.arange(a.shape[1])[None, :] < ol.cpu()[:, None])
    diff_train = float((a.cpu() - b_.cpu()).abs()[valid].max())
    diff_cpu = float((a.cpu() - c_).abs()[valid].max())
    out = {
        "miopen_find_mode": __import__("os").environ.get("MIOPEN_FIND_MODE"),
        "torch": torch.__version__, "device": torch.cuda.get_device_name(0),
        "params": sum(p.numel() for p in model.parameters()),
        "finite": finite, "eval_finite": bool(math.isfinite(ev["per"])),
        "max_abs_diff_eval_vs_trainmode_nodropout": diff_train, "max_abs_diff_gpu_vs_cpu": diff_cpu,
        "peak_mem_gb": round(torch.cuda.max_memory_allocated() / 2 ** 30, 3),
        "longest_batch_frames": int(max(r["n_frames"] for r in longest)), "longest_batch_items": len(longest),
        "sec_longest_step": [round(t, 3) for t in t_long], "sec_warmup_steps": [round(t, 3) for t in warm],
        "sec_typical_step_mean": round(float(np.mean(t_typ)), 4), "sec_short_step_mean": round(float(np.mean(t_short)), 4),
        "batches_per_epoch_all": len(all_b), "batches_per_epoch_curriculum": len(short_b),
        "curriculum_items": len(short), "train_items": len(train),
        "sec_dev_eval": round(t_eval, 2),
        "sec_epoch_curriculum_est": round(sec_short + t_eval, 1), "sec_epoch_all_est": round(sec_all + t_eval, 1),
        "probe_wall_s": None,
    }
    out["probe_wall_s"] = round(time.time() - t_start, 1)
    p = G.DATA / "derived" / "2026-12-11-gaddy-emg-path" / "gpu-probe.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
