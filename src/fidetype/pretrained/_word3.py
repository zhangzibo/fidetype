"""Word trigram LM (interpolated Kneser-Ney) in a pickle-free file: the extra LM term of the T12 guard.

The committed ``t12-v2`` guard was calibrated with a word decoder whose sentence LM is
``char6(text) + beta * word3(text)`` (``experiments/2026-11-13-confirmatory-t12-v2/wordlm.py``,
class ``WordKN3``: interpolated Kneser-Ney, one absolute discount ``D`` per order, Tatoeba English
sentences, CC BY 2.0 FR). That model was a Python pickle. A pickle can run code when it loads, so it
cannot be a download. This module stores the same model as plain arrays (``np.load(...,
allow_pickle=False)``) and scores a sentence with the same arithmetic, so the scores are equal bit
for bit (tested against ``WordKN3``).

File format (``fidetype.word3-kn/1``, a ``.npz``):

- ``schema``: the string above;
- ``vocab``: the word strings (``<s>`` and ``</s>`` included), a fixed-width unicode array;
- ``tri``: int32 ``(N, 3)`` word ids of every trigram seen in training (sorted, unique);
- ``count``: int64 ``(N,)`` the raw count of each trigram;
- ``D``, ``unk_logp``: float64 scalars.

Every other table of the model (context counts, continuation counts, the unigram continuation
probability) follows from the trigram counts, so :class:`WordTrigramLM` rebuilds them at load time.

Our own code (Apache-2.0).
"""

from __future__ import annotations

import math
from os import PathLike
from pathlib import Path
from typing import Any, Iterable, Mapping

import numpy as np

from fidetype.utils.atomic import replace_retry

__all__ = ["SCHEMA", "BOS", "EOS", "WordTrigramLM", "save_word3", "arrays_from_counts", "arrays_from_wordkn3"]

SCHEMA = "fidetype.word3-kn/1"
BOS, EOS = "<s>", "</s>"


def arrays_from_counts(c3: Mapping[tuple[str, str, str], int], D: float, unk_logp: float) -> dict[str, np.ndarray]:
    """The file arrays of a model from its raw trigram counts ``{(a, b, c): n}``."""
    words = sorted({w for k in c3 for w in k} | {BOS, EOS})
    ix = {w: i for i, w in enumerate(words)}
    keys = sorted(((ix[a], ix[b], ix[c]), int(n)) for (a, b, c), n in c3.items() if int(n) > 0)
    tri = np.array([k for k, _ in keys], dtype=np.int32).reshape(-1, 3)
    cnt = np.array([n for _, n in keys], dtype=np.int64)
    width = max(1, max(len(w) for w in words))
    return {"schema": np.array(SCHEMA), "vocab": np.array(words, dtype=f"<U{width}"), "tri": tri, "count": cnt,
            "D": np.array(float(D), dtype=np.float64), "unk_logp": np.array(float(unk_logp), dtype=np.float64)}


def arrays_from_wordkn3(model: Any) -> dict[str, np.ndarray]:
    """The file arrays of a fitted ``WordKN3`` object (attributes ``c3``, ``D``, ``unk_logp``)."""
    return arrays_from_counts(model.c3, model.D, model.unk_logp)


def save_word3(arrays: Mapping[str, np.ndarray], path: str | PathLike[str]) -> Path:
    """Write the arrays as an uncompressed ``.npz`` (a stable byte layout for the SHA-256)."""
    p = Path(path)
    tmp = p.with_name(p.name + ".tmp.npz")
    np.savez(tmp, **dict(arrays))
    replace_retry(tmp, p)  # Windows: a reader can hold the target
    return p


