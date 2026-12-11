r"""Phoneme targets with G2P for out-of-dictionary words (P19-09 step 2, F0b). CPU, about 2 min.

Reads the feature manifest of ``cache_features.py`` (feature paths and frame counts), re-derives every
target from the raw ``info.json`` text with the current ``fidetype.data.gaddy_emg`` normalisation, and adds
G2P pronunciations (``fidetype.lm.g2p``: lexicon rules plus our own letter model fitted on CMUdict).

Writes outside the repo (they hold sentence text):
    <bci-data>/derived/gaddy-emg/targets-v2.jsonl      one row per recording of train / dev / test
    <bci-data>/derived/gaddy-emg/train-oov-prons.json  G2P pronunciations of the TRAINING words that are not in
                                                       CMUdict (the back-end lexicon adds only these)
Writes to the repo (counts only): g2p-coverage.json.

Usage (repo root, CPU):
    set HIP_VISIBLE_DEVICES=-1 & set CUDA_VISIBLE_DEVICES=-1 & set OMP_NUM_THREADS=1
    .venv\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\prepare_targets.py ^
        --root <bci-data>\raw\gaddy-silent-speech\extracted ^
        --split references\repos\dgaddy-silent-speech-meta\testset_largedev.json ^
        --cmudict <bci-data>\lexicon\cmudict\cmudict.dict --feat <bci-data>\derived\gaddy-emg\feat-v1 ^
        --out <bci-data>\derived\gaddy-emg
"""
from __future__ import annotations

import argparse
import json
import random
import time
from collections import Counter
from pathlib import Path

from fidetype.data import gaddy_emg as G
from fidetype.lm.g2p import LetterG2P, WordG2P
from fidetype.lm.phoneme_words import edit_distance_str

HERE = Path(__file__).resolve().parent


def heldout_accuracy(prons: dict[str, list[str]], n_test: int = 2000, seed: int = 0) -> dict:
    """Word accuracy and PER of the letter model on CMUdict words it did not see (any listed variant counts)."""
    words = sorted(prons)
    random.Random(seed).shuffle(words)
    test, train = words[:n_test], {w: prons[w] for w in words[n_test:]}
    m = LetterG2P().fit(train)
    ok = err = tok = 0
    for w in test:
        h = m.predict(w.replace("'", ""))
        d = min(edit_distance_str(h, r) for r in prons[w])
        ok += d == 0
        err += d
        tok += len(prons[w][0])
    return {"n_test_words": n_test, "seed": seed, "word_accuracy": round(ok / n_test, 4), "per": round(err / tok, 4)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--split", required=True)
    ap.add_argument("--cmudict", required=True)
    ap.add_argument("--feat", required=True, help="feature cache folder of cache_features.py")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t0 = time.time()
    out = Path(a.out)
    prons = G.load_prons(a.cmudict)
    acc = heldout_accuracy(prons)
    print("letter model, held-out CMUdict words:", acc, flush=True)
    g2p = WordG2P(prons, LetterG2P().fit(prons))
    feat = {}
    for line in open(Path(a.feat) / "manifest.jsonl", encoding="utf-8"):
        r = json.loads(line)
        feat[r["id"]] = r
    utts = G.discover(a.root)
    parts = G.assign_split(utts, G.load_split(a.split))
    rows, cov = [], {}
    train_oov: dict[str, str] = {}
    for split in ("train", "dev", "test"):
        c = Counter()
        rules = Counter()
        for u in parts[split]:
            uid = f"{u.group}__{u.session}__{u.index}"
            f = feat[uid]
            words = G.normalize_sentence(u.text).split()
            sym_cmu, oov = G.phoneme_target(u.text, prons)
            dropped = G.dropped_letters(u.text)
            sym, wr = (None, []) if dropped else g2p.sentence(words)
            if not words:
                sym = None
            rules.update(r for r in wr if r != "lexicon")
            c["recordings"] += 1
            c["full_cmudict"] += sym_cmu is not None
            c["with_target_after_g2p"] += sym is not None
            c["dropped_letter"] += bool(dropped)
            c["with_digits"] += any(w.isdigit() for w in words)
            if split == "train":
                for w, r in zip(words, wr):
                    if r != "lexicon" and r != "number":
                        p, _ = g2p.pronounce(w)
                        if p and " " not in p:
                            train_oov[w] = p
            rows.append({"id": uid, "split": split, "group": u.group, "session": u.session, "mode": u.mode,
                         "path": f["path"], "n_frames": f["n_frames"], "symbols": sym, "symbols_cmudict": sym_cmu,
                         "n_g2p_words": sum(r != "lexicon" for r in wr), "text": " ".join(words)})
        cov[split] = {**dict(c), "g2p_rule_tokens": dict(rules)}
        print(split, cov[split], flush=True)
    with open(out / "targets-v2.jsonl", "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    (out / "train-oov-prons.json").write_text(json.dumps(train_oov, sort_keys=True, indent=0), encoding="utf-8")
    rep = {"schema": "p19-09.g2p-coverage/1", "g2p": "fidetype.lm.g2p (our own code, Apache-2.0); letter model "
           "fitted on CMUdict (BSD-2-Clause style licence)", "cmudict_words": len(prons),
           "letter_model_heldout": acc, "splits": cov, "train_oov_word_types_added_to_lexicon": len(train_oov),
           "seconds": round(time.time() - t0, 1)}
    (HERE / "g2p-coverage.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    print("done", rep["seconds"], "s", flush=True)


if __name__ == "__main__":
    main()
