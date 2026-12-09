r"""Training-speed benchmark of the F3 causal-conv trainer (f3s.py target runs; see audit.md and README.md). Our own code.

It times a few hundred steps of each speed-up candidate on the real target-run model (per-session input layers ->
P_in -> 8 causal blocks, d 512 -> head, CTC) and the real H2 train-pool trials, with numerics checks against the
unchanged f3s step:

  A_base / A_repeat     the f3s target_run step as it is (step_fn + train_loop body); A_repeat = noise floor
  B_prefetch            same maths and random numbers; host part (sampler, collate, augment_w CPU draws) in a
                        prefetch thread, pinned buffers, non-blocking copies, loss read once per window
  C_dwfast              depthwise conv in the (B, T, d) layout with a hand-written backward (fastconv.py), f3s feed
  D_dwfast_prefetch     C + B
  S_shift               the existing conv_impl "shift" of emgdec (reference; P11-01 found it slower)
  E_best_fusedadam      the fastest passing of B / C / D + AdamW(fused=True)   (float rounding only)
  F_best_bf16           the fastest passing of B / C / D + bf16 autocast       (changes results: information only)

Before the variants, ``parts`` times the pieces of one step with CUDA events (host prep, model forward + backward,
the depthwise conv per dilation in both layouts, the feed-forward, CTC, clip + AdamW).

f3s.py, e1.py and emgdec.py are imported unchanged (read only). The model is built by ``f3s.init_target`` (arm R).
Data: the P15-54 H2 cache (read only), train pool only (the first ``budget`` trials of each session); no eval or test
trial is read. The job writes only to ``config.json["out"]`` (run.log, curve.jsonl, parts.json, grad_checks.json,
variants/*.json, results.json, gpu_clock.json, viewer.json, DONE / FAILED / STOPPED). No checkpoint, no model.

Exit codes: 0 done, 2 refused (usage, DONE exists, pause/stop file at start, another GPU job alive), 3 paused,
4 no GPU visible, 5 data stop (A_base loss not finite). Other errors: FAILED with the traceback, exit code 1.

CPU dry run (tiny model, cropped trials, a scratch folder, no GPU):
  C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-29-conv-speed-bench\bench.py --dry-run --out <scratch>
"""

from __future__ import annotations

import os
import sys

DRY = "--dry-run" in sys.argv
if DRY:  # hide the GPU before torch loads (an empty string does NOT hide it on this ROCm build; -1 does)
    os.environ["HIP_VISIBLE_DEVICES"] = "-1"
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
# MIOPEN_FIND_MODE is left as the F3 runs have it (not set), so A_base times the production path.

import argparse  # noqa: E402
import contextlib  # noqa: E402
import ctypes  # noqa: E402
import importlib.util  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
F3S_DIR = ROOT / "experiments" / "2026-11-25-f3-small-data-falcon"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(F3S_DIR))
sys.path.insert(0, str(HERE))
CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))

import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402

import f3s  # noqa: E402  (P15-54 runner, unchanged)
from fidetype.utils.atomic import replace_retry  # noqa: E402
import fastconv as FC  # noqa: E402

e1, R8, ED = f3s.e1, f3s.R8, f3s.ED
FORBIDDEN = ("p15-49", "e2-self-teaching", "p15-54", "f3-emg-seeds", "f3-same-user", "derived/speed-bench/")
NORMAL, BELOW_NORMAL = 0x00000020, 0x00004000


class Paused(Exception):
    pass


class DataStop(Exception):
    pass


# ---------------------------------------------------------------------------------------------------------------------
# small helpers (as the GRU bench)
# ---------------------------------------------------------------------------------------------------------------------


def check_out_dir(d: Path) -> None:
    s = str(d).replace("\\", "/").lower() + "/"
    if any(f in s for f in FORBIDDEN):
        raise AssertionError(f"refusing to write to {d}")


