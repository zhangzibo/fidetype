"""A tiny synthetic world for the CPU tests and the smoke run of cg2.py: no T15 data, no E2 output, no GPU.

Our own code, Apache-2.0. Not a result. The decoder is a fake: each item emits a short phrase as character
log-probs (right words clear, wrong words weak), so the frozen-guard stand-in, the word route, the loop, the
harm stage and every branch run on real code paths. Versions differ by a quality factor from their name (so A3
rollbacks can certify), and a fitted harmful version swaps the words of the word set with a probability that
grows with its fit steps (so the harm stage and its pre-checks see a confident-wrong decoder).
"""

from __future__ import annotations

import hashlib
import json
import os
import string
import zlib
from pathlib import Path

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np  # noqa: E402
import torch  # noqa: E402

import cg2  # noqa: E402

E = cg2.E
VOCAB = ["_"] + list(string.ascii_lowercase) + [" "]
PHRASES = ["yes please", "thank you", "i am thirsty", "call my wife", "turn on the light", "i need help",
           "i am cold", "call the nurse", "turn off the light", "thank you very much"]
LEX = sorted({w for p in PHRASES for w in p.split()})
GRID = {"chosen": {"lr": 3e-4, "nightly_steps": 150}}
N_C = 15  # phase-C items per synthetic session


def fake_logits(text, rng, amp=8.0):
    rows = []
    for ch in text:
        for k in range(3):
            row = rng.normal(0.0, 1.0, len(VOCAB))
            row[VOCAB.index(ch) if k == 0 else 0] += amp
            rows.append(row)
    return np.array(rows)


def world_lp(text, rng, p_exact=0.55, p_mix=0.35, right_amp=(4.0, 8.0), wrong_amp=(2.0, 4.0)):
    """The decoder's output on one item: the truth, a mix (first word right) or another phrase."""
    r = rng.random()
    if r < p_exact:
        emit = text
    elif r < p_exact + p_mix:
        other = str(rng.choice([p for p in PHRASES if p != text]))
        emit = " ".join(text.split()[:1] + other.split()[1:])
    else:
        emit = str(rng.choice([p for p in PHRASES if p != text]))
    tw, parts = text.split(), []
    for j, w in enumerate(emit.split()):
        amp = float(rng.uniform(*right_amp) if j < len(tw) and tw[j] == w else rng.uniform(*wrong_amp))
        parts.append(fake_logits(w if j == 0 else " " + w, rng, amp))
    lp = np.concatenate(parts)
    return lp - np.log(np.exp(lp).sum(1, keepdims=True))


def phrase_decoder(log_probs):
    from fidetype.lm.beam import ctc_prefix_beam_search

    hyps = ctc_prefix_beam_search(log_probs, beam=16, n_best=16, prune_topk=None, blank_id=0)
    return [{"text": h.text, "score": float(h.score)} for h in hyps
            if h.text and all(w in LEX for w in h.text.split())][:8]


class FakeStore:
    """Sessions 0-7 (train / val_select / val_eval), 8 (tuning, all labelled) and the replay sessions."""

    def __init__(self, replay=(9, 10, 11, 12), seed=0, n_replay=24 + 45 + N_C):
        rng = np.random.default_rng(seed)
        self._items = {}

        def mk(si, part, i):
            return {"id": f"s{si}|{part}|{i}", "si": si, "part": part, "i": i, "n_bins": 200,
                    "text": str(rng.choice(PHRASES)), "ph": np.array([2, 3, 4], np.int64)}

        for si in range(8):
            self._items[si] = ([mk(si, "train", i) for i in range(12)] + [mk(si, "val_select", i) for i in range(8)]
                               + [mk(si, "val_eval", i) for i in range(8)])
        self._items[8] = [mk(8, "train", i) for i in range(240)]
        for si in replay:
            self._items[si] = [mk(si, "train", i) for i in range(n_replay)]

    def items(self, si):
        return [dict(it) for it in self._items[si]]

    def X(self, it):
        return np.zeros((it["n_bins"], 4), np.float16)


def quality(version) -> float:
    """A per-version quality factor in {0.6, 0.8, 1.0} (base and harmful versions: 1.0)."""
    if version.name == "base" or version.name.startswith("harm"):
        return 1.0
    return (0.6, 0.8, 1.0, 1.0)[zlib.crc32(version.name.encode()) % 4]


