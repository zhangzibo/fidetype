"""Registered full-data Willett comparison. Queue-only GPU path and separate generated CPU fixture."""

import argparse
import math
import multiprocessing as mp
import os
import threading
import sys
import time
from collections import deque
from pathlib import Path

# -I in queue execution omits the script directory.
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "src"))

import numpy as np
import torch

from inputs import CACHE, RECIPE, R8, SLOTS, STUDY, digest, e1, f3, f3s, file_hash, head_start, slot_data, verify
from report import choices, slot_name, summary
from state import Clock, exclusive, read, write

CONFIG = read(HERE / "config.json")
CAP = CONFIG["cap_hours"] * 3600
CHECKPOINT_MINUTES = 10


class Paused(Exception):
    pass


def paused(out):
    return any((out / flag).exists() for flag in ("pause", "stop"))


def bind(path, value):
    if path.exists():
        if read(path) != value:
            raise ValueError("existing state has a different binding")
    else:
        write(path, value)


def init_model(ctx, store, arm, seed, sources, bias):
    torch.manual_seed(seed)
    model = e1.XBody(ctx.trunk, "willett", store.n_sessions)
    model.mean.copy_(torch.as_tensor(store.mean))
    model.std.copy_(torch.as_tensor(store.std))
    if arm == "E":
        e1.load_trunk(model, sources[arm])
    else:
        if arm == "I":
            f3.load_trunk_no_head(model, sources[arm])
        with torch.no_grad():
            model.head.bias[e1.BLANK] = bias
    return model.to(ctx.device)


def fit(ctx, store, sources, start, seed, arm, j, a, d, clock, total, binding, fixture_pause,
        checkpoint_minutes=CHECKPOINT_MINUTES):
    init_seed = seed + 1000 * a
    pool, labels = slot_data(store, seed, j)
    model = init_model(ctx, store, arm, init_seed, sources, start["bias"])
    c = ctx.ft
    lr = 0.0005 if arm == "R" else 0.001
    opt = R8.make_optim(model, c.weight_decay, lr)
    step, skipped = 0, 0
    tail = deque(maxlen=100)
    latest = d / "latest.pt"
    signature = [binding, seed, arm, j, a, total]
    if latest.exists():
        ck = torch.load(latest, weights_only=True, map_location="cpu")
        if ck["signature"] != signature:
            raise ValueError("checkpoint binding mismatch")
        model.load_state_dict(ck["model"])
        opt.load_state_dict(ck["opt"])
        step, skipped = ck["step"], ck["skipped"]
        tail.extend(ck["tail"])
    prior = f3s.prior_loss([labels[i] for i in pool], [store.length[i] for i in pool])
    if not math.isfinite(prior):
        raise ValueError("invalid prior")
    last_save = time.monotonic()
    while step < total:
        rng = np.random.default_rng([init_seed, R8.budget_code("all"), int(j is not None), step])
        gen = torch.Generator().manual_seed(int(rng.integers(2 ** 62)))
        torch.manual_seed(int(rng.integers(2 ** 62)))
        bi = e1.pack_batch(pool, store.length, c.max_frames, rng)
        batch = e1.collate([(store.x[i], labels[i], store.meta[i]["session"]) for i in bi])
        x = torch.from_numpy(batch["x"]).to(ctx.device)
        sess = torch.from_numpy(batch["sess"]).to(ctx.device)
        lengths = torch.from_numpy(batch["lengths"])
        for group in opt.param_groups:
            group["lr"] = e1.lr_at(step, total, lr, c.lr_min, c.warmup)
        inputs = e1.augment_w(model.normalise(x, sess), lengths, c, gen)
        lp = model(inputs, sess, normalised=True)
        loss = torch.nn.functional.ctc_loss(lp.transpose(0, 1), torch.from_numpy(batch["targets"]).to(ctx.device),
                                           lengths, torch.from_numpy(batch["target_lengths"]),
                                           blank=e1.BLANK, reduction="mean", zero_infinity=True)
        value = float(loss.detach())
        opt.zero_grad(set_to_none=True)
        if math.isfinite(value):
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), c.clip)
            opt.step()
        else:
            skipped += 1
        tail.append(value if math.isfinite(value) else None)
        step += 1
        interrupt = paused(ctx.out) or step == fixture_pause
        # The supervisor kills the worker at the hard cap. Keep the original
        # two-minute recovery interval during the last normal checkpoint window.
        interval = checkpoint_minutes * 60
        if CAP - clock.elapsed() <= interval:
            interval = min(interval, 120)
        if interrupt or step == total or time.monotonic() - last_save >= interval:
            R8.atomic_save({"signature": signature, "model": model.state_dict(), "opt": opt.state_dict(),
                            "tail": list(tail), "step": step, "skipped": skipped}, latest)
            write(d / "progress.json", {"step": step, "init_seed": init_seed})
            last_save = time.monotonic()
        if interrupt:
            raise Paused
    mean = math.fsum(tail) / 100 if len(tail) == 100 and None not in tail else None
    return {"trained": f3s.trained_rule(mean, prior, {"trained_margin": 1}), "prior": prior,
            "final_loss": mean, "last_100": list(tail), "skipped": skipped, "init_seed": init_seed,
            "steps": step, "seconds": clock.elapsed() - read(d / "start.json")["elapsed"]}