class Out:
    def __init__(self, d: Path):
        self.d = Path(d)
        check_out_dir(self.d)
        self.d.mkdir(parents=True, exist_ok=True)
        (self.d / "variants").mkdir(exist_ok=True)
        self.logf = open(self.d / "run.log", "a", encoding="utf-8")
        self.curvef = open(self.d / "curve.jsonl", "a", encoding="utf-8")

    def log(self, *a) -> None:
        line = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(map(str, a))
        self.logf.write(line + "\n")
        self.logf.flush()
        print(line, flush=True)

    def curve(self, rec: dict) -> None:
        self.curvef.write(json.dumps(rec) + "\n")
        self.curvef.flush()

    def save(self, name: str, obj) -> None:
        p = self.d / name
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(obj, indent=1, default=float), encoding="utf-8")
        replace_retry(tmp, p, log=self.log)

    def load(self, name: str, default=None):
        p = self.d / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default

    def flag(self) -> str | None:
        for f in ("pause", "stop"):
            if (self.d / f).exists():
                return f
        return None

    def close(self) -> None:
        self.logf.close()
        self.curvef.close()


def set_priority(name: str) -> None:
    if sys.platform != "win32":
        return
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = ctypes.c_void_p
    k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.SetPriorityClass(k32.GetCurrentProcess(), NORMAL if name == "normal" else BELOW_NORMAL)


def pid_alive(pid: int) -> bool:
    """True if ``pid`` runs (Windows: any image; the GPU jobs are python.exe, but a reused pid of another program
    also counts, so the bench refuses rather than starts next to an unknown job)."""
    if pid <= 0 or pid == os.getpid():
        return False
    if sys.platform == "win32":
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return str(pid) in r.stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def other_gpu_jobs(queue_file: Path | None = None, extra_pid_files: list[str] | None = None) -> list[str]:
    """Live pids of the GPU queue's guard files and job pid files (tools/gpu_queue/queue.json, read only), plus
    ``extra_pid_files`` (config). A pid file that exists but cannot be read counts as alive (refuse)."""
    qf = queue_file or (ROOT / "tools" / "gpu_queue" / "queue.json")
    q = json.loads(Path(qf).read_text(encoding="utf-8"))
    files = list(q.get("guard_pid_files", [])) + [j["pid_file"] for j in q.get("jobs", []) if j.get("pid_file")]
    files += list(extra_pid_files or [])
    live, seen = [], set()
    for f in files:
        p = Path(os.path.expanduser(f))
        if str(p).lower() in seen:
            continue
        seen.add(str(p).lower())
        if not p.exists():
            continue
        try:
            pid = int(p.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            live.append(f"{p} (unreadable)")
            continue
        if pid_alive(pid):
            live.append(f"{p} (pid {pid})")
    return live


def register_viewer(out: Path, total_steps: int, names: list[str]) -> None:
    spec = importlib.util.spec_from_file_location("lv_register", ROOT / "tools" / "live_view" / "register.py")
    reg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reg)
    reg.register(out, "Training speed bench (F3 conv trainer)", kind="generic", run_log="run.log",
                 curve_log="curve.jsonl", pid_file="run.pid", total_steps=total_steps, total_runs=len(names),
                 stages=[(n, n, "") for n in names], gpu=not DRY, task="conv training-speed audit",
                 note="experiments/2026-11-29-conv-speed-bench; a step that goes back = the next variant")


def sync(dev: str) -> None:
    if dev != "cpu":
        torch.cuda.synchronize()


# ---------------------------------------------------------------------------------------------------------------------
# the f3s target run, set up as target_run does (arm R, stage s2, normal labels, attempt 0)
# ---------------------------------------------------------------------------------------------------------------------


