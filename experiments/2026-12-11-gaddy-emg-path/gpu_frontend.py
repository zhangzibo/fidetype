r"""P19-09 step 3: train the GPU front end F1g on Gaddy train recordings; select on dev. Our own code (Apache-2.0).

Start it only through tools/gpu_queue (job ``p19-09-gaddy-f1g``, launcher ``launch_gpu.py``); never by hand on
the GPU. The CPU dry run (``--dry-run``) is allowed by hand: tiny sizes, CPU only, its own output folder.

Model F1g (config-gpu.json "model"):

    112 features at 100 Hz (feat-v1, normalised per (group, session) with training recordings only)
      -> per-session affine 112 -> 112 (identity at start)
      -> linear 112 -> d, + mode embedding (silent / voiced), GELU
      -> 1 or 2 convs k=5 stride 2 (stride 2: 50 Hz; stride 4: 25 Hz, as F1c), GELU
      -> residual dilated conv blocks (frontend.Block)
      -> pre-norm Transformer encoder layers (key padding mask)
      -> LayerNorm, linear d -> 41 (blank, word boundary, 39 phonemes), log-softmax

Length curriculum (the stall-check fix): the first ``curriculum_epochs`` epochs use only the recordings with at
most ``curriculum_max_frames`` frames (8 s); then all recordings. With all lengths from the start, the model stays
on the phoneme-prior plateau (stall-check.md).

Training: CTC (blank 0, zero_infinity), AdamW, linear warm-up then cosine decay over the planned steps, gradient
clip, batches of at most ``max_frames`` padded frames, time masking from ``mask_start_epoch`` on (stall check:
heavy regularisation from the start slows the escape from the phoneme-prior plateau). Dev greedy PER after each
epoch; the lowest dev PER gives ``best.pt``. The test split is never loaded.

Guards:
- hard cap ``cap_hours``: the training and dev time of the saved epochs, summed over restarts, plus the current
  attempt (checked after every batch). Time of epochs lost in a crash is not counted;
- checkpoint ``ckpt.pt`` at the end of an epoch when ``ckpt_minutes`` have passed, with every new ``best.pt``, and
  always before a stop; resume from it (model, optimiser, scheduler, epoch, used seconds, numpy, torch and GPU RNG
  states; bit-exact on the CPU only); metrics.jsonl lines after the checkpoint epoch are dropped on resume;
- a real (GPU) run refuses (exit 2) unless the SHA-256 of preregistration-step3.md matches its .sha256 sidecar;
- ``<out>/pause`` or ``<out>/stop``: checkpoint, then exit 3;
- an unhandled error writes ``<out>/FAILED`` (exit 1); a normal end or the cap writes ``<out>/DONE`` (exit 0).

Outputs: ``<out>/run.log`` and ``<out>/metrics.jsonl`` (numbers only), ``<out>/summary.json``; weights in
``<run>/ckpt.pt`` and ``<run>/best.pt`` (never commit). <bci-data> = env var FIDETYPE_BCI_DATA, else
``~/bci-data``.

Dry run (repo root):
    set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=1
    C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\gpu_frontend.py --dry-run
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
import traceback
from pathlib import Path

import numpy as np

# MIOpen (ROCm) runs an exhaustive kernel search for each new conv shape. The GPU probe (gpu-probe.json) measured
# 19-45 s per step for new batch shapes against 0.26 s for a repeated shape. FAST find mode skips the search.
# Must be set before torch loads MIOpen. An explicit value in the environment wins.
os.environ.setdefault("MIOPEN_FIND_MODE", "FAST")
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from frontend import D_IN, N_CLASSES, SYM_ID, Block, edit_distance, greedy, load_rows, norm_stats, session_key  # noqa: E402
from train_frontend import batches  # noqa: E402
from train_frontend import collate as _collate  # noqa: E402

from fidetype.data.gaddy_emg import count_ctc_infeasible, ctc_min_frames  # noqa: E402
from fidetype.utils.atomic import replace_retry, write_text_atomic  # noqa: E402

DATA = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
EXIT_DONE, EXIT_FAILED, EXIT_REFUSED, EXIT_PAUSED = 0, 1, 2, 3
PAD_MULTIPLE = 64  # batch time axis padded to a multiple of 64 frames (fewer distinct GPU kernel shapes)
PREREG = HERE / "preregistration-step3.md"


def collate(b, feats, sess_index, rng=None, *a, **k):
    """train_frontend.collate, then the time axis zero-padded to a multiple of PAD_MULTIPLE frames.
    The model masks all padded frames, so the padding does not change the valid output (tests)."""
    x, lens, sess, mode, tg, tl = _collate(b, feats, sess_index, rng, *a, **k)
    t = x.shape[1]
    tp = -(-t // PAD_MULTIPLE) * PAD_MULTIPLE
    if tp > t:
        x = F.pad(x, (0, 0, 0, tp - t))
    return x, lens, sess, mode, tg, tl


def prereg_check(prereg: Path = PREREG) -> tuple[bool, str]:
    """(True, digest) if the SHA-256 of the pre-registration (bytes with LF line ends) equals its sidecar."""
    side = prereg.with_name(prereg.name + ".sha256")
    if not prereg.exists() or not side.exists():
        return False, f"missing {prereg.name} or its .sha256 sidecar"
    digest = hashlib.sha256(prereg.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    want = side.read_text(encoding="utf-8").split()[0].strip().lower()
    if digest != want:
        return False, f"{prereg.name} changed after the freeze: sha256 {digest} != sidecar {want}"
    return True, digest


class FrontEndG(nn.Module):
    def __init__(self, sessions: list[str], d: int = 384, stride: int = 2, conv_dilations=(1, 2, 4, 8),
                 transformer_layers: int = 6, heads: int = 6, ff: int = 1536, dropout: float = 0.1) -> None:
        super().__init__()
        if stride not in (1, 2, 4):
            raise ValueError("stride must be 1, 2 or 4")
        self.stride = stride
        self.sessions = list(sessions)
        self.sess_index = {s: i for i, s in enumerate(self.sessions)}
        S = len(self.sessions)
        self.sess_w = nn.Parameter(torch.eye(D_IN).repeat(S, 1, 1))
        self.sess_b = nn.Parameter(torch.zeros(S, D_IN))
        self.inp = nn.Linear(D_IN, d)
        self.mode = nn.Embedding(2, d)
        self.downs = nn.ModuleList(nn.Conv1d(d, d, 5, stride=2, padding=2) for _ in range({1: 0, 2: 1, 4: 2}[stride]))
        self.blocks = nn.ModuleList(Block(d, dl, dropout) for dl in conv_dilations)
        self.tf = nn.ModuleList(
            nn.TransformerEncoderLayer(d, heads, ff, dropout, activation="gelu", batch_first=True, norm_first=True)
            for _ in range(transformer_layers))
        self.norm = nn.LayerNorm(d)
        self.out = nn.Linear(d, N_CLASSES)
        self.drop = nn.Dropout(dropout)

    def out_len(self, n: torch.Tensor) -> torch.Tensor:
        """Output frames for n input frames: one conv (kernel 5, padding 2, stride 2) per factor 2 of the stride."""
        for _ in self.downs:
            n = (n + 4 - 5) // 2 + 1
        return n

    def forward(self, x, lens, sess, mode):
        x = torch.einsum("btd,bde->bte", x, self.sess_w[sess].transpose(1, 2)) + self.sess_b[sess][:, None, :]
        y = F.gelu(self.inp(x) + self.mode(mode)[:, None, :])
        n = lens.to(y.device)
        y = self.drop(y).transpose(1, 2)  # (B, d, T)
        # Padded frames are set to exactly 0 before each strided conv and after the last one, so the valid
        # output never depends on the padding (each conv writes non-zero values into the padded frames).
        y = y * (torch.arange(y.shape[2], device=y.device)[None, :] < n[:, None]).to(y.dtype)[:, None, :]
        for conv in self.downs:
            y = F.gelu(conv(y))
            n = (n - 1) // 2 + 1
            y = y * (torch.arange(y.shape[2], device=y.device)[None, :] < n[:, None]).to(y.dtype)[:, None, :]
        ol = n
        valid = torch.arange(y.shape[2], device=y.device)[None, :] < ol[:, None]
        mask = valid.to(y.dtype)[:, None, :]
        for b in self.blocks:
            y = b(y, mask)
        y = y.transpose(1, 2)
        for layer in self.tf:
            y = layer(y, src_key_padding_mask=~valid)
            y = y * valid[:, :, None].to(y.dtype)
        y = self.norm(y)
        return self.out(self.drop(y)).log_softmax(-1), ol


def curriculum_items(items: list[dict], max_frames: int) -> list[dict]:
    """The recordings used in the curriculum epochs: at most ``max_frames`` feature frames (100 Hz)."""
    out = [r for r in items if r["n_frames"] <= max_frames]
    if not out:
        raise ValueError(f"no training recording has <= {max_frames} frames")
    return out


class Stop(Exception):
    def __init__(self, code: int, why: str) -> None:
        super().__init__(why)
        self.code = code


def lr_lambda(step: int, warm: int, total: int) -> float:
    return min(1.0, (step + 1) / max(1, warm)) * 0.5 * (1 + math.cos(math.pi * min(1.0, step / max(1, total))))


@torch.no_grad()
def evaluate(model, items, feats, dev, max_frames, shuffle_seed: int | None = None) -> dict:
    model.eval()
    f = feats
    if shuffle_seed is not None:
        rng = np.random.default_rng(shuffle_seed)
        f = {r["id"]: feats[r["id"]][rng.permutation(feats[r["id"]].shape[0])] for r in items}
    errs = toks = blank = valid_n = 0
    for b in batches(items, max_frames, None):
        x, lens, sess, mode, _, _ = collate(b, f, model.sess_index)
        lp, ol = model(x.to(dev), lens.to(dev), sess.to(dev), mode.to(dev))
        lp, ol = lp.float().cpu(), ol.cpu()
        am = lp.argmax(-1)
        v = torch.arange(am.shape[1])[None, :] < ol[:, None]
        blank += int(((am == 0) & v).sum())
        valid_n += int(v.sum())
        for i, r in enumerate(b):
            ref = [SYM_ID[c] for c in r["symbols"]]
            errs += edit_distance(greedy(lp[i, : ol[i]].numpy()), ref)
            toks += len(ref)
    model.train()
    return {"per": errs / toks, "blank": blank / max(1, valid_n)}


class Runner:
    def __init__(self, cfg: dict, out: Path, run: Path, device: str, dry: bool) -> None:
        self.cfg, self.out, self.run, self.dry = cfg, out, run, dry
        self.dev = torch.device(device)
        out.mkdir(parents=True, exist_ok=True)
        run.mkdir(parents=True, exist_ok=True)

    def log(self, msg: str) -> None:
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
        print(line, flush=True)
        with open(self.out / "run.log", "a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    def stop_requested(self) -> str | None:
        for n in ("pause", "stop"):
            if (self.out / n).exists():
                return n
        return None

    def save(self, path: Path, obj: dict) -> None:
        tmp = path.with_name(path.name + ".tmp")
        torch.save(obj, tmp)
        replace_retry(tmp, path, log=self.log)

    def main(self, targets: Path) -> int:
        cfg = self.cfg
        mc, tc = dict(cfg["model"]), dict(cfg["train"])
        cap_h, ck_min = cfg["budget"]["cap_hours"], cfg["budget"]["ckpt_minutes"]
        if self.dry:
            dr = cfg["dry_run"]
            mc = dict(dr["model"])
            tc["epochs"] = dr["epochs"]
            tc["mask_start_epoch"] = dr.get("mask_start_epoch", 1)
            tc["curriculum_epochs"] = dr.get("curriculum_epochs", 1)
            tc["curriculum_max_frames"] = dr.get("curriculum_max_frames", tc["curriculum_max_frames"])
            cap_h, ck_min = dr["cap_hours"], dr["ckpt_minutes"]
        seed = int(cfg["seed"])
        torch.manual_seed(seed)
        rows = [r for r in load_rows(targets) if r["split"] in ("train", "dev") and r["symbols"]]
        feats = {r["id"]: np.load(r["path"]) for r in rows}
        stats = norm_stats(rows, feats)  # per (group, session), all TRAIN recordings only (also in the dry run)
        if self.dry:
            rng0 = np.random.default_rng(seed)
            tr = [r for r in rows if r["split"] == "train" and r["n_frames"] <= 600]
            dv = [r for r in rows if r["split"] == "dev" and r["n_frames"] <= 600]
            rows = [tr[i] for i in rng0.choice(len(tr), cfg["dry_run"]["n_train"], replace=False)] + \
                   [dv[i] for i in rng0.choice(len(dv), cfg["dry_run"]["n_dev"], replace=False)]
        if any(r["split"] == "test" for r in rows):
            raise Stop(EXIT_REFUSED, "test item in the training rows")
        keep = {r["id"] for r in rows}
        feats = {k: v for k, v in feats.items() if k in keep}
        for r in rows:
            m, s = stats[session_key(r)]
            feats[r["id"]] = ((feats[r["id"]] - m) / s).astype(np.float32)
        train = [r for r in rows if r["split"] == "train"]
        dev = [r for r in rows if r["split"] == "dev"]
        sessions = sorted({session_key(r) for r in rows})
        model = FrontEndG(sessions, **mc).to(self.dev)
        n_par = sum(p.numel() for p in model.parameters())
        for name, items in (("train", train), ("dev", dev)):
            tl = [ctc_min_frames([SYM_ID[c] for c in r["symbols"]]) for r in items]
            ol = model.out_len(torch.tensor([r["n_frames"] for r in items])).tolist()
            self.log(f"{name}: {len(items)} items, {count_ctc_infeasible(tl, ol)} with a CTC target longer than the output")
        self.log(f"device {self.dev}, params {n_par}, MIOPEN_FIND_MODE {os.environ.get('MIOPEN_FIND_MODE')}, sessions {len(sessions)}, model {json.dumps(mc)}, "
                 f"cap {cap_h} h, dry_run {self.dry}")
        opt = torch.optim.AdamW(model.parameters(), lr=tc["lr"], weight_decay=tc["weight_decay"])
        short = curriculum_items(train, tc["curriculum_max_frames"])
        cur_e = min(tc["curriculum_epochs"], tc["epochs"])
        spe_s, spe = len(batches(short, tc["max_frames"], None)), len(batches(train, tc["max_frames"], None))
        total = cur_e * spe_s + (tc["epochs"] - cur_e) * spe
        warm = int(tc["warmup_epochs"] * (spe_s if cur_e else spe))
        self.log(f"curriculum: epochs 1-{cur_e} on {len(short)} items with <= {tc['curriculum_max_frames']} frames "
                 f"({spe_s} batches), then all {len(train)} items ({spe} batches); {total} planned steps")
        sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: lr_lambda(s, warm, total))
        ctc = nn.CTCLoss(blank=0, zero_infinity=True)
        ck, best_p = self.run / "ckpt.pt", self.run / "best.pt"
        epoch, used_s, best = 0, 0.0, (math.inf, -1)
        rng = np.random.default_rng(seed)
        if ck.exists():
            st = torch.load(ck, map_location="cpu", weights_only=False)
            if st.get("config") != {"model": mc, "train": tc, "seed": seed, "dry_run": self.dry}:
                raise Stop(EXIT_REFUSED, f"{ck} was written with another config: refuse to resume")
            model.load_state_dict(st["model"])
            opt.load_state_dict(st["opt"])
            sched.load_state_dict(st["sched"])
            epoch, used_s, best = int(st["epoch"]), float(st["used_s"]), tuple(st["best"])
            rng.bit_generator.state = st["np_rng"]
            torch.set_rng_state(st["torch_rng"])
            if self.dev.type == "cuda" and st.get("cuda_rng") is not None:
                torch.cuda.set_rng_state_all(st["cuda_rng"])
            self.log(f"resumed after epoch {epoch}, {used_s / 3600:.3f} h used, best dev PER {best[0]:.4f} (epoch {best[1]})")
        elif self.dev.type == "cuda":
            torch.cuda.manual_seed_all(seed)

        def checkpoint() -> None:
            self.save(ck, {"model": model.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(),
                           "epoch": epoch, "used_s": used_s, "best": list(best), "np_rng": rng.bit_generator.state,
                           "torch_rng": torch.get_rng_state(),
                           "cuda_rng": torch.cuda.get_rng_state_all() if self.dev.type == "cuda" else None,
                           "config": {"model": mc, "train": tc, "seed": seed, "dry_run": self.dry}})

        mpath = self.out / "metrics.jsonl"
        if mpath.exists():  # drop lines of epochs after the checkpoint (lost work of a killed attempt)
            kept = [l for l in mpath.read_text(encoding="utf-8").splitlines()
                    if l.strip() and json.loads(l)["epoch"] <= epoch]
            write_text_atomic(mpath, "".join(l + "\n" for l in kept))
        mlog = open(mpath, "a", encoding="utf-8")
        last_ck = time.time()
        capped = False
        while epoch < tc["epochs"]:
            if used_s >= cap_h * 3600:
                capped = True
                break
            t0 = time.time()
            # The epoch is the unit of resume: pause / stop are checked at the end of an epoch only.
            tot = nb = 0.0
            pool = short if epoch < cur_e else train  # length curriculum (stall check, stall-check.md)
            for b in batches(pool, tc["max_frames"], rng):
                use_mask = epoch + 1 >= tc["mask_start_epoch"]
                x, lens, sess, mode, tg, tl = collate(b, feats, model.sess_index, rng if use_mask else None,
                                                      tc["mask_spans"], tc["mask_max_frac"])
                lp, ol = model(x.to(self.dev), lens.to(self.dev), sess.to(self.dev), mode.to(self.dev))
                loss = ctc(lp.transpose(0, 1).float(), tg.to(self.dev), ol, tl.to(self.dev))
                opt.zero_grad(set_to_none=True)
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), tc["grad_clip"])
                opt.step()
                sched.step()
                tot += float(loss.detach())
                nb += 1
                if used_s + (time.time() - t0) >= cap_h * 3600:
                    capped = True
                    break
            if capped:  # partial epoch at the cap: keep the best.pt of complete epochs; do not count it
                used_s += time.time() - t0
                self.log(f"cap reached inside epoch {epoch + 1}: {used_s / 3600:.3f} h >= {cap_h} h")
                break
            epoch += 1
            ev = evaluate(model, dev, feats, self.dev, tc["max_frames"])
            used_s += time.time() - t0
            new_best = ev["per"] < best[0]
            if new_best:
                best = (ev["per"], epoch)
                self.save(best_p, {"model": model.state_dict(), "sessions": sessions, "epoch": epoch,
                                   "dev_per": ev["per"], "model_config": mc,
                                   "norm_stats": {k: (v[0].tolist(), v[1].tolist()) for k, v in stats.items()}})
            rec = {"epoch": epoch, "train_ctc": round(tot / max(1, nb), 4), "dev_per_greedy": round(ev["per"], 4),
                   "dev_blank_share": round(ev["blank"], 4), "lr": round(sched.get_last_lr()[0], 7),
                   "hours": round(used_s / 3600, 4), "best_epoch": best[1]}
            mlog.write(json.dumps(rec) + "\n")
            mlog.flush()
            self.log(json.dumps(rec))
            why = self.stop_requested()
            # ckpt.pt is written with every new best.pt, so a resume never restarts behind best.pt
            if why or new_best or time.time() - last_ck >= ck_min * 60 or epoch == tc["epochs"]:
                checkpoint()
                last_ck = time.time()
            if why:
                mlog.close()
                raise Stop(EXIT_PAUSED, f"{why} file found: checkpoint after epoch {epoch}, exit 3")
        checkpoint()
        mlog.close()
        summary = {"epochs": epoch, "planned_epochs": tc["epochs"], "hours": round(used_s / 3600, 4), "capped": capped,
                   "best_epoch": best[1], "best_dev_per": best[0], "params": n_par, "dry_run": self.dry}
        if best[1] > 0:  # dev controls at the selected epoch (dev only; the test split is never loaded)
            st = torch.load(best_p, map_location="cpu", weights_only=False)
            model.load_state_dict(st["model"])
            ev = evaluate(model, dev, feats, self.dev, tc["max_frames"])
            sh = evaluate(model, dev, feats, self.dev, tc["max_frames"], shuffle_seed=1234)
            summary.update({"dev_per_selected": round(ev["per"], 4), "dev_per_timeshuffled": round(sh["per"], 4),
                            "dev_blank_share_selected": round(ev["blank"], 4)})
        write_text_atomic(self.out / "summary.json", json.dumps(summary, indent=1))
        self.log(f"done: {json.dumps(summary)}")
        write_text_atomic(self.out / "DONE", json.dumps(summary))
        return EXIT_DONE


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(HERE / "config-gpu.json"))
    ap.add_argument("--dry-run", action="store_true", help="CPU only, tiny sizes, separate output folders")
    ap.add_argument("--out", default=None, help="override the output folder (dry run / tests)")
    ap.add_argument("--run", default=None, help="override the weights folder (dry run / tests)")
    ap.add_argument("--targets", default=None)
    a = ap.parse_args(argv)
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8"))
    out = Path(a.out) if a.out else DATA / (cfg["out"] + ("-dryrun" if a.dry_run else ""))
    run = Path(a.run) if a.run else DATA / (cfg["run"] + ("-dryrun" if a.dry_run else ""))
    targets = Path(a.targets) if a.targets else DATA / cfg["targets"]
    if a.dry_run:
        if os.environ.get("HIP_VISIBLE_DEVICES") != "-1" or os.environ.get("CUDA_VISIBLE_DEVICES") != "-1":
            print("dry run needs HIP_VISIBLE_DEVICES=-1 and CUDA_VISIBLE_DEVICES=-1", file=sys.stderr)
            return EXIT_REFUSED
        torch.set_num_threads(int(os.environ.get("OMP_NUM_THREADS", "1")))
        device = "cpu"
    else:
        ok, why = prereg_check()
        if not ok:
            print(f"refuse: {why}", file=sys.stderr)
            return EXIT_REFUSED
        if not torch.cuda.is_available():
            print("no GPU visible: refuse (use --dry-run for the CPU check)", file=sys.stderr)
            return EXIT_REFUSED
        device = "cuda"
    r = Runner(cfg, out, run, device, a.dry_run)
    if (out / "DONE").exists():
        r.log("DONE exists: nothing to do")
        return EXIT_REFUSED
    try:
        return r.main(targets)
    except Stop as s:
        r.log(str(s))
        return s.code
    except Exception:  # noqa: BLE001
        tb = traceback.format_exc()
        r.log("FAILED\n" + tb)
        write_text_atomic(out / "FAILED", tb)
        return EXIT_FAILED


if __name__ == "__main__":
    raise SystemExit(main())