def execute(out, root, fixture, clock, fixture_pause):
    seeds = [70, 71] if fixture else list(range(70, 77))
    device = "cpu" if fixture else "cuda"
    verified, store, sources = verify(root, fixture)
    ctx = R8.ctx_from_config(RECIPE, out, device, root / CACHE)
    if fixture:
        ctx.trunk = e1.TrunkCfg(d=8, kernel=3, dilations=(1,))
        ctx.ft.max_frames = 75
    total = 100 if fixture else 6000
    start = head_start(store)
    identity = {"inputs": verified, "start": start, "generated": fixture, "seeds": seeds,
                "steps": total, "recipe": file_hash(RECIPE), "protocol": file_hash(HERE / "plan.md")}
    manifest = out / "manifest.json"
    if not manifest.exists() and any(out.glob("*-*-*/")):
        raise ValueError("existing attempts lack run manifest")
    # Earlier run manifests bound every checkpoint to an identity without a timer field.
    if not manifest.exists() or "checkpoint_minutes" in read(manifest):
        identity["checkpoint_minutes"] = CHECKPOINT_MINUTES
    bind(manifest, identity)
    checkpoint_minutes = identity.get("checkpoint_minutes", 2)
    binding = digest(identity)
    seal = out / "selection.json"
    reason = "complete"
    if not seal.exists():
        for a in range(3):
            for seed in seeds:
                for arm, j in SLOTS:
                    if paused(out):
                        raise Paused
                    slot = out / slot_name(seed, arm, j)
                    if any(read(slot / str(k) / "fit.json")["trained"] for k in range(a)):
                        continue
                    d = slot / str(a)
                    if (d / "fit.json").exists():
                        continue
                    if not (d / "start.json").exists():
                        durations = (read(p)["seconds"] for p in out.glob("*/*/fit.json"))
                        longest = max([0 if fixture else 0.57 * 3600, *durations])
                        reserve = 0 if fixture else 1800
                        if clock.cap - clock.elapsed() < longest + reserve:
                            reason = "admission cap"
                            break
                        d.mkdir(parents=True, exist_ok=True)
                        write(d / "start.json", {"elapsed": clock.elapsed()})
                    record = fit(ctx, store, sources, start, seed, arm, j, a, d, clock, total, binding, fixture_pause,
                                 checkpoint_minutes)
                    write(d / "fit.json", record)
                if reason != "complete":
                    break
            if reason != "complete":
                break
        write(seal, {"reason": reason, "binding": binding, "rows": choices(out, seeds)})
    selection = read(seal)
    if selection["binding"] != binding or choices(out, seeds) != selection["rows"]:
        raise ValueError("sealed selection differs from fit records")
    for row in selection["rows"]:
        for a in sorted({0, row["accepted"] or 0}):
            if paused(out):
                raise Paused
            if not row["attempts"]:
                continue
            d = out / row["slot"] / str(a)
            if (d / "score.json").exists():
                continue
            seed, arm, j = row["seed"], row["arm"], row["j"]
            model = init_model(ctx, store, arm, seed + a * 1000, sources, start["bias"])
            ck = torch.load(d / "latest.pt", weights_only=True, map_location="cpu")
            if ck["step"] != total or ck["signature"] != [binding, seed, arm, j, a, total]:
                raise ValueError("scoring checkpoint mismatch")
            model.load_state_dict(ck["model"])
            idx = store.splits["test"]
            raw = R8.eval_set(ctx, model, store, idx)
            score = {"run": row["slot"], "test_cer_final": raw["cer"], "test_ref": raw["ref"],
                     "test_edits_final": raw["edits"]}
            if j is None:
                score["c1_shuffled_cer"] = R8.eval_set(ctx, model, store, idx, shuffle_seed=12345)["cer"]
            write(d / "score.json", score)
    return selection["reason"]


