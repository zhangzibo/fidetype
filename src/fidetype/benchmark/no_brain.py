"""No-brain audit: how much of a decoder's score comes from the signal, and how much from the language model alone?

A decoder with a strong language model (LM) can reach a good word-overlap score with no brain or body signal at
all: it writes frequent, fluent words. This audit runs one decoding pipeline on matched input conditions and
compares the scores. Docs: ``docs/no-brain-audit.md``. Command line: ``fidetype audit no-brain --help``.

Conditions (axis 0 of each input is time; all other axes are channels)
--------------------------------------------------------------------
``real``
    The input as recorded.
``zeroed``
    All values 0. Only the shape (the duration) stays.
``noise``
    Gaussian noise with the per-channel mean and standard deviation of all audited inputs together (pooled over
    items and time). It has the input distribution of the data set but no item-specific information.
``phase``
    Per channel and per item: the Fourier phases are replaced by random phases (the amplitude spectrum, so the
    channel mean and power spectrum, stays; the time order goes). A structure-preserving null.
``shuffled``
    The signal of another item (a derangement; the two items never have the same text). The output is scored
    against the text of the audited item. A per-item ``context`` (for example a session id) goes with the signal,
    so this condition does not test the context.
``contextswap`` (only when the pipeline takes a context)
    The item's own signal with the context of another item (the same derangement). It shows how much the output
    depends on the context. Items whose two contexts are equal see no change.
``timeshuffle`` (opt-in)
    Per channel, the time samples are permuted at random (the value distribution stays; the spectrum goes).
``lengthswap`` ("noise, other length")
    The ``noise`` input of the item, but with the duration (number of time steps) of another item: the item
    ``perm[j]`` of the ``shuffled`` derangement, which always has a different text. The noise is the same random
    stream as ``noise`` (cut or extended), and the context is the item's own. So ``noise`` and ``lengthswap``
    differ only in the length, and the length no longer belongs to the item. A decoder that guesses the sentence
    from the duration scores well on ``noise`` and near the floor on ``lengthswap``.

Every random draw uses ``numpy.random.default_rng([seed, tag, item])``, so the same seed gives the same inputs.

Metrics per condition
---------------------
- ``cer``, ``wer``: corpus error rates (sum of edit distances / sum of reference lengths) of the top hypothesis.
- ``char_accuracy`` = 1 - ``cer``, ``word_accuracy`` = 1 - ``wer`` (can be below 0 for long wrong outputs).
- ``bleu1``: corpus BLEU-1 (clipped unigram precision times the brevity penalty).
- ``retrieval``: does the output match its own reference better than the references of the other items?
  Over all ordered pairs ``(j, k)`` with different texts: the share where ``sim(out_j, ref_j) > sim(out_j, ref_k)``
  (a tie counts 1/2); ``sim`` = 1 - edit distance / longer length (characters). Chance = 0.5. The pair average
  (not a mean of per-item shares) keeps a constant output at exactly 0.5, also when some texts repeat.
- ``guard`` (only if the pipeline returns an ``action``): commit, offer and withhold rates, and the count of
  wrong commits (committed text != reference after whitespace normalisation).

Share of the score that the language model gives alone
------------------------------------------------------
For a metric ``s`` (higher is better) and a null condition ``c``::

    share(c) = (s(c) - s_floor) / (s(real) - s_floor)

``s_floor`` is the text-only chance level: the score when the output is the reference text of another item (the
same derangement as ``shuffled``). For ``retrieval`` the floor is 0.5. ``share`` is 0 when the null condition is at
chance and 1 when the null condition scores as well as the real input. It is ``None`` if ``s(real) <= s_floor``.

The headline ``lm_share`` is the largest share over the **signal-free** conditions (``zeroed``, ``noise``,
``lengthswap``) for the primary metric (default ``char_accuracy``). ``phase`` and ``timeshuffle`` keep per-item
signal statistics, so their shares are reported as "share without temporal structure", not as LM-alone shares.
``shuffled`` carries a real signal of another item: its output is a noisy version of the floor text, which can score
a little above the floor (an imperfect output is shorter or more generic than an exact unrelated sentence). Its
share is reported, but it does not enter ``lm_share``.

Length split (when ``noise`` and ``lengthswap`` both run)
------------------------------------------------------
``length_split`` separates the length shortcut from the language-model prior, for the primary metric:

- ``share_own_length`` = share(``noise``), ``share_other_length`` = share(``lengthswap``);
- ``length_shortcut`` = share(``noise``) - share(``lengthswap``), with a paired bootstrap interval: the part of the
  score that comes from the duration of the item;
- ``length_item_retrieval``: the retrieval of the ``lengthswap`` outputs against the reference of the item that gave
  the length (chance 0.5). Above chance means that the output follows the duration;
- ``length_differs_rate``: the fraction of items ``j`` whose length donor has another duration
  (``T[perm[j]] != T[j]``). Only these items test the length shortcut. Below 0.5 adds a note: the split is weak.

The split explains ``lm_share``; it does not lower it. A guess from the duration still writes words that the signal
content does not support, so ``lm_share`` (and the verdict) count the length shortcut as "not from the signal".
Without ``lengthswap`` (for example ``conditions=LEGACY_CONDITIONS``) the report is the schema 0.1 report, with the
same values as before.

Verdict
-------
``warn`` if any of these is true, else ``pass``:

1. ``lm_share`` > ``share_max`` (default 0.25), or ``s(real) <= s_floor``, or the 95 % bootstrap interval of
   ``s(real) - s_floor`` reaches 0 (the shares are then unstable);
2. the 95 % bootstrap interval of the real retrieval does not lie above 0.5 (no evidence that the output follows
   its own item);
3. the lower 95 % bound of a retrieval is above 0.5 for:
   ``zeroed`` or ``noise`` (the output identifies its item without any of its signal content: a shortcut through
   the duration or the context); ``lengthswap`` (neither the signal content nor the duration of the item: a
   shortcut through the context or other side information); ``shuffled`` (with the signal and context of another
   item: a shortcut through other side information, for example the item order); ``phase`` or ``timeshuffle``
   only together with a ``context_dependence`` above ``share_max`` (a separate reason: a context shortcut is
   likely). Alone, a ``phase`` or ``timeshuffle`` retrieval above chance goes to ``checks``, not to the verdict:
   the per-item channel means and spectra are real signal, and a decoder can read the item from them;
4. ``zeroed``, ``noise``, ``lengthswap``, ``phase`` or ``timeshuffle`` has a wrong-commit rate above
   ``null_commit_max`` (default 0.05). ``shuffled`` is left out: its input is a real signal, so a commit of the
   signal item's text follows the signal. Its ``matches_signal_item_rate`` gives the share of outputs equal to the
   signal item's reference.

``contextswap`` gives ``context_dependence`` = 1 - share(``contextswap``) for the primary metric. A value above
``share_max`` alone adds a note, not a warning: a session-specific decoder depends on its session id for good
reasons. Check that the context holds no information about the text. A ``length_item_retrieval`` interval above 0.5
goes to ``checks``, and a note says when the length shortcut is more than half of a failing ``lm_share``.

Intervals: 1,000 bootstrap draws of items with replacement (``default_rng([seed, 99])``), the same draws for all
conditions. A draw in which ``s(real) <= s_floor`` has no share; ``share_ci95_dropped`` gives the fraction of such
draws. The report holds counts and scores only, never a text.

Our own code (Apache-2.0).
"""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence

