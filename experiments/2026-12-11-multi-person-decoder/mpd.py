r"""P19-05 multi-person decoder: the GPU runner of the core arms (D-36: core only, cap 10 GPU h).

Our own code, Apache-2.0. Pre-registration: preregistration.md (SHA-256 in preregistration.md.sha256). Configuration:
config.json. Pure rules (draws, splits, units, cut order, gate, labels): mpdlib.py. Start the GPU job only through
tools/gpu_queue (AGENTS.md), never by hand; the queue starts launch.py.

Reuses READ-ONLY and UNCHANGED (imported, never edited):
  - ``experiments/2026-11-15-m4-13-long-train/train.py`` (``collate`` with the E2 augmentation, ``micro_chunks``,
    ``patch_model`` (init + input dropout), ``edit``, ``greedy``, ``TC``) and ``t15.py`` (T15 sessions, derived folder).
  - ``experiments/2026-11-13-confirmatory-t12-v2/train_decoder.py`` (``GRUDecoder``, ``collate``, ``batches``, ``DC``):
    the T12 v2 recipe of O-full.
  - ``fidetype.decoders.lookahead_gru`` (the E2 trunk), ``fidetype.utils.atomic.replace_retry``.

Stages of ``all`` (finished parts are skipped; every training resumes from its last checkpoint):
  S0 checks   SHA-256 of the frozen files and of preregistration.md; 41 tokens, 80 ms frames, session lists, item
              counts and the draws against results/session_roles.json. A mismatch writes FAULT and exits 5 (label X).
  S0 timing   50-step timing smoke per arm kind (L, J, O at batch 32; O-full at batch 64); models are discarded.
  S1 pilot    L, J, O at K = 100 (sessions 1-8), m = 2 with checkpoints at m = 0.5, 1, 2; dev PER on 400 trials of
              sessions 9-16; writes results/pilot.json and exits 4. The later stages start only when that file is
              committed and on origin/main (gate).
  budget      projection of the core with the measured seconds per step and the chosen m; the pre-specified cut
              order (section 6b) until it fits 10 h; else BUDGET_STOP and exit 5.
  units       Z, O-full s1, then per seed and K: L, J, O (+ L-long-200), last Lin-200 and J-shuf-200. Before each unit
              the cap check (hours used + its estimate <= 10 h); a started unit finishes. Each unit writes its final
              model, the log-probs of the 4,560 decode items (gate pool + test sessions) and done.json (SHA-256).
  The test labels are never read here: test items are decoded from their features only (section 11).

Other commands:
  roles       CPU: write results/session_roles.json (counts only, no text) and <out>/draws.json (item keys).
  check       CPU: hash checks, input checks and the pilot gate status; no training.
  dry         CPU: the whole job on tiny sizes (tiny models, few items, few steps) into a scratch --out folder.

Exit codes: 0 done (a unit that the cap stops is N; still 0), 2 refused, 3 paused / stopped (a ``pause`` or ``stop``
file in --out), 4 waiting at the pilot gate, 5 data stop (FAULT: hash or input fault; BUDGET_STOP: budget gate).
"""
from __future__ import annotations

import os
import sys

_CPU = (len(sys.argv) > 1 and sys.argv[1] in ("dry", "roles", "check")) or (
    "--device" in sys.argv and sys.argv[sys.argv.index("--device") + 1:][:1] == ["cpu"])
if _CPU:  # hide every GPU before torch is imported (-1; an empty value does not hide it on this machine)
    os.environ["HIP_VISIBLE_DEVICES"] = "-1"
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
M413_DIR = HERE.parent / "2026-11-15-m4-13-long-train"
V2_DIR = HERE.parent / "2026-11-13-confirmatory-t12-v2"
for _p in (str(ROOT / "src"), str(M413_DIR), str(V2_DIR), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402

import mpdlib as L  # noqa: E402
import t15 as T  # noqa: E402
import train as M  # noqa: E402  (M4-13 trainer: sets 4 threads, below-normal priority, cudnn off on import)
import train_decoder as V2  # noqa: E402  (T12 v2 recipe; reads its own config.json on import)

from fidetype.adapters import b2t25 as B  # noqa: E402
from fidetype.decoders.lookahead_gru import LookaheadGRUConfig, build_torch_model  # noqa: E402
from fidetype.utils.atomic import replace_retry  # noqa: E402

CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
REL = "experiments/2026-12-11-multi-person-decoder"


class Paused(Exception):
    pass


class Broken(Exception):
    pass


class Fault(Exception):
    pass


def bci_data() -> Path:
    return Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))


def resolve(p: str) -> Path:
    s = str(p)
    if s.startswith("<bci-data>"):
        return bci_data() / s[len("<bci-data>"):].lstrip("/\\")
    q = Path(s)
    return q if q.is_absolute() else ROOT / q


def lf_bytes(p: Path) -> bytes:
    return Path(p).read_bytes().replace(b"\r\n", b"\n")


def sha256_file(p: Path, lf: bool = False) -> str:
    b = Path(p).read_bytes()
    if lf:
        b = b.replace(b"\r\n", b"\n")
    return hashlib.sha256(b).hexdigest()


def save_json(obj, p: Path) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    replace_retry(tmp, p)


def read_json(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def torch_save(obj, p: Path) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    torch.save(obj, tmp)
    replace_retry(tmp, p)


class Log:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def __call__(self, *a) -> None:
        line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} " + " ".join(str(x) for x in a)
        print(line, flush=True)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")