def worker(out, root, fixture, clock, fixture_pause):
    # The parent's independent clock can stop even a blocked GPU call. If the parent is
    # killed or interrupted, its process sentinel closes and this process must also stop.
    parent = mp.parent_process()
    def stop_with_parent():
        parent.join()
        os._exit(3)
    threading.Thread(target=stop_with_parent, daemon=True).start()
    if fixture:
        torch.set_num_threads(1)
    try:
        reason = execute(out, root, fixture, clock, fixture_pause)
        result = summary(out, [70, 71] if fixture else list(range(70, 77)), reason)
        write(out / "completed.json", result)
    except Paused:
        sys.exit(3)
    except Exception as exc:
        # Error messages from loaders may contain private fields. Publish only the type.
        write(out / "error.json", {"type": type(exc).__name__})
        sys.exit(2)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--registered", action="store_true")
    mode.add_argument("--fixture-root", type=Path)
    parser.add_argument("--fixture-pause-step", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    fixture = args.fixture_root is not None
    if fixture:
        if any(os.environ.get(k) != "-1" for k in ("CUDA_VISIBLE_DEVICES", "HIP_VISIBLE_DEVICES")):
            parser.error("fixture requires both device masks set to -1")
        torch.set_num_threads(1)
        root = args.fixture_root.resolve()
        if not read(root / "p15-62-admission" / "inputs.json")["generated"]:
            parser.error("fixture requires generated inputs")
    else:
        jobs = read(HERE.parents[1] / "tools/gpu_queue/queue.json")["jobs"]
        if [j["approved"] for j in jobs if j["id"] == STUDY] != [True]:
            parser.error("study is disabled in the queue")
        if args.fixture_pause_step is not None or not torch.cuda.is_available():
            parser.error("registered mode requires GPU and fixed production settings")
        root = Path.home() / "bci-data" / "derived"
    out = root / STUDY
    if CONFIG["out"] != f"<bci-data>/derived/{STUDY}" or CAP != 45 * 3600:
        parser.error("configuration differs from registered path or cap")
    out.mkdir(parents=True, exist_ok=True)
    seeds = [70, 71] if fixture else list(range(70, 77))
    with exclusive(out):
        if (out / "DONE").exists():
            return 0
        if (out / "FAILED").exists():
            return 2
        if paused(out):
            return 3
        if not (out / "clock.json").exists() and any(
                p.name not in {"run.lock", "run.lock-journal"} for p in out.iterdir()):
            raise ValueError("refusing to reset clock on existing output")
        clock = Clock(out, CAP)
        proc = None
        try:
            write(out / "run.pid", os.getpid())
            if clock.elapsed() < CAP:
                proc = mp.get_context("spawn").Process(target=worker, args=(
                    out, root, fixture, clock, args.fixture_pause_step))
                proc.start()
                proc.join(timeout=max(0, CAP - clock.elapsed()))
            if proc is None or proc.is_alive() or clock.elapsed() >= CAP:
                if proc is not None and proc.is_alive():
                    proc.kill()
                    proc.join()
                result = summary(out, seeds, "hard cap", cached_only=True)
            elif proc.exitcode == 3:
                return 3
            elif proc.exitcode == 0:
                result = read(out / "completed.json")
            else:
                result = summary(out, seeds, "fault", score=False)
                result["charged_seconds"] = min(CAP, clock.elapsed())
                result["generated"] = fixture
                err = out / "error.json"
                result["error_type"] = read(err)["type"] if err.exists() else "WorkerExit"
                write(out / "summary.json", result)
                write(out / "FAILED", {"type": result["error_type"]})
                return 2
            result["charged_seconds"] = min(CAP, clock.elapsed())
            result["generated"] = fixture
            write(out / "summary.json", result)
            write(out / "DONE", {"disposition": result["disposition"]})
        finally:
            if proc is not None and proc.pid is not None and proc.is_alive():
                proc.kill()
                proc.join()
            clock.close()
            (out / "run.pid").unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

