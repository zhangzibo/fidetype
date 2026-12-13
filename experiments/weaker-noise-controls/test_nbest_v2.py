"""Synthetic in-memory adapter checks, including the normal decoder entry."""

import hashlib
from pathlib import Path
from types import MappingProxyType

import numpy as np
import pytest

from nbest_v2 import prepare_nbest_caches
from test_decoder_v2 import A0, make, signal


KEY = bytes(20)


def candidate(text="a", **kwargs):
    return {"text": text, "score": 1., **kwargs}


def test_decoder_uses_historical_keys_layers_and_empty_hits(make):
    build, decoder, _ = make
    frames = [np.asfortranarray(np.roll(signal(), i, axis=1), dtype=np.float64)
              for i in range(5)]
    keys = [hashlib.sha1(x.astype("f4").tobytes(order="C")).digest() for x in frames]
    p5 = {keys[0]: [candidate("a")], keys[1]: [candidate("b")]}
    p6 = {keys[0]: [candidate("c")], keys[3]: []}
    previous = {k: [candidate("d")] for k in keys[:4]}
    pipe = build(**prepare_nbest_caches(p5, p6_cache=p6, previous=previous))
    assert [pipe.run(A0, x) for x in frames[:4]] == [
        [candidate("c")], [candidate("b")], [candidate("d")], []]
    assert decoder.streams == []
    first = pipe.run(A0, frames[4])
    assert first and pipe.run(A0, frames[4]) == first
    assert len(decoder.streams) == 1


@pytest.mark.parametrize("texts", [
    ["private-marker  b"], ["private-marker\tb"], [" "],
    ["private-marker", " private-marker "],
])
def test_rejects_noncanonical_text_without_echo(texts):
    with pytest.raises(ValueError) as error:
        prepare_nbest_caches({KEY: [candidate(text) for text in texts]})
    assert str(error.value) == "expected canonical candidate whitespace"


def test_canonical_empty_and_single_spaces_round_trip():
    rows = [candidate(""), candidate("a b")]
    assert prepare_nbest_caches({KEY: rows})["p5_cache"][KEY] == rows


def test_detached_values_preserve_ties_and_optional_fields():
    first = candidate("b", logp_acoustic=-3, logp_lm=0, char_confidences=[0.75])
    second = candidate("", char_confidences=[])
    source = {KEY: [first, second]}
    kwargs = prepare_nbest_caches(MappingProxyType(source))
    first["char_confidences"].clear()
    source.clear()
    assert kwargs == {"p5_cache": {KEY: [
        candidate("b", logp_acoustic=-3., logp_lm=0., char_confidences=[0.75]), second]},
        "p6_cache": None, "previous": None}


@pytest.mark.parametrize("source", [
    None, Path("private-marker"), b"private-marker", [], {KEY.hex(): []},
    {KEY.hex().encode(): []}, {KEY[:-1]: []}, {KEY: None}, {KEY: {}},
    {KEY: ["private-marker"]}, {KEY: [{}]}, {KEY: [{"score": 1}]},
    {KEY: [candidate(None)]}, {KEY: [candidate(**{"private-marker": True})]},
    {KEY: [candidate(score=True)]}, {KEY: [candidate(score="private-marker")]},
    {KEY: [candidate(score=float("nan"))]}, {KEY: [candidate(score=float("-inf"))]},
    {KEY: [candidate(score=10**400)]}, {KEY: [candidate(logp_lm=0.1)]},
    {KEY: [candidate(logp_acoustic=float("inf"))]}, {KEY: [candidate(char_confidences="1")]},
    {KEY: [candidate(char_confidences=[0, 1])]}, {KEY: [candidate(char_confidences=[-0.1])]},
    {KEY: [candidate(char_confidences=[1.1])]}, {KEY: [candidate(), candidate()]},
    {KEY: [candidate(score=0), candidate("b")]},
])
def test_rejects_invalid_input_without_echo(source):
    with pytest.raises(ValueError) as error:
        prepare_nbest_caches(source)
    assert "private-marker" not in str(error.value)


@pytest.mark.parametrize("layer", ["p5_cache", "p6_cache", "previous"])
def test_validates_even_shadowed_rows(layer):
    kwargs = {name: {KEY: []} for name in ("p5_cache", "p6_cache", "previous")}
    kwargs[layer] = {KEY: [{"text": "private-marker"}]}
    with pytest.raises(ValueError, match="record fields"):
        prepare_nbest_caches(**kwargs)
