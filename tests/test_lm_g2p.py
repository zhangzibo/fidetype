"""Tests for the grapheme-to-phoneme step (fidetype.lm.g2p). Tiny synthetic lexicons only."""

from __future__ import annotations

import pytest

from fidetype.adapters.b2t25 import phonemes_to_symbols as P
from fidetype.lm.g2p import LetterG2P, WordG2P, number_words, ordinal_words, possessive_suffix


def test_letter_g2p_learns_one_to_many_alignments():
    lex = {"cat": ["kat"], "bat": ["bat"], "tab": ["tab"], "cab": ["kab"], "box": ["boks"], "fox": ["foks"],
           "ox": ["oks"], "bob": ["bob"], "cot": ["kot"], "fob": ["fob"], "tot": ["tot"], "act": ["akt"]}
    m = LetterG2P().fit(lex)
    assert m.n_words == len(lex)
    assert m._viterbi("box", "boks") == ["b", "o", "ks"]   # x -> two phonemes
    assert m.predict("tox") == "toks"
    assert m.predict("bat") == "bat"
    assert m.predict("") == ""


def test_number_words():
    assert number_words("0") == ["zero"]
    assert number_words("17") == ["seventeen"]
    assert number_words("1914") == ["nineteen", "fourteen"]
    assert number_words("1905") == ["nineteen", "oh", "five"]
    assert number_words("2000") == ["two", "thousand"]
    assert number_words("300") == ["three", "hundred"]
    assert number_words("1000045") == ["one", "million", "forty", "five"]
    with pytest.raises(ValueError):
        number_words("12a")


def test_possessive_suffix():
    assert possessive_suffix(P(["K", "AE", "T"])) == P(["S"])
    assert possessive_suffix(P(["D", "AO", "G"])) == P(["Z"])
    assert possessive_suffix(P(["HH", "AO", "R", "S"])) == P(["IH", "Z"])


def test_word_g2p_rules_in_order():
    lex = {"dog": [P(["D", "AO", "G"])], "color": [P(["K", "AH", "L", "ER"])], "fire": [P(["F", "AY", "ER"])],
           "place": [P(["P", "L", "EY", "S"])], "one": [P(["W", "AH", "N"])], "two": [P(["T", "UW"])],
           "boys": [P(["B", "OY", "Z"])]}
    g = WordG2P(lex)
    assert g.pronounce("dog") == (lex["dog"][0], "lexicon")
    assert g.pronounce("dog's") == (lex["dog"][0] + P(["Z"]), "possessive")
    assert g.pronounce("boys'") == (lex["boys"][0], "possessive")
    assert g.pronounce("colour") == (lex["color"][0], "spelling")
    assert g.pronounce("fireplace") == (lex["fire"][0] + lex["place"][0], "compound")
    assert g.pronounce("12") == (None, "none")  # "twelve" is not in this lexicon
    assert g.pronounce("zzz") == (None, "none")  # no letter model
    sym, rules = g.sentence(["dog", "colour"])
    assert sym == lex["dog"][0] + " " + lex["color"][0] and rules == ["lexicon", "spelling"]
    assert g.sentence(["dog", "zzz"])[0] is None


def test_word_g2p_numbers_and_letter_fallback():
    lex = {"one": ["wan"], "two": ["tu"], "cat": ["kat"], "bat": ["bat"], "tab": ["tab"]}
    g = WordG2P(lex, LetterG2P().fit(lex))
    assert g.pronounce("1") == ("wan", "number")
    p, rule = g.pronounce("cab")
    assert rule == "letters" and p == "kab"


def test_ordinal_words():
    assert ordinal_words("4th") == ["fourth"]
    assert ordinal_words("22d") == ["twenty", "second"]
    assert ordinal_words("3rd") == ["third"]
    assert ordinal_words("20th") == ["twentieth"]
    assert ordinal_words("12th") == ["twelfth"]
    with pytest.raises(ValueError):
        ordinal_words("4x")
    g = WordG2P({"fourth": ["fort"]})
    assert g.pronounce("4th") == ("fort", "number")
