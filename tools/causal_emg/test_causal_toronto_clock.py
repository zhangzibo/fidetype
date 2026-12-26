"""Generated text and counts only. No recordings or sidecars are opened."""
from decimal import localcontext
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.causal_emg import toronto, toronto_clock as clock, toronto_eval  # noqa: E402


SESSION = "P1/T2"
A, B = "A_350101_000000", "B_350101_000001"
MANIFEST = ((A, 2000), (B, 2000))
HEADER = "Filename,Lag,Error\n"
LAGS = HEADER + f"{B},-2e-2,0.03\n{A},-0.020000,0.02\n"


def press(stamp, raw="Key.space"):
    return f" 2035-01-01 00:00:{stamp} - {raw}\n"


LOG = (press("00,020") + press("00,090") + press("00,120", "'Z'") + press("01,019", "'a'")
       + press("01,020", "'b'") + press("01,600", "'b'"))


def align(manifest=MANIFEST, log=LOG, lags=LAGS):
    pin = clock.session_digest(SESSION, manifest, log, lags)
    return clock.align(SESSION, manifest, log, lags, expected_sha256=pin)


def test_half_open_join_sdk_preamble_literal_labels_and_independent_event_pins():
    prefix = "Python 3.10.6 (tags/v3.10.6)\n= RESTART: KeyloggerV2.py\n"
    result = align(log=(prefix + LOG).replace("\n", "\r\n"), lags=LAGS.replace("\n", "\r\n"))
    assert tuple(result) == (A, B)
    expected = ((0, " "), (70000, " "), (100000, "z"), (999000, "a"))
    assert result[A] == expected and result[B] == ((0, "b"), (580000, "b"))
    assert toronto.labels(result[A], 2000) == (27, 27, 26, 1)
    key = toronto_eval.Key("a" * 16, "b" * 12, "c" * 16)
    assert toronto_eval.events_digest(key, 2000, result[A]) == toronto_eval.events_digest(key, 2000, expected)


def test_positive_lag_across_midnight_no_wall_clock_rounding():
    log = "2034-12-31 23:59:59,999 - 'a'\n" + press("00,018")
    with localcontext() as ctx:
        ctx.prec = 2
        got = align(((A, 40 * 2),), log, HEADER + f"{A},0.001001,0\n")
    assert got[A] == ((1, "a"), (19001, " "))


def test_original_sample_count_and_microsecond_suffix_boundary():
    manifest = ((A, 81),)
    log = press("00,040")
    assert align(manifest, log, HEADER + f"{A},-1e-6,0\n")[A] == ((39999, " "),)
    with pytest.raises(ValueError, match="suffix"):
        align(manifest, log, HEADER + f"{A},0,0\n")


@pytest.mark.parametrize("lags", [
    "", HEADER, HEADER + f"{A},0,0\n", LAGS + f"{A},0,0\n", LAGS + "C_350101_000002,0,0\n",
    LAGS.replace(B, B + ".rhd"), LAGS.replace("Lag", "Time"), LAGS.replace("Error", "Lag"),
    LAGS.replace("0.03", ""), LAGS.replace("0.03", "-1"), LAGS.replace("0.03", "inf"),
    LAGS.replace("0.03", "0,0"), LAGS.replace("0.03", '"0'), LAGS.replace("-2e-2", "NaN"),
    LAGS.replace("-2e-2", '"-2\ne-2"'), LAGS.replace(B, '"B_350101_\n000001"'),
    LAGS.replace("-2e-2", "-0.020000000000000000000000000000001"),
    LAGS.replace("-2e-2", "-0.019999"),  # overlap by one microsecond, no press in the overlap
])
def test_missing_ambiguous_or_imprecise_alignment(lags):
    with pytest.raises(ValueError):
        align(lags=lags)


@pytest.mark.parametrize("log", [
    "", "\n" + LOG, "unrecognized header\n" + LOG, LOG.replace("2035", "2036", 1),
    LOG.replace("01-01", "02-30"), LOG.replace(",020", ",02"), LOG.replace("'Z'", "Key.enter"),
    LOG.replace("'Z'", "'1'"), LOG.replace("'Z'", "'\u212a'"), LOG.replace("'Z'", "'a' extra"),
    LOG.replace("00,090", "00,020"), LOG.replace("00,090", "00,019"),
    press("00,019") + LOG, LOG + press("02,020"), LOG + press("02,021"),
    press("01,020"),  # no target for the first recording
])
def test_no_skipping_sorting_or_repair(log):
    with pytest.raises(ValueError):
        align(log=log)


@pytest.mark.parametrize("manifest", [
    (), MANIFEST[::-1], MANIFEST + (MANIFEST[0],), ((A, True), (B, 2000)),
    ((A, 2000.), (B, 2000)), ((A, 0), (B, 2000)), ((A, 1920), (B, 2000)),
])
def test_bad_roster_or_unexplained_gap(manifest):
    with pytest.raises(ValueError):
        align(manifest)


def test_no_inferred_targets_or_impossible_ctc():
    with pytest.raises(ValueError, match="impossible"):
        align(((A, 80),), press("00,000") + press("00,010"), HEADER + f"{A},0,0\n")


def test_independent_pin_before_parsing(monkeypatch):
    pin = clock.session_digest(SESSION, MANIFEST, LOG, LAGS)
    monkeypatch.setattr(clock, "_lags", lambda _: pytest.fail("read unverified session"))
    for args in (("P2/T2", MANIFEST, LOG, LAGS), (SESSION, ((A, 2000), (B, 2001)), LOG, LAGS),
                 (SESSION, MANIFEST, LOG.replace("'Z'", "'q'"), LAGS),
                 (SESSION, MANIFEST, LOG, LAGS.replace("0.03", "0.04")),
                 (SESSION, MANIFEST, LOG.replace("\n", "\r\n"), LAGS)):
        with pytest.raises(ValueError, match="unverified"):
            clock.align(*args, expected_sha256=pin)
    for missing in ("", None, "0" * 64):
        with pytest.raises(ValueError, match="unverified"):
            clock.align(SESSION, MANIFEST, LOG, LAGS, expected_sha256=missing)
