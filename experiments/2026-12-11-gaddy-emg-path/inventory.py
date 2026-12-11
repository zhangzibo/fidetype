"""Inventory of the extracted Gaddy silent-speech EMG archive (P19-09 step 1).

Usage (CPU, repo venv):
    .venv/Scripts/python.exe -I experiments/2026-12-11-gaddy-emg-path/inventory.py \
        --root D:/bci-data/raw/gaddy-silent-speech/extracted \
        --split references/repos/dgaddy-silent-speech-meta/testset_largedev.json \
        --cmudict D:/bci-data/lexicon/cmudict/cmudict.dict --out experiments/2026-12-11-gaddy-emg-path/inventory.json

Writes counts only (no sentence text) to --out.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter

import numpy as np

from fidetype.data import gaddy_emg as G


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--split", required=True)
    ap.add_argument("--orig-split", default=None)
    ap.add_argument("--cmudict", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    utts = G.discover(a.root)
    split = G.load_split(a.split)
    n_samples, dtypes, bad = {}, Counter(), []
    for u in utts:
        x = np.load(u.emg_path, allow_pickle=False, mmap_mode="r")
        dtypes[f"{x.dtype}/{x.ndim}d/{x.shape[1] if x.ndim == 2 else '?'}ch"] += 1
        n_samples[u.emg_path] = int(x.shape[0])
        if x.ndim != 2 or x.shape[1] != G.N_CHANNELS:
            bad.append(str(u.emg_path))
    rep = G.inventory(utts, split, n_samples)
    rep["emg_arrays"] = dict(dtypes)
    rep["bad_shape"] = bad[:20]

    # durations of sentence recordings per group (seconds)
    dur = {}
    for g in ("silent_parallel", "voiced_parallel", "nonparallel", "closed_silent", "closed_voiced"):
        s = np.array([n_samples[u.emg_path] for u in utts if u.group == g and u.is_speech]) / G.SAMPLE_RATE_HZ
        if s.size:
            dur[g] = {"median_s": round(float(np.median(s)), 2), "min_s": round(float(s.min()), 2),
                      "max_s": round(float(s.max()), 2)}
    rep["durations"] = dur

    # silent <-> voiced pairing inside parallel sessions
    sil = {(u.session_day, u.key) for u in utts if u.group == "silent_parallel" and u.is_speech}
    voi = {(u.session_day, u.key) for u in utts if u.group == "voiced_parallel" and u.is_speech}
    rep["parallel_pairs"] = {"silent_keys": len(sil), "voiced_keys": len(voi), "both": len(sil & voi)}

    # text: words, vocabulary, OOV against CMUdict, digits
    prons = G.load_prons(a.cmudict)
    a_ = G.assign_split(utts, split)
    words = Counter()
    oov_utts = {k: 0 for k in a_}
    oov_words = Counter()
    digit_utts = 0
    for k, us in a_.items():
        for u in us:
            w = G.normalize_sentence(u.text).split()
            words.update(w)
            if any(ch.isdigit() for ch in u.text):
                digit_utts += 1
            sym, oov = G.phoneme_target(u.text, prons)
            if sym is None:
                oov_utts[k] += 1
                oov_words.update(oov)
    n_open = sum(len(v) for v in a_.values())
    rep["text"] = {"open_sentence_recordings": n_open, "word_tokens": sum(words.values()),
                   "word_types": len(words), "mean_words_per_recording": round(sum(words.values()) / max(1, n_open), 2),
                   "recordings_with_oov": oov_utts, "oov_types": len(oov_words), "oov_tokens": sum(oov_words.values()),
                   "recordings_with_digits": digit_utts}
    # test / dev sentences also in train (by normalised text)?
    train_txt = {G.normalize_sentence(u.text) for u in a_["train"]}
    rep["text"]["test_text_in_train"] = sum(G.normalize_sentence(u.text) in train_txt for u in a_["test"])
    rep["text"]["dev_text_in_train"] = sum(G.normalize_sentence(u.text) in train_txt for u in a_["dev"])
    # sessions of the eval sets
    rep["split"]["test_sessions"] = dict(Counter(u.session for u in a_["test"]))
    rep["split"]["dev_sessions"] = dict(Counter(u.session for u in a_["dev"]))
    rep["split"]["test_books"] = dict(Counter(u.book for u in a_["test"]))
    # duplicates: a silent sentence key recorded more than once
    c = Counter(u.key for u in utts if u.group == "silent_parallel" and u.is_speech)
    rep["silent_keys_recorded_twice"] = sum(1 for v in c.values() if v > 1)
    if a.orig_split:
        o = G.load_split(a.orig_split, strict=False)
        rep["orig_split"] = {"dev_keys": len(o.dev), "test_keys": len(o.test), "test_same_as_largedev": o.test == split.test,
                             "orig_dev_subset_of_largedev_dev": o.dev <= split.dev,
                             "orig_dev_test_overlap": len(o.dev & o.test)}
    # sample-level statistics of a few files (raw value scale)
    rng = np.random.default_rng(0)
    pick = [utts[i] for i in rng.choice(len(utts), 20, replace=False)]
    xs = [np.asarray(np.load(u.emg_path, allow_pickle=False), dtype=np.float64) for u in pick]
    cat = np.concatenate(xs)
    rep["raw_value_scale"] = {"abs_median": float(np.median(np.abs(cat))), "std_per_channel": [round(float(v), 3) for v in cat.std(0)],
                              "mean_per_channel": [round(float(v), 3) for v in cat.mean(0)]}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=1, sort_keys=True)
    print(json.dumps(rep, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
