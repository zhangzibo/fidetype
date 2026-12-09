r"""Training-speed benchmark of the M4-13 trainer (see audit.md and README.md). Our own code.

It times a few hundred steps of each speed-up candidate on the real model (look-ahead GRU, 5 x 768, 45 day
layers) and the real T15 features, with numerics checks against the unchanged M4-13 step:

  A_base / A_repeat   the M4-13 train_step as it is; A_repeat gives the run-to-run noise floor
  B_nosync            same maths, host collate in a prefetch thread, no per-chunk host syncs
  C_miopen / D_...    MIOpen GRU (cudnn flag on around the GRUs only); grad check against the native GRU first
  H_hybrid_nosync     one input GEMM per GRU layer for all steps + the fused GRU cell kernel per step
  B2 / H2 / I2_*_nosync_fixed   B / H / I with feed "nosync2" (the fix of the nosync race: PinnedRing; one loss
                      read per step, as the E2 speed switch). B, D, H stay as they were (history reproducible).
  G_hybrid_sync       the hybrid GRU of H with the M4-13 feed of A (the GRU change alone)
  I_fused_sync        G with a custom backward (fused_gru.py: deferred dW_hh / bias gradients), M4-13 feed
  E_best_b96          batch 96 with the fastest passing variant (trials per second, peak memory)
  F_best_bf16         bf16 autocast with the fastest passing variant
  P_*                 a synthetic CPU load, trainer at below-normal vs normal priority

The M4-13 modules (train.py, t15.py) are imported unchanged. The job writes only to ``config.json["out"]``
(run.log, curve.jsonl, variants/*.json, results.json, gpu_clock.json, viewer.json, DONE / FAILED / STOPPED).
It writes no checkpoint and no model.

Exit codes: 0 done (DONE written; a capped or failed variant is a result, not an error), 2 refused (usage, DONE
exists, pause/stop file at start, another GPU job alive), 3 paused (pause/stop file during the run; a launch again
re-runs the unfinished variant), 4 no GPU visible (check the ROCm venv), 5 data stop (the baseline loss is not
finite: the setup is broken; STOPPED written). Any other error: FAILED with the traceback, exit code 1.

A named run (``--run NAME``) writes to ``<out>/runs/NAME`` instead (a new folder: earlier results stay as they
are). ``--only A_base,A_repeat,G_hybrid_sync`` runs only these variants (in config order); ``--cap-min N`` sets a
lower GPU cap for this run.

Run (repo root): see README.md. CPU dry run (tiny model, few short trials, a scratch folder, no GPU):
  C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments\2026-11-28-training-speed-bench\bench.py --dry-run --out <scratch>
"""

from __future__ import annotations

import os
import sys

DRY = "--dry-run" in sys.argv
if DRY:  # hide the GPU before torch loads (an empty string does NOT hide it on this ROCm build; -1 does)
    os.environ["HIP_VISIBLE_DEVICES"] = "-1"
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ.setdefault("MIOPEN_FIND_MODE", "FAST")  # as fidetype.decoders.train (compute-setup.md)

import argparse  # noqa: E402
import ctypes  # noqa: E402
import importlib.util  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import queue  # noqa: E402
import subprocess  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
import types  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RECIPE = ROOT / "experiments" / "2026-11-15-m4-13-long-train"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(RECIPE))
CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))

import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402

from fidetype.utils.atomic import replace_retry  # noqa: E402
import train as M  # noqa: E402  (M4-13 trainer, unchanged: sets 4 threads, below-normal priority, cudnn off)

sys.path.insert(0, str(HERE))
import fused_gru as FGU  # noqa: E402  (GRU backend "fused")

T = M.T
TC = M.TC
PAD = M.PAD_BINS
FORBIDDEN = ("p15-49", "e2-self-teaching")
NORMAL, BELOW_NORMAL = 0x00000020, 0x00004000
CREATE_NO_WINDOW = 0x08000000


class Paused(Exception):
    pass


class DataStop(Exception):
    pass


# ---------------------------------------------------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------------------------------------------------


class Out:
    """The output folder: append-only logs and small JSON files."""

    def __init__(self, d: Path):
        self.d = Path(d)
        s = str(self.d).replace("\\", "/").lower()
        assert not any(f in s for f in FORBIDDEN), f"refusing to write to {self.d}"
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
        if not p.exists():
            return default
        return json.loads(p.read_text(encoding="utf-8"))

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


def system_times() -> tuple[int, int] | None:
    """(idle, total) 100-ns ticks of all CPUs (Windows), for the CPU load of a variant."""
    if sys.platform != "win32":
        return None
    ft = [ctypes.c_ulonglong() for _ in range(3)]
    if not ctypes.windll.kernel32.GetSystemTimes(*[ctypes.byref(x) for x in ft]):
        return None
    idle, kern, user = (x.value for x in ft)
    return idle, kern + user  # kernel time includes idle time