class Job:
    """Everything target_run builds before its loop. ``env`` is an f3s.Env; ``spec``: budget, seed, lr, sessions."""

    def __init__(self, env, budget: int, seed: int, lr: float, sessions: list[str], stage_code: int = 2):
        cfg, t = env.cfg, env.cfg["target"]
        self.env, self.dev = env, env.device
        self.budget, self.seed, self.lr = int(budget), int(seed), float(lr)
        self.dates = list(sessions)
        self.pool, _ev = env.h2.split(self.dates, self.budget, int(env.roles["test_last"]))  # eval trials unused
        sidx = {dd: k for k, dd in enumerate(self.dates)}
        self.sess_of = {i: sidx[env.h2.meta[i]["date"]] for i in self.pool}
        mean, std = f3s.norm_stats([(self.sess_of[i], env.h2.x20[i]) for i in self.pool], len(self.dates),
                                   int(cfg["model"]["n_h2"]), float(cfg["model"]["std_floor"]))
        self.mean_t, self.std_t = torch.from_numpy(mean).to(self.dev), torch.from_numpy(std).to(self.dev)
        self.tgt = {i: env.h2.tgt[i] for i in self.pool}
        self.total = int(t["steps"][str(self.budget)])
        self.aug = f3s.aug_cfg(cfg)
        self.rng_key = [self.seed, self.budget, 0, stage_code]
        self.lr_min, self.warmup, self.clip = float(t["lr_min"]), int(t["warmup"]), float(t["clip"])
        self.wd = float(t["weight_decay"])

    def build(self, dw: str = "torch", fused_adam: bool = False):
        model = f3s.init_target(self.env, "R", self.seed, len(self.dates))
        if dw != "torch":
            FC.set_dw_mode(model, dw)
        if fused_adam:
            decay, no_decay = [], []
            for n, p in model.named_parameters():
                (no_decay if p.ndim < 2 or "norm" in n else decay).append(p)
            opt = torch.optim.AdamW([{"params": decay, "weight_decay": self.wd},
                                     {"params": no_decay, "weight_decay": 0.0}], lr=self.lr, fused=True)
        else:
            opt = R8.make_optim(model, self.wd, self.lr)
        return model, opt

    def lr_at(self, step: int) -> float:
        return e1.lr_at(step, self.total, self.lr, self.lr_min, self.warmup)

    def step_fn(self, model, step: int):
        """f3s target_run.step_fn, line for line."""
        env = self.env
        rng = np.random.default_rng(self.rng_key + [step])
        gen = torch.Generator().manual_seed(int(rng.integers(2 ** 62)))
        torch.manual_seed(int(rng.integers(2 ** 62)))
        bi = e1.pack_batch(self.pool, env.h2.length, env.max_frames(), rng)
        b = e1.collate([(env.h2.frames(i), self.tgt[i], self.sess_of[i]) for i in bi])
        sess = torch.from_numpy(b["sess"]).to(env.device)
        x = f3s.normalise(torch.from_numpy(b["x"]).to(env.device), sess, self.mean_t, self.std_t)
        x = e1.augment_w(x, torch.from_numpy(b["lengths"]), self.aug, gen)
        lp = model(x, "h2", sess)
        return F.ctc_loss(lp.transpose(0, 1), torch.from_numpy(b["targets"]).to(env.device),
                          torch.from_numpy(b["lengths"]), torch.from_numpy(b["target_lengths"]),
                          blank=e1.BLANK, reduction="mean", zero_infinity=True)

    def host(self, step: int, pin: bool = False) -> dict:
        return FC.host_batch(step, self.rng_key, self.pool, self.env.h2, self.tgt, self.sess_of,
                             self.env.max_frames(), self.aug, e1, pin=pin)

    def split_loss(self, model, h: dict):
        x, sess, tg = FC.device_batch(h, self.dev, self.mean_t, self.std_t, self.aug, f3s.normalise)
        lp = model(x, "h2", sess)
        return F.ctc_loss(lp.transpose(0, 1), tg, h["lengths"], h["target_lengths"], blank=e1.BLANK,
                          reduction="mean", zero_infinity=True)


def train_body(model, opt, loss, clip: float, defer: bool):
    """The f3s train_loop body after step_fn: zero_grad, finite check (a host sync, kept), backward, clip, step.
    Returns the loss as a float (defer False, as f3s) or as a GPU tensor (defer True: read once per window);
    None = skipped (non-finite)."""
    opt.zero_grad(set_to_none=True)
    if loss is not None and torch.isfinite(loss):
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), clip)
        opt.step()
        return loss.detach() if defer else float(loss.detach())
    return None


# ---------------------------------------------------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------------------------------------------------


