"""Generated frame distributions and raw character paths only."""

from __future__ import annotations

import math
import os
from collections import defaultdict
from itertools import groupby, product
from typing import Any
from unittest.mock import patch

import numpy as np
import pytest
from numpy.typing import NDArray

from fidetype.fast_ctc import CTCScorer
from fidetype.lm.beam import IncrementalPrefixBeam
from fidetype.streams.vocab import VOCAB
from fidetype.typing_decoder import TypingCandidate, TypingDecoder

KEYS = ("<blank>", "a", "b", "!", " ", "\b")


def _frames(keys: str, vocab: tuple[str, ...] = VOCAB) -> NDArray[np.float64]:
    labels = [i for key in keys for i in (vocab.index(key), 0)]
    frames = np.full((len(labels), len(vocab)), -np.inf)
    frames[np.arange(len(labels)), labels] = 0.0
    return frames


def test_default_preview_repeats_and_input_ownership() -> None:
    decoder = TypingDecoder()
    assert decoder.preview() == ""
    chunk = _frames("aa ")
    for i, row in enumerate(chunk):
        decoder.push(row[None, :])
        row.fill(np.nan)
        assert decoder.preview() == "aa "[:i // 2 + 1]
    assert decoder.finish() == (TypingCandidate("aa ", 0.0, 1.0),)
    with pytest.raises(RuntimeError):
        decoder.push(chunk)
    with pytest.raises(RuntimeError):
        decoder.preview()
    with pytest.raises(RuntimeError):
        decoder.finish()


def test_empty_then_silent_and_impossible_sequences() -> None:
    decoder = TypingDecoder()
    decoder.push(np.empty((0, len(VOCAB))))
    with pytest.raises(ValueError, match="frame"):
        decoder.finish()
    decoder.push(_frames("a")[1:])
    assert decoder.preview() == ""
    assert decoder.finish(["aa", "", "aa"]) == (
        TypingCandidate("", 0.0, 1.0), TypingCandidate("aa", -math.inf, 0.0)
    )


@pytest.mark.parametrize("count", [404, 1024])
def test_wide_uniform_frame_with_zero_blank_keeps_possible_paths(count: int) -> None:
    vocab = ("<blank>", *(chr(0x1000 + i) for i in range(count)))
    decoder = TypingDecoder(vocab=vocab)
    decoder.push([[-math.inf] + [-math.log(count)] * count])
    assert decoder.preview() in vocab[1:]
    ranked = decoder.finish()
    assert len(ranked) == len({c.text for c in ranked}) == 64
    for c in ranked:
        assert c.text in vocab[1:]
        assert c.log_likelihood == pytest.approx(-math.log(count))
        assert c.share == pytest.approx(1 / 64)


def test_default_vocabulary_keeps_original_pruning_boundary() -> None:
    x = np.full((1, len(VOCAB)), -np.inf)
    x[0, 1:3] = [-6., np.nextafter(-6., -np.inf)]
    x[0, 0] = math.log1p(-np.exp(x[0, 1:3]).sum())
    ordinary = IncrementalPrefixBeam(list(VOCAB), 0, beam=64, n_best=64, prune_topk=None,
                                     align=False, search="vector")
    ordinary.push(x)
    decoder = TypingDecoder()
    decoder.push(x)
    assert [c.text for c in decoder.finish()] == [h.text for h in ordinary.finalize()] == ["", "a"]


def test_exhaustive_ctc_mass_and_exact_ranking() -> None:
    vocab = ("", "a", "b")
    probs = np.array([[.2, .5, .3], [.3, .1, .6], [.6, .3, .1], [.4, .35, .25]])
    mass: defaultdict[str, float] = defaultdict(float)
    for path in product(range(len(vocab)), repeat=len(probs)):
        text = "".join(vocab[i] for i, _ in groupby(path) if i)
        mass[text] += math.prod(probs[t, key] for t, key in enumerate(path))
    decoder = TypingDecoder(vocab=vocab)
    decoder.push(np.log(probs))
    result = decoder.finish()
    assert [c.text for c in result] == sorted(mass, key=lambda text: -mass[text])
    for c in result:
        assert c.log_likelihood == pytest.approx(math.log(mass[c.text]), abs=1e-13)
        assert c.share == pytest.approx(mass[c.text], abs=1e-14)


def test_primary_adds_pruned_path_and_ties_sort_by_raw_text() -> None:
    frames = [[-math.inf, math.log(.5), math.log(.5)]]
    beam_only = TypingDecoder(vocab=("", "b", "a"))
    beam_only.push(frames)
    assert [(c.text, c.share) for c in beam_only.finish()] == [("a", .5), ("b", .5)]
    # The CTC blank is always considered. A low-mass nonblank can be added explicitly.
    decoder = TypingDecoder(vocab=("", "b", "a", "!"))
    decoder.push(np.log([[.001, .499, .499, .001]]))
    assert decoder.preview() == "a"
    ranked = decoder.finish(["b", "!", "a", "!"])
    assert [c.text for c in ranked] == ["a", "b", "", "!"]
    assert [c.share for c in ranked] == pytest.approx([.499, .499, .001, .001])


def _raw_union(scorer: CTCScorer) -> tuple[TypingCandidate, ...]:
    # Two independently streamed ordinary beams. The wider beam supplies
    # extra raw key sequences and overlaps the secondary beam.
    keys = "a!\b b  a"
    x = _frames(keys, KEYS)
    p = np.random.default_rng(812).dirichlet(np.ones(len(KEYS)), size=len(x))
    x = np.log(.82 * np.exp(x) + .18 * p)
    beams = [IncrementalPrefixBeam(list(KEYS), 0, beam=k, n_best=64, prune_topk=None,
                                   search="vector", align=False) for k in (96, 64)]
    decoder = TypingDecoder(scorer, vocab=KEYS)
    for chunk in np.split(x, [1, 4, 9, 12]):
        for beam in beams:
            beam.push(chunk)
        decoder.push(chunk)
        assert decoder.preview() == beams[1].partial(1)[0].text
    primary, secondary = [[h.text for h in beam.finalize()] for beam in beams]
    assert set(primary) - set(secondary) and set(secondary) - set(primary)
    assert set(primary) & set(secondary) and keys in secondary
    texts = list(dict.fromkeys(primary + secondary))
    paths = [tuple(KEYS.index(k) for k in text) for text in texts]
    with CTCScorer() as reference:
        scores = reference(x, paths, blank=0)
    order = sorted(range(len(texts)), key=lambda i: (-scores[i], texts[i]))
    weights = np.exp(scores - scores.max())
    with patch("fidetype.lm.beam._nbest_marginals", side_effect=AssertionError("unexpected marginal")):
        ranked = decoder.finish(primary + primary[:3])
    assert ranked[0].text == keys
    assert [c.text for c in ranked] == [texts[i] for i in order]
    np.testing.assert_allclose([c.log_likelihood for c in ranked], scores[order], rtol=0, atol=1e-8)
    np.testing.assert_allclose([c.share for c in ranked], weights[order] / weights.sum(), rtol=1e-8, atol=1e-14)
    assert math.fsum(c.share for c in ranked) == pytest.approx(1.)
    return ranked


def test_raw_union_and_borrowed_scorer_lifetime() -> None:
    with CTCScorer() as scorer:
        assert _raw_union(scorer) == _raw_union(scorer)
    closed = TypingDecoder(scorer)
    closed.push(_frames("a"))
    with pytest.raises(RuntimeError, match="closed"):
        closed.finish()
    with pytest.raises(RuntimeError, match="finished"):
        closed.finish()


def test_native_raw_union() -> None:
    compiler = os.environ.get("FIDETYPE_TEST_COMPILER")
    if not compiler:
        pytest.skip("set FIDETYPE_TEST_COMPILER to exercise the local native build")
    with CTCScorer.compile(compiler=compiler) as scorer:
        assert scorer.backend == "native"
        _raw_union(scorer)


@pytest.mark.parametrize("width", [1, 3, 4, 11])
def test_chunking_and_preview_do_not_change_final_scores(width: int) -> None:
    x = np.log(np.random.default_rng(123).dirichlet(np.ones(len(VOCAB)), size=15)).astype("f4")
    whole, chunked = TypingDecoder(), TypingDecoder()
    whole.push(x)
    for start in range(0, len(x), width):
        chunked.push(x[start:start + width])
        assert chunked.preview() == chunked.preview()
    assert whole.finish(["ab", ""]) == chunked.finish(["", "ab", "ab"])


@pytest.mark.parametrize("vocab", [None, "abc", (), ("",), ("", ""), ("", "aa"), ("", "a", "a"),
                                   ("a", "a"), (None, "a"), ("", 1)])
def test_invalid_vocabulary(vocab: Any) -> None:
    with pytest.raises((ValueError, TypeError)):
        TypingDecoder(vocab=vocab)


@pytest.mark.parametrize("bad", [np.zeros(2), np.zeros((1, 3)), np.zeros((1, 1, 2)), np.zeros((1, 2)),
                                [[0, np.nan]], [[np.inf, -np.inf]], [[-np.inf, -np.inf]], [[0j, 0j]],
                                [["0", "-inf"]], [[True, False]], [[0, -np.inf], [-1, -1]]])
def test_invalid_frames_leave_search_intact(bad: Any) -> None:
    decoder = TypingDecoder(vocab=("", "a"))
    decoder.push([[-np.inf, 0.]])
    with pytest.raises((TypeError, ValueError)):
        decoder.push(bad)
    decoder.push([[-np.inf, 0.]])
    assert decoder.finish() == (TypingCandidate("a", 0.0, 1.0),)


@pytest.mark.parametrize("bad", ["ab", None, [None], ["a", "!"], ["A"]])
def test_primary_validation_before_finalization(bad: Any) -> None:
    decoder = TypingDecoder()
    decoder.push(_frames("a"))
    with pytest.raises((ValueError, TypeError)):
        decoder.finish(bad)
    assert decoder.finish()[0].text == "a"
