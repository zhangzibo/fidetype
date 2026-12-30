"""Synthetic metadata only. No KT files, inference or training."""

from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.e1_c2 import kt_labels as k  # noqa: E402


ORIGIN = 1_700_000_000_000_000


def session(*events, n=164):
    return k.Session("a" * 64, "train", "typed-key-down", 2000, ORIGIN, n,
                     tuple((ORIGIN + us, char) for us, char in events))


def mapped(s):
    # Self-pins only in synthetic tests to probe validation behind a matching digest.
    return k.labels(s, expected_sha256=k.digest(s))


def test_full_typed_alphabet_including_chars_outside_sdk_classes():
    chars = tuple(map(chr, range(32, 127))) + ("\x08", "\r")
    s = session(*((i * 10_000, ch) for i, ch in enumerate(chars)), n=2000)
    assert k.VOCAB == ("<blank>", *chars[:-2], "⌫", "⏎")
    assert mapped(s).key_tok == tuple(range(1, 98))


def test_exact_sample_bins_and_first_causal_end_for_every_index():
    n = 165
    ends = range(64, n + 1, 20)
    for i in range(n):
        for us in (i * 500, i * 500 + 499):
            out = mapped(session((us, "a"), n=n))
            assert out.n_frames == len(ends)
            assert out.key_frame == (next(j for j, end in enumerate(ends) if i <= end),)


def test_unjittered_half_open_windows_preserve_order_edits_and_silence():
    s = session((0, "A"), (32499, "a"), (32500, "\x08"), (42500, " "), (52500, "\r"))
    out = mapped(s)
    assert out.key_frame == (0, 0, 1, 2, 3)
    assert out.window(0, 5) == (34, 66, 96, 1, 97)
    assert out.window(1, 3) == (96, 1)
    assert out.window(4, 6) == ()


def test_ctc_repeats_at_session_and_window_boundaries():
    s = session((0, "a"), (32500, "a"), n=104)
    out = mapped(s)
    assert out.window(0, 3) == (66, 66)
    assert out.window(1, 2) == (66,)
    with pytest.raises(ValueError, match="CTC"):
        out.window(0, 2)
    with pytest.raises(ValueError, match="CTC"):
        mapped(replace(s, n_samples=103))
    with pytest.raises(ValueError, match="CTC"):
        mapped(session((0, "A"), (500, "a"), n=64))


@pytest.mark.parametrize("bad", ["", "KeyA", "Space", "Shift", "Key.space", "Backspace", "Enter",
                                 "<blank>", "⌫", "⏎", "\x7f", "\t", "\n", "\r\n", "é", None, 0])
def test_no_codes_display_symbols_or_guessed_aliases(bad):
    with pytest.raises(ValueError, match="unsupported"):
        mapped(session((500, "a"), (32500, bad)))


@pytest.mark.parametrize("events", [
    (), ((-1, "a"),), ((82000, "a"),), ((500, "a"), (999, "b")),
    ((500, "a"), (500, "a")), ((500, "a"), (0, "b")), ((1.0, "a"),),
])
def test_invalid_time_or_missing_evidence(events):
    with pytest.raises(ValueError):
        mapped(session(*events))


def test_no_clipping_to_last_complete_frame():
    assert mapped(session((32499, "a"), n=66)).key_frame == (0,)
    with pytest.raises(ValueError, match="uncovered"):
        mapped(session((32500, "a"), n=66))


@pytest.mark.parametrize("change", [
    dict(source_sha256=""), dict(role="test"), dict(semantics="press"),
    dict(semantics="key-up"), dict(semantics="code"), dict(rate_hz=2000.0),
    dict(rate_hz=100), dict(n_samples=63), dict(origin_us=False),
    dict(events=((True, "a"),)), dict(events=((ORIGIN, "b", "down"),)),
    dict(events=([ORIGIN, "a"],)), dict(events=[(ORIGIN, "a")]),
])
def test_reject_even_if_pinned(change):
    with pytest.raises(ValueError):
        mapped(replace(session((0, "a")), **change))


def test_private_pin_binds_ordered_content_clock_and_source():
    s = session((500, "a"), (32500, "A"))
    raw = ('["kt-p11-labels-v1","' + "a" * 64 + '","train","typed-key-down",2000,'
           '1700000000000000,164,[[1700000000000500,"a"],[1700000000032500,"A"]]]')
    pin = sha256(raw.encode("ascii")).hexdigest()
    out = k.labels(s, expected_sha256=pin)
    assert s.source_sha256 not in repr(s) and str(out.key_tok) not in repr(out)
    for change in (dict(source_sha256="b" * 64), dict(n_samples=165), dict(origin_us=ORIGIN + 1),
                   dict(events=s.events[:1]), dict(events=session((500, "A"), (32500, "a")).events)):
        with pytest.raises(ValueError, match="mismatch"):
            k.labels(replace(s, **change), expected_sha256=pin)
    for invalid in (None, "", "0" * 64):
        with pytest.raises(ValueError):
            k.labels(s, expected_sha256=invalid)


@pytest.mark.parametrize("bounds", [(-1, 0), (True, 2), (1, 1), (2, 1), (0, 7), (0, 2.0)])
def test_bad_window(bounds):
    with pytest.raises(ValueError):
        mapped(session((0, "a"))).window(*bounds)
