"""Generated CPU smoke for the proposed Willett stable-head comparison."""

import argparse
import json
import math
import os
import sys
from pathlib import Path

for name in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
    os.environ[name] = "-1"
os.environ["OMP_NUM_THREADS"] = "1"

import numpy as np
import torch
from torch.nn.functional import ctc_loss

EXPERIMENTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENTS / "2026-11-25-f3-small-data-falcon"))
import f3s

f3 = f3s.F3
e1 = f3.e1
STABILITY = {"trained_margin": 1.0, "max_reseeds": 2, "reseed_offset": 1000}
SLOTS = (("E", None), ("R", None), ("I", None), ("E", 0),
         ("E", 1), ("E", 2), ("R", 0), ("I", 0))


def start_bias(lengths, targets):
    frames = sum(lengths)
    tokens = sum(len(target) for target in targets)
    if not 0 < tokens < frames:
        raise ValueError("need more output frames than target tokens")
    return round(math.log((len(e1.VOCAB) - 1) * (frames / tokens - 1)), 1)


def target_model(config, arm, init_seed, bias, sources):
    torch.manual_seed(init_seed)
    model = e1.XBody(config, "willett")
    if arm == "E":
        e1.load_trunk(model, sources["E"])
    elif arm in ("R", "I"):
        if arm == "I":
            f3.load_trunk_no_head(model, sources["I"])
        with torch.no_grad():
            model.head.bias[e1.BLANK] = bias
    else:
        raise ValueError("unknown target arm")
    return model


def training_record(losses, prior):
    tail = losses[-100:]
    mean = None
    if len(tail) == 100 and all(math.isfinite(x) for x in tail):
        mean = math.fsum(tail) / 100
    if not math.isfinite(prior):
        raise ValueError("nonfinite training prior")
    return {"final_train_loss": mean, "prior_loss": prior}


def run_smoke():
    torch.set_num_threads(1)
    torch.manual_seed(29)
    cfg = e1.TrunkCfg(d=8, kernel=3, dilations=(1,), dropout=0.1)
    sources = {"E": e1.XBody(cfg, "text").state_dict(),
               "I": f3.i_model(cfg, 512, 41).state_dict()}
    rng = np.random.default_rng(41)
    lengths = [18, 20, 23, 25, 27]
    inputs = [rng.normal(size=(n, e1.N_W)).astype(np.float32) for n in lengths]
    targets = [rng.integers(1, 6, size=k, dtype=np.int64) for k in (2, 3, 4, 2, 3)]
    bias = start_bias(lengths, targets)
    observed = []
    for arm, derangement in SLOTS:
        labels = targets
        if derangement is not None:
            order = e1.derangement(len(targets), np.random.default_rng([70, 77 + derangement]))
            labels = [targets[i] for i in order]
        prior = f3s.prior_loss(labels, lengths, vocab=len(e1.VOCAB), blank=e1.BLANK)
        batch = e1.collate(list(zip(inputs, labels, [0] * len(labels))))
        x, y, n, k = (torch.from_numpy(batch[key]) for key in
                      ("x", "targets", "lengths", "target_lengths"))
        attempts = []
        for attempt in range(3):
            init_seed = f3s.attempt_seed(70, attempt, STABILITY)
            model = target_model(cfg, arm, init_seed, bias, sources)
            opt = f3.R8.make_optim(model, 0.01, 0.0005 if arm == "R" else 0.001)
            losses = []
            for _ in range(100):
                loss = ctc_loss(model(x).transpose(0, 1), y, n, k,
                                blank=e1.BLANK, reduction="mean", zero_infinity=True)
                losses.append(float(loss.detach()))
                opt.zero_grad(set_to_none=True)
                if torch.isfinite(loss):
                    loss.backward()
                    torch.nn.utils.clip_grad_norm_(model.parameters(), 1)
                    opt.step()
            attempts.append(training_record(losses, prior))
            choice = f3s.accept(attempts, STABILITY)
            if choice["status"] == "done":
                break
        observed.append({"arm": arm, "derangement": derangement, "attempts": len(attempts),
                         "accepted": choice["attempt"], "trained": choice["trained"]})
    return {"fixture": "generated", "bias": bias, "slots": observed}


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(run_smoke(), allow_nan=False))