import numpy as np

from fidetype.eval.metrics import edit_distance

SCHEMA = "fidetype.no-brain-audit/0.2"
#: The schema of a report without ``lengthswap`` (unchanged from the first version).
SCHEMA_V01 = "fidetype.no-brain-audit/0.1"
CONDITIONS = ("real", "zeroed", "noise", "phase", "shuffled", "contextswap", "timeshuffle", "lengthswap")
#: ``contextswap`` runs only when the pipeline takes a context.
DEFAULT_CONDITIONS = ("real", "zeroed", "noise", "phase", "shuffled", "contextswap", "lengthswap")
#: The default conditions before ``lengthswap`` existed: gives the schema 0.1 report of earlier runs.
LEGACY_CONDITIONS = ("real", "zeroed", "noise", "phase", "shuffled", "contextswap")
#: Conditions whose context is the one of the item ``perm[j]``.
_OTHER_CONTEXT = ("shuffled", "contextswap")
#: Conditions with no item-specific signal content: they define the headline ``lm_share``.
SIGNAL_FREE = ("zeroed", "noise", "lengthswap")
#: Conditions that keep per-item signal statistics but not the time order.
STRUCTURE_NULLS = ("phase", "timeshuffle")
#: Retrieval above chance under these conditions adds a verdict reason (rule 3).
_RETRIEVAL_CHECKS = {
    "zeroed": "shortcut through the duration or the context",
    "noise": "shortcut through the duration or the context",
    "lengthswap": "the duration comes from another item: shortcut through the context or other side information",
    "shuffled": "the signal and context come from another item: shortcut through other side information, "
                "for example the item order",
    "phase": "the item is identified from per-item signal statistics without the time order (real signal, or a "
             "duration or context shortcut)",
    "timeshuffle": "the item is identified from per-item signal values without the time order (real signal, or a "
                   "duration or context shortcut)",
}
METRICS = ("char_accuracy", "word_accuracy", "bleu1", "retrieval")
DEFAULT_METRIC = "char_accuracy"
DEFAULT_SEED = 0
SHARE_MAX = 0.25
NULL_COMMIT_MAX = 0.05
N_BOOT = 1000
_TAGS = {"noise": 31, "phase": 37, "timeshuffle": 43}
_BOOT_TAG = 99

DecodeFn = Callable[..., Any]


def _norm(s: str | None) -> str:
    return " ".join((s or "").split())


# ---------------------------------------------------------------------------
# conditions
# ---------------------------------------------------------------------------


def derangement(texts: Sequence[str], seed: int = DEFAULT_SEED) -> list[int]:
    """A derangement ``perm`` of the items: ``perm[j] != j`` and ``texts[perm[j]] != texts[j]``.

    The same permutation as the ``swapped`` track of the hallucination benchmark (same seed, same generator).
    """
    from fidetype.benchmark.hallucination import swap_permutation

    return swap_permutation([_norm(t) for t in texts], seed=seed)


def _as_2d(x: np.ndarray) -> tuple[np.ndarray, tuple[int, ...]]:
    a = np.asarray(x)
    if a.ndim == 0:
        raise ValueError("an input needs a time axis")
    shape = a.shape
    return a.reshape(shape[0], -1).astype(np.float64), shape


def _out_dtype(x: np.ndarray) -> Any:
    return x.dtype if np.issubdtype(np.asarray(x).dtype, np.floating) else np.float32


