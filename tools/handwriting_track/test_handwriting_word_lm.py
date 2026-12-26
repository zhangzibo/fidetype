"""Generated cases only. No corpus, recorded frames or guard state."""
from itertools import islice, product
import math
from pathlib import Path
import string
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.handwriting_track.word_lm import VOCAB, counts, decoder, greedy  # noqa: E402

BLANK = "<blank>"


def frames(*rows):
    x = np.full((len(rows), 98), -80.0)
    for i, row in enumerate(rows):
        weights = {row: 1} if isinstance(row, str) else row
        for c, weight in weights.items():
            x[i, VOCAB.index(c)] = math.log(weight)
    return x - np.log(np.exp(x).sum(axis=1, keepdims=True))


def test_e1_columns_and_historical_tsv_rules():
    assert VOCAB == (BLANK, *(chr(i) for i in range(32, 127)), "⌫", "⏎")
    lines = ["1\txyz\tZ a  A Z\textra\n", "short\tline\n", "2\ten\tALL, it's Z.?\n",
             "3\ten\ta #\n", "4\ten\ta~\n", "5\ten\ta>\n", "6\ten\ta 1\n", "7\ten\ta!\n"]
    assert list(counts(iter(lines)).items()) == [("z", 2), ("a", 2), ("all,", 1), ("it's", 1), ("z.?", 1)]
    assert counts([]) == {}
    with pytest.raises(TypeError):
        counts([b"not text"])


def test_parser_cutoff_first_seen_and_production_denominator():
    tokens = ("".join(t) for t in islice(product(string.ascii_lowercase[::-1], repeat=4), 50_001))
    words = counts(f"i\ten\t{t}\n" for t in tokens)
    assert len(words) == 50_000
    assert next(iter(words)) == "zzzz"
    assert decoder(words)(frames("z")) == [("z", pytest.approx(0.4 * math.log(2 / 100_002)))]


def test_collapse_repeats_before_removing_blank_and_keep_punctuation():
    lp = frames(" ", "a", "a", BLANK, "a", "#", " ", BLANK, " ", "B", "?", " ", " ")
    assert greedy(lp) == "aa# B?"
    assert decoder({"cat": 5})(lp) == [("aa# B?", pytest.approx(0.8 * math.log(2 / 8)))]
    assert greedy(frames("⌫", "⏎", "~", ">")) == "⌫⏎~>"


@pytest.mark.parametrize("symbols", [(BLANK,), (" ", BLANK, " "), ({BLANK: 1, "a": 1},)])
def test_no_words(symbols):
    lp = frames(*symbols)
    assert greedy(lp) == ""
    assert decoder({"x": 1})(lp) == []


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_first_peak_of_run_including_odd_frames(dtype):
    lp = frames({"k": 5, "x": 4, "y": 1}, {"k": 6, "m": 3, "n": 1},
                {"k": 6, "x": 3, "y": 1}).astype(dtype)
    lp.flags.writeable = False
    decode = decoder({"x": 1, "y": 1, "m": 1, "n": 1})
    got = decode(lp)
    assert [t for t, _ in got] == ["k", "m", "n"]
    assert [s for _, s in got] == pytest.approx([math.log(p) + .4 * math.log(.2) for p in (.6, .3, .1)])


def test_alternatives_skip_blank_and_space_before_dictionary_filter():
    lp = frames({"d": 10, BLANK: 9, " ": 8, "c": 4, "b": 4, "a": 4})
    # Only a and b win alternative slots. An unknown a cannot promote c.
    got = decoder({"b": 2, "c": 1000})(lp)
    assert [t for t, _ in got] == ["d", "b"]


def test_prior_can_reverse_order_and_is_frozen():
    words = {"cat": 99, "car": 1}
    decode = decoder(words)
    words["cat"] = 1
    lp = frames("c", "a", {"r": 3, "t": 2})
    assert greedy(lp) == "car"
    assert decode(lp) == [("cat", pytest.approx(math.log(.4) + .4 * math.log(100 / 104))),
                          ("car", pytest.approx(math.log(.6) + .4 * math.log(2 / 104)))]


