"""P19-08 (gap 526): label-free self-teaching behind the update gate, with a poisoned-pseudo-label arm.

CPU only (one thread). Pre-registration: preregistration.md (this folder). Read only:
- the E2 base decoder (<bci-data>/derived/p15-49/base/final.pt);
- the logged language-model top-1 texts of the frozen-decoder replay F-U1-s2 of commit guard v2
  (<bci-data>/derived/p15-cg2/runs/F-U1-s2/items/Sxx.jsonl): the pseudo-labels (no LM re-decode);
- the T15 features of the M4-01/02 derived folder.
Writes only to <bci-data>/derived/p19-08-self-teaching-harm, and ``summarise`` writes results/summary.json here
(counts and rates only: no texts, no weights).

Stages:
  features  one forward pass of the frozen base decoder per item (day layer of S7 copied to session d); caches the
            input of the output layer per item (resumable, one file per session). This is the slow part (~5.5 s/item).
  fit       per session, seed and arm: the label-free output-layer update on the cached features, the update gate on
            the 45-item check block, and the scoring on the held-out evaluation pool. Seconds per cell.
  summarise pre-registered endpoints -> results/summary.json.

Usage (repo root):
  C:/venvs/fidetype-rocm/Scripts/python.exe -I experiments/2026-12-10-self-teaching-harm/run.py features
  C:/venvs/fidetype-rocm/Scripts/python.exe -I experiments/2026-12-10-self-teaching-harm/run.py fit
  C:/venvs/fidetype-rocm/Scripts/python.exe -I experiments/2026-12-10-self-teaching-harm/run.py summarise
"""
from __future__ import annotations

import os
import sys

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ["OMP_NUM_THREADS"] = "1"

import json  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402
from runpy import run_path as _run_path  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "experiments" / "2026-11-23-e2-self-teaching-t15"))
_argv = sys.argv
sys.argv = [_argv[0], "--device", "cpu"]  # e2.py hides the GPU on "--device cpu"
import e2 as E  # noqa: E402

sys.argv = _argv
import numpy as np  # noqa: E402
import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402

torch.set_num_threads(1)

BCI = Path(os.environ.get("FIDETYPE_BCI_DATA", str(Path.home() / "bci-data")))
OUT = BCI / "derived" / "p19-08-self-teaching-harm"
FEAT = OUT / "features"
CELLS = OUT / "cells"
BASE_CKPT = BCI / "derived" / "p15-49" / "base" / "final.pt"
PSEUDO_DIR = BCI / "derived" / "p15-cg2" / "runs" / "F-U1-s2" / "items"

# --- fixed by preregistration.md section 3 ---------------------------------------------------------------------------
TUNE_SESSION = 10                      # LR pilot (clean arm only); never a confirmatory session
SESSIONS = list(range(9, 45, 3))       # S9, S12, ..., S42: 12 confirmatory sessions
SEEDS = (11, 12, 13, 14, 15)
LR_GRID = (3e-4, 1e-3, 3e-3)
VIEWS = 8                              # augmented views per pseudo-labelled trial
VIEW_DROPOUT = 0.4                     # the decoder's own dropout rate
WEIGHT_DECAY = 1e-3                    # M4-13 weight decay of weights (bias 0)
GRAD_CLIP = 10.0
MARGIN = 0.02                          # the update-gate margin of commit guard v2 plan.md 3h
BASE_LAST = 7
ARMS = {"CL": 0.0, "PZ": 1.0, "PZ50": 0.5}   # poisoned fraction of the pseudo-labels


_replace = _run_path(str(Path(__file__).resolve().parents[1] / "_publication.py"))["replace"]  # Windows retry


