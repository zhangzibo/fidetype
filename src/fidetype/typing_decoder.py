"""Stream character CTC frames and rank raw key sequences for one utterance."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from fidetype.fast_ctc import CTCScorer
from fidetype.lm.beam import IncrementalPrefixBeam
from fidetype.streams.spec import NORM_TOL
from fidetype.streams.vocab import VOCAB

__all__ = ["TypingCandidate", "TypingDecoder"]


@dataclass(frozen=True, slots=True)
class TypingCandidate:
    """A raw key sequence with its exact CTC log likelihood and relative mass.

    The share normalizes the likelihood over this candidate set only. It can
    change when other candidates are added. It gives no calibrated estimate
    of correctness. An impossible sequence has score -inf and share zero.
    """

    text: str
    log_likelihood: float
    share: float


class TypingDecoder:
    """Use one decoder per utterance. Push chunks, preview, then finish once.

    The decoder keeps a copy of the frames for final scoring. Search uses a
    width-64 prefix beam without a language model. Search can miss sequences.
    Exact CTC scoring covers all alignments of each retained or supplied text.
    The caller decides whether to use a candidate.

    The vocabulary lists the blank at index zero followed by distinct single
    characters. The default uses lowercase letters and space. Every nonblank
    character is a raw key. Spaces, punctuation and backspace are preserved
    literally. Apply any edits downstream.

    By default, finish uses a compiler-free NumPy scorer. A supplied scorer
    is borrowed. Keep it open through finish and close it yourself after use.
    """

    def __init__(self, scorer: CTCScorer | None = None, *, vocab: Sequence[str] = VOCAB) -> None:
        if isinstance(vocab, str) or not isinstance(vocab, Sequence):
            raise TypeError("vocab must be a sequence of tokens")
        tokens = list(vocab)
        if (len(tokens) < 2 or not all(isinstance(t, str) for t in tokens)
                or any(len(t) != 1 for t in tokens[1:]) or len(set(tokens)) != len(tokens)):
            raise ValueError("expected a distinct blank followed by unique single-character keys")
        if scorer is not None and not callable(scorer):
            raise TypeError("scorer must be callable")
        self._scorer = scorer
        self._ids = {key: i for i, key in enumerate(tokens) if i}
        self._chunks: list[NDArray[np.float64]] = []
        # A row's largest probability is at least its total mass divided
        # by the vocabulary size. Keep the usual cutoff wherever it fits.
        cutoff = min(-6.0, -math.log(len(tokens)) - NORM_TOL)
        self._beam: IncrementalPrefixBeam | None = IncrementalPrefixBeam(
            tokens, 0, lm=None, beam=64, n_best=64, prune_topk=None, prune_logp=cutoff,
            align=False, search="vector", frame_only=True, confidence="frame",
        )

    def _active(self) -> IncrementalPrefixBeam:
        if self._beam is None:
            raise RuntimeError("utterance already finished")
        return self._beam

    def push(self, log_probs: ArrayLike) -> None:
        """Append normalized natural log probabilities of shape (frames, vocabulary).

        Negative infinity denotes zero mass. A zero-frame chunk is a no-op.
        Validation precedes any change to the beam.
        """
        beam = self._active()
        raw = np.asarray(log_probs)
        if raw.ndim != 2 or raw.shape[1] != len(beam.vocab):
            raise ValueError("expected a frame matrix with one column per vocabulary token")
        if raw.dtype.kind not in "fiu":
            raise TypeError("log probabilities must be real numbers")
        if not len(raw):
            return
        chunk = np.array(raw, dtype=np.float64, order="C", copy=True)
        with np.errstate(invalid="ignore", under="ignore"):
            totals = np.logaddexp.reduce(chunk, axis=1)
        if not np.all(np.abs(totals) <= NORM_TOL):
            raise ValueError("each frame must contain normalized log probabilities")
        beam.push(chunk)
        self._chunks.append(chunk)

    def preview(self) -> str:
        """Return the provisional beam leader, or an empty string before input.

        Later frames and exact scoring can revise the entire preview.
        """
        prefixes = self._active().partial(1)
        return prefixes[0].text if prefixes else ""

    def finish(self, primary: Sequence[str] = ()) -> tuple[TypingCandidate, ...]:
        """Rank the distinct union of extra raw strings and all beam outputs.

        Supply at least one frame. Blank-only input supports the empty string.
        Ties sort by raw text. Input errors can be corrected before finalization.
        Once scoring starts the utterance is closed, even if the scorer fails.
        """
        beam = self._active()
        if not self._chunks:
            raise ValueError("push at least one frame before finish")
        if isinstance(primary, str) or not isinstance(primary, Sequence):
            raise TypeError("primary must be a sequence of strings")
        paths: dict[str, tuple[int, ...]] = {}
        for text in primary:
            if not isinstance(text, str):
                raise TypeError("each primary candidate must be a string")
            if any(key not in self._ids for key in text):
                raise ValueError("primary contains a key outside the vocabulary")
            paths[text] = tuple(self._ids[key] for key in text)

        self._beam = None
        frames = np.concatenate(self._chunks)
        self._chunks.clear()
        for hyp in beam.finalize():
            paths.setdefault(hyp.text, hyp.ids)
        sequences = list(paths.values())
        if self._scorer is None:
            with CTCScorer() as scorer:
                scores = scorer(frames, sequences, blank=0)
        else:
            scores = self._scorer(frames, sequences, blank=0)
        if (scores.shape != (len(paths),) or not np.isfinite(scores).any()
                or np.isnan(scores).any() or np.isposinf(scores).any()):
            raise ValueError("invalid CTC scores or no possible candidate")
        with np.errstate(under="ignore"):
            weights = np.exp(scores - scores.max())
        shares = weights / weights.sum()
        ranked = [TypingCandidate(text, float(score), float(share))
                  for text, score, share in zip(paths, scores, shares, strict=True)]
        return tuple(sorted(ranked, key=lambda candidate: (-candidate.log_likelihood, candidate.text)))
