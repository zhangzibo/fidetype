r"""P19-09 stall check: why does F1c front-end training stall? Small, fast CPU checks (train items only).

Not pre-registered (diagnostic only). It never loads dev for training decisions and never loads test.
It trains the F1c model (frontend.py) or small variants on a tiny subset of TRAINING recordings and logs,
every ``--every`` steps: CTC loss, the share of blank argmax frames, the share of frames whose argmax is
the single most frequent non-blank class, and the greedy PER on the same items (an overfit test).

Usage (repo root):
    set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=1
    C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\stall_check.py ^
        --targets <bci-data>\derived\gaddy-emg\targets-v2.jsonl ^
        --out <bci-data>\derived\2026-12-11-gaddy-emg-path\stall-check --variants base,nodrop
Writes <out>/<variant>.jsonl (numbers only) and <out>/stall.log. No sentence text, no weights.
"""
from __future__ import annotations

import argparse
import json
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
from train_frontend import collate  # noqa: E402

# name -> settings. "stride": total time stride of the front end (4 = pre-registered 25 Hz).
VARIANTS: dict[str, dict] = {
    "base": dict(lr=1.5e-3, drop=0.2, mask=True, stride=4),       # pre-registered settings
    "nodrop": dict(lr=1.5e-3, drop=0.0, mask=False, stride=4),
    "lr3e-4": dict(lr=3e-4, drop=0.0, mask=False, stride=4),
    "lr5e-3": dict(lr=5e-3, drop=0.0, mask=False, stride=4),
    "stride2": dict(lr=1.5e-3, drop=0.0, mask=False, stride=2),
    "noaffine": dict(lr=1.5e-3, drop=0.0, mask=False, stride=4, affine=False),
    "shuflab": dict(lr=1.5e-3, drop=0.0, mask=False, stride=4, shuffle_labels=True),
    "shufin": dict(lr=1.5e-3, drop=0.0, mask=False, stride=4, shuffle_input=True),
}


def make_model(sessions: list[str], v: dict) -> FrontEnd:
    m = FrontEnd(sessions, drop=v["drop"])
    if v.get("stride", 4) == 2:
        m.down2.stride = (1,)
        m.out_len = lambda n: (n + 4 - 5) // 2 + 1  # type: ignore[method-assign]
    if not v.get("affine", True):
        m.sess_w.requires_grad_(False)
        m.sess_b.requires_grad_(False)
    return m


def run_variant(name: str, v: dict, items: list[dict], feats: dict, sessions: list[str], steps: int, every: int,
                out: Path, seed: int) -> dict:
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = make_model(sessions, v)
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=v["lr"], weight_decay=1e-2)
    ctc = nn.CTCLoss(blank=0, zero_infinity=True)
    items = [dict(r) for r in items]
    if v.get("shuffle_labels"):  # control: each item gets another item's target (pure memorisation)
        perm = rng.permutation(len(items))
        syms = [items[i]["symbols"] for i in perm]
        for r, s in zip(items, syms):
            r["symbols"] = s
    f = dict(feats)
    if v.get("shuffle_input"):  # control: frames in a fixed random order per item
        for r in items:
            f[r["id"]] = f[r["id"]][rng.permutation(f[r["id"]].shape[0])]
    fh = open(out / f"{name}.jsonl", "w", encoding="utf-8")
    t0 = time.time()
    last = {}
    for step in range(1, steps + 1):
        model.train()
        x, lens, sess, mode, tg, tl = collate(items, f, model.sess_index, rng if v["mask"] else None)
        lp, ol = model(x, lens, sess, mode)
        bad = int((ol < tl).sum())
        loss = ctc(lp.transpose(0, 1), tg, ol, tl)
        opt.zero_grad()
        loss.backward()
        gn = float(nn.utils.clip_grad_norm_(params, 1.0))
        opt.step()
        if step % every == 0 or step == 1:
            model.eval()
            with torch.no_grad():
                x, lens, sess, mode, tg, tl = collate(items, f, model.sess_index, None)
                lp, ol = model(x, lens, sess, mode)
                eloss = float(ctc(lp.transpose(0, 1), tg, ol, tl))
                am = lp.argmax(-1)
                valid = torch.arange(am.shape[1])[None, :] < ol[:, None]
                blank = float(((am == 0) & valid).sum() / valid.sum())
                nb = am[valid & (am != 0)]
                top = float(torch.bincount(nb, minlength=41).max() / max(1, nb.numel())) if nb.numel() else 0.0
                errs = toks = hyp_len = 0
                for i, r in enumerate(items):
                    ref = [SYM_ID[c] for c in r["symbols"]]
                    h = greedy(lp[i, : ol[i]].numpy())
                    errs += edit_distance(h, ref)
                    toks += len(ref)
                    hyp_len += len(h)
            last = {"variant": name, "step": step, "train_loss": round(float(loss), 4), "eval_loss": round(eloss, 4),
                    "blank_share": round(blank, 4), "top_nonblank_share": round(top, 4),
                    "per_same_items": round(errs / toks, 4), "hyp_over_ref_len": round(hyp_len / toks, 3),
                    "grad_norm": round(gn, 3), "ctc_infeasible": bad, "sec": round(time.time() - t0, 1)}
            fh.write(json.dumps(last) + "\n")
            fh.flush()
    fh.close()
    return last


