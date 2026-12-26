"""Private, in-memory Toronto truth preparation on generated sessions only.

An independent verifier must pin the original session identity, complete sidecar
strings (preserve line endings) and chronological SDK stems with full observed
sample counts. Verify source bytes, split, 2 kHz counters and sample-zero
alignment separately. The second-resolution filename and the undocumented
Error units cannot prove that start minus Lag is the first ADC sample. No
counter correction, historical press filtering or residual cutoff is inferred.

Resolve every unexplained event upstream. Never trim a session to one role.
Day two mixes roles, so keep this join with the independent verifier and
release only approved test tuples after all hypotheses are sealed. Bind each
tuple via toronto_eval.events_digest using its observed SDK key and full N.
"""

import csv
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import StringIO
import json
import re

from fidetype.adapters import toronto_semg as sdk

from . import toronto

Manifest = tuple[tuple[str, int], ...]
_US = timedelta(microseconds=1)
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_PRESS = re.compile(r"[ \t]*(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3}) - ('[A-Za-z]'|Key\.space)[ \t]*",
                    re.ASCII)


def session_digest(session: str, manifest: Manifest, keylog: str, lags: str) -> str:
    """Commit to a single SDK participant/session and both exact sidecars."""
    fields = ("toronto-clock-v1", session, manifest, keylog, lags)
    return sha256(json.dumps(fields, separators=(",", ":")).encode("ascii")).hexdigest()


def _lines(text):
    lines = text.replace("\r\n", "\n").removesuffix("\n").split("\n")
    if any(not line or not line.replace("\t", " ").isprintable() for line in lines):
        raise ValueError("invalid sidecar line")
    return lines


def _lags(text):
    # Preserve embedded newlines so a quoted field cannot splice two rows.
    rows = csv.reader(StringIO("\n".join(_lines(text))), strict=True)
    if next(rows) != ["Filename", "Lag", "Error"]:
        raise ValueError("invalid lag header")
    result = {}
    for row in rows:
        if len(row) != 3 or not all(_NUMBER.fullmatch(v) for v in row[1:]):
            raise ValueError("invalid lag row")
        stem, seconds, error = row
        lag, residual = Decimal(seconds), Decimal(error)
        if stem in result or not lag.is_finite() or not residual.is_finite() or residual < 0:
            raise ValueError("duplicate lag or invalid residual")
        # Limit to representable wall-clock differences before expanding exponents.
        if lag and not -6 <= lag.adjusted() <= 11:
            raise ValueError("unrepresentable lag")
        num, den = lag.as_integer_ratio() if lag else (0, 1)
        us, fraction = divmod(num * 1_000_000, den)
        if fraction:
            raise ValueError("sub-microsecond lag")
        result[stem] = us
    return result


def _time_us(dt):
    return (dt - datetime.min) // _US


def _presses(text):
    lines = _lines(text)
    # Only the two-line interpreter preamble in the SDK fixture is optional.
    if (len(lines) >= 2 and re.fullmatch(r"Python (3\.\d+\.\d+) \(tags/v\1\)", lines[0], re.ASCII)
            and re.fullmatch(r"= RESTART: (?:[A-Za-z]:)?(?:[\w .-]*[\\/])*KeyloggerV2\.py", lines[1])):
        lines = lines[2:]
    previous = -1
    for line in lines:
        m = _PRESS.fullmatch(line)
        if not m:
            raise ValueError("unsupported keylog line")
        when = _time_us(datetime.strptime(m[1], "%Y-%m-%d %H:%M:%S,%f"))
        char = sdk.key_label(m[2])
        if when <= previous or char is None:
            raise ValueError("ambiguous press or key order")
        previous = when
        yield when, char


def align(session: str, manifest: Manifest, keylog: str, lags: str, *,
          expected_sha256: str) -> dict[str, tuple[tuple[int, str], ...]]:
    """Join every observed press to exactly one half-open recording interval."""
    if (type(session) is not str or not re.fullmatch(r"P(?:[1-9]|1[0-9])/T[12]", session)
            or type(manifest) is not tuple or not manifest
            or any(type(r) is not tuple or len(r) != 2 or type(r[0]) is not str
                   or type(r[1]) is not int or r[1] <= 0 for r in manifest)
            or type(keylog) is not str or type(lags) is not str
            or type(expected_sha256) is not str
            or session_digest(session, manifest, keylog, lags) != expected_sha256):
        raise ValueError("unverified Toronto session")

    try:
        offsets = _lags(lags)
        spans = []
        previous = -1
        for stem, n in manifest:
            if not re.fullmatch(r"[A-Za-z]_[0-9]{6}_[0-9]{6}", stem) or stem not in offsets:
                raise ValueError
            start = _time_us(sdk.parse_recording_name(stem)[1])
            origin = start - offsets.pop(stem)
            if start <= previous or (spans and origin < spans[-1][1]):
                raise ValueError
            previous = start
            spans.append((origin, origin + n * 500))
        if offsets:
            raise ValueError

        events = {stem: [] for stem, _ in manifest}
        index = 0
        for when, char in _presses(keylog):
            while index < len(spans) and when >= spans[index][1]:
                index += 1
            if index == len(spans) or when < spans[index][0]:
                raise ValueError
            events[manifest[index][0]].append((when - spans[index][0], char))
    except (ValueError, csv.Error, InvalidOperation):
        raise ValueError("invalid or ambiguous Toronto session clock") from None

    result = {stem: tuple(rows) for stem, rows in events.items()}
    for stem, n in manifest:
        toronto.labels(result[stem], n)  # Includes discarded suffix and CTC feasibility.
    return result