def grad_check(job: Job, mode: str, tol: dict, step: int = 0) -> dict:
    """One fixed batch, dropout off: output, loss and every gradient of dw mode ``mode`` vs 'torch'. Also the
    train-mode output with the same random numbers (equal only if the dropout masks are the same; reported)."""
    rec = {"mode": mode, "ok": False}
    try:
        h = job.host(step)
        res = {}
        for m in ("torch", mode):
            model, _ = job.build(m)
            model.eval()
            loss = job.split_loss(model, h)
            x, sess, _ = FC.device_batch(h, job.dev, job.mean_t, job.std_t, job.aug, f3s.normalise)
            with torch.no_grad():
                out = model(x, "h2", sess).float().cpu()
            loss.backward()
            grads = {k: p.grad.detach().float().cpu() for k, p in model.named_parameters() if p.grad is not None}
            model.train()
            with torch.no_grad():
                torch.manual_seed(job.seed + 1)
                tr = model(x, "h2", sess).float().cpu()
            res[m] = (out, float(loss.detach()), grads, tr)
            del model
        (a, la, ga, ta), (b, lb, gb, tb) = res["torch"], res[mode]
        rec["out_rel"] = float((a - b).norm() / a.norm().clamp_min(1e-12))
        rec["loss_rel"] = abs(la - lb) / max(1e-12, abs(la))
        rec["train_mode_out_rel"] = float((ta - tb).norm() / ta.norm().clamp_min(1e-12))
        rel = {k: float((ga[k] - gb[k]).norm() / ga[k].norm().clamp_min(1e-12)) for k in ga if k in gb}
        worst = max(rel, key=rel.get)
        rec.update(grad_rel_max=rel[worst], grad_rel_worst=worst, n_grads=len(rel), missing=sorted(set(ga) ^ set(gb)))
        rec["ok"] = bool(rec["out_rel"] <= tol["out_rel_tol"] and rec["grad_rel_max"] <= tol["grad_rel_tol"]
                         and not rec["missing"])
    except Exception as ex:  # noqa: BLE001
        rec["error"] = f"{type(ex).__name__}: {str(ex)[:500]}"
    return rec


def curve_check(ref: list[float], got: list[float], win: int, ck: dict, floor: float | None, loose: bool) -> dict:
    n = min(len(ref), len(got))
    if n == 0:
        return {"ok": False, "reason": "no steps"}
    first = [abs(a - b) / max(1e-9, abs(a)) for a, b in zip(ref[:ck["first_steps"]], got[:ck["first_steps"]])]
    wins = []
    for s in range(0, n - win + 1, win):
        ma, mb = float(np.mean(ref[s:s + win])), float(np.mean(got[s:s + win]))
        wins.append(abs(ma - mb) / max(1e-9, abs(ma)))
    tol = max(ck["window_rel_tol_min"], ck["floor_factor"] * (floor or 0.0)) * (3.0 if loose else 1.0)
    ok = (max(wins) <= tol if wins else True) and (loose or max(first) <= ck["first_step_rel_tol"])
    return {"ok": bool(ok), "steps_compared": n, "first_step_rel_max": max(first), "window_rel": wins,
            "window_rel_max": max(wins) if wins else None, "tol": tol, "loose": loose}


# ---------------------------------------------------------------------------------------------------------------------
# parts: where the time of one step goes
# ---------------------------------------------------------------------------------------------------------------------


def _time(fn, dev: str, reps: int) -> float:
    """Median ms of ``fn`` over ``reps`` calls (after 2 warm-up calls), GPU synchronised around each call."""
    for _ in range(2):
        fn()
    ts = []
    for _ in range(reps):
        sync(dev)
        t0 = time.perf_counter()
        fn()
        sync(dev)
        ts.append(1000.0 * (time.perf_counter() - t0))
    return float(np.median(ts))