class Clock:
    """Wall-clock hours of the job, summed over launches (gpu_clock.json); pauses between launches are excluded."""

    def __init__(self, path: Path):
        self.path = path
        old = read_json(path) if path.exists() else {}
        self.base = float(old.get("seconds", 0.0))
        self.launches = old.get("launches", []) + [{"start": time.strftime("%Y-%m-%dT%H:%M:%S")}]
        self.t0 = time.time()

    def hours(self) -> float:
        return (self.base + time.time() - self.t0) / 3600.0

    def save(self) -> None:
        self.launches[-1]["end"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        self.launches[-1]["seconds"] = round(time.time() - self.t0, 1)
        save_json({"seconds": round(self.base + time.time() - self.t0, 1), "launches": self.launches}, self.path)


# --- data ------------------------------------------------------------------------------------------------------------


class T12Data:
    """T12 items of the confirmatory-t12-v2 derived folder (read only). Labels (phoneme ids, known flags) can be read
    only for the calibration sessions 1-16; a read of a test-session label raises (section 11: test labels are read
    only in the CPU scoring stage)."""

    def __init__(self, derived: Path, n_calib: int = 16, per_part: int | None = None):
        self.derived = Path(derived)
        self.names = sorted(p.stem for p in self.derived.glob("t12.*.npz"))
        self.n_calib = int(n_calib)
        self.per_part = per_part
        self._z: dict = {}
        self.n = []
        for j in range(len(self.names)):
            z = self.z(j)
            n = {p: int(z[f"{p}_n"]) for p in ("train", "val", "pool")}
            if per_part:
                n = {p: min(v, per_part) for p, v in n.items()}
            self.n.append(n)

    def z(self, j: int):
        if j not in self._z:
            self._z[j] = np.load(self.derived / f"{self.names[j]}.npz")
        return self._z[j]

    def key(self, j: int, p: str, i: int) -> str:
        return f"{self.names[j]}|{p}|{i}"

    def X(self, j: int, p: str, i: int) -> np.ndarray:
        return self.z(j)[f"{p}_X{i}"]

    def ph(self, j: int, p: str, i: int) -> np.ndarray:
        if j >= self.n_calib:
            raise Fault(f"label read of test session {j + 1} refused (section 11)")
        return self.z(j)[f"{p}_ph{i}"].astype(np.int64)

    def known(self, j: int, p: str, i: int) -> bool:
        if j >= self.n_calib:
            raise Fault(f"label read of test session {j + 1} refused (section 11)")
        return bool(self.z(j)[f"{p}_known"][i])

    def eligible(self, sessions) -> list[tuple]:
        """Section 4a eligible calibration items of the given 0-based sessions (``train``): known words and the v2
        CTC rule. Sorted by (session, trial index)."""
        out = []
        for j in sessions:
            for i in range(self.n[j]["train"]):
                if self.known(j, "train", i) and L.v2_ctc_ok(self.X(j, "train", i).shape[0], len(self.ph(j, "train", i))):
                    out.append((j, "train", i))
        return sorted(out)


def e2_ctc_ok(n_bins: int, n_lab: int) -> bool:
    """The E2 / M4-13 training filter (random cut 3 bins, patch 14, stride 4)."""
    return n_lab > 0 and (int(n_bins) - M.TC["random_cut_bins"] - 14) // 4 + 1 >= int(n_lab)


def t15_source(sessions, per_session: int | None = None) -> list[tuple]:
    """T15 S0-S7 ``train`` items for source replay: (session, X, phoneme ids); known words and the E2 filter."""
    ss = T.sessions()
    out = []
    for si in sessions:
        z = np.load(T.DERIVED / f"{ss[si]}.npz")
        n = int(z["train_n"])
        got = 0
        for i in range(n):
            if not bool(z["train_known"][i]):
                continue
            X, ph = z[f"train_X{i}"], z[f"train_ph{i}"].astype(np.int64)
            if not e2_ctc_ok(X.shape[0], len(ph)):
                continue
            out.append((int(si), X, ph))
            got += 1
            if per_session and got >= per_session:
                break
    return out


def p19_06_items(path: Path) -> set:
    fs = read_json(path)
    return {(int(j), str(p), int(i)) for j, p, i in fs["fit"] + fs["stop"]}


# --- models ----------------------------------------------------------------------------------------------------------


class E2Net(nn.Module):
    """The E2 trunk (LookaheadGRU, lookahead 0) plus ONE target input layer (A, c) after the source day slots.

    Items with session index ``n_sessions`` use the target layer; other indices use their source day layer. The
    forward pass repeats LookaheadGRU.forward at lookahead 0 (checked in test_mpd.py), with dropout only after the
    GRU layers >= ``drop_from`` (frozen layers stay in eval mode) and the E2 input dropout."""

    def __init__(self, m):
        super().__init__()
        self.m = m
        n = m.cfg.n_in
        self.A = nn.Parameter(torch.eye(n))
        self.c = nn.Parameter(torch.zeros(n))
        self.target = m.cfg.n_sessions

    def n_frames(self, lens):
        return self.m.n_frames(lens)

    def forward(self, X, sess, lens, train: bool = False, drop_from: int = 0, p_in: float = 0.0):
        m, c = self.m, self.m.cfg
        B, Tn, C = X.shape
        k = m.kern.numel()
        xs = F.pad(X.transpose(1, 2), (k - 1, 0))
        xs = F.conv1d(xs, m.kern.view(1, 1, -1).repeat(C, 1, 1), groups=C).transpose(1, 2)
        W = torch.cat([m.day_W, self.A.unsqueeze(0)], 0)
        b = torch.cat([m.day_b, self.c.unsqueeze(0)], 0)
        z = F.softsign(torch.einsum("btc,bcd->btd", xs, W[sess]) + b[sess].unsqueeze(1))
        if train and p_in > 0:
            z = F.dropout(z, p_in, True)
        p = z.unfold(1, c.patch, c.stride)
        K = p.shape[1]
        h = p.permute(0, 1, 3, 2).reshape(B, K, c.patch * C)
        for i, g in enumerate(m.grus):
            h, _ = g(h)
            if train and i >= drop_from:
                h = F.dropout(h, c.dropout, True)
        # lookahead 0: no future bin is visible, so the branch is la_out(0) + la_emb[0] = la_out.bias + la_emb[0]
        f = m.la_out.bias + m.la_emb.weight[0]
        return m.out(h + torch.tanh(f))


def build_e2(mc: dict, sd: dict | None, init_seed: int, dev: str, src_day: int | None) -> E2Net:
    torch.manual_seed(int(init_seed))
    m = build_torch_model(LookaheadGRUConfig(**mc))
    M.patch_model(m)  # M4-13 init (Xavier / orthogonal); its input-dropout wrapper is not used by E2Net
    if sd is not None:
        m.load_state_dict(sd)
    net = E2Net(m)
    if sd is not None and src_day is not None:
        with torch.no_grad():
            net.A.copy_(m.day_W[src_day])
            net.c.copy_(m.day_b[src_day])
    return net.to(dev)


def build_v2(dc: dict, n_sessions: int, init_seed: int, dev: str):
    torch.manual_seed(int(init_seed))
    return V2.GRUDecoder(n_sessions, dc["n_in"], dc["hidden"], dc["gru_layers"], dc["dropout"], dc["patch"],
                         dc["stride"], dc["smooth_sd_bins"]).to(dev)


def e2_groups(net: E2Net, arm: str, R: dict) -> tuple[list[dict], int]:
    """Trainable parameters, optimiser groups and the first GRU layer with dropout, per arm (section 5c)."""
    m = net.m
    nl = len(m.grus)
    for p in net.parameters():
        p.requires_grad_(False)
    wd = float(R["weight_decay"])
    inp = [net.A, net.c]

    def split(ps):
        return [p for p in ps if p.dim() > 1], [p for p in ps if p.dim() <= 1]

    if arm in ("L", "LLONG", "LSHUF"):
        top = list(m.grus[nl - 1].parameters()) + list(m.out.parameters())
        w, b = split(top)
        groups = [{"params": inp, "lr": R["L"]["lr_input"], "weight_decay": 0.0},
                  {"params": w, "lr": R["L"]["lr_top"], "weight_decay": wd},
                  {"params": b, "lr": R["L"]["lr_top"], "weight_decay": 0.0}]
        drop_from = nl - 1
    elif arm == "LIN":
        groups = [{"params": inp, "lr": R["LIN"]["lr_input"], "weight_decay": 0.0}]
        drop_from = nl
    elif arm in ("J", "JSHUF", "O"):
        lr_in = R["J"]["lr_input"] if arm != "O" else R["O"]["lr"]
        lr_rest = R["J"]["lr_rest"] if arm != "O" else R["O"]["lr"]
        day = [m.day_W, m.day_b]
        rest = [p for n, p in m.named_parameters() if n not in ("day_W", "day_b") and not n.startswith("la_emb")]
        w, b = split(rest)
        b = b + [m.la_emb.weight]
        groups = [{"params": inp, "lr": lr_in, "weight_decay": 0.0},
                  {"params": day, "lr": lr_rest, "weight_decay": 0.0},
                  {"params": w, "lr": lr_rest, "weight_decay": wd},
                  {"params": b, "lr": lr_rest, "weight_decay": 0.0}]
        drop_from = 0
    else:
        raise ValueError(arm)
    for g in groups:
        for p in g["params"]:
            p.requires_grad_(True)
        g["base_lr"] = float(g["lr"])
    return groups, drop_from


# --- training --------------------------------------------------------------------------------------------------------


class Ctx:
    def __init__(self, out: Path, dev: str, log: Log, dry: bool, clock: Clock | None = None):
        self.out, self.dev, self.log, self.dry = Path(out), dev, log, dry
        self.clock = clock
        D = CFG["dry"] if dry else {}
        self.D = D
        self.ks = list(D.get("ks", CFG["ks"]))
        self.steps = dict(D.get("steps", CFG["steps"]))
        self.ck_min = float(D.get("checkpoint_minutes", CFG["checkpoint_minutes"]))
        self.R = json.loads(json.dumps(CFG["recipe"]))
        if dry:
            self.R["L"]["batch"] = self.R["O"]["batch"] = D["batch"]
            self.R["J"]["batch_target"], self.R["J"]["batch_source"] = D["batch_target"], D["batch_source"]
        self.results = (self.out / "results") if dry else (HERE / "results")
        self.t12 = T12Data(resolve(CFG["t12_derived"]), CFG["t12"]["calibration_sessions"], D.get("items_per_part"))
        self.n_calib = CFG["t12"]["calibration_sessions"]
        self._source = None
        self._pool = None
        self._base = None
        self.stop_hook = None  # tests: callable(unit_dir, step) -> None (may create a pause file)

    # data
    def source(self) -> list[tuple]:
        if self._source is None:
            self._source = t15_source(CFG["t15"]["source_sessions"], self.D.get("source_per_session"))
        return self._source

    def pool(self) -> list[tuple]:
        if self._pool is None:
            self._pool = self.t12.eligible(range(self.n_calib))
        return list(self._pool)

    def draws(self) -> dict:
        """All item draws of the job (item keys only): section 6a K sets per seed and the pilot sets (section 6c)."""
        pool = self.pool()
        out = {"pool_n": len(pool), "k": {}}
        for s in CFG["seeds"]:
            out["k"][str(s)] = {str(k): v for k, v in L.nested_draws(pool, s, self.ks).items()}
        P = dict(CFG["pilot"])
        P.update(self.D.get("pilot", {}))
        cal_s = [x - 1 for x in CFG["pilot"]["calib_sessions_1based"]]
        dev_s = [x - 1 for x in CFG["pilot"]["dev_sessions_1based"]]
        pc = [x for x in pool if x[0] in cal_s]
        pd = [x for x in pool if x[0] in dev_s]
        out["pilot_calib"] = L.nested_draws(pc, P["seed"], [P["k"]])[P["k"]]
        out["pilot_dev"] = L.nested_draws(pd, P["seed"], [P["n_dev"]])[P["n_dev"]]
        return out

    def decode_keys(self) -> list[tuple]:
        r = L.roles(self.t12.names, self.t12.n, self.n_calib)
        return r["gate_pool"] + r["test"]

    def base(self):
        """(model_config, state dict) of the source trunk. Dry: a tiny random trunk (no real weights used)."""
        if self._base is None:
            if self.dry:
                mc = dict(CFG["dry"]["e2_model"])
                torch.manual_seed(0)
                m = build_torch_model(LookaheadGRUConfig(**mc))
                M.patch_model(m)
                self._base = (mc, {k: v.detach().clone() for k, v in m.state_dict().items()})
            else:
                ck = torch.load(resolve(CFG["frozen"]["base_ckpt"][0]), map_location="cpu", weights_only=False)
                self._base = (dict(ck["model_config"]), ck["model"])
        return self._base

    def v2_config(self) -> dict:
        dc = dict(V2.DC)
        if self.dry:
            dc["hidden"] = CFG["dry"]["v2_model"]["hidden"]
            dc["gru_layers"] = CFG["dry"]["v2_model"]["layers"]
        return dc

    def stop_requested(self) -> str | None:
        for f in ("pause", "stop"):
            if (self.out / f).exists():
                return f
        return None


def lr_factor(step: int, warmup: int) -> float:
    """Section 5c: linear warm-up over ``warmup`` steps, then constant."""
    return min(1.0, (step + 1) / float(warmup))


def train_loop(ctx: Ctx, d: Path, model: nn.Module, groups: list[dict], step_fn, steps: int, tseed: int, lr_at,
               snaps: tuple = (), params_for_clip=None) -> dict:
    """The shared training loop: resumable (latest.pt every ``checkpoint_minutes`` and on pause), batches and noise a
    function of (seed, step), pause / stop file checked every step, non-finite loss or weight -> Broken.
    ``snaps``: steps at which a model snapshot snap-<step>.pt is kept (pilot). Writes final.pt; returns stats."""
    d.mkdir(parents=True, exist_ok=True)
    if (d / "final.pt").exists():  # a kill between final.pt and done.json: never train the unit again
        ck = torch.load(d / "final.pt", map_location=ctx.dev, weights_only=False)
        model.load_state_dict(ck["model"])
        model.eval()
        ctx.log(f"{d.name}: final.pt exists, training skipped")
        return dict(ck["stats"])
    opt = torch.optim.AdamW(groups, lr=groups[0]["lr"])
    state = {"step": 0, "loss_sum": 0.0, "n": 0, "seconds": 0.0}
    if (d / "latest.pt").exists():
        ck = torch.load(d / "latest.pt", map_location=ctx.dev, weights_only=False)
        model.load_state_dict(ck["model"])
        opt.load_state_dict(ck["opt"])
        state = ck["state"]
        ctx.log(f"{d.name}: resume at step {state['step']}")
    clip = params_for_clip if params_for_clip is not None else [p for g in groups for p in g["params"]]

    def finite() -> bool:
        return all(bool(torch.isfinite(t).all()) for t in model.state_dict().values() if t.is_floating_point())

    def save_latest():
        if not finite():
            raise Broken("non-finite weights before a checkpoint")
        torch_save({"model": model.state_dict(), "opt": opt.state_dict(), "state": state}, d / "latest.pt")
        if ctx.clock is not None:
            ctx.clock.save()

    last = time.time()
    model.train()
    while state["step"] < steps:
        f = ctx.stop_requested()
        if f:
            save_latest()
            raise Paused(f)
        s = state["step"]
        for g in opt.param_groups:
            g["lr"] = g["base_lr"] * lr_at(s)
        torch.manual_seed(L.step_seed(tseed, s))
        t0 = time.time()
        opt.zero_grad(set_to_none=True)
        lv = step_fn(s)
        if not math.isfinite(lv):
            raise Broken(f"non-finite loss at step {s}")
        gn = torch.nn.utils.clip_grad_norm_(clip, 10.0)
        if not math.isfinite(float(gn)):
            raise Broken(f"non-finite gradient norm at step {s}")
        opt.step()
        state["step"] = s + 1
        state["loss_sum"] += lv
        state["n"] += 1
        state["seconds"] += time.time() - t0
        if state["step"] in snaps:
            torch_save({"model": model.state_dict(), "step": state["step"]}, d / f"snap-{state['step']}.pt")
        if ctx.stop_hook is not None:
            ctx.stop_hook(d, state["step"])
        if time.time() - last >= 60.0 * ctx.ck_min and state["step"] < steps:
            save_latest()
            last = time.time()
    model.eval()
    sd = model.state_dict()
    if not all(bool(torch.isfinite(t).all()) for t in sd.values() if t.is_floating_point()):
        raise Broken("non-finite weights at the end")
    stats = {"steps": state["step"], "mean_loss": state["loss_sum"] / max(1, state["n"]),
             "train_seconds": round(state["seconds"], 2), "s_per_step": state["seconds"] / max(1, state["n"])}
    torch_save({"model": sd, "state": state, "stats": stats}, d / "final.pt")
    # latest.pt is kept: nothing is deleted without the owner's yes (AGENTS.md)
    return stats


def e2_step_fn(ctx: Ctx, net: E2Net, tgt: list[tuple], src: list[tuple], bt: int, bs: int, tseed: int,
               drop_from: int):
    """One CTC step on a batch drawn with default_rng([seed, step]): min(bt, K) target items (+ bs source items)."""
    p_in = float(ctx.R["input_dropout"])

    def fn(step: int) -> float:
        rng = np.random.default_rng([int(tseed), int(step)])
        b = list(tgt) if len(tgt) <= bt else [tgt[j] for j in rng.choice(len(tgt), bt, replace=False)]
        if bs:
            b += [src[j] for j in rng.choice(len(src), bs, replace=False)]
        tot = 0.0
        for ch in M.micro_chunks(b):
            X, sess, lens, tg, tl = M.collate(ch, ctx.dev, True, rng)
            lp = net(X, sess, lens, True, drop_from, p_in).log_softmax(-1)
            loss = F.ctc_loss(lp.transpose(0, 1), tg, net.n_frames(lens).cpu(), tl.cpu(), blank=0,
                              reduction="mean", zero_infinity=True)
            w = len(ch) / len(b)
            (loss * w).backward()
            tot += float(loss.detach()) * w
        return tot

    return fn


def pad_batch(Xs: list[np.ndarray], dev: str):
    """Zero-pad to a multiple of M.PAD_BINS (few distinct shapes, as the M4-13 collate; the decoders are causal, so
    the padding does not change the valid frames)."""
    Tm = int(math.ceil(max(x.shape[0] for x in Xs) / M.PAD_BINS) * M.PAD_BINS)
    X = np.zeros((len(Xs), Tm, Xs[0].shape[1]), np.float32)
    for i, x in enumerate(Xs):
        X[i, :x.shape[0]] = x
    return torch.from_numpy(X).to(dev), torch.tensor([x.shape[0] for x in Xs], device=dev)


@torch.no_grad()
def decode(ctx: Ctx, fwd, n_frames, keys: list[tuple], sess_of) -> dict[str, np.ndarray]:
    """(frames, 41) float32 log-probs of each item key, from its features only (no label is read)."""
    t = ctx.t12
    lens = {k: t.X(*k).shape[0] for k in keys}
    order = sorted(keys, key=lambda k: lens[k])
    out = {}
    ch = int(CFG["decode_chunk"])
    for a in range(0, len(order), ch):
        ks = order[a:a + ch]
        X, ln = pad_batch([t.X(*k) for k in ks], ctx.dev)
        sess = torch.tensor([sess_of(k) for k in ks], device=ctx.dev)
        lp = fwd(X, sess, ln).log_softmax(-1)
        fl = n_frames(ln)
        for q, k in enumerate(ks):
            out[t.key(*k)] = lp[q, :int(fl[q])].float().cpu().numpy()
    return out


def save_lp(lps: dict, p: Path) -> str:
    tmp = p.with_name(p.name + ".tmp.npz")
    np.savez(tmp, **lps)
    replace_retry(tmp, p)
    return sha256_file(p)


def greedy_per(lps: dict, ctx: Ctx, keys: list[tuple]) -> float:
    ed = n = 0
    for k in keys:
        ph = list(ctx.t12.ph(*k))
        ed += M.edit(ph, M.greedy(lps[ctx.t12.key(*k)]))
        n += len(ph)
    return ed / max(1, n)


# --- units -----------------------------------------------------------------------------------------------------------


class Job:
    def __init__(self, ctx: Ctx):
        self.ctx = ctx
        self.out = ctx.out
        self.units_dir = ctx.out / "models"  # section 13: <out>/models/

    # items
    def target_items(self, keys, labels_from=None) -> list[tuple]:
        t = self.ctx.t12
        tgt = self.ctx.base()[0]["n_sessions"]
        if labels_from is None:
            return [(tgt, t.X(*k), t.ph(*k)) for k in keys]
        return [(tgt, t.X(*keys[a]), t.ph(*keys[b])) for a, b in labels_from]

    def shuffled(self, keys) -> list[tuple[int, int]]:
        t = self.ctx.t12
        nb = [t.X(*k).shape[0] for k in keys]
        nl = [len(t.ph(*k)) for k in keys]
        return L.shuffled_pairs(nb, nl, 1, e2_ctc_ok)

    def e2_fwd(self, net):
        return lambda X, s, ln: net(X, s, ln, False)

    def decode_e2(self, net, keys) -> dict:
        tgt = net.target
        return decode(self.ctx, self.e2_fwd(net), net.n_frames, keys, lambda k: tgt)

    def decode_v2(self, model, keys) -> dict:
        last = self.ctx.n_calib - 1
        model.eval()
        return decode(self.ctx, lambda X, s, ln: model(X, s), model.n_frames, keys, lambda k: min(k[0], last))

    def m_of(self) -> dict:
        p = read_json(self.out / "pilot.json")
        return {a: float(p["chosen_m"][a]) for a in ("L", "J", "O")}

    def run_e2(self, uid: str, arm: str, keys, seed: int, steps: int, init_from: Path | None, labels_from=None,
               snaps=()) -> tuple[E2Net, dict]:
        ctx = self.ctx
        mc, sd = ctx.base()
        tseed = L.torch_seed(seed, arm)
        if arm == "O":
            net = build_e2(mc, None, tseed, ctx.dev, None)
        else:
            net = build_e2(mc, sd, tseed, ctx.dev, CFG["t15"]["source_day_init"])
        if init_from is not None:
            net.load_state_dict(torch.load(init_from, map_location=ctx.dev, weights_only=False)["model"])
        groups, drop_from = e2_groups(net, arm, ctx.R)
        tgt = self.target_items(keys, labels_from)
        if arm in ("J", "JSHUF"):
            bt, bs, src = ctx.R["J"]["batch_target"], ctx.R["J"]["batch_source"], ctx.source()
        else:
            bt, bs, src = (ctx.R["O"]["batch"] if arm == "O" else ctx.R["L"]["batch"]), 0, []
        fn = e2_step_fn(ctx, net, tgt, src, bt, bs, tseed, drop_from)
        warm = int(ctx.R["warmup"])
        st = train_loop(ctx, self.units_dir / uid if not uid.startswith("pilot/") else self.out / uid, net, groups, fn,
                        steps, tseed, lambda s: lr_factor(s, warm), snaps)
        st.update({"n_target": len(tgt), "batch_target": min(bt, len(tgt)), "batch_source": bs})
        return net, st

    def run_ofull(self, uid: str, seed: int) -> tuple[nn.Module, dict]:
        ctx = self.ctx
        dc = ctx.v2_config()
        tseed = L.torch_seed(seed, "OFULL")
        model = build_v2(dc, len(ctx.t12.names), tseed, ctx.dev)
        keys = ctx.pool()
        if ctx.dry:
            keys = keys[:CFG["dry"]["ofull_items"]]
        items = [(k[0], ctx.t12.X(*k), ctx.t12.ph(*k).astype(np.int64)) for k in keys]
        bs = CFG["dry"]["ofull_batch"] if ctx.dry else CFG["ofull"]["batch"]
        epochs = CFG["dry"]["ofull_epochs"] if ctx.dry else CFG["ofull"]["epochs"]
        pos = {id(x): q for q, x in enumerate(items)}
        cache: dict = {}

        def epoch(e):
            if e not in cache:
                cache.clear()
                cache[e] = [[pos[id(x)] for x in b] for b in V2.batches(items, bs, np.random.default_rng([tseed, e]))]
            return cache[e]

        spe = len(epoch(0))
        total = spe * epochs
        lr, warm = float(dc["lr"]), int(dc["warmup_steps"])

        def lr_at(step):  # the v2 schedule (warm-up, then cosine to 0 over all steps), as a factor of lr
            if step < warm:
                return (step + 1) / warm
            return 0.5 * (1 + math.cos(math.pi * min(1.0, (step - warm) / max(1, total - warm))))

        def fn(step):
            e, i = divmod(step, spe)
            b = [items[q] for q in epoch(e)[i]]
            X, sess, lens, tg, tl = V2.collate(b, ctx.dev, True, None)
            lp = model(X, sess).log_softmax(-1)
            loss = F.ctc_loss(lp.transpose(0, 1), tg, model.n_frames(lens), tl, blank=0, reduction="mean",
                              zero_infinity=True)
            loss.backward()
            return float(loss.detach())

        groups = [{"params": list(model.parameters()), "lr": lr, "weight_decay": float(dc["weight_decay"]),
                   "eps": float(dc.get("adam_eps", 1e-8)), "base_lr": lr}]
        st = train_loop(ctx, self.units_dir / uid, model, groups, fn, total, tseed, lr_at)
        st.update({"epochs": epochs, "steps_per_epoch": spe, "n_train": len(items)})
        return model, st

    # one unit
    def unit(self, u: dict, draws: dict, m: dict) -> dict:
        ctx = self.ctx
        uid, arm, k, seed = u["id"], u["arm"], u["k"], u["seed"]
        d = self.units_dir / uid
        d.mkdir(parents=True, exist_ok=True)
        keys = [tuple(x) for x in draws["k"][str(seed)][str(k)]] if k else None
        steps = L.unit_steps(arm, m, self.steps_base(), 0)
        dk = self.dk
        rec = {"id": uid, "arm": arm, "k": k, "seed": seed}
        t0 = time.time()
        if arm == "Z":
            mc, sd = ctx.base()
            net = build_e2(mc, sd, 0, ctx.dev, CFG["t15"]["source_day_init"])
            if not (d / "final.pt").exists():
                torch_save({"model": net.state_dict()}, d / "final.pt")
            lps = self.decode_e2(net, dk)
        elif arm == "OFULL":
            model, st = self.run_ofull(uid, seed)
            rec.update(st)
            lps = self.decode_v2(model, dk)
        else:
            init = None
            labels_from = None
            if arm in ("J", "JSHUF"):
                init = self.units_dir / u["after"] / "final.pt"
            if arm in ("LSHUF", "JSHUF"):
                labels_from = self.shuffled(keys)
                rec["n_shuffled_pairs"] = len(labels_from)
            net, st = self.run_e2(uid, arm, keys, seed, steps, init, labels_from)
            rec.update(st)
            lps = None if arm == "LSHUF" else self.decode_e2(net, dk)
        rec["final_sha256"] = sha256_file(d / "final.pt")
        if lps is not None:
            rec["lp_sha256"] = save_lp(lps, d / "lp.npz")
            rec["n_decoded"] = len(lps)
        if ctx.clock is not None:
            ctx.clock.save()  # after each decode
        rec["seconds"] = round(time.time() - t0, 1)
        save_json(rec, d / "done.json")
        return rec

    def steps_base(self) -> dict:
        return dict(self.ctx.steps)

    # stages
    def pilot(self) -> dict:
        ctx = self.ctx
        dr = self.draws
        cal = [tuple(x) for x in dr["pilot_calib"]]
        dev = [tuple(x) for x in dr["pilot_dev"]]
        grid = [float(x) for x in CFG["pilot"]["m_grid"]]
        base = self.steps_base()
        res = {"per": {}, "chosen_m": {}, "n_calib": len(cal), "n_dev": len(dev), "steps": {}, "s_per_step": {},
               "seed": CFG["pilot"]["seed"], "rule": "lowest dev greedy PER; tie (< 0.005) -> smaller m"}
        pdir = self.out / "pilot"
        if (pdir / "partial.json").exists():
            res = read_json(pdir / "partial.json")
        dec_s = []
        for arm in ("L", "J", "O"):
            if arm in res["chosen_m"]:
                continue
            snaps = tuple(int(round(base[arm] * mm)) for mm in grid)
            init = None
            if arm == "J":
                init = pdir / "L" / f"snap-{int(round(base['L'] * res['chosen_m']['L']))}.pt"
            uid = f"pilot/{arm}"
            if not (pdir / arm / "final.pt").exists():
                _, st = self.run_e2(uid, arm, cal, CFG["pilot"]["seed"], max(snaps), init, None, snaps)
                res["s_per_step"][arm] = st["s_per_step"]
            if ctx.clock is not None:
                ctx.clock.save()
            mc, sd = ctx.base()
            per = {}
            for mm, s in zip(grid, snaps):
                net = build_e2(mc, sd, 0, ctx.dev, None)
                net.load_state_dict(torch.load(pdir / arm / f"snap-{s}.pt", map_location=ctx.dev,
                                               weights_only=False)["model"])
                t0 = time.time()
                lps = self.decode_e2(net, dev)
                dec_s.append((time.time() - t0) / max(1, len(dev)))
                per[str(mm)] = greedy_per(lps, ctx, dev)
                if ctx.clock is not None:
                    ctx.clock.save()
            res["per"][arm] = per
            res["steps"][arm] = list(snaps)
            res["chosen_m"][arm] = L.choose_m({float(a): b for a, b in per.items()}, CFG["pilot"]["tie"])
            res.setdefault("decode_s_per_item", [])
            res["decode_s_per_item"] = res["decode_s_per_item"] + dec_s
            dec_s = []
            save_json(res, pdir / "partial.json")
            ctx.log(f"pilot {arm}: dev PER {per} -> m = {res['chosen_m'][arm]}")
        res["decode_s_per_item"] = float(np.median(res["decode_s_per_item"]))
        return res

    def timing(self) -> dict:
        """S0 timing smoke: N steps of each arm kind on pilot items; seconds per step after the first 10 % of steps."""
        ctx = self.ctx
        n = int(CFG["dry"]["timing_smoke_steps"] if ctx.dry else CFG["timing_smoke_steps"])
        cal = [tuple(x) for x in self.draws["pilot_calib"]]
        mc, sd = ctx.base()
        res = {}
        for arm in ("L", "J", "O"):
            net = build_e2(mc, None if arm == "O" else sd, 0, ctx.dev, CFG["t15"]["source_day_init"])
            groups, drop_from = e2_groups(net, arm, ctx.R)
            tgt = self.target_items(cal)
            if arm == "J":
                bt, bs, src = ctx.R["J"]["batch_target"], ctx.R["J"]["batch_source"], ctx.source()
            else:
                bt, bs, src = ctx.R["L"]["batch"], 0, []
            fn = e2_step_fn(ctx, net, tgt, src, bt, bs, 0, drop_from)
            res[arm] = self._time(net, groups, fn, n)
        dc = ctx.v2_config()
        model = build_v2(dc, len(ctx.t12.names), 0, ctx.dev)
        keys = ctx.pool()[: (CFG["dry"]["ofull_items"] if ctx.dry else 2000)]
        items = [(k[0], ctx.t12.X(*k), ctx.t12.ph(*k)) for k in keys]
        bs = CFG["dry"]["ofull_batch"] if ctx.dry else CFG["ofull"]["batch"]
        bl = list(V2.batches(items, bs, np.random.default_rng(0)))

        def fn(step):
            X, sess, lens, tg, tl = V2.collate(bl[step % len(bl)], ctx.dev, True, None)
            lp = model(X, sess).log_softmax(-1)
            loss = F.ctc_loss(lp.transpose(0, 1), tg, model.n_frames(lens), tl, blank=0, reduction="mean",
                              zero_infinity=True)
            loss.backward()
            return float(loss.detach())

        res["OFULL"] = self._time(model, [{"params": list(model.parameters()), "lr": 1e-4}], fn, n)
        res["steps"] = n
        return res

    def _time(self, model, groups, fn, n) -> float:
        opt = torch.optim.AdamW(groups, lr=groups[0]["lr"])
        model.train()
        ts = []
        for s in range(n):
            if self.ctx.stop_requested():
                raise Paused(self.ctx.stop_requested())
            if self.ctx.dev != "cpu":
                torch.cuda.synchronize()
            t0 = time.time()
            opt.zero_grad(set_to_none=True)
            fn(s)
            opt.step()
            if self.ctx.dev != "cpu":
                torch.cuda.synchronize()
            ts.append(time.time() - t0)
        model.eval()
        return float(np.median(ts[max(1, n // 10):] or ts))


# --- checks ----------------------------------------------------------------------------------------------------------


def hash_checks(dry: bool) -> dict:
    """Section 5a / 11: SHA-256 of the frozen files and of preregistration.md (LF bytes)."""
    res = {}
    for name, (path, want) in CFG["frozen"].items():
        p = resolve(path)
        # repo files (git may convert line ends) are hashed as LF bytes; derived files keep their raw bytes
        in_repo = p.resolve().is_relative_to(ROOT.resolve())
        got = sha256_file(p, lf=in_repo) if p.exists() else None
        res[name] = {"ok": got == want, "sha256": got}
    got = sha256_file(HERE / "preregistration.md", lf=True)
    res["preregistration"] = {"ok": got == CFG["preregistration_sha256"], "sha256": got}
    side = (HERE / "preregistration.md.sha256").read_text(encoding="utf-8").split()[0]
    res["preregistration_sidecar"] = {"ok": side == got, "sha256": side}
    return res


def roles_record(ctx: Ctx) -> dict:
    """results/session_roles.json: counts per session and role (no text, no labels of test sessions)."""
    t = ctx.t12
    p06 = p19_06_items(resolve(CFG["p19_06_fit_set"])) if not ctx.dry else set()
    nck = CFG["t12"]["n_check"]
    rows = []
    for j, name in enumerate(t.names):
        n = t.n[j]
        r = {"session": j + 1, "name": name, "train": n["train"], "val": n["val"], "pool": n["pool"]}
        if j < ctx.n_calib:
            r["role"] = "calibration + gate pool"
            r["eligible_calibration"] = len(t.eligible([j]))
            r["gate_pool"] = n["val"] + n["pool"]
        else:
            chk, phc = L.check_and_phase_c(n, nck)
            r["role"] = "test"
            r["check_block"] = len(chk)
            r["phase_c"] = len(phc)
            fresh = [x for x in phc if x[0] == "train" and (j, "train", x[1]) not in p06]
            r["fresh_phase_c"] = len(fresh)
            r["p19_06_items"] = sum(1 for x in p06 if x[0] == j)
        rows.append(r)
    dr = ctx.draws()
    dr_bytes = json.dumps(dr, sort_keys=True, separators=(",", ":")).encode()
    rl = L.roles(t.names, t.n, ctx.n_calib)
    problems = L.check_disjoint(
        {"calibration_pool": ctx.pool(), "gate_pool": rl["gate_pool"]}, {"test": rl["test"]})
    src = ctx.source()
    tot = {"calibration_train": sum(r["train"] for r in rows[:ctx.n_calib]),
           "eligible_calibration": dr["pool_n"],
           "gate_pool": len(rl["gate_pool"]), "test": len(rl["test"]),
           "test_train": sum(r["train"] for r in rows[ctx.n_calib:]),
           "phase_c": sum(r.get("phase_c", 0) for r in rows), "fresh_phase_c": sum(r.get("fresh_phase_c", 0) for r in rows),
           "t15_source_items": len(src), "decode_items": len(rl["gate_pool"]) + len(rl["test"])}
    return {"rows": rows, "totals": tot, "draws_sha256": hashlib.sha256(dr_bytes).hexdigest(),
            "k_sizes": {s: {k: len(v) for k, v in x.items()} for s, x in dr["k"].items()},
            "pilot": {"calib": len(dr["pilot_calib"]), "dev": len(dr["pilot_dev"])},
            "split_problems": problems, "note": "counts only; item keys in <out>/draws.json; D2 (T15 target) not run (D-36 Q2)"}, dr


def input_checks(ctx: Ctx) -> list[str]:
    bad = []
    if len(B.VOCAB) != CFG["tokens"]:
        bad.append(f"tokens {len(B.VOCAB)} != {CFG['tokens']}")
    mc = ctx.base()[0]
    if mc["n_out"] != CFG["tokens"] or mc["stride"] * 20 != CFG["frame_ms"]:
        bad.append("E2 trunk: tokens or frame length differ")
    if V2.DC["stride"] * 20 != CFG["frame_ms"] or V2.N_OUT != CFG["tokens"]:
        bad.append("v2 recipe: tokens or frame length differ")
    if len(ctx.t12.names) != CFG["t12"]["n_sessions"]:
        bad.append(f"T12 sessions {len(ctx.t12.names)}")
    if not ctx.dry:
        rec, _ = roles_record(ctx)
        for k, v in CFG["t12"]["expected"].items():
            if rec["totals"].get(k) != v:
                bad.append(f"T12 {k}: {rec['totals'].get(k)} != {v}")
        if rec["split_problems"]:
            bad += rec["split_problems"]
        f = HERE / "results" / "session_roles.json"
        if not f.exists():
            bad.append("results/session_roles.json missing (run: mpd.py roles)")
        elif read_json(f) != json.loads(json.dumps(rec)):
            bad.append("results/session_roles.json differs from the data now")
    return bad


def git_committed(rel: str) -> tuple[bool, str]:
    """The repo file is committed, unchanged and the same on origin/main (the local ref; no fetch)."""
    p = ROOT / rel
    if not p.exists():
        return False, f"{rel} missing"

    def git(*a):
        return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)

    if git("diff", "--quiet", "HEAD", "--", rel).returncode != 0:
        return False, f"{rel} has local changes or is not committed"
    head = git("rev-parse", f"HEAD:{rel}")
    origin = git("rev-parse", f"origin/main:{rel}")
    if head.returncode or origin.returncode:
        return False, f"{rel} is not committed on HEAD and origin/main"
    if head.stdout.strip() != origin.stdout.strip():
        return False, f"{rel} on HEAD differs from origin/main (push it)"
    return True, "ok"


# --- the job ---------------------------------------------------------------------------------------------------------


def unit_progress(d: Path) -> dict | None:
    """Section 11. Never infer a fresh retry budget from ambiguous unit state."""
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate progress field")
        return obj

    path = d / "started.json"
    try:
        if (d / "started.json.tmp").exists():
            raise ValueError("interrupted progress write")
        if not path.exists():
            if d.exists() and any(d.iterdir()):
                raise ValueError("unit files without progress")
            return None
        state = json.loads(path.read_bytes(), object_pairs_hook=unique)
        count = state["broken_count"]
        if (state["id"] != d.name or not isinstance(state["start"], str) or not state["start"]
                or type(state["used_h"]) not in (int, float) or not math.isfinite(state["used_h"])
                or state["used_h"] < 0 or type(count) is not int or count not in (0, 1, 2)
                or (count > 0) != ("broken_reason" in state)
                or (count and not isinstance(state["broken_reason"], str))):
            raise ValueError("invalid retry state")
        return state
    except (OSError, KeyError, TypeError, ValueError, OverflowError, RecursionError) as ex:
        raise Fault(f"{d.name}: cannot verify broken-unit counter") from ex


def run_all(ctx: Ctx) -> int:
    out, log = ctx.out, ctx.log
    for f in ("FAULT", "BUDGET_STOP", "DONE"):
        if (out / f).exists():
            log(f"{f} exists in {out}: refused")
            return 2
    clock = ctx.clock
    job = Job(ctx)
    try:
        # S0 checks
        hc = hash_checks(ctx.dry)
        bad = [k for k, v in hc.items() if not v["ok"]]
        bad_in = input_checks(ctx)
        save_json({"hashes": hc, "input_problems": bad_in}, out / "checks.json")
        if bad or bad_in:
            log("FAULT (label X): hash mismatch", bad, "input problems", bad_in)
            save_json({"hash_mismatch": bad, "input_problems": bad_in}, out / "FAULT")
            return 5
        log("S0 checks pass")
        job.draws = ctx.draws()
        if not ctx.dry:
            want = read_json(HERE / "results" / "session_roles.json")["draws_sha256"]
            got = hashlib.sha256(json.dumps(job.draws, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            if want != got:
                save_json({"draws": "draws differ from session_roles.json"}, out / "FAULT")
                return 5
        roles = L.roles(ctx.t12.names, ctx.t12.n, ctx.n_calib)
        job.dk = roles["gate_pool"] + roles["test"]
        # S0 timing
        if not (out / "timing.json").exists():
            tm = job.timing()
            save_json(tm, out / "timing.json")
            log("S0 timing (s per step)", tm)
        clock.save()
        # S1 pilot
        if not (out / "pilot.json").exists():
            try:
                p = job.pilot()
            except Broken as ex:
                save_json({"fault": f"pilot: {ex}"}, out / "FAULT")
                log("FAULT: broken pilot fit (exit 5):", ex)
                return 5
            save_json(p, out / "pilot.json")
            save_json(p, ctx.results / "pilot.json")
            clock.save()
            log("S1 pilot done: commit and push results/pilot.json, then requeue (exit 4)")
            if not ctx.dry:
                return 4
        if not ctx.dry:
            ok, why = git_committed(f"{REL}/results/pilot.json")
            if not ok or lf_bytes(HERE / "results" / "pilot.json") != lf_bytes(out / "pilot.json"):
                log("waiting at the pilot gate:", why)
                return 4
        else:
            log("dry: pilot gate skipped")
        m = job.m_of()
        # budget gate
        tm = read_json(out / "timing.json")
        pil = read_json(out / "pilot.json")
        sps = {k: max(float(tm[k]), float(pil["s_per_step"].get(k, 0.0))) for k in ("L", "J", "O")}
        sps["OFULL"] = float(tm["OFULL"])
        n_dec = len(job.dk)
        dec_s = float(pil["decode_s_per_item"]) * n_dec
        n_of = len(ctx.pool()) if not ctx.dry else CFG["dry"]["ofull_items"]
        bs_of = CFG["dry"]["ofull_batch"] if ctx.dry else CFG["ofull"]["batch"]
        ep_of = CFG["dry"]["ofull_epochs"] if ctx.dry else CFG["ofull"]["epochs"]
        of_steps = math.ceil(n_of / bs_of) * ep_of
        units = L.core_units(ctx.ks, CFG["seeds"])
        base = job.steps_base()

        def hours_of(u):
            return L.unit_hours(u, m, base, sps, dec_s, of_steps)

        if not (out / "budget.json").exists():
            bg = L.apply_cuts(units, hours_of, clock.hours(), CFG["cap_core_h"], L.cut_groups(ctx.ks))
            rec = {"used_h": round(clock.hours(), 4), "cap_h": CFG["cap_core_h"], "m": m, "s_per_step": sps,
                   "decode_s_per_model": dec_s, "ofull_steps": of_steps,
                   "units": {u["id"]: round(hours_of(u), 4) for u in units},
                   "kept": [u["id"] for u in bg["kept"]], "cuts": bg["cuts"], "projection_h": bg["projection_h"],
                   "projection_h_before_cuts": bg["projection_h_before_cuts"], "fits": bg["fits"]}
            save_json(rec, out / "budget.json")
            save_json(rec, ctx.results / "budget.json")
            log("budget gate", {k: rec[k] for k in ("projection_h_before_cuts", "projection_h", "cuts", "fits")})
            if not bg["fits"]:
                save_json(rec, out / "BUDGET_STOP")
                log("BUDGET_STOP: the projection exceeds the core cap after the pre-specified cuts (exit 5)")
                return 5
        budget = read_json(out / "budget.json")
        kept = [u for u in units if u["id"] in set(budget["kept"])]
        # units
        for u in kept:
            d = job.units_dir / u["id"]
            if any((d / f).exists() for f in ("done.json", "failed.json", "skipped.json")):
                continue
            if u["after"] and not (job.units_dir / u["after"] / "done.json").exists():
                save_json({"status": "N", "reason": f"needs {u['after']}"}, d / "skipped.json")
                log(u["id"], "N: dependency", u["after"], "did not finish")
                continue
            progress = unit_progress(d)
            if progress is None and not L.may_start(clock.hours(), hours_of(u), CFG["cap_core_h"]):
                save_json({"status": "N", "reason": "GPU cap", "used_h": clock.hours(), "estimate_h": hours_of(u)},
                          d / "skipped.json")
                log(u["id"], "N: GPU cap")
                continue
            if progress is None:
                progress = {"id": u["id"], "start": time.strftime("%Y-%m-%dT%H:%M:%S"),
                            "used_h": clock.hours(), "broken_count": 0}
                save_json(progress, d / "started.json")
            for attempt in range(progress["broken_count"], 2):
                log("unit", u["id"], "start", f"(used {clock.hours():.2f} h, estimate {hours_of(u):.2f} h)")
                try:
                    rec = job.unit(u, job.draws, m)
                    log("unit", u["id"], "done", {k: rec.get(k) for k in ("steps", "mean_loss", "seconds")})
                    break
                except Broken as ex:
                    # Persist before logging or retrying. The checkpoint itself
                    # predates the failure and must not reset the counter.
                    progress.update(broken_count=attempt + 1, broken_reason=str(ex))
                    try:
                        save_json(progress, d / "started.json")
                    except OSError as err:
                        raise Fault(f"{d.name}: cannot persist broken-unit counter") from err
                    log("unit", u["id"], "broken:", ex, "attempt", attempt)
            else:
                # Includes restart after failure two but before marker publication.
                save_json({"status": "failed", "reason": progress["broken_reason"]}, d / "failed.json")
            clock.save()
        ex_rec = {}
        for u in units:
            d = job.units_dir / u["id"]
            st = "done" if (d / "done.json").exists() else "failed" if (d / "failed.json").exists() else \
                "N" if (d / "skipped.json").exists() else "cut" if u["id"] not in set(budget["kept"]) else "missing"
            ex_rec[u["id"]] = st
        save_json({"units": ex_rec, "gpu_h": round(clock.hours(), 4)}, out / "execution.json")
        save_json({"units": ex_rec, "gpu_h": round(clock.hours(), 4)}, ctx.results / "execution.json")
        clock.save()
        (out / "DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n", encoding="utf-8")
        log("DONE", ex_rec)
        return 0
    except Paused as ex:
        clock.save()
        log(f"{ex} file: stopped at a safe point (exit 3)")
        return 3
    except Fault as ex:
        save_json({"fault": str(ex)}, out / "FAULT")
        log("FAULT", ex)
        return 5


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="P19-05 multi-person decoder runner")
    ap.add_argument("cmd", choices=["all", "roles", "check", "dry"])
    ap.add_argument("--out", default=None)
    ap.add_argument("--device", default=None)
    a = ap.parse_args(argv)
    dry = a.cmd == "dry"
    out = Path(a.out) if a.out else resolve(CFG["out"])
    real_out = resolve(CFG["out"])
    if dry and out.resolve() == real_out.resolve():
        print("dry run refused in the result folder", file=sys.stderr)
        return 2
    if a.cmd == "all" and out.resolve() != real_out.resolve():
        print("'all' writes only to the configured out folder", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    dev = "cpu" if (_CPU or a.device == "cpu") else (a.device or CFG["device"])
    torch.set_num_threads(1 if dev == "cpu" else int(CFG["torch_threads"]))
    log = Log(out / "run.log")
    if a.cmd in ("roles", "check"):
        ctx = Ctx(out, "cpu", log, False)
        if a.cmd == "roles":
            rec, dr = roles_record(ctx)
            save_json(dr, out / "draws.json")
            save_json(rec, HERE / "results" / "session_roles.json")
            log("roles:", rec["totals"], "problems", rec["split_problems"])
            return 0
        hc = hash_checks(False)
        log("hashes", {k: v["ok"] for k, v in hc.items()})
        log("input problems", input_checks(ctx))
        log("pilot gate", git_committed(f"{REL}/results/pilot.json"))
        return 0
    if dev != "cpu" and not torch.cuda.is_available():
        log("no GPU visible: refused")
        return 2
    clock = Clock(out / "gpu_clock.json")
    ctx = Ctx(out, dev, log, dry, clock)
    log("start", a.cmd, "dev", dev, "pid", os.getpid())
    return run_all(ctx)


if __name__ == "__main__":
    raise SystemExit(main())
