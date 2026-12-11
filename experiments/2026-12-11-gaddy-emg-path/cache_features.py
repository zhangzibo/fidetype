"""Cache 100 Hz EMG feature frames + phoneme targets for the open-vocabulary split (P19-09).

Resumable: an utterance whose .npy exists is skipped. Writes outside the repo:
    <out>/<split>/<group>__<session>__<index>.npy   (F, 112) float32
    <out>/manifest.jsonl                            one line per utterance (holds sentence text: local only)
Usage (CPU):
    set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=1
    .venv/Scripts/python.exe -I experiments/2026-12-11-gaddy-emg-path/cache_features.py \
        --root <bci-data>/raw/gaddy-silent-speech/extracted \
        --split references/repos/dgaddy-silent-speech-meta/testset_largedev.json \
        --cmudict <bci-data>/lexicon/cmudict/cmudict.dict --out <bci-data>/derived/gaddy-emg/feat-v1 --workers 4
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from fidetype.data import gaddy_emg as G


def _job(args: tuple[str, str]) -> tuple[str, int]:
    src, dst = args
    d = Path(dst)
    if d.exists():
        return dst, int(np.load(d, mmap_mode="r").shape[0])
    f = G.emg_features(G.load_emg(src))
    tmp = d.with_suffix(".tmp.npy")
    np.save(tmp, f)
    os.replace(tmp, d)
    return dst, int(f.shape[0])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--split", required=True)
    ap.add_argument("--cmudict", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    out = Path(a.out)
    utts = G.discover(a.root)
    parts = G.assign_split(utts, G.load_split(a.split))
    prons = G.load_prons(a.cmudict)
    rows, jobs = [], []
    for split in ("train", "dev", "test"):
        (out / split).mkdir(parents=True, exist_ok=True)
        for u in parts[split]:
            uid = f"{u.group}__{u.session}__{u.index}"
            dst = out / split / f"{uid}.npy"
            sym, oov = G.phoneme_target(u.text, prons)
            rows.append({"id": uid, "split": split, "group": u.group, "session": u.session, "mode": u.mode,
                         "path": str(dst), "symbols": sym, "n_oov": len(oov), "text": G.normalize_sentence(u.text)})
            jobs.append((str(u.emg_path), str(dst)))
    t0 = time.time()
    nf = {}
    with Pool(a.workers) as pool:
        for k, (dst, n) in enumerate(pool.imap_unordered(_job, jobs, chunksize=8), 1):
            nf[dst] = n
            if k % 250 == 0:
                print(f"{k}/{len(jobs)} {time.time() - t0:.0f}s", flush=True)
    for r in rows:
        r["n_frames"] = nf[r["path"]]
    with open(out / "manifest.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"done {len(rows)} in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    sys.exit(main())