def parts(job: Job, reps: int) -> dict:
    dev = job.dev
    rec: dict = {}
    hs = [job.host(s) for s in range(reps)]
    t = []
    for s in range(reps):
        t0 = time.perf_counter()
        job.host(s)
        t.append(1000.0 * (time.perf_counter() - t0))
    rec["host_prep_ms"] = float(np.median(t))
    rec["batch_frames_padded_mean"] = float(np.mean([h["frames"] for h in hs]))
    rec["batch_frames_real_mean"] = float(np.mean([int(h["lengths"].sum()) for h in hs]))
    rec["batch_n_mean"] = float(np.mean([h["n"] for h in hs]))
    h = max(hs, key=lambda q: q["frames"])  # a large batch (fixed)
    for mode in ("torch", "fast", "shift"):
        model, opt = job.build(mode)
        model.train()

        def fb():
            loss = job.split_loss(model, h)
            opt.zero_grad(set_to_none=True)
            loss.backward()

        rec[f"model_fwd_bwd_ms_{mode}"] = _time(fb, dev, reps)
        if mode == "torch":
            def st():
                torch.nn.utils.clip_grad_norm_(model.parameters(), job.clip)
                opt.step()
            rec["clip_adamw_ms"] = _time(st, dev, reps)
            x, sess, tg = FC.device_batch(h, dev, job.mean_t, job.std_t, job.aug, f3s.normalise)
            with torch.no_grad():
                feats = model.features(x, "h2", sess)
            lp = F.log_softmax(model.head(feats).float(), dim=-1).detach().requires_grad_(True)

            def ctc():
                lp.grad = None
                F.ctc_loss(lp.transpose(0, 1), tg, h["lengths"], h["target_lengths"], blank=0, reduction="mean",
                           zero_infinity=True).backward()
            rec["ctc_fwd_bwd_ms"] = _time(ctc, dev, reps)
            blk = model.blocks[0]
            hin = feats.detach().requires_grad_(True)

            def ffb():
                hin.grad = None
                blk.ff(F.gelu(hin)).sum().backward()
            rec["block_ff_fwd_bwd_ms"] = _time(ffb, dev, reps)
            for dil in sorted({int(b.dil) for b in model.blocks}):
                b = next(q for q in model.blocks if int(q.dil) == dil)

                def conv_torch():
                    hin.grad = None
                    hp = F.pad(hin.transpose(1, 2), (b.pad, 0))
                    torch.nn.functional.conv1d(hp, b.dw.weight, b.dw.bias, dilation=b.dil,
                                               groups=b.dw.groups).transpose(1, 2).sum().backward()

                def conv_fast():
                    hin.grad = None
                    FC.dw_conv_btd(hin, b.dw, b.dil).sum().backward()
                rec[f"dwconv_fwd_bwd_ms_torch_dil{dil}"] = _time(conv_torch, dev, reps)
                rec[f"dwconv_fwd_bwd_ms_fast_dil{dil}"] = _time(conv_fast, dev, reps)
        del model, opt
        if dev != "cpu":
            torch.cuda.empty_cache()
    rec["shape"] = [h["n"], h["frames"] // max(1, h["n"])]
    return rec


# ---------------------------------------------------------------------------------------------------------------------
# one variant
# ---------------------------------------------------------------------------------------------------------------------


def run_variant(v: dict, env: dict, out: Out) -> dict:
    job, dev, win = env["job"], env["dev"], env["window"]
    steps = int(env.get("steps_override") or v["steps"])
    best = env.get("best") or {}
    dw = best.get("dw", "torch") if v["dw"] == "best" else v["dw"]
    feed = best.get("feed", "base") if v["feed"] == "best" else v["feed"]
    rec = {"name": v["name"], "dw": dw, "feed": feed, "amp": v.get("amp"), "fused_adam": bool(v.get("fused_adam")),
           "steps": steps}
    if dw in ("fast", "shift") and not env["grad"].get(dw, {}).get("ok"):
        return {**rec, "status": "skipped", "reason": f"{dw} grad check did not pass"}
    amp_dtype = torch.bfloat16 if v.get("amp") == "bf16" else None

    def amp():
        if amp_dtype is None or dev == "cpu":
            return contextlib.nullcontext()
        return torch.autocast("cuda", dtype=amp_dtype)

    model, opt = job.build(dw, fused_adam=bool(v.get("fused_adam")))
    model.train()
    pre = FC.Prefetch(lambda s: job.host(s, pin=dev != "cpu"), 0, steps) if feed == "prefetch" else None
    hold = FC.HostHold(dev)
    losses, wins, enqueue, frames = [], [], [], []
    if dev != "cpu":
        torch.cuda.reset_peak_memory_stats()
    t_all = time.perf_counter()
    try:
        s = 0
        while s < steps:
            sync(dev)
            t0 = time.perf_counter()
            pend = []
            n_w = min(win, steps - s)
            for _ in range(n_w):
                tq = time.perf_counter()
                model.train()
                for g in opt.param_groups:
                    g["lr"] = job.lr_at(s)
                if feed == "prefetch":
                    h = pre.get(s)
                    with amp():
                        loss = job.split_loss(model, h)
                    hold.add(h)  # keep the pinned buffers until their copies are done
                    frames.append(h["frames"])
                    pend.append(train_body(model, opt, loss, job.clip, defer=True))
                else:
                    with amp():
                        loss = job.step_fn(model, s)
                    pend.append(train_body(model, opt, loss, job.clip, defer=False))
                enqueue.append(time.perf_counter() - tq)
                s += 1
            vals = [float("nan") if x is None else float(x) for x in pend]  # one read per window (deferred tensors)
            sync(dev)
            hold.release(wait=True)
            dt = (time.perf_counter() - t0) / n_w
            losses += vals
            wins.append(dt)
            out.curve({"variant": v["name"], "step": s, "train_loss": round(float(np.nanmean(vals)), 5)
                       if any(math.isfinite(x) for x in vals) else None, "s_per_step": round(dt, 4),
                       "total_steps": steps})
            if v["name"] == "A_base" and not all(math.isfinite(x) for x in vals):
                raise DataStop(f"A_base: non-finite loss in steps {s - n_w}..{s}")
            f = out.flag()
            if f:
                raise Paused(f)
    finally:
        if pre:
            pre.close()
        sync(dev)
        hold.release(wait=True)
    med = float(np.median(wins[1:] if len(wins) > 1 else wins))
    rec.update(status="done", s_per_step_median=med, s_per_step_mean=float(np.mean(wins)), window_s_per_step=wins,
               s_first_window=wins[0], wall_s=time.perf_counter() - t_all,
               cpu_enqueue_s_median=float(np.median(enqueue[win:] or enqueue)), losses=losses,
               peak_mem_gb=(torch.cuda.max_memory_allocated() / 1e9) if dev != "cpu" else None,
               nonfinite=int(sum(not math.isfinite(x) for x in losses)))
    del model, opt
    if dev != "cpu":
        torch.cuda.empty_cache()
    return rec


# ---------------------------------------------------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------------------------------------------------


def summarise(res: dict, env: dict) -> dict:
    base = res.get("A_base", {}).get("s_per_step_median")
    rows = []
    for name, r in res.items():
        row = {k: r.get(k) for k in ("name", "status", "reason", "dw", "feed", "amp", "fused_adam",
                                     "s_per_step_median", "s_first_window", "cpu_enqueue_s_median", "peak_mem_gb",
                                     "nonfinite", "error")}
        if base and r.get("s_per_step_median"):
            row["speedup_vs_A"] = base / r["s_per_step_median"]
        row["curve_check"] = r.get("curve_check")
        rows.append(row)
    return {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "device": env["device_name"], "torch": torch.__version__,
            "hip": getattr(torch.version, "hip", None), "dry_run": DRY, "miopen_find_mode":
            os.environ.get("MIOPEN_FIND_MODE"), "n_pool": len(env["job"].pool), "parts": env.get("parts"),
            "grad_checks": env["grad"], "best": env.get("best"), "noise_floor": env.get("floor"), "variants": rows}


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="CPU, tiny model, cropped trials, few steps")
    ap.add_argument("--out", default=None, help="output folder (required with --dry-run)")
    ap.add_argument("--only", default=None, help="comma-separated variant names")
    ap.add_argument("--run", default=None, help="run name: write to <out>/runs/<name>")
    ap.add_argument("--cap-min", type=float, default=None, help="GPU cap of this run in minutes (<= config cap)")
    return ap.parse_args(argv)