def cpu_load_pct(a, b) -> float | None:
    if a is None or b is None or b[1] == a[1]:
        return None
    return round(100.0 * (1.0 - (b[0] - a[0]) / (b[1] - a[1])), 1)


def pid_alive(pid: int) -> bool:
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


def other_gpu_jobs() -> list[str]:
    """Live pids of the GPU queue's guard files and job pid files (tools/gpu_queue/queue.json, read only)."""
    q = json.loads((ROOT / "tools" / "gpu_queue" / "queue.json").read_text(encoding="utf-8"))
    files = list(q.get("guard_pid_files", [])) + [j["pid_file"] for j in q.get("jobs", []) if j.get("pid_file")]
    live = []
    for f in files:
        p = Path(os.path.expanduser(f))
        try:
            pid = int(p.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            continue
        if pid_alive(pid):
            live.append(f"{p} (pid {pid})")
    return live


def register_viewer(out: Path, total_steps: int, names: list[str]) -> None:
    """viewer.json once, before any training (tools/live_view/register.py, loaded by path)."""
    spec = importlib.util.spec_from_file_location("lv_register", ROOT / "tools" / "live_view" / "register.py")
    reg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reg)
    reg.register(out, "Training speed bench (M4-13 trainer)", kind="generic", run_log="run.log",
                 curve_log="curve.jsonl", pid_file="run.pid", total_steps=total_steps, total_runs=len(names),
                 stages=[(n, n, "") for n in names], gpu=not DRY, task="training-speed audit",
                 note="experiments/2026-11-28-training-speed-bench; a step that goes back = the next variant")


# ---------------------------------------------------------------------------------------------------------------------
# data
# ---------------------------------------------------------------------------------------------------------------------