def make_ctx(out: Path, cfg_over: dict | None = None):
    """A cg2.Ctx on the synthetic world, with a frozen-guard stand-in and its hashes in the config."""
    out = Path(out)
    cfg = cg2.merged_config()
    cfg["sessions"] = dict(cfg["sessions"], base=list(range(8)), tuning=8, replay=[9, 10, 11, 12])
    cfg["branch"] = {"after": "S10", "swap": "S11"}
    cfg["rules"] = dict(cfg["rules"], futility_min_commits=0)
    cfg["harm"] = dict(cfg["harm"], fit_day=10)
    for k, v in (cfg_over or {}).items():
        cfg[k] = dict(cfg[k], **v) if isinstance(v, dict) and isinstance(cfg.get(k), dict) else v
    store = FakeStore()
    cmu = {w: ["AA", "B"] for w in LEX}
    log = E.Log(out / "run.log")
    ctx = cg2.Ctx(cfg, out, "cpu", log, {"null_trials": 10, "batch": 4}, store=store, cmu=cmu)
    ctx.route_fn = lambda: phrase_decoder
    n_days = 13
    ctx.base_sd = {"day_W": torch.zeros(n_days, 2), "day_b": torch.zeros(n_days, 2), "out.weight": torch.zeros(3),
                   "harm_level": torch.zeros(())}
    ctx.keys, ctx.base_last, ctx.layers = list(ctx.base_sd), 7, 1
    ctx.model = "fake"

    def lps(version, items):
        q = quality(version)
        level = float(version.delta.get("harm_level", torch.zeros(())))
        out_ = []
        for it in items:
            rng = np.random.default_rng(zlib.crc32((it["id"]).encode()))
            text = it["text"]
            if level > 0 and ctx.harm_sigma and np.random.default_rng(zlib.crc32(("h" + it["id"]).encode())
                                                                      ).random() < min(1.0, level):
                text = cg2.apply_sigma(text, ctx.harm_sigma)
            amp = {"right_amp": (4.0 * q, 8.0 * q), "wrong_amp": (2.0, 4.0)}
            out_.append(world_lp(text, rng, **amp))
        return out_

    ctx.lps = lps
    ctx.lps_cpu = lps
    ctx.fits = []

    def fit_fn(model, v, data, d, mode, steps, lr, batch, seed, dev, layers, stop_fn, speed=None):
        ctx.fits.append((mode, len(data), d, steps, tuple(seed)))
        delta = {k: t.clone() + (0.001 if k != "harm_level" else 0.0) for k, t in v.delta.items()}
        if int(seed[0]) >= 100:  # a harmful fit (fit seed 100 x run seed + attempt)
            delta["harm_level"] = torch.tensor(float(steps) / 1100.0 * ctx.harm_strength)
        return delta, False, 0.1

    ctx.harm_strength = 1.0
    ctx.fit_fn = fit_fn
    fz = out / "frozen"
    ctx.guard_dir = fz
    if not (fz / "start_guard.json").exists():
        make_frozen_guard(ctx, fz)
    cfg["frozen"] = dict(cfg["frozen"], guard_dir=str(fz), base_ckpt=str(fz / "final.pt"),
                         sha256={str(fz / n): cg2.sha256_file(fz / n)
                                 for n in ("start_guard.json", "guard.json", "sentence_guard.json", "final.pt")})
    return ctx


def make_frozen_guard(ctx, fz: Path) -> None:
    """The stand-in of the frozen prefix guard: a learned prefix guard on S0-S7 val + S8 (base decoder)."""
    import fidetype.trust as ft

    fz.mkdir(parents=True, exist_ok=True)
    items = []
    for si in range(8):
        items += [it for it in ctx.store.items(si) if it["part"] in ("val_select", "val_eval")]
    items += ctx.store.items(8)
    ctx.ensure_route()
    xs = ctx.lps(ctx.base_version(), items)
    g = ft.calibrate(xs, [it["text"] for it in items], confidence="learned", commit_unit="prefix", vocab=VOCAB,
                     blank="_", decode_fn=ctx.tap, null_trials=30, decoder_name="test", alpha=0.05, delta=0.1)
    g.save(fz / "start_guard.json")
    (fz / "guard.json").write_text(json.dumps({"config_id": g.config_id}), encoding="utf-8")
    (fz / "sentence_guard.json").write_text("{}", encoding="utf-8")
    (fz / "final.pt").write_bytes(hashlib.sha256(b"synthetic base").digest())


def run_smoke(out: Path, cfg_over: dict | None = None, harm_strength: float = 1.0) -> tuple[int, dict, object]:
    """The whole job on the synthetic world (CPU). Returns (exit code, summary, ctx)."""
    cg2.ALLOW_LOCAL_CAP_STANDIN = True  # only if the library has no cap yet (the call site prefers the library)
    ctx = make_ctx(out, cfg_over)
    ctx.harm_strength = harm_strength
    ctx.out.mkdir(parents=True, exist_ok=True)
    clock = E.Clock(ctx.out / "gpu_clock.json")
    code = cg2.run_job(ctx, clock, None, GRID, check_hashes=True, speed=E.Speed())
    s = json.loads((ctx.out / "summary.json").read_text(encoding="utf-8")) if (ctx.out / "summary.json").exists() \
        else {}
    return code, s, ctx


def smoke_main(out: Path) -> int:
    code, s, _ = run_smoke(out)
    print(json.dumps({"exit": code, "core": s.get("core", {}).get("label"),
                      "harm": s.get("harm", {}).get("per_seed"), "runs_done": s.get("runs_done")}, indent=1))
    return code