def out_dir_of(a) -> Path:
    d = Path(a.out or CFG["out"])
    if a.run:
        assert a.run.replace("-", "").replace("_", "").isalnum(), a.run
        d = d / "runs" / a.run
    return d


def main(argv=None) -> int:
    a = parse_args(argv)
    if a.dry_run and not a.out:
        print("--dry-run needs --out <scratch folder>", file=sys.stderr)
        return 2
    if a.only:
        unknown = set(a.only.split(",")) - {v["name"] for v in CFG["variants"]}
        if unknown:
            print(f"--only: unknown variants {sorted(unknown)}", file=sys.stderr)
            return 2
    out_dir = out_dir_of(a)
    if not a.dry_run:
        base = Path(CFG["out"])
        assert out_dir == base or (out_dir.parent.parent == base and out_dir.parent.name == "runs"), out_dir
        assert base.name == "conv-speed-bench", base
    if (out_dir / "DONE").exists():
        print(f"{out_dir / 'DONE'} exists: the bench is finished", file=sys.stderr)
        return 2
    out = Out(out_dir)
    try:
        return _main(a, out)
    finally:
        out.close()


def make_job(dev: str, dry: dict):
    f3cfg = json.loads((F3S_DIR / "config.json").read_text(encoding="utf-8"))
    d = CFG["data"]
    roles = json.loads(Path(d["roles"]).read_text(encoding="utf-8"))
    t = dict(f3cfg["trunk"])
    t.update(dry.get("trunk", {}))
    t["dilations"] = tuple(t["dilations"])
    env = f3s.Env(cfg=f3cfg, out=Path(CFG["out"]), device=dev, trunk=e1.TrunkCfg(**t), roles=roles)
    env.h2 = f3s.H2Store.load(Path(d["h2_cache"]), crop=dry.get("crop"))
    if dry.get("max_frames"):
        env.max_frames_override = int(dry["max_frames"])
    sessions = roles[d["sessions"]]
    return Job(env, int(d["budget"]), int(CFG["seed"]), float(CFG["lr"]), sessions)


