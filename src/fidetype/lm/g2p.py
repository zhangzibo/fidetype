"""Grapheme-to-phoneme (G2P) for words that are not in the pronunciation lexicon.

Our own code (Apache-2.0). It reads a CMUdict-style lexicon (word -> symbol strings, one character
per phoneme, see :func:`fidetype.adapters.b2t25.phonemes_to_symbols`) and needs no other data.

Two parts:

1. :class:`LetterG2P`, a small letter-to-phoneme model.

   - **Alignment.** Each letter of a word emits 0, 1 or 2 phonemes (``x`` -> ``K S``, a silent
     ``e`` -> nothing). Expectation maximisation (forward-backward over this alignment lattice)
     learns ``p(phoneme chunk | letter)`` from the lexicon. A final Viterbi pass gives one hard
     alignment per word. This is the classic many-to-many alignment idea for G2P (for example
     Jiampojamarn et al. 2007), reduced to 1-to-{0,1,2}.
   - **Prediction.** For each letter, the most frequent chunk among training letters with the
     same context window (up to 4 letters left and right), backing off to smaller windows when
     a window was not seen often enough (``min_count``).

2. :class:`WordG2P`, rules on top of the lexicon, tried in this order:
   lexicon -> possessive (``'s``, ``s'``) -> spelling variants (British -> American forms that are
   in the lexicon) -> compound of two lexicon words -> numbers (digits and ordinals such as ``4th`` -> English
   number words)
   -> :class:`LetterG2P`. :meth:`WordG2P.pronounce` returns the symbol string and the rule used.

The model holds counts only, so it is small and deterministic (no random state).
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Iterable, Mapping, Sequence

__all__ = ["LetterG2P", "WordG2P", "number_words", "ordinal_words", "possessive_suffix"]

_PAD = "#"
#: Context windows (left, right), widest first.
WINDOWS: tuple[tuple[int, int], ...] = ((4, 4), (3, 4), (4, 3), (3, 3), (2, 3), (3, 2), (2, 2), (1, 2), (2, 1),
                                        (1, 1), (0, 1), (1, 0), (0, 0))
MAX_CHUNK = 2


def _pad_width() -> int:
    return max(max(L, R) for L, R in WINDOWS)


def _lattice_chunks(m: int, j: int) -> range:
    """Chunk lengths k (0..MAX_CHUNK) that end at phoneme position j."""
    return range(0, min(MAX_CHUNK, j) + 1)


class LetterG2P:
    """Letter-window G2P model (see the module docstring). Fit with :meth:`fit`, use :meth:`predict`."""

    def __init__(self, min_count: int = 1, n_iter: int = 4) -> None:
        self.min_count = min_count
        self.n_iter = n_iter
        self.table: dict[str, tuple[str, int]] = {}   # window key -> (best chunk, count of the key)
        self.p_chunk: dict[tuple[str, str], float] = {}
        self.n_words = 0
        self.n_skipped = 0

    # --- alignment -------------------------------------------------------------------

    def _p(self, letter: str, chunk: str) -> float:
        return self.p_chunk.get((letter, chunk), 1e-6)

    def _forward_backward(self, w: str, ph: str, counts: dict[tuple[str, str], float]) -> bool:
        n, m = len(w), len(ph)
        alpha = [[0.0] * (m + 1) for _ in range(n + 1)]
        alpha[0][0] = 1.0
        for i in range(1, n + 1):
            row, prev, c = alpha[i], alpha[i - 1], w[i - 1]
            for j in range(0, min(m, MAX_CHUNK * i) + 1):
                s = 0.0
                for k in _lattice_chunks(m, j):
                    a = prev[j - k]
                    if a:
                        s += a * self._p(c, ph[j - k:j])
                row[j] = s
        z = alpha[n][m]
        if not z > 0 or not math.isfinite(z):
            return False
        beta = [[0.0] * (m + 1) for _ in range(n + 1)]
        beta[n][m] = 1.0
        for i in range(n, 0, -1):
            c, prev_b = w[i - 1], beta[i - 1]
            for j in range(m, -1, -1):
                b = beta[i][j]
                if not b:
                    continue
                for k in _lattice_chunks(m, j):
                    a = alpha[i - 1][j - k]
                    if not a:
                        continue
                    ch = ph[j - k:j]
                    p = self._p(c, ch)
                    counts[(c, ch)] += a * p * b / z
                    prev_b[j - k] += p * b
        return True

    def _viterbi(self, w: str, ph: str) -> list[str] | None:
        n, m = len(w), len(ph)
        neg = -math.inf
        best = [[neg] * (m + 1) for _ in range(n + 1)]
        back = [[0] * (m + 1) for _ in range(n + 1)]
        best[0][0] = 0.0
        for i in range(1, n + 1):
            c = w[i - 1]
            for j in range(0, min(m, MAX_CHUNK * i) + 1):
                bv, bk = neg, 0
                for k in _lattice_chunks(m, j):
                    a = best[i - 1][j - k]
                    if a == neg:
                        continue
                    v = a + math.log(self._p(c, ph[j - k:j]))
                    if v > bv:
                        bv, bk = v, k
                best[i][j], back[i][j] = bv, bk
        if best[n][m] == neg:
            return None
        out, j = [], m
        for i in range(n, 0, -1):
            k = back[i][j]
            out.append(ph[j - k:j])
            j -= k
        return out[::-1]

    def fit(self, prons: Mapping[str, Sequence[str]]) -> "LetterG2P":
        """Learn from ``{word: [symbol string, ...]}`` (the first pronunciation of each word)."""
        pairs = [(w, ps[0]) for w, ps in prons.items() if ps and ps[0] and " " not in ps[0]]
        pairs = [(w, p) for w, p in pairs if len(p) <= MAX_CHUNK * len(w)]
        self.n_skipped = len(prons) - len(pairs)
        # start: every (letter, chunk) of a length-feasible lattice equally likely
        letters = {c for w, _ in pairs for c in w}
        chunks = {""} | {p[i:i + k] for _, p in pairs for k in (1, 2) for i in range(len(p) - k + 1)}
        self.p_chunk = {(c, ch): 1.0 / len(chunks) for c in letters for ch in chunks}
        for _ in range(self.n_iter):
            counts: dict[tuple[str, str], float] = defaultdict(float)
            for w, p in pairs:
                self._forward_backward(w, p, counts)
            tot: dict[str, float] = defaultdict(float)
            for (c, _), v in counts.items():
                tot[c] += v
            self.p_chunk = {k: v / tot[k[0]] for k, v in counts.items() if v / tot[k[0]] > 1e-5}
        tab: dict[str, Counter] = defaultdict(Counter)
        pad = _pad_width()
        n_ok = 0
        for w, p in pairs:
            al = self._viterbi(w, p)
            if al is None:
                self.n_skipped += 1
                continue
            n_ok += 1
            padded = _PAD * pad + w + _PAD * pad
            for i, ch in enumerate(al):
                for L, R in WINDOWS:
                    tab[self._key(padded, i + pad, L, R)][ch] += 1
        self.n_words = n_ok
        self.table = {}
        for k, cnt in tab.items():
            ch, _ = max(cnt.items(), key=lambda kv: (kv[1], -len(kv[0]), kv[0]))
            self.table[k] = (ch, sum(cnt.values()))
        return self

    @staticmethod
    def _key(padded: str, pos: int, L: int, R: int) -> str:
        return f"{L}{R}{padded[pos - L:pos + R + 1]}"

    # --- prediction ------------------------------------------------------------------

    def predict(self, word: str) -> str:
        """The symbol string of ``word`` (lower-case letters and ``'``). Empty if nothing is known."""
        pad = _pad_width()
        padded = _PAD * pad + word + _PAD * pad
        out = []
        for i in range(len(word)):
            ch = ""
            for L, R in WINDOWS:
                hit = self.table.get(self._key(padded, i + pad, L, R))
                if hit is not None and (hit[1] >= self.min_count or (L, R) == (0, 0)):
                    ch = hit[0]
                    break
            out.append(ch)
        return "".join(out)


# --- rules -----------------------------------------------------------------------------

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
         "sixteen seventeen eighteen nineteen").split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def number_words(digits: str) -> list[str]:
    """English cardinal words of a digit string (0 to 999,999,999). ``"1914"`` -> nineteen fourteen
    (four-digit numbers from 1100 to 1999 read as years); otherwise plain cardinals."""
    if not digits.isdigit():
        raise ValueError(f"not a digit string: {digits!r}")
    n = int(digits)

    def below_1000(k: int) -> list[str]:
        out: list[str] = []
        if k >= 100:
            out += [_ONES[k // 100], "hundred"]
            k %= 100
            if k == 0:
                return out
        if k < 20:
            out.append(_ONES[k])
        else:
            out.append(_TENS[k // 10])
            if k % 10:
                out.append(_ONES[k % 10])
        return out

    if len(digits) == 4 and 1100 <= n <= 1999 and n % 100 != 0:
        return below_1000(n // 100) + (["oh"] + below_1000(n % 100) if n % 100 < 10 else below_1000(n % 100))
    if n == 0:
        return ["zero"]
    if n >= 1_000_000_000:
        raise ValueError("number too large")
    out: list[str] = []
    for div, name in ((1_000_000, "million"), (1000, "thousand")):
        if n >= div:
            out += below_1000(n // div) + [name]
            n %= div
    if n:
        out += below_1000(n)
    return out


_ORD = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth",
        "twelve": "twelfth"}


def ordinal_words(token: str) -> list[str]:
    """English words of an ordinal like ``4th``, ``22d``, ``3rd``, ``21st`` (old ``2d`` / ``3d`` forms too)."""
    m = re.fullmatch(r"(\d+)(st|nd|rd|th|d)", token)
    if not m:
        raise ValueError(f"not an ordinal: {token!r}")
    words = number_words(m.group(1))
    last = words[-1]
    if last in _ORD:
        last = _ORD[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last = last + "th"
    return words[:-1] + [last]


#: Symbols (b2t25 single characters) of the phonemes that decide the possessive ending.
def _sym(ph: str) -> str:
    from fidetype.adapters.b2t25 import phonemes_to_symbols

    return phonemes_to_symbols([ph])


def possessive_suffix(base: str) -> str:
    """The ``'s`` ending after a pronunciation: ``IH Z`` after a sibilant, ``S`` after another
    voiceless consonant, ``Z`` otherwise (the English plural rule)."""
    if not base:
        return _sym("Z")
    last = base[-1]
    if last in {_sym(p) for p in ("S", "Z", "SH", "ZH", "CH", "JH")}:
        return _sym("IH") + _sym("Z")
    if last in {_sym(p) for p in ("P", "T", "K", "F", "TH")}:
        return _sym("S")
    return _sym("Z")


#: British -> American spelling rewrites, tried one at a time (the result must be in the lexicon).
_SPELLING = (("our", "or"), ("ise", "ize"), ("ised", "ized"), ("ising", "izing"), ("isation", "ization"),
             ("yse", "yze"), ("tre", "ter"), ("lled", "led"), ("lling", "ling"), ("ller", "ler"), ("ogue", "og"),
             ("ae", "e"), ("oe", "e"), ("ence", "ense"), ("grey", "gray"), ("eable", "able"), ("wards", "ward"))


class WordG2P:
    """Lexicon look-up plus rules plus :class:`LetterG2P` (see the module docstring)."""

    RULES = ("lexicon", "possessive", "spelling", "compound", "number", "letters")

    def __init__(self, prons: Mapping[str, Sequence[str]], letters: LetterG2P | None = None,
                 min_part: int = 3) -> None:
        self.prons = prons
        self.letters = letters
        self.min_part = min_part

    def _lex(self, w: str) -> str | None:
        ps = self.prons.get(w)
        return ps[0] if ps else None

    def pronounce(self, word: str) -> tuple[str | None, str]:
        """``(symbols, rule)``. ``symbols`` is None only when no rule applies and there is no
        letter model. A number gives several words joined by spaces."""
        w = word.lower()
        p = self._lex(w)
        if p:
            return p, "lexicon"
        if w.endswith("'s") and len(w) > 2:
            base = self._lex(w[:-2]) or self._spelling(w[:-2]) or self._compound(w[:-2])
            if base:
                return base + possessive_suffix(base), "possessive"
        if w.endswith("s'") and len(w) > 2:
            base = self._lex(w[:-1]) or self._spelling(w[:-1])
            if base:
                return base, "possessive"
        p = self._spelling(w)
        if p:
            return p, "spelling"
        p = self._compound(w)
        if p:
            return p, "compound"
        if w.isdigit() or re.fullmatch(r"\d+(st|nd|rd|th|d)", w):
            try:
                parts = [self.pronounce(x)[0] for x in (number_words(w) if w.isdigit() else ordinal_words(w))]
            except ValueError:
                parts = [None]
            if all(parts):
                return " ".join(parts), "number"  # type: ignore[arg-type]
        if self.letters is not None and re.fullmatch(r"[a-z']+", w):
            p = self.letters.predict(w.replace("'", "")) or None
            if p:
                return p, "letters"
        return None, "none"

    def _spelling(self, w: str) -> str | None:
        for a, b in _SPELLING:
            i = w.find(a)
            while i >= 0:
                v = w[:i] + b + w[i + len(a):]
                p = self._lex(v)
                if p:
                    return p
                i = w.find(a, i + 1)
        return None

    def _compound(self, w: str) -> str | None:
        best = None
        for i in range(self.min_part, len(w) - self.min_part + 1):
            a, b = self._lex(w[:i]), self._lex(w[i:])
            if a and b:
                cand = (min(i, len(w) - i), a + b)  # prefer the most balanced split
                if best is None or cand[0] > best[0]:
                    best = cand
        return best[1] if best else None

    def sentence(self, words: Iterable[str]) -> tuple[str | None, list[str]]:
        """Symbols of a word list (words joined by a space) and the rule used per word."""
        syms, rules = [], []
        for w in words:
            p, r = self.pronounce(w)
            rules.append(r)
            if p is None:
                return None, rules
            syms.append(p)
        return " ".join(syms), rules