def load_items(stride: int, max_bins: int | None) -> list:
    """Every ``stride``-th train trial of each session (as T.load_part, read only), with the train.py length filter."""
    items = []
    for si, s in enumerate(T.sessions()):
        z = np.load(T.DERIVED / f"{s}.npz")
        n = int(z["train_n"]) if "train_n" in z else 0
        known = z["train_known"] if n else []
        for i in range(0, n, stride):
            if not bool(known[i]):
                continue
            x = z[f"train_X{i}"]
            if max_bins and x.shape[0] > max_bins:
                continue
            items.append((si, x, z[f"train_ph{i}"].astype(np.int64), f"{s}|train|{i}"))
    return [x for x in items if (x[1].shape[0] - TC["random_cut_bins"] - 14) // 4 + 1 >= len(x[2])]


# ---------------------------------------------------------------------------------------------------------------------
# GRU modes
# ---------------------------------------------------------------------------------------------------------------------


def _cell_math(gi, gh, h, b_ih, b_hh):
    """The GRU cell (gate order r, z, n) as nn.GRU; the CPU stand-in of the fused kernel (dry run, tests)."""
    if b_ih is not None:
        gi = gi + b_ih
        gh = gh + b_hh
    i_r, i_z, i_n = gi.chunk(3, -1)
    h_r, h_z, h_n = gh.chunk(3, -1)
    r = torch.sigmoid(i_r + h_r)
    z = torch.sigmoid(i_z + h_z)
    n = torch.tanh(i_n + r * h_n)
    return n + z * (h - n)


def hybrid_gru_forward(self, x, h0=None):
    """Single-layer batch-first GRU, same parameters and maths as nn.GRU: the input projection of all steps is one
    GEMM; each step runs one hidden GEMM and the fused GRU cell kernel of the native CUDA/HIP path."""
    W_ih, W_hh, b_ih, b_hh = self.weight_ih_l0, self.weight_hh_l0, self.bias_ih_l0, self.bias_hh_l0
    B = x.shape[0]
    gi = F.linear(x.transpose(0, 1), W_ih)  # (K, B, 3H): one GEMM for all steps
    h = x.new_zeros(B, W_hh.shape[1]) if h0 is None else h0[0]
    fused = x.is_cuda
    outs = []
    for gik in gi.unbind(0):
        gh = F.linear(h, W_hh)
        if fused:
            h = torch.ops.aten._thnn_fused_gru_cell(gik, gh, h, b_ih, b_hh)[0]
        else:
            h = _cell_math(gik, gh, h, b_ih, b_hh)
        outs.append(h)
    # time-major storage, batch-first view: the same strides as the native nn.GRU output, so the dropout mask that
    # follows (filled in memory order) is the same for the same random numbers
    return torch.stack(outs, 0).transpose(0, 1), h.unsqueeze(0)


def miopen_gru_forward(self, x, h0=None):
    """nn.GRU.forward with the cudnn (MIOpen) flag on for this call only. The backward node is chosen here."""
    with torch.backends.cudnn.flags(enabled=True, benchmark=False, deterministic=False):
        return nn.GRU.forward(self, x, h0)


def set_gru_mode(model, mode: str) -> None:
    for g in model.grus:
        if "forward" in g.__dict__:
            del g.forward
        if mode == "native":
            continue
        if mode == "miopen":
            if next(g.parameters()).is_cuda:
                with torch.backends.cudnn.flags(enabled=True):
                    g.flatten_parameters()
            g.forward = types.MethodType(miopen_gru_forward, g)
        elif mode == "hybrid":
            g.forward = types.MethodType(hybrid_gru_forward, g)
        elif mode == "fused":
            g.forward = types.MethodType(FGU.fused_gru_forward, g)
        else:
            raise ValueError(mode)


# ---------------------------------------------------------------------------------------------------------------------
# model, steps
# ---------------------------------------------------------------------------------------------------------------------


def model_cfg(n_sessions: int, dry_model: dict | None):
    from fidetype.decoders.lookahead_gru import LookaheadGRUConfig
    c = dict(T.CONFIG["model"])
    if dry_model:
        c.update(dry_model)
    return LookaheadGRUConfig(n_sessions=n_sessions, **c)


def build(cfg, dev: str, seed: int, mode: str):
    from fidetype.decoders.lookahead_gru import build_torch_model
    torch.manual_seed(seed)  # also seeds the GPU generator
    model = build_torch_model(cfg).to(dev)
    M.patch_model(model)  # M4-13 init + input dropout (fast_gru false: nn.GRU stays)
    set_gru_mode(model, mode)
    opt = torch.optim.AdamW(M.param_groups(model), lr=TC["lr_max"], betas=(0.9, 0.999), eps=TC["adam_eps"])
    return model, opt


def lr_at(step: int, total: int) -> float:
    """The M4-13 schedule (115,000-step cosine with 1,000 warm-up steps)."""
    if step < TC["warmup_steps"]:
        return TC["lr_max"] * (step + 1) / TC["warmup_steps"]
    q = min(1.0, (step - TC["warmup_steps"]) / max(1, total - TC["warmup_steps"]))
    return TC["lr_min"] + (TC["lr_max"] - TC["lr_min"]) * 0.5 * (1 + math.cos(math.pi * q))


def n_frames_host(n: int, cfg) -> int:
    return max(0, (n - cfg.patch) // cfg.stride + 1)


def step_base(model, opt, b, b_rng, dev, la, lr, amp):
    """The M4-13 train_step (train.py main), unchanged except the optional autocast."""
    for g in opt.param_groups:
        g["lr"] = lr
    opt.zero_grad()
    lv = 0.0
    for ch in M.micro_chunks(b):
        X, sess, lens, tg, tl = M.collate(ch, dev, True, b_rng)
        with amp():
            lp = model(X, sess, la, lens).log_softmax(-1)
        loss = F.ctc_loss(lp.float().transpose(0, 1), tg, model.n_frames(lens).cpu(), tl.cpu(), blank=0,
                          reduction="mean", zero_infinity=True)
        w = len(ch) / len(b)
        (loss * w).backward()
        lv += float(loss.detach()) * w
    nn.utils.clip_grad_norm_(model.parameters(), TC["grad_clip"])
    opt.step()
    return lv


def host_collate(ch, b_rng, cfg, pin: bool) -> dict:
    """The host part of M.collate (random cuts from b_rng in the same order, padding to a multiple of 100 bins),
    kept in float16 (the stored dtype; the GPU converts it to float32: the same values)."""
    cuts = [0] * len(ch)
    if TC["random_cut_bins"] > 0:
        cuts = [int(b_rng.integers(0, TC["random_cut_bins"] + 1)) for _ in ch]
    xs = [x[1][c:] for x, c in zip(ch, cuts)]
    Tm = int(math.ceil(max(x.shape[0] for x in xs) / PAD) * PAD)
    X = np.zeros((len(ch), Tm, 512), np.float16)
    for i, x in enumerate(xs):
        X[i, :x.shape[0]] = x
    lens = [x.shape[0] for x in xs]
    t = {"X": torch.from_numpy(X), "sess": torch.tensor([x[0] for x in ch]), "lens": torch.tensor(lens),
         "tg": torch.cat([torch.from_numpy(x[2]) for x in ch]), "tl": torch.tensor([len(x[2]) for x in ch])}
    if pin:
        t = {k: v.pin_memory() for k, v in t.items()}
    t["fl_host"] = torch.tensor([n_frames_host(n, cfg) for n in lens])
    t["tl_host"] = torch.tensor([len(x[2]) for x in ch])
    t["n"] = len(ch)
    return t


def device_collate(h: dict, dev: str):
    """The device part of M.collate: same ops and the same GPU random-number calls, in the same order."""
    nb = dev != "cpu"
    X = h["X"].to(dev, non_blocking=nb).float()
    lens = h["lens"].to(dev, non_blocking=nb)
    Tm = X.shape[1]
    noise = TC["white_noise_sd"] * torch.randn_like(X) + TC["offset_sd"] * torch.randn(h["n"], 1, 512, device=dev)
    valid = (torch.arange(Tm, device=dev)[None, :] < lens[:, None]).unsqueeze(-1)
    X = X + noise * valid
    return X, h["sess"].to(dev, non_blocking=nb), lens, h["tg"].to(dev, non_blocking=nb)


class Prefetch:
    """Builds the host batches of the next steps in a thread (sampler + micro_chunks + host_collate)."""

    def __init__(self, batch_fn, start: int, stop: int, cfg, pin: bool, depth: int = 2):
        self.q: queue.Queue = queue.Queue(maxsize=depth)
        self.err = None
        self.halt = threading.Event()

        def put(item) -> bool:
            while not self.halt.is_set():
                try:
                    self.q.put(item, timeout=0.2)
                    return True
                except queue.Full:
                    continue
            return False

        def run():
            try:
                for s in range(start, stop):
                    if self.halt.is_set():
                        return
                    b, b_rng = batch_fn(s)
                    if not put((len(b), [host_collate(ch, b_rng, cfg, pin) for ch in M.micro_chunks(b)])):
                        return
            except BaseException as ex:  # noqa: BLE001
                self.err = ex
                put(None)

        self.t = threading.Thread(target=run, daemon=True)
        self.t.start()

    def get(self):
        r = self.q.get()
        if r is None:
            raise RuntimeError(f"prefetch failed: {self.err!r}")
        return r

    def close(self) -> None:
        """Stop the thread (it must not touch the sampler cache while the next variant starts)."""
        self.halt.set()
        self.t.join(timeout=30)


class _NoEvent:
    """The CPU stand-in for torch.cuda.Event (a CPU copy is done when ``copy_`` returns)."""

    def record(self, stream=None) -> None:
        pass

    def query(self) -> bool:
        return True

    def synchronize(self) -> None:
        pass


class PinnedRing:
    """The host staging buffers of feed "nosync2" (the fix of the nosync race; README "nosync2").

    The old feed pinned each batch in the prefetch thread and dropped the pinned tensors when the step returned, while
    their non-blocking copies could still wait in the GPU queue (the loop syncs only at window ends). Its safety then
    rests on the pinned allocator of this ROCm build (an event per freed block, and pin_memory() off the main thread).

    Here the prefetch thread makes pageable tensors only (no HIP call in the thread). On the main thread, ``stage``
    copies a batch into slot ``i % n`` of ``n`` preallocated pinned buffers; ``record`` records an event after the
    non-blocking copies of that slot are queued. A slot is used again only after ``event.synchronize()``: its last copy
    is complete. The pinned buffers are made on the main thread, and a slot keeps them (and the staged views) alive
    until that point. A buffer grows (x1.25) only after the event wait, so the old buffer is free too.
    The values are the same bytes as the host batch: the maths is the same as the sync feed."""

    KEYS = ("X", "sess", "lens", "tg")

    def __init__(self, n: int, dev: str, make_event=None, pin: bool | None = None):
        assert n >= 1
        self.n = int(n)
        self.pin = (dev != "cpu") if pin is None else bool(pin)
        self.make_event = make_event or ((lambda: torch.cuda.Event()) if dev != "cpu" else _NoEvent)
        self.slots = [{"buf": {}, "event": None, "staged": None} for _ in range(self.n)]
        self.i = 0
        self.cur = None
        self.waits = 0  # reuses that found the last copy of the slot not yet done (event.query() False)
        self.allocs = 0  # pinned buffer allocations (grows included)

    def stage(self, h: dict) -> dict:
        assert self.cur is None, "stage() without record() of the previous slot"
        k = self.i % self.n
        slot = self.slots[k]
        ev = slot["event"]
        if ev is not None:
            if not ev.query():
                self.waits += 1
            ev.synchronize()
        slot["event"] = None
        slot["staged"] = None
        out = dict(h)
        for key in self.KEYS:
            src = h[key].contiguous()
            buf = slot["buf"].get(key)
            if buf is None or buf.dtype != src.dtype or buf.numel() < src.numel():
                cap = max(1, int(math.ceil(src.numel() * 1.25)))
                buf = torch.empty(cap, dtype=src.dtype, pin_memory=self.pin)
                slot["buf"][key] = buf
                self.allocs += 1
            view = buf[:src.numel()].view(src.shape)
            view.copy_(src)
            out[key] = view
        slot["staged"] = out
        self.cur = k
        self.i += 1
        return out

    def record(self) -> None:
        """After the copies of the staged slot are queued (also on an error: then the slot waits for what was queued)."""
        if self.cur is None:
            return
        ev = self.make_event()
        ev.record()
        self.slots[self.cur]["event"] = ev
        self.cur = None

    def drain(self) -> None:
        for slot in self.slots:
            if slot["event"] is not None:
                slot["event"].synchronize()
                slot["event"] = None
            slot["staged"] = None


def step_nosync2(model, opt, nb_items, hosts, dev, la, lr, amp, ring: PinnedRing) -> float:
    """step_nosync with the fixed feed: each chunk goes through the pinned ring (copies event-guarded); one loss read
    per step before clip / opt.step, as the E2 speed switch (its broken-fit rule needs the loss there)."""
    for g in opt.param_groups:
        g["lr"] = lr
    opt.zero_grad()
    parts = []
    for h in hosts:
        hs = ring.stage(h)
        try:
            X, sess, lens, tg = device_collate(hs, dev)
        finally:
            ring.record()
        with amp():
            lp = model(X, sess, la, lens).log_softmax(-1)
        loss = F.ctc_loss(lp.float().transpose(0, 1), tg, h["fl_host"], h["tl_host"], blank=0, reduction="mean",
                          zero_infinity=True)
        w = h["n"] / nb_items
        (loss * w).backward()
        parts.append((loss.detach(), w))
    lv = 0.0
    for l_, w in parts:  # the one host read of the step
        lv += float(l_) * w
    nn.utils.clip_grad_norm_(model.parameters(), TC["grad_clip"])
    opt.step()
    return lv


def step_nosync(model, opt, nb_items, hosts, dev, la, lr, amp):
    """Same maths as step_base; no host sync (lengths from the host, the loss stays on the GPU)."""
    for g in opt.param_groups:
        g["lr"] = lr
    opt.zero_grad()
    lv = None
    for h in hosts:
        X, sess, lens, tg = device_collate(h, dev)
        with amp():
            lp = model(X, sess, la, lens).log_softmax(-1)
        loss = F.ctc_loss(lp.float().transpose(0, 1), tg, h["fl_host"], h["tl_host"], blank=0, reduction="mean",
                          zero_infinity=True)
        w = h["n"] / nb_items
        (loss * w).backward()
        lv = loss.detach() * w if lv is None else lv + loss.detach() * w
    nn.utils.clip_grad_norm_(model.parameters(), TC["grad_clip"])
    opt.step()
    return lv


# ---------------------------------------------------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------------------------------------------------


def grad_check(cfg, dev, seed, items, mode, la, tol) -> dict:
    """Loss, output and every gradient of one fixed batch: ``mode`` GRU vs the native GRU (dropout off; the GRU
    modules stay in train mode, which the MIOpen backward needs)."""
    rec = {"mode": mode, "ok": False}
    try:
        res = {}
        for m in ("native", mode):
            model, _ = build(cfg, dev, seed, m)
            model.eval()
            for g in model.grus:
                g.train()
            X, sess, lens, tg, tl = M.collate(items, dev, False)
            lp = model(X, sess, la, lens).log_softmax(-1)
            loss = F.ctc_loss(lp.transpose(0, 1), tg, model.n_frames(lens).cpu(), tl.cpu(), blank=0,
                              reduction="sum", zero_infinity=True)
            loss.backward()
            res[m] = (lp.detach().float().cpu(), float(loss.detach()), {k: p.grad.detach().float().cpu()
                                                               for k, p in model.named_parameters() if p.grad is not None})
            # train mode (noise + dropout) with the same random numbers: equal only if the GRU output layout is the
            # same (the dropout mask is filled in memory order); reported, not part of "ok"
            model.train()
            torch.manual_seed(seed + 1)
            with torch.no_grad():
                X2, s2, l2, _, _ = M.collate(items, dev, True, np.random.default_rng(seed + 1))
                res[m + "_train"] = model(X2, s2, la, l2).float().cpu()
            del model
        (a, la_, ga), (b, lb, gb) = res["native"], res[mode]
        rec["out_rel"] = float((a - b).norm() / a.norm().clamp_min(1e-12))
        rec["loss_rel"] = abs(la_ - lb) / max(1e-12, abs(la_))
        ta, tb = res["native_train"], res[mode + "_train"]
        rec["train_mode_out_rel"] = float((ta - tb).norm() / ta.norm().clamp_min(1e-12))
        rel = {k: float((ga[k] - gb[k]).norm() / ga[k].norm().clamp_min(1e-12)) for k in ga}
        worst = max(rel, key=rel.get)
        rec.update(grad_rel_max=rel[worst], grad_rel_worst=worst, n_grads=len(rel), missing=sorted(set(ga) ^ set(gb)))
        rec["ok"] = (rec["out_rel"] <= tol["out_rel_tol"] and rec["grad_rel_max"] <= tol["grad_rel_tol"]
                     and not rec["missing"])
    except Exception as ex:  # noqa: BLE001  (MIOpen may raise here: that is a result)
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
    # Python max() skips a NaN that comes after a finite value, so a non-finite loss or window must fail on its
    # own (a NaN window after finite ones was reported "ok" before this check).
    finite = bool(np.all(np.isfinite(ref[:n])) and np.all(np.isfinite(got[:n]))
                  and np.all(np.isfinite(wins)) and np.all(np.isfinite(first)))
    wmax = float(np.max(wins)) if wins else None  # np.max propagates NaN
    fmax = float(np.max(first)) if first else None
    ok = finite and (wmax <= tol if wins else True) and (loose or fmax is None or fmax <= ck["first_step_rel_tol"])
    return {"ok": bool(ok), "steps_compared": n, "first_step_rel_max": fmax, "window_rel": wins,
            "window_rel_max": wmax, "tol": tol, "loose": loose, "finite": finite}


# ---------------------------------------------------------------------------------------------------------------------
# one variant
# ---------------------------------------------------------------------------------------------------------------------


class Load:
    """``n`` busy processes at normal priority (a stand-in for CPU-heavy agents)."""

    def __init__(self, n: int):
        flags = (CREATE_NO_WINDOW | NORMAL) if sys.platform == "win32" else 0
        self.ps = [subprocess.Popen([sys.executable, "-I", "-c", "while True: pass"], creationflags=flags,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                   for _ in range(n)]

    def close(self):
        for p in self.ps:
            try:
                p.kill()
                p.wait(10)
            except Exception:  # noqa: BLE001
                pass


def run_variant(v: dict, env: dict, out: Out) -> dict:
    dev, cfg, tr, la, win = env["dev"], env["cfg"], env["tr"], env["la"], env["window"]
    steps = int(env.get("steps_override") or v["steps"])
    # the variant batch, scaled to the dry-run batch (a dry run keeps the ratio 96 / 64)
    batch = max(2, int(round(int(v.get("batch") or env["base_batch"]) * env["batch"] / env["base_batch"])))
    mode = v["gru"] if v["gru"] != "best" else env["best"]["gru"]
    feed = v["feed"]
    rec = {"name": v["name"], "gru": mode, "feed": feed, "amp": v.get("amp"), "batch": batch, "steps": steps,
           "priority": v.get("priority", env["priority"]), "load": bool(v.get("load"))}
    if mode in ("miopen",) and not env["grad"].get("miopen", {}).get("ok"):
        return {**rec, "status": "skipped", "reason": "MIOpen grad check did not pass"}
    if mode in ("hybrid", "fused") and not env["grad"].get(mode, {}).get("ok"):
        return {**rec, "status": "skipped", "reason": f"{mode} grad check did not pass"}
    TC["batch"] = batch
    M._EPOCHS.clear()
    set_priority(rec["priority"])
    amp_dtype = torch.bfloat16 if v.get("amp") == "bf16" else None

    def amp():
        if amp_dtype is None or dev == "cpu":
            return torch.autocast("cpu", enabled=False)
        return torch.autocast("cuda", dtype=amp_dtype)

    def batch_fn(s):
        return M.bucket_batch(tr, s)

    model, opt = build(cfg, dev, env["seed"], mode)
    model.train()
    load = Load(env["load_n"]) if v.get("load") else None
    pre = Prefetch(batch_fn, 0, steps, cfg, pin=dev != "cpu") if feed == "nosync" else None
    ring = None
    if feed == "nosync2":  # the fixed feed: pageable host batches from the thread, pinned ring on the main thread
        pre = Prefetch(batch_fn, 0, steps, cfg, pin=False)
        ring = PinnedRing(int(CFG.get("nosync2_ring_slots", 8)), dev)
    losses, sizes, wins, enqueue = [], [], [], []
    if dev != "cpu":
        torch.cuda.reset_peak_memory_stats()
    st0 = system_times()
    t_all = time.perf_counter()
    try:
        s = 0
        while s < steps:
            if dev != "cpu":
                torch.cuda.synchronize()
            t0 = time.perf_counter()
            pend = []
            n_w = min(win, steps - s)
            for _ in range(n_w):
                lr = lr_at(s, int(TC["total_steps"]))
                tq = time.perf_counter()
                if feed == "nosync":
                    nb, hosts = pre.get()
                    pend.append(step_nosync(model, opt, nb, hosts, dev, la, lr, amp))
                elif feed == "nosync2":
                    nb, hosts = pre.get()
                    pend.append(step_nosync2(model, opt, nb, hosts, dev, la, lr, amp, ring))
                else:
                    b, b_rng = batch_fn(s)
                    nb = len(b)
                    pend.append(step_base(model, opt, b, b_rng, dev, la, lr, amp))
                enqueue.append(time.perf_counter() - tq)
                sizes.append(nb)
                s += 1
            vals = [float(x) for x in (torch.stack(pend).cpu().tolist() if feed == "nosync" else pend)]
            if dev != "cpu":
                torch.cuda.synchronize()
            dt = (time.perf_counter() - t0) / n_w
            losses += vals
            wins.append(dt)
            out.curve({"variant": v["name"], "step": s, "train_loss": round(float(np.mean(vals)), 5),
                       "s_per_step": round(dt, 4), "total_steps": steps})
            if v["name"] == "A_base" and not all(math.isfinite(x) for x in vals):
                raise DataStop(f"A_base: non-finite loss in steps {s - n_w}..{s}")
            f = out.flag()
            if f:
                raise Paused(f)
    finally:
        if pre:
            pre.close()
        if ring is not None:
            ring.drain()
            rec.update(ring_slots=ring.n, ring_waits=ring.waits, ring_allocs=ring.allocs, ring_stages=ring.i)
        if load:
            load.close()
        set_priority(env["priority"])
        TC["batch"] = env["batch"]
        M._EPOCHS.clear()
    med = float(np.median(wins[1:] if len(wins) > 1 else wins))
    rec.update(status="done", s_per_step_median=med, s_per_step_mean=float(np.mean(wins)), window_s_per_step=wins,
               s_first_window=wins[0], wall_s=time.perf_counter() - t_all, trials_per_s=float(np.mean(sizes)) / med,
               mean_batch=float(np.mean(sizes)), cpu_enqueue_s_median=float(np.median(enqueue[win:] or enqueue)),
               cpu_load_pct=cpu_load_pct(st0, system_times()), losses=losses,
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
    a = res.get("A_base", {})
    base = a.get("s_per_step_median")
    rows = []
    for name, r in res.items():
        row = {k: r.get(k) for k in ("name", "status", "reason", "gru", "feed", "amp", "batch", "priority", "load",
                                     "s_per_step_median", "s_first_window", "trials_per_s", "cpu_enqueue_s_median",
                                     "peak_mem_gb", "cpu_load_pct", "nonfinite")}
        if base and r.get("s_per_step_median"):
            row["speedup_vs_A"] = base / r["s_per_step_median"]
        if a.get("trials_per_s") and r.get("trials_per_s"):
            row["throughput_vs_A"] = r["trials_per_s"] / a["trials_per_s"]
        row["curve_check"] = r.get("curve_check")
        rows.append(row)
    return {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "device": env["device_name"], "torch": torch.__version__,
            "hip": getattr(torch.version, "hip", None), "dry_run": DRY, "n_items": len(env["tr"]),
            "grad_checks": env["grad"], "best": env.get("best"), "noise_floor": env.get("floor"), "variants": rows}


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="CPU, tiny model, short trials, few steps")
    ap.add_argument("--out", default=None, help="output folder (required with --dry-run)")
    ap.add_argument("--only", default=None, help="comma-separated variant names")
    ap.add_argument("--run", default=None, help="run name: write to <out>/runs/<name> (keeps earlier results)")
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
        assert base.name == "speed-bench", base
    if (out_dir / "DONE").exists():
        print(f"{out_dir / 'DONE'} exists: the bench is finished", file=sys.stderr)
        return 2
    out = Out(out_dir)
    try:
        return _main(a, out)
    finally:
        out.close()


def _main(a, out: Out) -> int:
    dry = CFG["dry_run"] if a.dry_run else {}
    variants = [v for v in CFG["variants"] if not a.only or v["name"] in a.only.split(",")]
    f = out.flag()
    if f:
        out.log(f"{f} file present at start: exit without work (remove it first)")
        return 2
    if not a.dry_run:
        live = other_gpu_jobs()
        if live:
            out.log(f"refused: another GPU job is alive: {live}")
            return 2
    steps_of = (lambda v: int(dry["steps"])) if dry else (lambda v: int(v["steps"]))
    register_viewer(out.d, sum(steps_of(v) for v in variants), [v["name"] for v in variants])
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    if not a.dry_run and dev == "cpu":
        out.log("no GPU visible (torch.cuda.is_available() is False): check the ROCm venv; nothing done")
        return 4
    try:
        from fidetype.utils.power import set_keep_awake
        set_keep_awake(True)
    except Exception:  # noqa: BLE001
        pass
    torch.set_num_threads(int(dry.get("torch_threads", CFG["torch_threads"])))
    set_priority(CFG["priority"])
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
    tr = load_items(int(dry.get("item_stride", CFG["data"]["item_stride"])), dry.get("max_bins"))
    sessions = T.sessions()
    cfg = model_cfg(len(sessions), dry.get("model"))
    env = {"dev": dev, "cfg": cfg, "tr": tr, "la": int(CFG["lookahead_bins"]), "seed": int(CFG["seed"]),
           "window": int(dry.get("window", CFG["window"])), "batch": int(dry.get("batch", TC["batch"])),
           "priority": CFG["priority"], "load_n": int(dry.get("load_processes", CFG["load_processes"])),
           "steps_override": dry.get("steps"), "base_batch": int(TC["batch"]),
           "device_name": torch.cuda.get_device_name(0) if dev != "cpu" else "cpu"}
    TC["batch"] = env["batch"]
    M.bucket_batch.by_id = {id(x): x for x in tr}
    out.log(f"start dev={dev} ({env['device_name']}) torch={torch.__version__} hip={getattr(torch.version, 'hip', None)} "
            f"dry_run={a.dry_run} items={len(tr)} load_s={time.time() - t0:.1f} model={json.dumps(cfg.to_dict())} "
            f"batch={env['batch']} window={env['window']} cap_min={cap_s / 60:.0f} clock_s={clock['seconds']:.0f} "
            f"MIOPEN_FIND_MODE={os.environ.get('MIOPEN_FIND_MODE')} run={a.run} only={a.only}")
    # grad checks (C, D, H need them); stored, so a re-launch does not repeat them
    env["grad"] = out.load("grad_checks.json", {})
    gc_items = sorted(tr, key=lambda x: x[1].shape[0])[len(tr) // 2: len(tr) // 2 + int(CFG["grad_check"]["items"])]
    for mode in ("miopen", "hybrid", "fused"):
        if mode not in env["grad"] and any(v["gru"] in (mode, "best") for v in variants):
            t1 = time.time()
            env["grad"][mode] = {**grad_check(cfg, dev, env["seed"], gc_items, mode, env["la"], CFG["grad_check"]),
                                 "sec": round(time.time() - t1, 1)}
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
        if v["gru"] == "best":
            cands = [r for k, r in res.items() if k in ("B_nosync", "D_miopen_nosync", "H_hybrid_nosync")
                     and r.get("status") == "done" and (r.get("curve_check") or {}).get("ok")]
            best = min(cands, key=lambda r: r["s_per_step_median"]) if cands else None
            env["best"] = ({"name": best["name"], "gru": best["gru"]} if best else
                           {"name": "none passed: native GRU + nosync feed", "gru": "native"})
        est = (int(env["steps_override"] or v["steps"]) * float((res.get("A_base") or {}).get("s_per_step_median")
                                                                 or CFG["default_s_per_step_estimate"]) * 1.1)
        if clock_now() + est > cap_s:
            res[name] = {"name": name, "status": "skipped", "reason": f"cap: clock {clock_now():.0f} s + estimate {est:.0f} s > {cap_s:.0f} s"}
            out.save(f"variants/{name}.json", res[name])
            out.log(f"[{name}] skipped (cap)")
            continue
        out.log(f"[{name}] start: {v['what']}")
        try:
            r = run_variant(v, env, out)
        except Paused as ex:
            save_clock()
            out.log(f"[{name}] {ex} file: exit 3 (this variant runs again from its start at the next launch)")
            return 3
        except DataStop:
            raise
        except Exception as ex:  # noqa: BLE001  (a variant that crashes is a result; the baseline is not)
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
                f"{r.get('s_first_window')}, trials/s {r.get('trials_per_s')}, peak GB {r.get('peak_mem_gb')}, "
                f"curve {json.dumps((r.get('curve_check') or {}).get('ok'))} {r.get('error', '')}")
    if env.get("floor") is None and "A_repeat" in res:
        env["floor"] = (res["A_repeat"].get("curve_check") or {}).get("window_rel_max")
    summ = summarise(res, env)
    out.save("results.json", summ)
    save_clock()
    for row in summ["variants"]:
        out.log(f"summary {row['name']}: {row.get('status')} speedup {row.get('speedup_vs_A')} "
                f"throughput {row.get('throughput_vs_A')} curve {(row.get('curve_check') or {}).get('ok')}")
    (out.d / "DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
    out.log(f"done: GPU clock {clock_now() / 3600:.3f} h")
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
