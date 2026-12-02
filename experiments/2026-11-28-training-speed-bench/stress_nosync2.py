r"""GPU stress test of the fixed data feed "nosync2" (bench.PinnedRing). Our own code. NOT run on the GPU yet.

Part 1, feed only (no model): ``--feed-steps`` steps (default 300) of synthetic float16 batches through the real
prefetch thread, micro_chunks and host_collate. Every chunk is copied to the GPU with non-blocking copies, then the
GPU runs busy work (matmuls), so the host runs ahead of the GPU queue as in the bench. An exact checksum (int64 sum and
position-weighted sum of the raw bits) of each chunk is taken on the host before the copy and on the GPU after it. The
GPU is synchronised only every 25 steps (as the bench windows). Pass: zero mismatches.
``--with-old-feed`` also runs the old feed "nosync" (pinned in the thread, buffers dropped after the step) as a
control, last: mismatches there confirm the race; zero mismatches there point to another cause.

Part 2, training (real model and data, native GRU, fp32, no bf16): 50 steps of the M4-13 step (feed "base") vs 50 steps
of feed "nosync2", same seed and batch sequence (bench.run_variant). Pass: no non-finite loss, every step loss within
1e-3 (relative) of the base step, and the bench curve check.

Exit code 0 = all parts passed, 1 = a part failed, 2 = refused (another GPU job alive, no GPU). Output: one JSON file
``<out>/stress.json`` and ``<out>/run.log`` (default out: derived/speed-bench/runs/nosync2-stress).

Run (repo root; only when no other GPU job runs; about 5-10 min):
  C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-28-training-speed-bench\stress_nosync2.py
  ... --with-old-feed      (also the old-feed control, after the passing parts)
CPU logic check (GPU hidden, tiny sizes):
  ... stress_nosync2.py --cpu --out <scratch folder>
"""

from __future__ import annotations

import os
import sys

CPU = "--cpu" in sys.argv
if CPU:  # an empty string does NOT hide the GPU on this ROCm build; -1 does
    os.environ["HIP_VISIBLE_DEVICES"] = "-1"
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import argparse  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench as Bn  # noqa: E402

import numpy as np  # noqa: E402
import torch  # noqa: E402

KEYS = Bn.PinnedRing.KEYS


def checksum(x: torch.Tensor) -> torch.Tensor:
    """Exact checksum of the raw bits (on the device of ``x``): int64 sum and position-weighted sum."""
    v = x.contiguous().view(-1)
    if v.dtype == torch.float16:
        v = v.view(torch.int16)
    v = v.long()
    pos = torch.arange(v.numel(), device=v.device) % 9973 + 1
    return torch.stack([v.sum(), (v * pos).sum()])