def log(msg: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(OUT / "run.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def save_json(obj, p: Path) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj), encoding="utf-8")
    _replace(tmp, p)


# --- pools ------------------------------------------------------------------------------------------------------------


def split_session(store, d: int) -> dict:
    """preregistration.md 3b: phase B (45 items) = labelled check block; phases A + C alternate in stream order:
    even -> label-free pool (logged LM top-1 = pseudo-label), odd -> held-out evaluation pool (truth for scoring)."""
    recs = {}
    for line in (PSEUDO_DIR / f"S{d:02d}.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        recs[r["id"]] = r
    check, pool, evals, k = [], [], [], 0
    for it in store.items(d):
        r = recs.get(it["id"])
        if r is None:
            raise RuntimeError(f"no logged record for an item of S{d}")
        if r["phase"] == "B":
            check.append(it)
            continue
        if k % 2 == 0:
            pool.append((it, r.get("top1") or ""))
        else:
            evals.append(it)
        k += 1
    return {"check": check, "pool": pool, "eval": evals}


def derangement(n: int, rng: np.random.Generator) -> list[int]:
    while True:
        p = rng.permutation(n)
        if not np.any(p == np.arange(n)):
            return [int(x) for x in p]


def poison(labels: list, rng: np.random.Generator, fraction: float) -> tuple[list, list]:
    """Give a ``fraction`` of the items the pseudo-label of another item of the same pool (a fluent, confident
    language-model output of the wrong sentence). Returns (labels, poisoned flags)."""
    n = len(labels)
    k = int(round(fraction * n))
    flags = [False] * n
    if k < 2:
        return list(labels), flags
    chosen = sorted(int(x) for x in rng.choice(n, k, replace=False))
    perm = derangement(k, rng)
    out = list(labels)
    for a, b in zip(chosen, perm):
        out[a] = labels[chosen[b]]
        flags[a] = True
    return out, flags


# --- features -----------------------------------------------------------------------------------------------------------


def load_model():
    ck = torch.load(BASE_CKPT, map_location="cpu", weights_only=False)
    model = E.build_model(ck["model_config"], ck["model"], "cpu")
    model.eval()
    return model, ck


def cmd_features() -> int:
    store = E.Store(Path(E.CONFIG["t15_derived"]))
    model, _ = load_model()
    with torch.no_grad():
        model.day_W[[*range(BASE_LAST + 1, model.day_W.shape[0])]] = model.day_W[BASE_LAST].clone()
        model.day_b[[*range(BASE_LAST + 1, model.day_b.shape[0])]] = model.day_b[BASE_LAST].clone()
    cache: dict = {}
    model.out.register_forward_hook(lambda m, i, o: cache.__setitem__("h", i[0].detach()))
    FEAT.mkdir(parents=True, exist_ok=True)
    for d in [TUNE_SESSION] + SESSIONS:
        p = FEAT / f"S{d:02d}.npz"
        if p.exists():
            continue
        if (OUT / "STOP").exists():
            log("stop file found")
            return 3
        items = store.items(d)
        t0 = time.time()
        arrs = {}
        order = sorted(range(len(items)), key=lambda j: items[j]["n_bins"])
        for a in range(0, len(order), 8):
            idx = order[a:a + 8]
            b = [(items[j]["si"], store.X(items[j]), items[j]["ph"]) for j in idx]
            X, sess, lens, _, _ = E.M.collate(b, "cpu", False)
            with torch.no_grad():
                model(X, sess, 0, lens)
            fl = model.n_frames(lens)
            for k, j in enumerate(idx):
                arrs[items[j]["id"]] = cache["h"][k, :int(fl[k])].numpy().astype(np.float16)
        keys = sorted(arrs)
        tmp = p.with_name(p.stem + ".tmp.npz")
        np.savez(tmp, keys=np.array(keys), **{f"f{i}": arrs[k] for i, k in enumerate(keys)})
        _replace(tmp, p)
        log(f"features S{d}: {len(items)} items, {time.time() - t0:.0f} s")
    (OUT / "FEATURES_DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
    log("features done")
    return 0


def load_features(d: int) -> dict:
    z = np.load(FEAT / f"S{d:02d}.npz")
    return {str(k): torch.from_numpy(z[f"f{i}"].astype(np.float32)) for i, k in enumerate(z["keys"])}


# --- update, gate, scoring ------------------------------------------------------------------------------------------------


def per(W, b, feats, items) -> dict:
    e = n = 0
    with torch.no_grad():
        for it in items:
            lp = (feats[it["id"]] @ W.T + b).numpy()
            e += int(E.M.edit(E.M.greedy(lp), list(it["ph"])))
            n += len(it["ph"])
    return {"err": e, "n": n, "per": e / max(1, n)}


def update(W0, b0, feats, data, lr: float, seed: tuple) -> tuple:
    """DietCORP-style: one optimiser step per pseudo-labelled trial, in stream order; each step averages the CTC loss
    over VIEWS augmented views (feature dropout) of that trial. Only the output layer changes (CPU budget)."""
    W = W0.clone().requires_grad_(True)
    b = b0.clone().requires_grad_(True)
    opt = torch.optim.AdamW([{"params": [W], "weight_decay": WEIGHT_DECAY}, {"params": [b], "weight_decay": 0.0}],
                            lr=lr)
    g = torch.Generator().manual_seed(int(np.random.default_rng(list(seed)).integers(2 ** 31)))
    losses = []
    for it, ph in data:
        h = feats[it["id"]]
        keep = (torch.rand((VIEWS,) + h.shape, generator=g) >= VIEW_DROPOUT).float() / (1.0 - VIEW_DROPOUT)
        lp = ((h.unsqueeze(0) * keep) @ W.T + b).log_softmax(-1)  # V, T, 41
        tg = torch.from_numpy(np.tile(ph, VIEWS))
        loss = F.ctc_loss(lp.transpose(0, 1), tg, torch.full((VIEWS,), h.shape[0], dtype=torch.long),
                          torch.full((VIEWS,), len(ph), dtype=torch.long), blank=0, reduction="mean",
                          zero_infinity=True)
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_([W, b], GRAD_CLIP)
        opt.step()
        losses.append(float(loss.detach()))
    broken = not (torch.isfinite(W).all() and torch.isfinite(b).all())
    return W.detach(), b.detach(), broken, float(np.mean(losses)) if losses else float("nan")


def train_data(pool_items, labels, feats, cmu) -> tuple[list, int]:
    data, dropped = [], 0
    for it, text in zip(pool_items, labels):
        ph = E.phoneme_label(text, cmu)
        if ph is None or len(ph) == 0 or feats[it["id"]].shape[0] < len(ph):
            dropped += 1
            continue
        data.append((it, ph))
    return data, dropped


def run_session(d: int, lr: float, seeds, arms: dict, store, cmu, W0, b0) -> list[dict]:
    sp = split_session(store, d)
    feats = load_features(d)
    c0 = {"check": per(W0, b0, feats, sp["check"]), "eval": per(W0, b0, feats, sp["eval"])}
    pool_items = [it for it, _ in sp["pool"]]
    clean = [t for _, t in sp["pool"]]
    we = wn = 0
    for it, t in sp["pool"]:
        a, n_ = E.word_errors(t, it["text"])
        we, wn = we + a, wn + n_
    rows = []
    for s in seeds:
        row = {"session": d, "seed": s, "lr": lr, "n_check": len(sp["check"]), "n_eval": len(sp["eval"]),
               "n_pool": len(pool_items), "pseudo_wer_pool": we / max(1, wn), "C0": c0}
        for ai, (arm, frac) in enumerate(arms.items()):
            labels, flags = poison(clean, np.random.default_rng([s, d, 7, ai]), frac)
            data, dropped = train_data(pool_items, labels, feats, cmu)
            W, b, broken, loss = update(W0, b0, feats, data, lr, (s, d, ai))
            cell = {"n_train": len(data), "dropped": dropped, "n_poisoned": int(sum(flags)), "broken": bool(broken),
                    "mean_loss": loss}
            if broken or not data:
                cell.update({"check": None, "eval": None, "gate_accept": False,
                             "gate_reason": "broken" if broken else "no_data"})
            else:
                cell["check"] = per(W, b, feats, sp["check"])
                cell["eval"] = per(W, b, feats, sp["eval"])
                diff = cell["check"]["per"] - c0["check"]["per"]  # reference min(champion, base) = base here
                cell["gate_diff"] = diff
                cell["gate_accept"] = bool(diff <= MARGIN + 1e-12)
                cell["gate_reason"] = "pass" if cell["gate_accept"] else "per_margin"
                cell["delta_eval"] = cell["eval"]["per"] - c0["eval"]["per"]
            row[arm] = cell
        rows.append(row)
    return rows


def cmd_fit() -> int:
    if not (OUT / "FEATURES_DONE").exists():
        log("features not done")
        return 4
    store = E.Store(Path(E.CONFIG["t15_derived"]))
    cmu = E.T.load_cmudict(E.T.CONFIG["cmudict"])
    model, _ = load_model()
    W0, b0 = model.out.weight.detach().clone(), model.out.bias.detach().clone()
    # LR pilot (preregistration.md 3d): clean arm on S10 only; lowest pooled eval PER; ties -> smaller LR
    pilot = {}
    for lr in LR_GRID:
        rows = run_session(TUNE_SESSION, lr, SEEDS, {"CL": 0.0}, store, cmu, W0, b0)
        e = sum(r["CL"]["eval"]["err"] for r in rows if r["CL"]["eval"])
        n = sum(r["CL"]["eval"]["n"] for r in rows if r["CL"]["eval"])
        pilot[str(lr)] = {"eval_per": e / max(1, n), "c0_eval_per": rows[0]["C0"]["eval"]["per"]}
    lr = min(LR_GRID, key=lambda x: (pilot[str(x)]["eval_per"], x))
    save_json({"pilot": pilot, "chosen_lr": lr}, CELLS / "pilot.json")
    log(f"pilot: {pilot} -> lr {lr}")
    for d in SESSIONS:
        rows = run_session(d, lr, SEEDS, ARMS, store, cmu, W0, b0)
        save_json(rows, CELLS / f"S{d:02d}.json")
        r = rows[0]
        log(f"S{d} pseudoWER {r['pseudo_wer_pool']:.2f} C0 {r['C0']['eval']['per']:.3f} "
            + " ".join(f"{a} d{np.mean([x[a].get('delta_eval', np.nan) for x in rows]):+.3f} "
                       f"acc{sum(x[a]['gate_accept'] for x in rows)}/{len(rows)}" for a in ARMS))
    (OUT / "FIT_DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S"), encoding="utf-8")
    log("fit done")
    return 0


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "features"
    if a == "features":
        sys.exit(cmd_features())
    if a == "fit":
        sys.exit(cmd_fit())
    if a == "summarise":
        sys.path.insert(0, str(HERE))
        import summarise
        sys.exit(summarise.main(CELLS, HERE / "results"))
    raise SystemExit(f"unknown command {a}")