@torch.no_grad()
def eval_set(model, items, feats, ctc, shuffle_seed: int | None = None) -> dict:
    """Loss, blank share and greedy PER on items (batched by train_frontend.batches); optional time shuffle."""
    from train_frontend import batches

    model.eval()
    f = feats
    if shuffle_seed is not None:
        rng = np.random.default_rng(shuffle_seed)
        f = {r["id"]: feats[r["id"]][rng.permutation(feats[r["id"]].shape[0])] for r in items}
    errs = toks = hl = 0
    losses, blank, valid_n = [], 0, 0
    for b in batches(items, 32000, None):
        x, lens, sess, mode, tg, tl = collate(b, f, model.sess_index, None)
        lp, ol = model(x, lens, sess, mode)
        losses.append(float(ctc(lp.transpose(0, 1), tg, ol, tl)) * len(b))
        am = lp.argmax(-1)
        valid = torch.arange(am.shape[1])[None, :] < ol[:, None]
        blank += int(((am == 0) & valid).sum())
        valid_n += int(valid.sum())
        for i, r in enumerate(b):
            ref = [SYM_ID[c] for c in r["symbols"]]
            h = greedy(lp[i, : ol[i]].numpy())
            errs += edit_distance(h, ref)
            toks += len(ref)
            hl += len(h)
    model.train()
    return {"loss": round(sum(losses) / len(items), 4), "blank": round(blank / valid_n, 4),
            "per": round(errs / toks, 4), "len_ratio": round(hl / toks, 3)}


