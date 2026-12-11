r"""Leakage-blocked English text resources for the B0 back end (P19-09 step 2). CPU, about 10 min.

The Gaddy texts come from two public books (*War of the Worlds*, *Sherlock Holmes*). The test sentences are
public. So the language-model corpus (Tatoeba English, CC BY 2.0 FR) must not hold them. This script removes
every Tatoeba sentence that

1. equals a Gaddy sentence (any open-vocabulary sentence of the data set: train, dev and test, so text of
   both books is excluded as far as the data set holds it), or
2. shares a run of 8 words with one (for a Gaddy sentence of 4 to 7 words: the whole sentence as a run).

Gaddy sentences of fewer than 4 words block exact matches only. Comparison in ``normalize_text`` form
(a-z and space). Then it builds, from the kept sentences, with the recipe of
``experiments/2026-11-08-lm-beam/build_lms.py`` (same de-duplication, seed 20261108, 5,000 held-out
sentences, 600,000 training sentences, order 6, modified Kneser-Ney):

    <out>/eng_tatoeba_6gram_mkn_noGaddy.npz     character 6-gram LM
    <out>/eng_tatoeba_word_counts_noGaddy.json  word counts (all kept sentences)

Report (counts only, no text) to the repo: lm-blocklist.json.

Usage (repo root, CPU):
    .venv\Scripts\python.exe -I experiments\2026-12-11-gaddy-emg-path\build_lm.py ^
        --targets <bci-data>\derived\gaddy-emg\targets-v2.jsonl ^
        --corpus <bci-data>\corpora\tatoeba\eng_sentences.tsv.bz2 --out <bci-data>\derived\gaddy-emg\lm
"""
from __future__ import annotations

import argparse
import bz2
import json
import time
from collections import Counter
from pathlib import Path

import numpy as np

from fidetype.adapters.b2t25 import normalize_words
from fidetype.lm.ngram import CharNgramLM
from fidetype.streams.vocab import normalize_text

HERE = Path(__file__).resolve().parent
SEED, N_HELDOUT, MAX_TRAIN, ORDER, NGRAM = 20261108, 5000, 600_000, 6, 8


def grams(words: list[str], n: int) -> set[tuple[str, ...]]:
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


class Blocker:
    """Exact match plus word-run overlap (see the module docstring)."""

    def __init__(self, targets: list[str]) -> None:
        self.exact = set(targets)
        self.by_n: dict[int, set[tuple[str, ...]]] = {}
        for t in targets:
            w = t.split()
            if len(w) >= 4:
                n = min(NGRAM, len(w))
                self.by_n.setdefault(n, set()).update(grams(w, n))

    def blocked(self, s: str) -> str | None:
        if s in self.exact:
            return "exact"
        w = s.split()
        for n, g in self.by_n.items():
            if len(w) >= n and grams(w, n) & g:
                return f"run{n}"
        return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", required=True)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t0 = time.time()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(l) for l in open(a.targets, encoding="utf-8")]
    by_split = {k: sorted({normalize_text(r["text"]) for r in rows if r["split"] == k and r["text"]})
                for k in ("train", "dev", "test")}
    blk = Blocker(sorted(set().union(*by_split.values())))
    blk_eval = Blocker(by_split["dev"] + by_split["test"])  # for the report: hits caused by dev / test text
    seen: set[str] = set()
    sents: list[str] = []
    raw_lines = 0
    with bz2.open(a.corpus, "rt", encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3:
                continue
            raw_lines += 1
            s = normalize_text(parts[2])
            if s and s not in seen:
                seen.add(s)
                sents.append(s)
    reasons = Counter()
    eval_hits = Counter()
    blocked: set[str] = set()
    for s in sents:
        r = blk.blocked(s)
        if r:
            reasons[r] += 1
            blocked.add(s)
            re_ = blk_eval.blocked(s)
            if re_:
                eval_hits[re_] += 1
    print(f"{len(sents)} unique sentences, blocked {len(blocked)} {dict(reasons)} "
          f"(dev/test: {dict(eval_hits)}) ({time.time() - t0:.0f}s)", flush=True)
    perm = np.random.default_rng(SEED).permutation(len(sents))
    kept = [sents[i] for i in perm if sents[i] not in blocked]
    heldout, train = kept[:N_HELDOUT], kept[N_HELDOUT:][:MAX_TRAIN]
    lm = CharNgramLM(order=ORDER, smoothing="mkn")
    lm.meta.update(language="eng", source="Tatoeba English sentence export (downloads.tatoeba.org)",
                   licence="CC BY 2.0 FR (Tatoeba default; some sentences CC0). Attribution: Tatoeba contributors",
                   seed=SEED, n_heldout=len(heldout), n_blocked=len(blocked),
                   blocklist="P19-09: every Gaddy open-vocabulary sentence (exact, or a shared 8-word run)")
    lm.train(train, normalize=False)
    lm_path = out / "eng_tatoeba_6gram_mkn_noGaddy.npz"
    lm.save(lm_path)
    print(f"LM trained on {len(train)} sentences ({time.time() - t0:.0f}s)", flush=True)
    wc: Counter = Counter()
    n_wc_removed = 0
    with bz2.open(a.corpus, "rt", encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3:
                continue
            if normalize_text(parts[2]) in blocked:
                n_wc_removed += 1
                continue
            wc.update(normalize_words(parts[2]).split())
    (out / "eng_tatoeba_word_counts_noGaddy.json").write_text(json.dumps(dict(wc)), encoding="utf-8")
    # check: no dev / test sentence (normalised) is in the LM training slice or contains an 8-word run of one
    train_set = set(train)
    leak_exact = sum(1 for s in by_split["dev"] + by_split["test"] if s in train_set)
    leak_run = sum(1 for s in train if blk_eval.blocked(s))
    rep = {"schema": "p19-09.lm-blocklist/1", "corpus": "Tatoeba English (CC BY 2.0 FR)",
           "corpus_lines": raw_lines, "unique_sentences": len(sents),
           "gaddy_sentences_blocking": {k: len(v) for k, v in by_split.items()},
           "blocked_sentences": len(blocked), "blocked_by_rule": dict(reasons),
           "blocked_that_match_dev_or_test": dict(eval_hits),
           "lm_train_sentences": len(train), "lm_heldout_sentences": len(heldout),
           "word_count_lines_removed": n_wc_removed, "word_types": len(wc),
           "check_dev_test_exact_in_lm_train": leak_exact, "check_lm_train_with_dev_test_run": leak_run,
           "lm_file": lm_path.name, "seconds": round(time.time() - t0, 1)}
    (HERE / "lm-blocklist.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    print(rep, flush=True)


if __name__ == "__main__":
    main()