def test_single_substitution_and_no_space_score():
    row = {"b": 1, "a": 1}
    lp = frames(row, BLANK, row, {" ": 3, "c": 2}, "z")
    assert greedy(lp) == "aa z"
    got = decoder({"ab": 1, "ba": 1, "bb": 100})(lp)
    assert [t for t, _ in got] == ["aa z", "ab z", "ba z"]
    expected = 2 * math.log(.5) + .8 * math.log(2 / 107)
    assert all(s == pytest.approx(expected) for _, s in got)


def test_ten_distinct_best_sentences_with_lexical_ties():
    row = {"c": 1, "b": 1, "a": 1}
    lp = frames(row, " ", row, " ", row, " ", row)
    got = decoder({"a": 1, "b": 1, "c": 1})(lp)
    assert [t for t, _ in got] == [" ".join(p) for p in list(product("abc", repeat=4))[:10]]


@pytest.mark.parametrize("words", [{}, {"a": 0}, {"a": -1}, {"a": True}, {"a": 1.5},
                                   {"": 1}, {"a b": 1}, {"#": 1}, {1: 1}])
def test_bad_counts(words):
    with pytest.raises(ValueError):
        decoder(words)


@pytest.mark.parametrize("read", [greedy, decoder({"a": 1})])
def test_bad_frames(read):
    x = frames("a")
    for bad in (x[0], x[None], x[:0], x[:, :-1], x.astype(int), x.astype(complex),
                x.astype(bool), x + .1, np.zeros_like(x), np.exp(x)):
        with pytest.raises(ValueError):
            read(bad)
    for value in (np.nan, np.inf, -np.inf):
        corrupted = x.copy()
        corrupted[0, -1] = value
        with pytest.raises(ValueError):
            read(corrupted)


def test_four_identical_positions_match_exhaustive_cutoff():
    filler = islice(map("".join, product(string.ascii_lowercase, repeat=4)), 49_998)
    words = dict.fromkeys(filler, 1)
    words.update(a=1, b=1)
    row = {"a": 13, "b": 10}
    lp = frames(row, " ", row, " ", row, " ", row)
    prior = 0.4 * math.log(2 / 100_002)
    expected = []
    for spelling in product("ab", repeat=4):
        peaks = [float(lp[0, VOCAB.index(c)]) for c in spelling]
        expected.append((" ".join(spelling), math.fsum(peaks + [prior] * 4)))
    expected.sort(key=lambda item: (-item[1], item[0]))
    assert expected[9][1] == expected[10][1]
    assert decoder(words)(lp) == expected[:10]


def test_prune_only_after_combining_with_prefix():
    # Eleven choices. The greedy word wins locally, but the prefix makes
    # all eleven scores round to the same value, so it loses lexically.
    prefix = [{"x": 1, "y": 1, "z": 1}, BLANK] * 256
    suffix = [{"z": 1 + 1e-14, "a": 1, "b": 1}, BLANK] * 5
    words = {"z" * i + c + "z" * (4 - i): 1 for i in range(5) for c in "ab"}
    words["zzzzz"] = 1
    got = decoder(words)(frames(*prefix, " ", *suffix))
    assert len({score for _, score in got}) == 1
    assert [text.split()[1] for text, _ in got] == sorted(words)[:10]


@pytest.mark.parametrize("read", [greedy, decoder({"a": 1})])
def test_masked_peak_is_not_read(read):
    lp = np.ma.array(frames("a"), mask=False)
    lp[0, VOCAB.index("a")] = np.ma.masked
    with pytest.raises(ValueError):
        read(lp)


def test_overflow_from_finite_alternatives_stops_decode():
    lp = np.full((3, len(VOCAB)), -1.5e308)
    lp[1, VOCAB.index(" ")] = 0
    lp[::2, VOCAB.index("a")] = 0
    lp[::2, VOCAB.index("b")] = -1e308
    read = decoder({"b": 1})
    assert greedy(lp) == "a a"
    assert read(lp[:1])[1] == ("b", -1e308)
    with pytest.raises(ValueError):
        read(lp)
