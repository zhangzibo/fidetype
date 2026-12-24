"""In-memory P15-03 fits. No file inputs, admission, guard decisions or launcher.

Supply a verified seven-row native v2 module, an admitted signal(key) lookup,
torch, a private record(dict) sink and a stop() predicate. Use s7_fit_day as
the callback factory for s7.tune. For replay create ReplayOptimizer per run,
use live.model for A, call begin before B, then finish after C with the
gate-selected live version. A run owns its models and advances them in place.
A broken version has no callable model. Abandon this instance on interruption.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
import json
import math
import time

import numpy as np

if __package__:
    from . import labels, s7, stage2 as s
else:
    import labels
    import s7
    import stage2 as s


@dataclass(frozen=True, eq=False, repr=False)
class Version:
    model: object
    trained_on: frozenset = frozenset()

    @property
    def broken(self):
        return self.model is None


def _extend(base, torch, tuning):
    w, b = base.day_W, base.day_b
    s.require(w.shape == (7, 512, 512) and b.shape == (7, 512) and len(base.grus) == 5
              and (base.patch, base.stride, base.drop.p) == (32, 4, 0.4), "expected seven-day v2")
    s.require(w.device.type == "cpu" or not torch.backends.cudnn.enabled, "native v2 GRUs required")
    model = copy.deepcopy(base).eval()
    with torch.no_grad():
        if tuning:
            state = s7.tuning_state({"day_W": w, "day_b": b}, torch)
            W, B = state["day_W"], state["day_b"]
        else:
            identity = torch.eye(512, dtype=w.dtype, device=w.device).expand(17, -1, -1)
            W = torch.cat((w, identity))
            B = torch.cat((b, b.new_zeros((17, 512))))
        model.day_W = torch.nn.Parameter(W)
        model.day_b = torch.nn.Parameter(B)
    return Version(model)


def _advance(version, d, torch):
    if not version.broken:
        with torch.no_grad():
            for p in (version.model.day_W, version.model.day_b):
                p[d].copy_(p[6 if d == 8 else d - 1])


def _feed(torch):
    # Use the exact synchronous helpers without importing training setup or patch_model.
    root = "experiments/2026-11-15-m4-13-long-train/"
    tc = json.loads(s7._blob(root + "config.json"))["train"]
    return s7._definitions(s7._blob(root + "train.py"), {"micro_chunks", "collate"},
                           np=np, math=math, torch=torch, TC=tc, PAD_BINS=100)


def _signal(signal, key, bins):
    x = signal(key)
    s.require(isinstance(x, np.ndarray) and x.shape == (bins, 512) and x.dtype in (np.float16, np.float32)
              and np.isfinite(x).all(), "invalid admitted input")
    return x


def _fit(start, fit, d, mode, seed, lr, *, torch, feed, signal, record, stop):
    """The E2 synchronous step with v2 frames, native forward and fit-only dropout."""
    s.require(mode in ("day", "nightly") and (8 <= d < 24 or (d == 7 and mode == "day" and seed == 0)),
              "unregistered fit")
    night = mode == "nightly"
    steps = 150 if night else 100
    key = (seed, d, 0, 2 if night else 1)
    touched = start.trained_on | fit.trained_on
    s.require(touched.isdisjoint(x.key for x in fit.validation), "validation contamination")
    if start.broken or not fit.examples:
        record(dict(mode=mode, seed=key, status="inherited_broken" if start.broken else "empty",
                    requested_steps=steps, completed_steps=0, windows=[], s_per_step_median=None))
        return Version(copy.deepcopy(start.model), touched)
    data = [(x.key[0], _signal(signal, x.key, x.bins), np.asarray(x.phones, np.int64)) for x in fit.examples]
    model = copy.deepcopy(start.model)
    days = [model.day_W, model.day_b]
    extra = [p for name, p in model.named_parameters() if night and name.startswith(("grus.4.", "out."))]
    params = days + extra
    ids = {id(p) for p in params}
    for p in model.parameters():
        p.requires_grad_(id(p) in ids)
    groups = [dict(params=days, weight_decay=0.)]
    if night:
        groups.extend([dict(params=[p for p in extra if p.dim() > 1], weight_decay=.001),
                       dict(params=[p for p in extra if p.dim() <= 1], weight_decay=0.)])
    opt = torch.optim.AdamW(groups, lr=lr)
    dev = model.day_W.device
    rng = np.random.default_rng(key)
    torch.manual_seed(int(rng.integers(2 ** 31)))
    F = torch.nn.functional

    def clock():
        if torch.device(dev).type == "cuda":
            torch.cuda.synchronize(dev)
        return time.perf_counter()

    def dropout(module, args):
        return (F.dropout(args[0], p=.2, training=module.training), *args[1:])

    windows, losses = [], []
    status = "error"
    model.train()
    hook = model.grus[0].register_forward_pre_hook(dropout)
    try:
        tick = clock()
        for step in range(steps):
            if step % 25 == 0 and stop():
                status = "paused"
                raise InterruptedError("fit interrupted")
            batch = data if len(data) <= 32 else [data[j] for j in rng.choice(len(data), 32, replace=False)]
            aug = np.random.default_rng((*key, step))
            opt.zero_grad(set_to_none=True)
            total = 0.
            for chunk in feed.micro_chunks(batch):
                x, sess, lens, targets, lengths = feed.collate(chunk, dev, True, aug)
                lp = model(x, sess).log_softmax(-1)
                loss = F.ctc_loss(lp.transpose(0, 1), targets, model.n_frames(lens).cpu(), lengths.cpu(),
                                  blank=0, reduction="mean", zero_infinity=True)
                weight = len(chunk) / len(batch)
                total += float(loss.detach()) * weight
                if not math.isfinite(total):
                    status = "broken"
                    return Version(None, touched)
                (loss * weight).backward()
            for p in days:
                p.grad[:d].zero_()
                p.grad[d + 1:].zero_()
            if not math.isfinite(float(torch.nn.utils.clip_grad_norm_(params, 10.))):
                status = "broken"
                return Version(None, touched)
            opt.step()
            losses.append(total)
            if len(losses) % 25 == 0 or len(losses) == steps:
                end = clock()
                n = step % 25 + 1
                windows.append(dict(end_step=step + 1, steps=n, s_per_step=(end - tick) / n))
                tick = end
        with torch.no_grad():
            for p, original in zip(days, (start.model.day_W, start.model.day_b)):
                p[:d].copy_(original[:d])
                p[d + 1:].copy_(original[d + 1:])
            if not all(bool(torch.isfinite(p).all()) for p in params):
                status = "broken"
                return Version(None, touched)
        status = "done"
        return Version(model, touched)
    finally:
        hook.remove()
        opt.zero_grad(set_to_none=True)
        model.eval()
        rates = [w["s_per_step"] for w in windows]
        record(dict(mode=mode, seed=key, lr=lr, status=status, requested_steps=steps,
                    completed_steps=len(losses), windows=windows,
                    mean_loss=float(np.mean(losses)) if losses else None,
                    s_per_step_median=float(np.median(rates[1:] or rates)) if rates else None))


def s7_fit_day(base, row, bins, *, torch, signal, record, stop):
    """bins maps eligible S7 keys to lengths. Only training signals are read during fit."""
    keys = s.items(7, row)
    start = _extend(base, torch, True)
    feed = _feed(torch)

    def fit_day(targets, *, lr, steps, seed):
        s.require(lr in s.LR and steps == 100 and seed == (0, 7, 0, 1), "S7 settings")
        s.check_fit(7, "day", set(targets), keys, set(), set(keys[24:69]))
        rows = tuple(labels.Example(k, bins[k], k, targets[k]) for k in keys[:24] if k in targets)
        s.require(all(x.phones and labels._fits(x) and all(type(t) is int and 1 <= t <= 40 for t in x.phones)
                      for x in rows), "invalid S7 fit")
        ch = _fit(start, labels.Fit(rows, ()), 7, "day", 0, lr, torch=torch, feed=feed,
                  signal=signal, record=record, stop=stop)
        if ch.broken:
            return None

        def predict(k):
            s.require(k in keys[24:], "S7 evaluation only")
            x = _signal(signal, k, bins[k])
            dev = ch.model.day_W.device
            batch = torch.tensor(x[None], dtype=torch.float32, device=dev)
            return s7.native_batch(ch.model, batch, torch.tensor([7], device=dev), [bins[k]], torch)[0]

        return predict
    return fit_day


class ReplayOptimizer:
    def __init__(self, base, arm, seed, cmu, lr, *, torch, signal, record, stop):
        s.require(lr in s.LR, "unregistered LR")
        self.labels = labels.ReplayLabels(arm, seed, cmu)
        self.lr = lr
        self.kw = dict(torch=torch, signal=signal, record=record, stop=stop, feed=_feed(torch))
        self.live = _extend(base, torch, False)
        _advance(self.live, 8, torch)  # phase A needs the new row before feedback exists
        self.night = self.challenger = None
        self.phase = "A"

    def begin(self, row, phase_a):
        s.require(self.phase == "A", "not ready for phase A")
        d = self.labels.day_index
        fit = self.labels.begin(row, phase_a)
        self.phase = "fitting"  # errors or interruptions cannot skip ahead to scoring
        if self.labels.arm != "F":
            if self.night is not None:
                _advance(self.night, d, self.kw["torch"])
            self.challenger = _fit(self.night or self.live, fit, d, "day", self.labels.seed, self.lr, **self.kw)
            self.night = None
        self.phase = "BC"
        return self.live, self.challenger, fit.validation

    def finish(self, phase_bc, *, live):
        """Pass the exact version selected externally by the gate. Never promote a night."""
        s.require(self.phase == "BC", "incomplete phase A")
        s.require(live is not None and (live is self.live or live is self.challenger) and not live.broken,
                  "ineligible live version")
        d = self.labels.day_index
        fit = self.labels.finish(phase_bc)
        self.phase = "fitting"
        self.live, self.challenger = live, None
        if self.labels.arm != "F":
            self.night = _fit(live, fit, d, "nightly", self.labels.seed, self.lr, **self.kw)
        if d < 23:
            _advance(self.live, d + 1, self.kw["torch"])
        self.phase = "A" if d < 23 else "done"
        return self.night