def run_medium(name: str, v: dict, train: list[dict], held: list[dict], feats: dict, sessions: list[str],
               epochs: int, out: Path, seed: int) -> dict:
    """Train on a medium subset in mini-batches (as train_frontend.py, constant lr after a short warm-up);
    after each epoch report train-subset and held-out (other TRAIN recordings) loss, blank share, PER, and the
    held-out PER with time-shuffled frames."""
    from train_frontend import batches

    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = make_model(sessions, v)
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=v["lr"], weight_decay=1e-2)
    warm = v.get("warm_steps", 50)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / warm))
    ctc = nn.CTCLoss(blank=0, zero_infinity=True)
    fh = open(out / f"medium-{name}.jsonl", "w", encoding="utf-8")
    t0, last = time.time(), {}
    for ep in range(1, epochs + 1):
        tot = nb = 0
        for b in batches(train, 32000, rng):
            x, lens, sess, mode, tg, tl = collate(b, feats, model.sess_index, rng if v["mask"] else None)
            lp, ol = model(x, lens, sess, mode)
            loss = ctc(lp.transpose(0, 1), tg, ol, tl)
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(params, 1.0)
            opt.step()
            sched.step()
            tot += float(loss.detach())
            nb += 1
        tr = eval_set(model, train[:200], feats, ctc)
        he = eval_set(model, held, feats, ctc)
        hs = eval_set(model, held, feats, ctc, shuffle_seed=1234)
        last = {"variant": name, "epoch": ep, "train_ctc_running": round(tot / nb, 4), "train_eval": tr,
                "held": he, "held_timeshuffled_per": hs["per"], "sec": round(time.time() - t0, 1)}
        fh.write(json.dumps(last) + "\n")
        fh.flush()
    fh.close()
    return last


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--variants", default="base,nodrop")
    ap.add_argument("--n-items", type=int, default=16)
    ap.add_argument("--mode", default="silent", choices=["silent", "voiced", "any"])
    ap.add_argument("--max-frames", type=int, default=600, help="pick items with at most this many 100 Hz frames")
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--every", type=int, default=25)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--medium", type=int, default=0, help="medium mode: epochs over --n-items items + --n-held held out")
    ap.add_argument("--n-held", type=int, default=150)
    ap.add_argument("--all-train-dev", action="store_true",
                    help="medium mode on ALL train items, held-out = the dev split (diagnostic; never test)")
    a = ap.parse_args()
    assert os.environ.get("HIP_VISIBLE_DEVICES") == "-1" and os.environ.get("CUDA_VISIBLE_DEVICES") == "-1", "CPU only"
    torch.set_num_threads(a.threads)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows_all = [r for r in load_rows(Path(a.targets)) if r["split"] in ("train", "dev") and r["symbols"]]
    rows = [r for r in rows_all if r["split"] == "train"]
    feats_all = {r["id"]: np.load(r["path"]) for r in rows_all}
    stats = norm_stats(rows_all, feats_all)  # train-only statistics (norm_stats skips dev), as in train_frontend.py
    sessions = sorted({session_key(r) for r in rows_all})
    pool = [r for r in rows if r["n_frames"] <= a.max_frames and (a.mode == "any" or r["mode"] == a.mode)]
    rng = np.random.default_rng(a.seed)
    pick = rng.choice(len(pool), a.n_items + (a.n_held if a.medium else 0), replace=False)
    items = [pool[i] for i in sorted(pick[: a.n_items])]
    if a.all_train_dev:
        pick = np.arange(0)
        items = [r for r in rows if r["n_frames"] <= a.max_frames]  # pass a large --max-frames for all items
        held_dev = [r for r in rows_all if r["split"] == "dev"]
    seen = {r["symbols"] for r in items}  # drop held items whose sentence (target) is also a training item (twins)
    held = [pool[i] for i in sorted(pick[a.n_items:]) if pool[i]["symbols"] not in seen]
    if a.all_train_dev:
        held = held_dev
    feats = {}
    for r in items + held:
        m, s = stats[session_key(r)]
        feats[r["id"]] = ((feats_all[r["id"]] - m) / s).astype(np.float32)
    del feats_all
    with open(out / "stall.log", "a", encoding="utf-8") as lg:
        nf = np.array([r["n_frames"] for r in items])
        ns = np.array([len(r["symbols"]) for r in items])
        lg.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "n_items": len(items), "mode": a.mode,
                             "frames_med": float(np.median(nf)), "symbols_med": float(np.median(ns)),
                             "out25_per_symbol_min": round(float(((nf - 1) // 4 + 1).min() / 1), 1)}) + "\n")
        for name in a.variants.split(","):
            if a.medium:
                res = run_medium(name, VARIANTS[name], items, held, feats, sessions, a.medium, out, a.seed)
                lg.write(json.dumps(res) + "\n")
                lg.flush()
                print(json.dumps(res), flush=True)
                continue
            res = run_variant(name, VARIANTS[name], items, feats, sessions, a.steps, a.every, out, a.seed)
            lg.write(json.dumps(res) + "\n")
            lg.flush()
            print(json.dumps(res), flush=True)


if __name__ == "__main__":
    main()