class WordTrigramLM:
    """A loaded word trigram LM. :meth:`score_sentence` equals ``WordKN3.score_sentence``."""

    def __init__(self, arrays: Mapping[str, np.ndarray]) -> None:
        if str(np.asarray(arrays.get("schema", ""))) != SCHEMA:
            raise ValueError(f"not a {SCHEMA} file")
        vocab = [str(w) for w in np.asarray(arrays["vocab"]).tolist()]
        tri = np.asarray(arrays["tri"], dtype=np.int64).reshape(-1, 3)
        cnt = np.asarray(arrays["count"], dtype=np.int64)
        if len(tri) != len(cnt) or (len(cnt) and cnt.min() <= 0):
            raise ValueError("tri and count must have the same length and positive counts")
        V = len(vocab)
        if len(tri) and (tri.min() < 0 or tri.max() >= V):
            raise ValueError("a word id is outside the vocabulary")
        self.D = float(np.asarray(arrays["D"]))
        self.unk_logp = float(np.asarray(arrays["unk_logp"]))
        self.vocab = vocab
        self._id = {w: i for i, w in enumerate(vocab)}
        self._V = V
        k3 = (tri[:, 0] * V + tri[:, 1]) * V + tri[:, 2]
        order = np.argsort(k3, kind="stable")
        k3, cnt, tri = k3[order], cnt[order], tri[order]
        if len(k3) > 1 and np.any(np.diff(k3) == 0):
            raise ValueError("repeated trigram")
        self._k3, self._c3 = k3, cnt
        # context (a, b): sum of counts and number of distinct continuations
        ab = k3 // V
        self._kab, first = np.unique(ab, return_index=True)
        self._c3_ctx = np.add.reduceat(cnt, first) if len(cnt) else cnt
        self._n3_ctx = np.diff(np.append(first, len(ab)))
        # continuation counts N1+(. b c): the number of distinct a for each (b, c)
        bc = tri[:, 1] * V + tri[:, 2]
        self._kbc, self._cont2 = np.unique(bc, return_counts=True)
        b_of = self._kbc // V
        self._kb, fb = np.unique(b_of, return_index=True)
        self._cont2_ctx = np.add.reduceat(self._cont2, fb) if len(self._cont2) else self._cont2
        self._n2_ctx = np.diff(np.append(fb, len(b_of)))
        # N1+(. c): the number of distinct b with (b, c) seen
        c_of = self._kbc % V
        cs, n1 = np.unique(c_of, return_counts=True)
        tot = int(n1.sum())
        self._p1 = {int(c): int(n) / tot for c, n in zip(cs, n1)}

    @classmethod
    def load(cls, path: str | PathLike[str]) -> "WordTrigramLM":
        with np.load(Path(path), allow_pickle=False) as z:
            return cls({k: z[k] for k in z.files})

    @staticmethod
    def _get(keys: np.ndarray, vals: np.ndarray, k: int) -> int:
        i = int(np.searchsorted(keys, k))
        return int(vals[i]) if i < len(keys) and int(keys[i]) == k else 0

    def _p2(self, b: int | None, c: int | None) -> float:
        p1 = self._p1.get(c, 0.0) if c is not None else 0.0
        if b is None:
            return p1
        den = self._get(self._kb, self._cont2_ctx, b)
        if den == 0:
            return p1
        cont = self._get(self._kbc, self._cont2, b * self._V + c) if c is not None else 0
        num = max(cont - self.D, 0.0)
        lam = self.D * self._get(self._kb, self._n2_ctx, b) / den
        return num / den + lam * p1

    def _p3(self, a: int | None, b: int | None, c: int | None) -> float:
        p2 = self._p2(b, c)
        if a is None or b is None:
            return p2
        kab = a * self._V + b
        den = self._get(self._kab, self._c3_ctx, kab)
        if den == 0:
            return p2
        c3 = self._get(self._k3, self._c3, kab * self._V + c) if c is not None else 0
        num = max(c3 - self.D, 0.0)
        lam = self.D * self._get(self._kab, self._n3_ctx, kab) / den
        return num / den + lam * p2

    def score_sentence(self, text: str) -> float:
        """Natural-log probability of ``text`` (words split on white space), with ``<s> <s>`` and ``</s>``."""
        ids = [self._id.get(w) for w in [BOS, BOS] + text.split() + [EOS]]
        tot = 0.0
        for i in range(2, len(ids)):
            p = self._p3(ids[i - 2], ids[i - 1], ids[i])
            tot += math.log(p) if p > 0 else self.unk_logp
        return tot


def fit_counts(sentences: Iterable[str]) -> dict[tuple[str, str, str], int]:
    """Raw trigram counts of sentences, as ``WordKN3.fit`` counts them (for tests and rebuilds)."""
    c3: dict[tuple[str, str, str], int] = {}
    for s in sentences:
        w = [BOS, BOS] + s.split() + [EOS]
        if len(w) < 4:
            continue
        for i in range(2, len(w)):
            k = (w[i - 2], w[i - 1], w[i])
            c3[k] = c3.get(k, 0) + 1
    return c3