def _main(a, out: Out) -> int:
    dry = CFG["dry_run"] if a.dry_run else {}
    variants = [v for v in CFG["variants"] if not a.only or v["name"] in a.only.split(",")]
    f = out.flag()
    if f:
        out.log(f"{f} file present at start: exit without work (remove it first)")
        return 2
    if not a.dry_run:
        live = other_gpu_jobs(extra_pid_files=CFG["refuse_if_alive"])
        if live:
            out.log(f"refused: another GPU job is alive: {live}")
            return 2
    steps_of = (lambda v: int(dry["steps"])) if dry else (lambda v: int(v["steps"]))
    register_viewer(out.d, sum(steps_of(v) for v in variants), [v["name"] for v in variants])
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    if not a.dry_run and dev == "cpu":
        out.log("no GPU visible (torch.cuda.is_available() is False): check the ROCm venv; nothing done")
        return 4
    R8.keep_awake(True)
    torch.set_num_threads(int(dry.get("torch_threads", CFG["torch_threads"])))
    set_priority(dry.get("priority", CFG["priority"]))
    clock = out.load("gpu_clock.json", {"seconds": 0.0, "launches": 0})
    clock["launches"] += 1
    t_launch = time.time()
    cap_s = 60.0 * float(dry.get("gpu_cap_min", CFG["gpu_cap_min"]))
    if a.cap_min is not None:
        cap_s = min(cap_s, 60.0 * float(a.cap_min))

    def clock_now() -> float:
        return clock["seconds"] + (time.time() - t_launch)

    def save_clock():
        out.save("gpu_clock.json", {**clock, "seconds": clock_now(), "cap_s": cap_s})

    t0 = time.time()
    job = make_job(dev, dry)
    env = {"dev": dev, "job": job, "window": int(dry.get("window", CFG["window"])),
           "steps_override": dry.get("steps"), "device_name": torch.cuda.get_device_name(0) if dev != "cpu" else "cpu"}
    out.log(f"start dev={dev} ({env['device_name']}) torch={torch.__version__} hip={getattr(torch.version, 'hip', None)} "
            f"dry_run={a.dry_run} pool={len(job.pool)} budget={job.budget} sessions={job.dates} "
            f"max_frames={job.env.max_frames()} trunk={json.dumps(e1.cfg_json(job.env.trunk))} "
            f"load_s={time.time() - t0:.1f} cap_min={cap_s / 60:.0f} clock_s={clock['seconds']:.0f} "
            f"MIOPEN_FIND_MODE={os.environ.get('MIOPEN_FIND_MODE')} run={a.run} only={a.only}")
    env["parts"] = out.load("parts.json")
    if env["parts"] is None and CFG.get("parts", True):
        t1 = time.time()
        try:
            env["parts"] = {**parts(job, int(dry.get("parts_reps", CFG["parts_reps"]))), "sec": round(time.time() - t1, 1)}
        except Exception as ex:  # noqa: BLE001  (a parts error is a result)
            env["parts"] = {"error": f"{type(ex).__name__}: {str(ex)[:500]}"}
        out.save("parts.json", env["parts"])
        out.log(f"parts: {json.dumps(env['parts'])}")
    env["grad"] = out.load("grad_checks.json", {})
    for mode in ("fast", "shift"):
        if mode not in env["grad"] and any(v["dw"] in (mode, "best") for v in variants):
            t1 = time.time()
            env["grad"][mode] = {**grad_check(job, mode, CFG["grad_check"]), "sec": round(time.time() - t1, 1)}
            out.save("grad_checks.json", env["grad"])
            out.log(f"grad check {mode}: {json.dumps(env['grad'][mode])}")
    save_clock()
    res = {}
    for p in sorted((out.d / "variants").glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        res[r["name"]] = r
    for v in variants:
        name = v["name"]
        if name in res:
            continue
        if "best" in (v["dw"], v["feed"]):
            cands = [r for k, r in res.items() if k in ("A_base", "B_prefetch", "C_dwfast", "D_dwfast_prefetch")
                     and r.get("status") == "done" and (k == "A_base" or (r.get("curve_check") or {}).get("ok"))]
            b = min(cands, key=lambda r: r["s_per_step_median"]) if cands else None
            env["best"] = {"name": b["name"], "dw": b["dw"], "feed": b["feed"]} if b else \
                {"name": "none: torch conv + f3s feed", "dw": "torch", "feed": "base"}
        est = (int(env["steps_override"] or v["steps"]) * float((res.get("A_base") or {}).get("s_per_step_median")
                                                                 or CFG["default_s_per_step_estimate"]) * 1.2)
        if clock_now() + est > cap_s:
            res[name] = {"name": name, "status": "skipped", "reason": f"cap: clock {clock_now():.0f} s + estimate {est:.0f} s > {cap_s:.0f} s"}
            out.save(f"variants/{name}.json", res[name])
            out.log(f"[{name}] skipped (cap)")
            continue
        out.log(f"[{name}] start: {v['what']}" + (f" (best = {env['best']})" if "best" in (v["dw"], v["feed"]) else ""))
        try:
            r = run_variant(v, env, out)
        except Paused as ex:
            save_clock()
            out.log(f"[{name}] {ex} file: exit 3 (this variant runs again from its start at the next launch)")
            return 3
        except DataStop:
            raise
        except Exception as ex:  # noqa: BLE001
            if name == "A_base":
                raise
            r = {"name": name, "status": "error", "error": f"{type(ex).__name__}: {str(ex)[:500]}",
                 "trace": traceback.format_exc()[-2000:]}
            if dev != "cpu":
                torch.cuda.empty_cache()
        if r.get("status") == "done" and v.get("check"):
            ref = res.get("A_base", {}).get("losses", [])
            if v["check"] == "floor":
                cc = curve_check(ref, r["losses"], env["window"], CFG["curve_check"], None, False)
                env["floor"] = cc.get("window_rel_max")
                r["curve_check"] = cc
            elif "curve" in v["check"]:
                if env.get("floor") is None and "A_repeat" in res:
                    env["floor"] = (res["A_repeat"].get("curve_check") or {}).get("window_rel_max")
                r["curve_check"] = curve_check(ref, r["losses"], env["window"], CFG["curve_check"], env.get("floor"),
                                               v["check"] == "curve_loose")
        res[name] = r
        out.save(f"variants/{name}.json", r)
        save_clock()
        out.log(f"[{name}] {r.get('status')}: s/step median {r.get('s_per_step_median')}, first window "
                f"{r.get('s_first_window')}, peak GB {r.get('peak_mem_gb')}, curve "
                f"{json.dumps((r.get('curve_check') or {}).get('ok'))} {r.get('error', '')}")
    if env.get("floor") is None and "A_repeat" in res:
        env["floor"] = (res["A_repeat"].get("curve_check") or {}).get("window_rel_max")
    summ = summarise(res, env)
    out.save("results.json", summ)
    save_clock()
    for row in summ["variants"]:
        out.log(f"summary {row['name']}: {row.get('status')} speedup {row.get('speedup_vs_A')} "
                f"curve {(row.get('curve_check') or {}).get('ok')}")
    (out.d / "DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
    out.log(f"done: GPU clock {clock_now() / 3600:.3f} h")
    R8.keep_awake(False)
    return 0


def hard_exit(code: int) -> None:
    """TerminateProcess skips the HIP DLL-detach hang at exit (compute-setup.md)."""
    sys.stdout.flush()
    sys.stderr.flush()
    if sys.platform == "win32" and not DRY:
        k32 = ctypes.WinDLL("kernel32")
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        k32.TerminateProcess(k32.GetCurrentProcess(), code)
    os._exit(code)


def _status_dir() -> Path:
    try:
        return out_dir_of(parse_args())
    except BaseException:  # noqa: BLE001
        return Path(CFG["out"])


if __name__ == "__main__":
    try:
        rc = main()
    except DataStop as ex:
        d = _status_dir()
        (d / "STOPPED").write_text(f"{ex}\n", encoding="utf-8")
        print(f"data stop: {ex}", file=sys.stderr)
        rc = 5
    except Exception:  # noqa: BLE001
        d = _status_dir()
        try:
            d.mkdir(parents=True, exist_ok=True)
            (d / "FAILED").write_text(traceback.format_exc(), encoding="utf-8")
        except OSError:
            pass
        traceback.print_exc()
        rc = 1
    hard_exit(rc)
