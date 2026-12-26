"""P14-12 writing-only CTC readout. No file access or calibration.

The caller verifies the corpus pin and exactly 50,000 retained words before
production use. Smaller generated dictionaries use the same smoothing rule.
"""
from collections import Counter
from collections.abc import Callable, Iterable
from heapq import nsmallest
import math

import numpy as np

# E1 output columns. The historical TSV parser uses a smaller alphabet.
VOCAB = ("<blank>", *map(chr, range(32, 127)), "⌫", "⏎")
_ALPHABET = frozenset("abcdefghijklmnopqrstuvwxyz ,'.?")
_LIMIT = 50_000


def counts(lines: Iterable[str]) -> dict[str, int]:
    """Historical third-field parser. Counter keeps first occurrence on ties."""
    if isinstance(lines, (str, bytes)):
        raise TypeError("expected lines of TSV text")
    tokens = Counter()
    for line in lines:
        if not isinstance(line, str):
            raise TypeError("expected TSV text")
        fields = line.rstrip("\n").split("\t")
        if len(fields) >= 3:
            text = fields[2].lower()
            if set(text) <= _ALPHABET:
                tokens.update(text.split())
    return dict(tokens.most_common(_LIMIT))


def _words(lp):
    """Yield nonspace (column, peak row) pairs grouped by greedy boundaries."""
    if np.ma.isMaskedArray(lp):
        raise ValueError("masked E1 log probabilities")
    x = np.asarray(lp)
    if (x.ndim != 2 or not len(x) or x.shape[1] != len(VOCAB)
            or x.dtype not in (np.float32, np.float64) or not np.isfinite(x).all() or (x > 0).any()):
        raise ValueError("expected nonempty finite E1 log probabilities")
    x = x.astype(np.float64, copy=False)
    with np.errstate(under="ignore", divide="ignore"):
        if (np.abs(np.log(np.exp(x).sum(axis=1))) > 1e-3).any():
            raise ValueError("unnormalized log probabilities")

    winners = x.argmax(axis=1)
    edges = np.flatnonzero(np.r_[True, winners[1:] != winners[:-1], True])
    word = []
    for start, stop in zip(edges, edges[1:]):
        col = winners[start]
        if col == 0:  # Collapse runs before removing blanks.
            continue
        if col == 1:
            if word:
                yield word
                word = []
        else:
            peak = start + x[start:stop, col].argmax()
            word.append((col, x[peak]))
    if word:
        yield word


def _text(word):
    return "".join(VOCAB[col] for col, _ in word)


def greedy(lp: np.ndarray) -> str:
    return " ".join(_text(word) for word in _words(lp))


def _score(terms):
    try:
        value = math.fsum(terms)
    except OverflowError as exc:
        raise ValueError("candidate score overflow") from exc
    if not math.isfinite(value):
        raise ValueError("nonfinite candidate score")
    return value


def decoder(words: dict[str, int]) -> Callable[[np.ndarray], list[tuple[str, float]]]:
    """Freeze unigram scores and return the writing-only n-best callback."""
    if (not isinstance(words, dict) or not 0 < len(words) <= _LIMIT
            or any(not isinstance(w, str) or not w or " " in w or not set(w) <= _ALPHABET
                   or type(n) is not int or n <= 0 for w, n in words.items())):
        raise ValueError("expected positive counts for retained words")
    total = sum(words.values()) + len(words) + 2
    prior = {w: math.log((n + 1) / total) for w, n in words.items()}
    unknown = math.log(2 / total)

    def options(word):
        token = _text(word)
        peaks = tuple(float(row[col]) for col, row in word)
        yield token, peaks + (0.4 * prior.get(token, unknown),)
        for j, (_, row) in enumerate(word):
            # The first eligible column is the winner. Skip blank and space
            # before selecting alternatives, and check membership afterwards.
            for k in np.argsort(-row[2:], kind="stable")[1:3] + 2:
                other = token[:j] + VOCAB[k] + token[j+1:]
                if other in prior:
                    edited = peaks[:j] + (float(row[k]),) + peaks[j+1:]
                    yield other, edited + (0.4 * prior[other],)

    def expand(partial, word):
        # Fixed boundaries and unique single edits yield distinct prefixes.
        # Retain every term so permutations sum identically. A local cutoff
        # can discard a lexical winner when adding a prefix creates a tie.
        for token, local in options(word):
            for prefix, previous, _ in partial:
                text = prefix + " " + token if prefix else token
                terms = previous + local
                yield text, terms, _score(terms)

    def decode(lp):
        partial = [("", (), 0.0)]
        for word in _words(lp):
            partial = nsmallest(10, expand(partial, word), key=lambda p: (-p[2], p[0]))
        return [(text, score) for text, _, score in partial if text]

    return decode
