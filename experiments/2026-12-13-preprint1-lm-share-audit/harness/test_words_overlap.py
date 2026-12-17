"""Tests of per_word.py and overlap.py on made-up sentences."""

import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
for _p in ("adapters", "pilot", "harness"):
    sys.path.insert(0, str(HERE.parent / _p))

import overlap as O  # noqa: E402
import per_word as W  # noqa: E402


def test_word_hits():
    h = lambda r, y: W.word_hits(r.split(), y.split()).tolist()  # noqa: E731
    assert h("the red cat", "the red cat") == [1, 1, 1]
    assert h("the red cat", "") == [0, 0, 0]
    assert h("the red cat", "red cat") == [0, 1, 1]
    assert h("the red cat", "a the big red cat") == [1, 1, 1]
    assert h("a b", "b a") in ([0, 1], [1, 0])  # two edits with one match, not two substitutions
    assert h("a a", "a") in ([1, 0], [0, 1])


def test_quintiles_are_balanced():
    assert np.bincount(W.quintiles(np.arange(100.0))).tolist() == [20] * 5


class FakeLlama:
    """One token per three bytes; the log-probability of token i is the same for every position."""

    def __init__(self):
        self.n_tokens, self.table = 0, []
        self.scores = np.log(np.full((64, 4), 0.25))

    def tokenize(self, b, add_bos=False, special=False):
        self.table = [b[i:i + 3] for i in range(0, len(b), 3)]
        return [i % 4 for i in range(len(self.table))]

    def eval(self, toks):
        self.k = 0

    def detokenize(self, toks, special=False):
        self.k += 1
        return self.table[self.k - 1]


def test_word_surprisal_gives_each_token_to_one_word():
    s = type("S", (), {})()
    s._llm, s._prefix, s._prefix_ready = FakeLlama(), [0], True
    v = W.word_surprisal(s, "abcde fg hi")  # tokens abc|de_|fg_|hi ; each 2 bits
    assert v == pytest.approx([4.0, 2.0, 2.0])


def test_analyse_finds_words_written_without_signal():
    refs = ["the red cat", "the blue dog", "the green fish", "the old bird"]
    rows, llm = [], []
    for j, r in enumerate(refs):
        for c, seeds in (("real", 1), ("zeroed", 1), ("noise", 2), ("lengthswap", 2)):
            for s in range(seeds):
                text = r if c == "real" else "the"
                rows.append({"c": c, "seed": s, "item": j, "L0": r.split()[-1] if c == "real" else "",
                             "nbest": [{"text": text, "score": 0.0}], "t": [0, 0, 0]})
                llm.append({"c": c, "seed": s, "item": j, "logp": [0.0], "t": 0})
    sur = [[1.0, 5.0 + j, 9.0 + j] for j in range(4)]
    d = W.analyse(rows, llm, refs, ["a", "a", "b", "b"], sur, 0.5, 2, ("L0", "L1", "L3"), n_boot=50)
    t = d["tiers"]
    assert t["L0"]["lm_only_word_rate"]["rate"] == 0 and t["L3"]["lm_only_word_rate"]["rate"] == pytest.approx(1 / 3)
    assert t["L3"]["signal_dependent_hit_rate"]["rate"] == pytest.approx(2 / 3)
    assert t["L3"]["phantom_agreement"]["rate"] == pytest.approx(2 / 3) and t["L3"]["prior_overturn"]["rate"] == 0
    assert d["hit_floor"]["rate"] == pytest.approx(1 / 3)  # "the" is right by chance
    assert t["L3"]["slope_q1_minus_q5"]["value"] == pytest.approx(0)  # so the slope above chance is 0
    with pytest.raises(SystemExit):
        W.analyse(rows[:-1], llm, refs, list("aabb"), sur, 0.5, 2, ("L0", "L1", "L3"), n_boot=5)


def test_overlap_flags():
    refs = ["See it now.", "one two three four five six seven eight nine", "a b c d", "no match in here at all"]
    texts = ["see it now", "zero one two three four five six seven eight", "x a b c d y"]
    e, r = O.seen_flags(refs, texts)
    assert e.tolist() == [True, False, False, False]
    assert r.tolist() == [False, True, True, False]  # three words: exact match only


def test_overlap_report_counts_clean_clusters():
    z = np.array([False, False, False])
    d = O.report(["a", "b", "c"], ["x", "x", "y"], {"corpus_exact": z, "corpus_run": z, "train_exact": z,
                                                    "train_run": np.array([False, False, True])})
    assert d["clean"] == {"items": 2, "clusters": 1} and d["seen_any"]["items"] == 1
