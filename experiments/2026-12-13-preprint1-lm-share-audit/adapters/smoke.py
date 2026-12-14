r"""Smoke checks of the preprint 1 audit adapters on a few train or dev items (never test items). CPU only.

Writes an aggregate JSON (no text) per adapter to ``<bci-data>/derived/2026-12-13-preprint1-adapters/``:
item count, per-tier decode cost per item (model pass and text stage, measured on real inputs), and the
audit headline per tier on the few smoke items (all default conditions). Six items give no stable share;
the numbers only show that every tier and condition runs. The SpanishBCBL step ``sb`` needs the torch
environment; ``sb-llm`` then runs L3 in the repo environment from the saved private log-prob cache.

Run (repo root, PowerShell, CPU masks set)::

    .venv\Scripts\python.exe -I experiments/2026-12-13-preprint1-lm-share-audit/adapters/smoke.py t12
    .venv\Scripts\python.exe -I experiments/2026-12-13-preprint1-lm-share-audit/adapters/smoke.py e2q
    C:\venvs\fidetype-rocm\Scripts\python.exe -I experiments/2026-12-13-preprint1-lm-share-audit/adapters/smoke.py sb
    .venv\Scripts\python.exe -I experiments/2026-12-13-preprint1-lm-share-audit/adapters/smoke.py sb-llm
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common as C  # noqa: E402

C.cpu_only()

import numpy as np  # noqa: E402

OUT = C.data_root() / "derived/2026-12-13-preprint1-adapters"
N_BOOT = 50
#: Provenance of the SB smoke cache (checked when the L3 step loads it).
SB_META = {"seed": 0, "conditions": ["real", "zeroed", "noise", "phase", "shuffled", "contextswap", "lengthswap"],
           "items": "val smoke"}


def cost(adapter, xs, ctx, tiers, llm_weight=None):
    """Seconds per item on real inputs: the model pass, then each text tier (model output cached)."""
    out = {}
    t0 = time.perf_counter()
    for x, c in zip(xs, ctx):
        adapter.log_probs(x, c)
    out["model_pass_s_per_item"] = round((time.perf_counter() - t0) / len(xs), 4)
    for tier in tiers:
        t0 = time.perf_counter()
        for x, c in zip(xs, ctx):
            adapter.decode(x, c, tier=tier, llm_weight=llm_weight)
        out[f"text_{tier}_s_per_item"] = round((time.perf_counter() - t0) / len(xs), 4)
    return out


def headline(rep):
    return {"verdict": rep["verdict"], "lm_share": rep["lm_share"], "seconds": rep["seconds"],
            "conditions": rep["conditions"], "n_items": rep["n_items"],
            "real_char_accuracy": rep["per_condition"]["real"].get("char_accuracy"),
            "floor_char_accuracy": rep["floor"]["char_accuracy"]}


def write(name, doc):
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / f"smoke-{name}.json"
    p.write_text(json.dumps(doc, indent=1, default=str) + "\n", encoding="utf-8")
    print(json.dumps(doc, indent=1, default=str))
    return p


def run_tiers(adapter, xs, refs, ctx, tiers, llm_weight=None):
    reps = {}
    for tier in tiers:
        rep = C.audit(adapter, xs, refs, ctx, tier, n_boot=N_BOOT, llm_weight=llm_weight)
        reps[tier] = headline(rep)
        reps[tier]["context_dependence"] = rep.get("context_dependence")
        reps[tier]["adapter"] = rep.get("adapter")
        print(f"{adapter.name} {tier}: {reps[tier]['verdict']} ({rep['seconds']} s)", file=sys.stderr, flush=True)
    return reps


def smoke_t12(a):
    import t12 as T

    root = C.data_root() / "raw/b2t24/extracted/competitionData"
    half = max(1, a.n // 2)
    xs, refs, ctx, _ = T.load_items(root, "train", sessions=["t12.2022.04.28", "t12.2022.05.05"],
                                    limit_per_session=half)
    ad = T.T12Adapter.load(C.data_root() / "pretrained")
    tiers = ad.TIERS if a.llm else ("L0", "L1", "L2")
    if a.llm:
        ad.llm = C.load_qwen("en")
    doc = {"adapter": ad.name, "items": len(xs), "item_source": "competitionData/train (decoder training trials)",
           "weights_sha256": ad.weights_sha256, "frames_mean": float(np.mean([len(x) for x in xs]))}
    doc["cost"] = cost(ad, xs, ctx, tiers)
    doc["audit"] = run_tiers(ad, xs, refs, ctx, tiers)
    doc["model_passes"] = dict(ad.cache.stats)
    write("t12", doc)


def smoke_e2q(a):
    import e2q as E

    splits = json.loads((C.data_root() / "derived/p11-01-emg-decoder/splits.json").read_text(encoding="utf-8"))
    root = C.data_root() / "raw/emg2qwerty/extracted/emg2qwerty-data-2021-08"
    xs, refs, _ = E.load_items(root, splits["generic_val"][:1], limit_per_session=a.n)
    ad = E.Emg2QwertyAdapter.load(C.data_root() / "pretrained")
    tiers = ad.TIERS if a.llm else ("L0", "L1")
    if a.llm:
        ad.llm = C.load_qwen("en")
    w = C.LLM_WEIGHT_GRID[2]  # smoke only: 0.5; the audit weight is selected on dev items in the pilot
    ctx = [None] * len(xs)
    doc = {"adapter": ad.name, "items": len(xs), "item_source": "P11-01 generic_val session (dev)",
           "weights_sha256": ad.weights_sha256, "lm_sha256": C.sha256_file(C.data_root() / E.LM_FILE),
           "samples_mean": float(np.mean([len(x) for x in xs])), "smoke_llm_weight": w}
    doc["cost"] = cost(ad, xs, ctx, tiers, llm_weight=w)
    doc["audit"] = run_tiers(ad, xs, refs, None, tiers, llm_weight=w)
    doc["model_passes"] = dict(ad.cache.stats)
    write("e2q", doc)


def smoke_sb(a):
    import sb_meg as S

    ad = S.SpanishSyncAdapter.load()
    xs, refs, ctx, _ = S.load_items("val", subject_map=ad.subject_map, limit=a.n)
    tiers = ("L0", "L1")
    doc = {"adapter": ad.name, "items": len(xs), "item_source": "cache split val (dev)",
           "checkpoint_sha256": ad.checkpoint_sha256, "lm_sha256": C.sha256_file(C.data_root() / S.LM_FILE),
           "keys_mean": float(np.mean([len(x) for x in xs]))}
    doc["cost"] = cost(ad, xs, ctx, tiers)
    doc["audit"] = run_tiers(ad, xs, refs, ctx, tiers)
    doc["model_passes"] = dict(ad.cache.stats)
    rows = S.roster()
    doc["timing_only_roster"] = S.roster_summary(rows)
    T = S.TimingOnlySentences
    t0 = time.perf_counter()
    txs, _, _, _ = S.load_items("val", subject_map=ad.subject_map, limit=a.n, dataset_cls=T)
    doc["timing_only_inputs"] = {"items": len(txs), "same_shapes": [x.shape for x in txs] == [x.shape for x in xs],
                                 "seconds": round(time.perf_counter() - t0, 2)}
    OUT.mkdir(parents=True, exist_ok=True)
    ad.cache.save(OUT / "sb-smoke-logprobs.npz", meta=SB_META)  # private: log-probs of the smoke inputs
    np.savez(OUT / "sb-smoke-items.npz", *xs)  # private: MEG windows of the smoke items
    (OUT / "sb-smoke-items.json").write_text(json.dumps({"refs": refs, "ctx": ctx}), encoding="utf-8")  # private
    write("sb", doc)


def smoke_sb_llm(a):
    import sb_meg as S

    with np.load(OUT / "sb-smoke-items.npz") as z:
        xs = [z[f"arr_{i}"] for i in range(len(z.files))]
    meta = json.loads((OUT / "sb-smoke-items.json").read_text(encoding="utf-8"))
    ad = S.SpanishSyncAdapter.lookup_only(OUT / "sb-smoke-logprobs.npz", expect=SB_META)
    ad.llm = C.load_qwen("es")
    w = C.LLM_WEIGHT_GRID[2]
    doc = {"adapter": ad.name, "items": len(xs), "smoke_llm_weight": w,
           "cost": cost(ad, xs, meta["ctx"], ("L3",), llm_weight=w),
           "audit": run_tiers(ad, xs, meta["refs"], meta["ctx"], ("L3",), llm_weight=w)}
    write("sb-llm", doc)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("which", choices=["t12", "e2q", "sb", "sb-llm"])
    p.add_argument("--n", type=int, default=6, help="smoke items (train or dev only)")
    p.add_argument("--no-llm", dest="llm", action="store_false", help="skip L3 (t12, e2q)")
    a = p.parse_args(argv)
    {"t12": smoke_t12, "e2q": smoke_e2q, "sb": smoke_sb, "sb-llm": smoke_sb_llm}[a.which](a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