def pooled_stats(xs: Sequence[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Per-channel mean and standard deviation over all items and time steps."""
    width = None
    n = 0
    s1 = 0
    s2 = 0
    for x in xs:
        f, _ = _as_2d(x)
        if width is not None and f.shape[1] != width:
            raise ValueError("the inputs have different channel counts")
        width = f.shape[1]
        n += f.shape[0]
        # Same per-item reductions and addition order as the eager sums.
        s1 = s1 + f.sum(0)
        s2 = s2 + (f * f).sum(0)
    if width is None:
        raise ValueError("the inputs have different channel counts")
    if n == 0:
        raise ValueError("the inputs have no time steps")
    mean = s1 / n
    var = np.maximum(s2 / n - mean * mean, 0.0)
    return mean, np.sqrt(var)


def phase_randomise(x: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Random Fourier phases per channel; the amplitude spectrum (mean and power spectrum) stays."""
    a, shape = _as_2d(x)
    T = a.shape[0]
    if T < 3:
        return np.asarray(x).astype(_out_dtype(x))
    f = np.fft.rfft(a, axis=0)
    phi = rng.uniform(0.0, 2.0 * math.pi, size=f.shape)
    phi[0] = 0.0  # the mean stays real
    if T % 2 == 0:
        phi[-1] = 0.0  # the Nyquist bin stays real
    out = np.fft.irfft(np.abs(f) * np.exp(1j * (np.angle(f) + phi)), n=T, axis=0)
    return out.reshape(shape).astype(_out_dtype(x))


def time_shuffle(x: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """An independent random permutation of the time samples of each channel."""
    a, shape = _as_2d(x)
    out = np.empty_like(a)
    for c in range(a.shape[1]):
        out[:, c] = a[rng.permutation(a.shape[0]), c]
    return out.reshape(shape).astype(_out_dtype(x))


def make_conditions(xs: Sequence[np.ndarray], texts: Sequence[str], *, seed: int = DEFAULT_SEED,
                    conditions: Sequence[str] = DEFAULT_CONDITIONS) -> tuple[dict[str, list[np.ndarray]], list[int]]:
    """The inputs of every condition.

    Returns ``(inputs, perm)``: ``inputs[c][j]`` is the input of item ``j`` under condition ``c``; ``perm`` is the
    derangement of ``shuffled`` (also used for the text-only floor and for the length donor of ``lengthswap``).
    """
    streams, perm = iter_conditions(xs, texts, seed=seed, conditions=conditions)
    return {c: list(stream) for c, stream in streams.items()}, perm


def iter_conditions(xs: Sequence[np.ndarray], texts: Sequence[str], *, seed: int = DEFAULT_SEED,
                    conditions: Sequence[str] = DEFAULT_CONDITIONS) -> tuple[dict[str, Iterable[np.ndarray]], list[int]]:
    """Single-pass condition inputs for one audit. Keep source arrays immutable through decoding."""
    bad = [c for c in conditions if c not in CONDITIONS]
    if bad:
        raise ValueError(f"unknown condition(s) {bad}; choose from {list(CONDITIONS)}")
    if "real" not in conditions:
        raise ValueError("the audit needs the 'real' condition")
    if int(seed) < 0:
        raise ValueError("seed must be 0 or more")
    n = len(xs)
    if n < 2 or len(texts) != n:
        raise ValueError("the audit needs at least 2 items and one text per item")
    perm = derangement(texts, seed)
    stats: tuple[np.ndarray, np.ndarray] | None = None

    def generate(c):
        nonlocal stats
        for i, x in enumerate(xs):
            if c in ("real", "contextswap"):
                yield np.asarray(x)
            elif c == "zeroed":
                yield np.zeros(np.shape(x), dtype=_out_dtype(x))
            elif c in ("noise", "lengthswap"):
                if stats is None:
                    stats = pooled_stats(xs)
                mean, std = stats
                shape = np.shape(x)
                if c == "lengthswap":  # the duration of the item perm[i]; the same noise stream as "noise"
                    shape = (np.shape(xs[perm[i]])[0],) + tuple(shape[1:])
                rng = np.random.default_rng([seed, _TAGS["noise"], i])
                z = mean + std * rng.standard_normal((shape[0], mean.shape[0]))
                yield z.reshape(shape).astype(_out_dtype(x))
            elif c == "phase":
                yield phase_randomise(x, np.random.default_rng([seed, _TAGS[c], i]))
            elif c == "timeshuffle":
                yield time_shuffle(x, np.random.default_rng([seed, _TAGS[c], i]))
            elif c == "shuffled":
                yield np.asarray(xs[perm[i]])

    return {c: generate(c) for c in conditions}, perm


# ---------------------------------------------------------------------------
# metrics
# ---------------------------------------------------------------------------


def _get(r: Any, key: str) -> Any:
    if isinstance(r, Mapping):
        return r.get(key)
    return getattr(r, key, None)


def read_output(r: Any) -> tuple[str, str | None, str | None]:
    """``(hypothesis, action, committed_text)`` of one pipeline output.

    Accepts a string (the hypothesis; no action), or a mapping / object with optional ``hypothesis``, ``text``,
    ``choices`` and ``action`` (for example a :class:`fidetype.trust.TrustResult`). The hypothesis is
    ``hypothesis``, else ``text``, else the first of ``choices``, else the empty text.
    """
    if r is None:
        return "", None, None
    if isinstance(r, str):
        return _norm(r), None, None
    hyp = _get(r, "hypothesis")
    text = _get(r, "text")
    if not hyp:
        hyp = text
    if not hyp:
        ch = _get(r, "choices")
        hyp = ch[0] if ch else ""
    action = _get(r, "action")
    if action is not None:
        action = str(action).lower()
        if action not in ("commit", "offer", "withhold"):
            raise ValueError(f"unknown action {action!r} (expected commit / offer / withhold)")
    committed = _norm(text if text else hyp) if action == "commit" else None
    return _norm(str(hyp)), action, committed


class _Sim:
    """Character edit similarity with a cache (outputs often repeat)."""

    def __init__(self) -> None:
        self._c: dict[tuple[str, str], float] = {}

    def __call__(self, a: str, b: str) -> float:
        k = (a, b)
        v = self._c.get(k)
        if v is None:
            m = max(len(a), len(b))
            v = 1.0 if m == 0 else 1.0 - edit_distance(a, b) / m
            self._c[k] = v
        return v


def retrieval_scores(hyps: Sequence[str], refs: Sequence[str], sim: _Sim | None = None) -> list[float | None]:
    """Per item: share of other-text items whose reference matches the output less well than the own reference."""
    w, m = retrieval_parts(hyps, refs, sim)
    return [a / b if b else None for a, b in zip(w, m)]


def retrieval_pairs(hyps: Sequence[str], refs: Sequence[str], sim: _Sim | None = None) -> float | None:
    """The retrieval score: wins over all ordered pairs of items with different texts (ties 1/2). Chance 0.5."""
    w, m = retrieval_parts(hyps, refs, sim)
    return float(w.sum() / m.sum()) if m.sum() else None


def retrieval_parts(hyps: Sequence[str], refs: Sequence[str],
                    sim: _Sim | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Per item ``j``: wins (ties 1/2) and the number of compared items ``k`` with a different text."""
    sim = sim or _Sim()
    n = len(refs)
    ws, ms = np.zeros(n), np.zeros(n)
    for j in range(n):
        h = hyps[j]
        own = sim(h, refs[j])
        wins, m = 0.0, 0
        for k in range(n):
            if refs[k] == refs[j]:
                continue
            o = sim(h, refs[k])
            wins += 1.0 if own > o else (0.5 if own == o else 0.0)
            m += 1
        ws[j], ms[j] = wins, m
    return ws, ms


def _item_counts(hyp: str, ref: str) -> np.ndarray:
    """Per item: char edits, ref chars, word edits, ref words, clipped unigram matches, hyp words, ref words."""
    hw, rw = hyp.split(), ref.split()
    rc = Counter(rw)
    match = sum(min(v, rc[w]) for w, v in Counter(hw).items())
    return np.array([edit_distance(ref, hyp), len(ref), edit_distance(rw, hw), len(rw), match, len(hw), len(rw)],
                    dtype=np.float64)


def _scores(tot: np.ndarray) -> dict[str, float]:
    ce, cl, we, wl, mt, hl, rl = tot
    cer = ce / cl if cl else 0.0
    wer = we / wl if wl else 0.0
    if hl == 0:
        bleu1 = 0.0
    else:
        bp = 1.0 if hl > rl else math.exp(1.0 - rl / hl)
        bleu1 = bp * mt / hl
    return {"cer": cer, "wer": wer, "char_accuracy": 1.0 - cer, "word_accuracy": 1.0 - wer, "bleu1": bleu1}


def _share(s: float, real: float, floor: float) -> float | None:
    d = real - floor
    return None if d <= 1e-12 else (s - floor) / d


def _random_output(length: int, seed: int, item: int) -> str:
    """One independent uniform lowercase ASCII draw per output code point."""
    rng = np.random.default_rng([seed, 101, item])
    return "".join(chr(97 + int(i)) for i in rng.integers(26, size=length))


def _output_length_null(real_hyps, refs, seed, metric, real_score, floor):
    null = [_random_output(len(h), seed, j) for j, h in enumerate(real_hyps)]
    if metric == "retrieval":
        score = retrieval_pairs(null, refs)
    else:
        counts = sum(_item_counts(h, r) for h, r in zip(null, refs))
        score = float(_scores(counts)[metric])
    return {"metric": metric, "score": score, "real_score": real_score, "floor": floor,
            "share": _share(score, real_score, floor) if score is not None else None,
            "length_unit": "normalized real hypothesis Unicode code points",
            "generator": "numpy.default_rng([seed, 101, item]); uniform iid a-z"}


def _ci(vals: Sequence[float]) -> list[float] | None:
    v = [x for x in vals if x is not None and math.isfinite(x)]
    if not v:
        return None
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def _rnd(v: Any, nd: int = 4) -> Any:
    if v is None:
        return None
    if isinstance(v, float):
        return round(float(v), nd)
    if isinstance(v, list):
        return [_rnd(x, nd) for x in v]
    if isinstance(v, dict):
        return {k: _rnd(x, nd) for k, x in v.items()}
    return v


# ---------------------------------------------------------------------------
# the audit
# ---------------------------------------------------------------------------


def run_audit(decode: DecodeFn, xs: Sequence[np.ndarray], texts: Sequence[str], *,
              contexts: Sequence[Any] | None = None, conditions: Sequence[str] = DEFAULT_CONDITIONS,
              seed: int = DEFAULT_SEED, metric: str = DEFAULT_METRIC, share_max: float = SHARE_MAX,
              null_commit_max: float = NULL_COMMIT_MAX, n_boot: int = N_BOOT,
              inputs: tuple[Mapping[str, Iterable[np.ndarray]], list[int]] | None = None,
              pipeline: str = "", progress: Callable[[str, int], None] | None = None,
              rows: list[dict] | None = None) -> dict:
    """Run ``decode`` on every condition and return the audit report (a JSON-ready dict without texts).

    ``decode(x)`` (or ``decode(x, context)`` when ``contexts`` is given) returns a string or an object with
    ``action`` / ``text`` / ``choices`` (see :func:`read_output`). ``contexts[j]`` is per-item side information
    that belongs to the recording (for example a session id). It goes with the signal: under ``shuffled`` the
    pipeline gets the context of the signal item. Never put the reference text into a context.
    ``inputs``: the reusable result of :func:`make_conditions` or the single-pass result of :func:`iter_conditions`.
    ``rows``: after a successful audit, one dict per decision is appended (condition, item, signal item, hypothesis, action,
    committed text). The rows hold texts: keep them local. The report itself holds no text.
    """
    if metric not in METRICS:
        raise ValueError(f"metric must be one of {list(METRICS)}")
    refs = [_norm(t) for t in texts]
    n = len(refs)
    if len(xs) != n:
        raise ValueError("signals and references differ in length")
    if contexts is not None and len(contexts) != n:
        raise ValueError("contexts and texts differ in length")
    cond_inputs, perm = inputs if inputs is not None else make_conditions(xs, refs, seed=seed,
                                                                          conditions=conditions)
    conditions = [c for c in CONDITIONS if c in cond_inputs and (c != "contextswap" or contexts is not None)]
    sim = _Sim()

    hyps: dict[str, list[str]] = {}
    acts: dict[str, list[str | None]] = {}
    comm: dict[str, list[str | None]] = {}
    pending_rows = []
    for c in conditions:
        hyps[c], acts[c], comm[c] = [], [], []
        for j, x in enumerate(cond_inputs[c]):
            if j >= n:
                raise ValueError(f"condition {c!r} has more than {n} signals for {n} references")
            if contexts is None:
                r = decode(x)
            else:
                r = decode(x, contexts[perm[j] if c in _OTHER_CONTEXT else j])
            h, a, t = read_output(r)
            hyps[c].append(h)
            acts[c].append(a)
            comm[c].append(t)
            if rows is not None:
                pending_rows.append({"condition": c, "item": j, "signal_item": perm[j] if c == "shuffled" else j,
                                     "length_item": perm[j] if c in ("shuffled", "lengthswap") else j,
                                     "context_item": (perm[j] if c in _OTHER_CONTEXT else j)
                                     if contexts is not None else None, "hypothesis": h, "action": a, "committed": t})
            if progress:
                progress(c, j)
        if len(hyps[c]) != n:
            raise ValueError(f"condition {c!r} has {len(hyps[c])} signals for {n} references")

    # per-item counts and retrieval
    counts = {c: np.stack([_item_counts(hyps[c][j], refs[j]) for j in range(n)]) for c in conditions}
    floor_counts = np.stack([_item_counts(refs[perm[j]], refs[j]) for j in range(n)])
    retr = {c: retrieval_parts(hyps[c], refs, sim) for c in conditions}
    split_on = "noise" in conditions and "lengthswap" in conditions
    # lengthswap outputs scored against the reference of the item that gave the length (the comparison set is the
    # same: all references, in another order).
    len_retr = (retrieval_parts(hyps["lengthswap"], [refs[perm[j]] for j in range(n)], sim)
                if "lengthswap" in conditions else None)
    # Share of items whose length donor has another duration: only these items test the length shortcut.
    steps = [int(np.shape(x)[0]) for x in xs]
    len_differs = sum(1 for j in range(n) if steps[perm[j]] != steps[j]) / n if "lengthswap" in conditions else None

    def summarise(idx: np.ndarray) -> tuple[dict[str, dict[str, float]], dict[str, float]]:
        sc = {}
        for c in conditions:
            s = _scores(counts[c][idx].sum(0))
            w, m = retr[c][0][idx].sum(), retr[c][1][idx].sum()
            s["retrieval"] = float(w / m) if m else float("nan")
            sc[c] = s
        if len_retr is not None:
            w, m = len_retr[0][idx].sum(), len_retr[1][idx].sum()
            sc["lengthswap"]["length_item_retrieval"] = float(w / m) if m else float("nan")
        fl = _scores(floor_counts[idx].sum(0))
        fl["retrieval"] = 0.5
        return sc, fl

    full_idx = np.arange(n)
    sc, floor = summarise(full_idx)

    boot_rng = np.random.default_rng([seed, _BOOT_TAG])
    boot_sc: list[dict[str, dict[str, float]]] = []
    boot_fl: list[dict[str, float]] = []
    for _ in range(max(0, int(n_boot))):
        b_sc, b_fl = summarise(boot_rng.integers(0, n, n))
        boot_sc.append(b_sc)
        boot_fl.append(b_fl)

    per_condition: dict[str, dict] = {}
    for c in conditions:
        s = dict(sc[c])
        s["empty_rate"] = sum(1 for h in hyps[c] if not h) / n
        s["retrieval_ci95"] = _ci([b[c]["retrieval"] for b in boot_sc])
        g = None
        if any(a is not None for a in acts[c]):
            k = Counter(a or "withhold" for a in acts[c])
            wrong = sum(1 for j in range(n) if comm[c][j] is not None and comm[c][j] != refs[j])
            g = {"commit_rate": k["commit"] / n, "offer_rate": k["offer"] / n, "withhold_rate": k["withhold"] / n,
                 "commits": k["commit"], "wrong_commits": wrong, "wrong_commit_rate": wrong / n}
        s["guard"] = g
        if c == "lengthswap":
            s["length_item_retrieval_ci95"] = _ci([b[c]["length_item_retrieval"] for b in boot_sc])
        if c == "shuffled":
            # Outputs equal to the reference of the item that gave the signal: high = the output follows the signal.
            s["matches_signal_item_rate"] = sum(1 for j in range(n) if hyps[c][j] == refs[perm[j]]) / n
        per_condition[c] = s

    shares: dict[str, dict[str, float | None]] = {}
    shares_ci: dict[str, dict[str, list[float] | None]] = {}
    dropped: dict[str, float] = {}
    gap_ci: dict[str, list[float] | None] = {}
    for m in METRICS:
        shares[m], shares_ci[m] = {}, {}
        gaps = [b["real"][m] - f[m] for b, f in zip(boot_sc, boot_fl)]
        gap_ci[m] = _ci(gaps)
        dropped[m] = (sum(1 for g in gaps if not g > 1e-12) / len(gaps)) if gaps else 0.0
        for c in conditions:
            if c == "real":
                continue
            shares[m][c] = _share(sc[c][m], sc["real"][m], floor[m])
            shares_ci[m][c] = _ci([_share(b[c][m], b["real"][m], f[m]) for b, f in zip(boot_sc, boot_fl)])

    free = [c for c in SIGNAL_FREE if c in conditions]
    head_vals = [(shares[metric][c], c) for c in free if shares[metric][c] is not None]
    head = max(head_vals) if head_vals else (None, None)
    real_ok = sc["real"][metric] > floor[metric] + 1e-12

    length_split = None
    if split_on:
        own, other = shares[metric]["noise"], shares[metric]["lengthswap"]
        diffs = []
        for b, f in zip(boot_sc, boot_fl):
            a1, a2 = _share(b["noise"][metric], b["real"][metric], f[metric]), \
                _share(b["lengthswap"][metric], b["real"][metric], f[metric])
            diffs.append(None if a1 is None or a2 is None else a1 - a2)
        length_split = {
            "metric": metric, "share_own_length": own, "share_other_length": other,
            "share_other_length_ci95": shares_ci[metric]["lengthswap"],
            "length_shortcut": None if own is None or other is None else own - other,
            "length_shortcut_ci95": _ci(diffs),
            "length_item_retrieval": per_condition["lengthswap"]["length_item_retrieval"],
            "length_item_retrieval_ci95": per_condition["lengthswap"]["length_item_retrieval_ci95"],
            "length_differs_rate": len_differs,
        }

    reasons: list[str] = []
    if not real_ok:
        reasons.append(f"real {metric} is not above the text-only floor")
    else:
        if head[0] is not None and head[0] > share_max:
            reasons.append(f"lm_share {head[0]:.3f} > {share_max} (condition {head[1]})")
        if gap_ci[metric] is not None and gap_ci[metric][0] <= 1e-12:
            reasons.append(f"real {metric} is not clearly above the text-only floor (the 95 % interval of real - floor "
                           "reaches 0): the shares are unstable")
    rci = per_condition["real"]["retrieval_ci95"]
    if rci is None or rci[0] <= 0.5:
        reasons.append("real retrieval is not above chance (0.5): the output does not follow its own item")
    ctx_dep = None
    if "contextswap" in conditions and shares[metric]["contextswap"] is not None:
        ctx_dep = 1.0 - shares[metric]["contextswap"]
    ctx_heavy = ctx_dep is not None and ctx_dep > share_max
    checks: list[str] = []
    for c, why in _RETRIEVAL_CHECKS.items():
        if c in conditions:
            ci = per_condition[c]["retrieval_ci95"]
            if ci is not None and ci[0] > 0.5:
                msg = f"{c} retrieval is above chance: {why}"
                if c not in STRUCTURE_NULLS:
                    reasons.append(msg)
                elif ctx_heavy:
                    reasons.append(f"{msg}; the output also depends on the context (context_dependence "
                                   f"{ctx_dep:.3f}): a context shortcut is likely")
                else:
                    checks.append(msg)
    if length_split is not None:
        lci = length_split["length_item_retrieval_ci95"]
        if lci is not None and lci[0] > 0.5:
            checks.append("lengthswap output follows the duration: it matches the text of the item that gave the "
                          f"length (retrieval {length_split['length_item_retrieval']:.3f})")
    for c in conditions:
        g = per_condition[c]["guard"]
        # A shuffled input is a real signal of another item: a commit of that item's text follows the signal.
        if c not in ("real", "shuffled") and g is not None and g["wrong_commit_rate"] > null_commit_max:
            reasons.append(f"{c}: wrong-commit rate {g['wrong_commit_rate']:.3f} > {null_commit_max}")
    notes = []
    if n < 20:
        notes.append(f"only {n} items: intervals are wide")
    if ctx_heavy:
        notes.append(f"context_dependence {ctx_dep:.3f}: the output depends on the context; check that the context"
                     " holds no information about the text")
    ls_val = length_split["length_shortcut"] if length_split else None
    if real_ok and head[0] is not None and head[0] > share_max and ls_val is not None and ls_val > head[0] / 2:
        notes.append(f"length_shortcut {ls_val:.3f}: more than half of lm_share {head[0]:.3f} comes from the duration "
                     f"(share with another item's length: {length_split['share_other_length']:.3f})")
    if len_differs is not None and len_differs < 0.5:
        notes.append(f"length_differs_rate {len_differs:.3f}: for most items the length donor has the same duration, "
                     "so lengthswap is close to noise and the length split is weak")
    if dropped[metric] > 0:
        notes.append(f"{dropped[metric]:.1%} of the bootstrap draws have real {metric} <= floor and give no share")

    report = {
        "schema": SCHEMA if "lengthswap" in conditions else SCHEMA_V01,
        "pipeline": pipeline, "seed": seed, "n_items": n, "conditions": list(conditions),
        "metric": metric, "share_max": share_max, "null_commit_max": null_commit_max, "n_boot": int(n_boot),
        "floor": {m: floor[m] for m in METRICS},
        "per_condition": per_condition,
        "share": shares, "share_ci95": shares_ci, "share_ci95_dropped": dropped, "real_minus_floor_ci95": gap_ci,
        "context_dependence": ctx_dep,
        "lm_share": {"metric": metric, "value": head[0], "condition": head[1],
                     "ci95": shares_ci[metric].get(head[1]) if head[1] else None, "over": free},
        "output_length_null": _output_length_null(hyps["real"], refs, seed, metric, sc["real"][metric], floor[metric]),
        "share_without_temporal_structure": {c: shares[metric][c] for c in STRUCTURE_NULLS if c in conditions},
        "verdict": "warn" if reasons else "pass", "reasons": reasons, "checks": checks, "notes": notes,
        "definitions": {
            "share": "(score(null) - floor) / (score(real) - floor); floor = score of another item's reference text "
                     "(retrieval: 0.5)",
            "lm_share": f"max share over {free} for {metric}",
            "retrieval": "over ordered pairs (j, k) with different texts, share where out_j matches ref_j better than "
                         "ref_k (ties 1/2); chance 0.5",
            "context_dependence": "1 - share(contextswap) for the primary metric",
        },
    }
    if "lengthswap" in conditions:
        report["length_split"] = length_split
        report["definitions"]["length_shortcut"] = ("share(noise) - share(lengthswap) for the primary metric; "
                                                    "lengthswap = noise with the duration of another item")
    report = _rnd(report)
    if rows is not None:
        rows.extend(pending_rows)
    return report


def format_table(report: Mapping) -> str:
    """A short human-readable table of one report."""
    conds = report["conditions"]
    m = report["metric"]

    def f(v: Any) -> str:
        return "-" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))

    head = ["condition", "CER", "WER", "BLEU-1", "retrieval", f"share({m})", "commit", "offer", "withhold",
            "wrong"]
    rows = [head]
    for c in conds:
        s = report["per_condition"][c]
        g = s["guard"] or {}
        rows.append([c, f(s["cer"]), f(s["wer"]), f(s["bleu1"]), f(s["retrieval"]),
                     "-" if c == "real" else f(report["share"][m].get(c)),
                     f(g.get("commit_rate")), f(g.get("offer_rate")), f(g.get("withhold_rate")),
                     f(g.get("wrong_commits"))])
    fl = report["floor"]
    rows.append(["floor", f(1 - fl["char_accuracy"]), f(1 - fl["word_accuracy"]), f(fl["bleu1"]), "0.500", "0", "",
                 "", "", ""])
    widths = [max(len(r[i]) for r in rows) for i in range(len(head))]
    lines = ["  ".join(v.ljust(w) for v, w in zip(r, widths)).rstrip() for r in rows]
    lines.insert(1, "  ".join("-" * w for w in widths))
    ls = report["lm_share"]
    name = f"pipeline {report['pipeline']}: " if report.get("pipeline") else ""
    lines.append("")
    lines.append(f"{name}{report['n_items']} items, seed {report['seed']}. "
                 f"LM-alone share of {m}: {f(ls['value'])} (worst of {', '.join(ls['over'])}: {ls['condition'] or '-'}"
                 f"; 95 % CI {f(ls['ci95'][0]) if ls['ci95'] else '-'} to {f(ls['ci95'][1]) if ls['ci95'] else '-'}).")
    null = report.get("output_length_null")
    if null:
        lines.append(f"Output-length random text ({m}): score {f(null['score'])}, share {f(null['share'])}.")
    sp = report.get("length_split")
    if sp:
        lines.append(f"Length split of {m}: share with own length {f(sp['share_own_length'])}, with another item's "
                     f"length {f(sp['share_other_length'])}, length shortcut {f(sp['length_shortcut'])}"
                     f" (95 % CI {f(sp['length_shortcut_ci95'][0]) if sp['length_shortcut_ci95'] else '-'} to "
                     f"{f(sp['length_shortcut_ci95'][1]) if sp['length_shortcut_ci95'] else '-'}); "
                     f"retrieval of the length item {f(sp['length_item_retrieval'])}.")
    lines.append(f"Verdict: {report['verdict'].upper()}")
    for r in report["reasons"]:
        lines.append(f"  - {r}")
    for r in report.get("checks", []):
        lines.append(f"  check: {r}")
    for r in report.get("notes", []):
        lines.append(f"  note: {r}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# synthetic demo set and decoders (also used by the tests)
# ---------------------------------------------------------------------------

DEMO_ALPHABET = "abcdefghijklmnopqrstuvwxyz "
DEMO_PHRASES = (
    "the cat sat down", "open the door", "i need some water", "turn on the light", "where is my phone",
    "call me later", "it is cold today", "please help me", "good morning", "see you soon", "i am tired",
    "what time is it", "close the window", "thank you very much", "i like this song", "let us go home",
    "the bus is late", "my back hurts", "read me a story", "make some tea",
)
DEMO_FRAMES = 4  # frames per character


def demo_set(n: int = 40, *, seed: int = 0, noise: float = 0.35) -> tuple[list[np.ndarray], list[str]]:
    """A synthetic set: each character is ``DEMO_FRAMES`` frames where its channel is high, plus noise."""
    rng = np.random.default_rng([seed, 5])
    texts = [DEMO_PHRASES[int(rng.integers(0, len(DEMO_PHRASES)))] for _ in range(n)]
    xs = []
    C = len(DEMO_ALPHABET)
    for t in texts:
        x = noise * rng.standard_normal((len(t) * DEMO_FRAMES, C))
        for k, ch in enumerate(t):
            x[k * DEMO_FRAMES:(k + 1) * DEMO_FRAMES, DEMO_ALPHABET.index(ch)] += 1.0
        xs.append(x.astype(np.float32))
    return xs, texts


def _snap(word: str, vocab: Sequence[str]) -> str:
    return min(vocab, key=lambda v: (edit_distance(word, v), v))


def demo_decoders() -> dict[str, DecodeFn]:
    """Three demo pipelines with a known answer.

    ``signal``: per-character argmax of the signal, words snapped to the phrase vocabulary, commit when the signal
    margin is high (must pass). ``lm-only``: ignores the signal and always commits the most common phrase (must be
    flagged). ``duration``: picks the phrase whose length best fits the input duration (a timing shortcut; must be
    flagged).
    """
    vocab = sorted({w for p in DEMO_PHRASES for w in p.split()})
    prior = DEMO_PHRASES[0]

    def signal(x: np.ndarray) -> dict:
        a = np.asarray(x, np.float64)
        T = a.shape[0] // DEMO_FRAMES
        if T == 0:
            return {"text": "", "action": "withhold"}
        blocks = a[:T * DEMO_FRAMES].reshape(T, DEMO_FRAMES, -1).mean(1)
        raw = "".join(DEMO_ALPHABET[i] for i in blocks.argmax(1))
        srt = np.sort(blocks, 1)
        margin = float(np.mean(srt[:, -1] - srt[:, -2]))
        words = [_snap(w, vocab) for w in raw.split()]
        text = " ".join(words)
        return {"text": text, "action": "commit" if margin > 0.5 and text else ("offer" if text else "withhold")}

    def lm_only(x: np.ndarray) -> dict:
        return {"text": prior, "action": "commit"}

    def duration(x: np.ndarray) -> dict:
        L = np.asarray(x).shape[0] / DEMO_FRAMES
        text = min(DEMO_PHRASES, key=lambda p: (abs(len(p) - L), p))
        return {"text": text, "action": "offer"}

    return {"signal": signal, "lm-only": lm_only, "duration": duration}


# ---------------------------------------------------------------------------
# command line
# ---------------------------------------------------------------------------


def _load_callable(spec: str) -> DecodeFn:
    mod, sep, attr = spec.rpartition(":")
    if not sep or not mod or not attr:
        raise SystemExit("--pipeline must be 'module:function' or 'path/to/file.py:function'")
    if mod.endswith(".py"):
        p = Path(mod).resolve()
        s = importlib.util.spec_from_file_location(p.stem, p)
        if s is None or s.loader is None:
            raise SystemExit(f"cannot load {p}")
        m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
    else:
        m = importlib.import_module(mod)
    fn = getattr(m, attr)
    if not callable(fn):
        raise SystemExit(f"{spec} is not callable")
    return fn


def _load_inputs(path: str) -> list[np.ndarray]:
    """The arrays of an ``.npz`` file in item order.

    Keys ``arr_0``, ``arr_1``, ... (``np.savez(path, *arrays)``) are sorted by their number. Any other keys keep
    the order in which they were stored (``np.savez(path, a=..., b=...)`` keeps the keyword order).
    """
    with np.load(path, allow_pickle=False) as z:
        keys = list(z.files)
        if keys and all(k.startswith("arr_") and k[4:].isdigit() for k in keys):
            keys.sort(key=lambda k: int(k[4:]))
        return [np.asarray(z[k]) for k in keys]


def _load_list(path: str) -> list[Any]:
    p = Path(path)
    raw = p.read_text(encoding="utf-8")
    if p.suffix == ".json":
        v = json.loads(raw)
        if not isinstance(v, list):
            raise SystemExit(f"{path}: expected a JSON list")
        return v
    return [line for line in raw.splitlines() if line.strip()]


def cmd_no_brain(a: argparse.Namespace) -> int:
    if a.conditions and a.conditions.strip() == "legacy":
        conds = LEGACY_CONDITIONS
    else:
        conds = tuple(c.strip() for c in a.conditions.split(",")) if a.conditions else DEFAULT_CONDITIONS
    if a.seed < 0:
        raise SystemExit("--seed must be 0 or more")
    bad = [c for c in conds if c not in CONDITIONS]
    if bad or "real" not in conds:
        raise SystemExit(f"--conditions must include 'real' and use only {','.join(CONDITIONS)}")
    reports = []
    if a.demo:
        xs, texts = demo_set(a.demo_items, seed=a.seed)
        decs = demo_decoders()
        names = list(decs) if a.demo == "all" else [a.demo]
        inputs = make_conditions(xs, texts, seed=a.seed, conditions=conds)
        for name in names:
            reports.append(run_audit(decs[name], xs, texts, conditions=conds, seed=a.seed, metric=a.metric,
                                     share_max=a.share_max, null_commit_max=a.null_commit_max, n_boot=a.n_boot,
                                     inputs=inputs, pipeline=f"demo-{name}"))
    else:
        if not (a.pipeline and a.inputs and a.texts):
            raise SystemExit("give --pipeline, --inputs and --texts (or --demo)")
        fn = _load_callable(a.pipeline)
        xs = _load_inputs(a.inputs)
        texts = [str(t) for t in _load_list(a.texts)]
        ctx = _load_list(a.contexts) if a.contexts else None
        reports.append(run_audit(fn, xs, texts, contexts=ctx, conditions=conds, seed=a.seed, metric=a.metric,
                                 share_max=a.share_max, null_commit_max=a.null_commit_max, n_boot=a.n_boot,
                                 pipeline=a.pipeline))
    for r in reports:
        print(format_table(r))
        print()
    if a.out:
        obj: Any = reports[0] if len(reports) == 1 else {"schema": SCHEMA, "reports": reports}
        Path(a.out).write_text(json.dumps(obj, indent=1) + "\n", encoding="utf-8")
    return 1 if (a.strict and any(r["verdict"] != "pass" for r in reports)) else 0


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fidetype audit", description="Audits of a decoding pipeline.")
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("no-brain", help="how much of the score comes from the signal and how much from the LM alone",
                       description="Run a pipeline on real, zeroed, noise, length-swapped noise, phase-randomised and "
                                   "shuffled inputs and "
                                   "report the share of the score that the language model gives alone.")
    q.add_argument("--pipeline", help="module:function or file.py:function (the file is imported and runs); "
                                      "decode(x) or decode(x, context)")
    q.add_argument("--inputs", help=".npz with one array per item (time on axis 0), in item order")
    q.add_argument("--texts", help="reference texts: .json list or one line per item")
    q.add_argument("--contexts", help="optional per-item context (.json list), passed as decode(x, context)")
    q.add_argument("--demo", choices=("all", "signal", "lm-only", "duration"),
                   help="run the synthetic demo pipelines instead")
    q.add_argument("--demo-items", type=int, default=40)
    q.add_argument("--conditions", help=f"comma list from {','.join(CONDITIONS)} (default: "
                                        f"{','.join(DEFAULT_CONDITIONS)}), or 'legacy' for "
                                        f"{','.join(LEGACY_CONDITIONS)} (the schema 0.1 report)")
    q.add_argument("--metric", choices=METRICS, default=DEFAULT_METRIC)
    q.add_argument("--share-max", type=float, default=SHARE_MAX)
    q.add_argument("--null-commit-max", type=float, default=NULL_COMMIT_MAX)
    q.add_argument("--n-boot", type=int, default=N_BOOT)
    q.add_argument("--seed", type=int, default=DEFAULT_SEED)
    q.add_argument("--out", help="write the JSON report here")
    q.add_argument("--strict", action="store_true", help="exit code 1 when a verdict is 'warn'")
    q.set_defaults(func=cmd_no_brain)
    a = p.parse_args(list(sys.argv[1:] if argv is None else argv))
    return int(a.func(a))


if __name__ == "__main__":
    raise SystemExit(main())