def synth_pool(n: int, t_lo: int, t_hi: int, seed: int) -> list:
    r = np.random.default_rng(seed)
    out = []
    for i in range(n):
        T = int(r.integers(t_lo, t_hi))
        out.append((i % 3, r.standard_normal((T, 512)).astype(np.float16),
                    r.integers(1, 41, max(4, T // 40)).astype(np.int64), f"synth|{i}"))
    return out


def feed_stress(feed: str, steps: int, batch: int, pool: list, cfg, dev: str, window: int = 25, busy: int = 8,
                ring_slots: int = 8, log=print) -> dict:
    """Part 1 for one feed ("nosync2" or the old "nosync"). Returns mismatch counts and ring counters."""
    pin_thread = feed == "nosync" and dev != "cpu"

    def batch_fn(s):
        r = np.random.default_rng([7, s])
        idx = r.choice(len(pool), min(batch, len(pool)), replace=False)
        return [pool[j] for j in idx], np.random.default_rng([8, s])

    ring = Bn.PinnedRing(ring_slots, dev) if feed == "nosync2" else None
    pre = Bn.Prefetch(batch_fn, 0, steps, cfg, pin=pin_thread)
    w = torch.randn(1024, 1024, device=dev) if busy else None
    host_sums, dev_sums = [], []
    rec = {"feed": feed, "steps": steps, "chunks": 0, "mismatch_chunks": 0, "mismatch_keys": {k: 0 for k in KEYS}}
    t0 = time.perf_counter()
    try:
        s = 0
        while s < steps:
            n_w = min(window, steps - s)
            host_sums, dev_sums = [], []
            for _ in range(n_w):
                nb, hosts = pre.get()
                for h in hosts:
                    host_sums.append(torch.stack([checksum(h[k]) for k in KEYS]))  # before any copy is queued
                    src = ring.stage(h) if ring is not None else h
                    try:
                        d = {k: src[k].to(dev, non_blocking=dev != "cpu") for k in KEYS}
                    finally:
                        if ring is not None:
                            ring.record()
                    dev_sums.append(torch.stack([checksum(d[k]) for k in KEYS]))
                    if w is not None:  # keep the GPU queue long: the host runs ahead, as in the bench
                        y = w
                        for _ in range(busy):
                            y = torch.tanh(y @ w)
                    del d, src, h
                del hosts
                s += 1
            got = torch.stack(dev_sums).cpu()  # the only sync: once per window
            if dev != "cpu":
                torch.cuda.synchronize()
            want = torch.stack(host_sums)
            bad = (got != want).any(-1)  # (chunks, keys)
            rec["chunks"] += int(want.shape[0])
            rec["mismatch_chunks"] += int(bad.any(-1).sum())
            for j, k in enumerate(KEYS):
                rec["mismatch_keys"][k] += int(bad[:, j].sum())
            log(f"[feed {feed}] step {s}/{steps}: chunks {rec['chunks']}, mismatches {rec['mismatch_chunks']}")
    finally:
        pre.close()
        if ring is not None:
            ring.drain()
    rec["sec"] = round(time.perf_counter() - t0, 1)
    if ring is not None:
        rec.update(ring_slots=ring.n, ring_waits=ring.waits, ring_allocs=ring.allocs, ring_stages=ring.i)
    rec["ok"] = rec["mismatch_chunks"] == 0 and rec["chunks"] > 0
    return rec


def train_compare(dev: str, out, steps: int, dry: dict, log=print) -> dict:
    """Part 2: feed "base" vs feed "nosync2", native GRU, fp32, same seed and batches (bench.run_variant)."""
    tr = Bn.load_items(int(dry.get("item_stride", Bn.CFG["data"]["item_stride"])), dry.get("max_bins"))
    cfg = Bn.model_cfg(len(Bn.T.sessions()), dry.get("model"))
    batch = int(dry.get("batch", Bn.TC["batch"]))
    win = int(dry.get("window", 25))
    env = {"dev": dev, "cfg": cfg, "tr": tr, "la": int(Bn.CFG["lookahead_bins"]), "seed": int(Bn.CFG["seed"]),
           "window": win, "batch": batch, "priority": Bn.CFG["priority"], "load_n": 0, "steps_override": steps,
           "base_batch": int(Bn.TC["batch"]), "grad": {}}
    Bn.TC["batch"] = batch
    Bn.M.bucket_batch.by_id = {id(x): x for x in tr}
    log(f"[train] items {len(tr)} batch {batch} steps {steps} dev {dev}")
    res = {}
    for name, feed in (("base", "base"), ("nosync2", "nosync2")):
        v = {"name": f"stress_{name}", "gru": "native", "feed": feed, "amp": None, "steps": steps}
        res[name] = Bn.run_variant(v, env, out)
        log(f"[train] {name}: s/step {res[name]['s_per_step_median']:.4f} nonfinite {res[name]['nonfinite']}")
    a, b = res["base"]["losses"], res["nosync2"]["losses"]
    rel = [abs(x - y) / max(1e-9, abs(x)) for x, y in zip(a, b)]
    cc = Bn.curve_check(a, b, win, Bn.CFG["curve_check"], None, False)
    rec = {"steps": steps, "items": len(tr), "batch": batch, "rel_max": float(np.max(rel)) if rel else None,  # np.max: a NaN gives NaN (max() can skip it)
           "nonfinite_base": res["base"]["nonfinite"], "nonfinite_nosync2": res["nosync2"]["nonfinite"],
           "s_per_step_base": res["base"]["s_per_step_median"], "s_per_step_nosync2": res["nosync2"]["s_per_step_median"],
           "ring": {k: res["nosync2"].get(k) for k in ("ring_slots", "ring_waits", "ring_allocs", "ring_stages")},
           "curve_check": cc, "losses_base": a, "losses_nosync2": b}
    rec["ok"] = (len(a) == len(b) == steps and rec["nonfinite_base"] == 0 and rec["nonfinite_nosync2"] == 0
                 and rec["rel_max"] is not None and bool(np.isfinite(rec["rel_max"])) and rec["rel_max"] <= 1e-3
                 and cc["ok"])
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="stress_nosync2.py")
    ap.add_argument("--cpu", action="store_true", help="logic check on the CPU (GPU hidden, tiny sizes)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--feed-steps", type=int, default=None)
    ap.add_argument("--train-steps", type=int, default=None)
    ap.add_argument("--with-old-feed", action="store_true", help="also the old feed 'nosync' as a control (last)")
    a = ap.parse_args(argv)
    out_d = Path(a.out) if a.out else Path(Bn.CFG["out"]) / "runs" / "nosync2-stress"
    out = Bn.Out(out_d)  # refuses p15-49 / e2 paths
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    if not a.cpu:
        if dev == "cpu":
            out.log("no GPU visible: nothing done")
            return 2
        live = Bn.other_gpu_jobs()
        if live:
            out.log(f"refused: another GPU job is alive: {live}")
            return 2
    dry = Bn.CFG["dry_run"] if a.cpu else {}
    torch.set_num_threads(int(dry.get("torch_threads", Bn.CFG["torch_threads"])))
    Bn.set_priority(Bn.CFG["priority"])
    feed_steps = a.feed_steps or (6 if a.cpu else 300)
    train_steps = a.train_steps or (6 if a.cpu else 50)
    cfg = Bn.model_cfg(len(Bn.T.sessions()), dry.get("model"))
    pool = synth_pool(24, 100, 300, 0) if a.cpu else synth_pool(256, 300, 2500, 0)
    batch = 4 if a.cpu else int(Bn.TC["batch"])
    out.log(f"start dev={dev} torch={torch.__version__} hip={getattr(torch.version, 'hip', None)} cpu={a.cpu} "
            f"feed_steps={feed_steps} train_steps={train_steps} batch={batch} old_feed={a.with_old_feed}")
    rep = {"dev": dev, "torch": torch.__version__, "hip": getattr(torch.version, "hip", None)}
    rep["feed_nosync2"] = feed_stress("nosync2", feed_steps, batch, pool, cfg, dev, window=2 if a.cpu else 25,
                                      busy=0 if a.cpu else 8, ring_slots=int(Bn.CFG.get("nosync2_ring_slots", 8)),
                                      log=out.log)
    out.save("stress.json", rep)
    rep["train"] = train_compare(dev, out, train_steps, dry, log=out.log)
    out.save("stress.json", rep)
    if a.with_old_feed:  # last: on the GPU it may leave the process state broken
        try:
            rep["feed_old_nosync_control"] = feed_stress("nosync", feed_steps, batch, pool, cfg, dev,
                                                         window=2 if a.cpu else 25, busy=0 if a.cpu else 8,
                                                         log=out.log)
        except Exception as ex:  # noqa: BLE001  (a crash of the old feed is a control result)
            rep["feed_old_nosync_control"] = {"error": f"{type(ex).__name__}: {str(ex)[:500]}"}
    ok = bool(rep["feed_nosync2"]["ok"] and rep["train"]["ok"])
    rep["ok"] = ok
    out.save("stress.json", rep)
    out.log(f"done: ok={ok} feed={json.dumps({k: rep['feed_nosync2'][k] for k in ('chunks', 'mismatch_chunks')})} "
            f"train rel_max={rep['train']['rel_max']} control={json.dumps(rep.get('feed_old_nosync_control', {}).get('mismatch_chunks'))}")
    out.close()
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        code = main()
    except Exception:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        code = 1
    Bn.hard_exit(code)  # skips the HIP DLL-detach hang at exit
