"""P15-67 section 6. Private, generated evidence only. No file or model access.

Compact sorted ASCII JSON. Roster pairs, Attempt and Row are arrays in their
declared field order, including empty C1 arrays and explicit null draws.
The caller authenticates the latest whole-archive SHA-256 independently,
including the roster, stopping point and reason, plus source, clock, admission
and injected code. The embedded evidence digest binds the report inputs to
those bytes. It is never a substitute for the external pin.
"""

from hashlib import sha256
import json
import re

from . import session_pair, session_partial, session_prefix, session_report


def encode(attempts, *, roster, source_sha256, reason=None):
    """Snapshot all finished attempts in order. Schedule validation is at replay."""
    if (type(source_sha256) is not str or not re.fullmatch("[0-9a-f]{64}", source_sha256)
            or (reason is not None and (type(reason) is not str or reason not in ("cap", "interruption")))
            or type(attempts) not in (list, tuple) or type(roster) not in (list, tuple)):
        raise ValueError("invalid archive inputs")
    roster = tuple(roster)
    session_pair._references(roster)
    items = tuple(session_report._snapshot(a, roster) for a in tuple(attempts))
    for item in items:
        r = item.result
        if r["source_sha256"] != (None if r["arm"] == "R" else source_sha256):
            raise ValueError("attempt source mismatch")
        prior, final = r["prior_loss"], r["final_train_loss"]
        if (not session_prefix._finite(prior) or prior < 0
                or final is not None and (not session_prefix._finite(final) or final < 0)):
            raise ValueError("invalid training loss")
    archive = dict(format="P15-67/v1", source_sha256=source_sha256, reason=reason,
                   roster=roster, attempts=items,
                   evidence_sha256=session_report.evidence_digest(roster, items))
    return json.dumps(archive, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def replay(data, *, expected_sha256, source_sha256, controls, rules):
    """Authenticate before parsing. Return only the existing aggregate report."""
    if (type(data) is not bytes or type(expected_sha256) is not str
            or sha256(data).hexdigest() != expected_sha256):
        raise ValueError("archive pin mismatch")
    try:
        doc = json.loads(data)
        reason = doc["reason"]
        roster = tuple(tuple(pair) for pair in doc["roster"])
        attempts = tuple(
            session_report.Attempt(result, tuple(session_pair.Row(*r) for r in trials),
                                   tuple(session_pair.Row(*r) for r in c1))
            for result, trials, c1 in doc["attempts"]
        )
        # Rebuild the entire typed envelope with the external source. This also
        # rejects duplicate/unknown keys, omitted defaults and stale inner pins.
        if data != encode(attempts, roster=roster, source_sha256=source_sha256, reason=reason):
            raise ValueError
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        raise ValueError("invalid or noncanonical private archive") from None

    args = dict(roster=roster, expected_sha256=doc["evidence_sha256"],
                source_sha256=source_sha256, controls=controls, rules=rules)
    if reason is None:
        return session_report.report(attempts, **args)
    return session_partial.report(attempts, reason=reason, **args)
