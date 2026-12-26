"""Generated private bytes stay in memory. Only tests mint synthetic pins."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.f3_outcomes import session_archive as archive, session_partial, session_report  # noqa: E402
from tools.f3_outcomes.test_session_report import ROSTER, SOURCE, Row, controls, rules, study  # noqa: E402


def encode(attempts, reason=None):
    return archive.encode(attempts, roster=ROSTER, source_sha256=SOURCE, reason=reason)


def replay(data, *, pin=None, source=SOURCE):
    return archive.replay(data, expected_sha256=sha256(data).hexdigest() if pin is None else pin,
                          source_sha256=source, controls=controls, rules=rules)


def canonical(doc):
    return json.dumps(doc, sort_keys=True, separators=(",", ":")).encode("ascii")


def repack(doc):
    # Simulate a changed record with a fresh inner checksum.
    doc["evidence_sha256"] = session_report.evidence_digest(doc["roster"], doc["attempts"])
    return canonical(doc)


def direct(attempts, reason):
    kwargs = dict(roster=ROSTER, source_sha256=SOURCE, controls=controls, rules=rules,
                  expected_sha256=session_report.evidence_digest(ROSTER, attempts))
    if reason is None:
        return session_report.report(attempts, **kwargs)
    return session_partial.report(attempts, reason=reason, **kwargs)


def test_complete_round_trip_and_private_snapshot():
    attempts = study()
    expected = direct(attempts, None)
    data = encode(attempts)
    assert type(data) is bytes and data == canonical(json.loads(data))
    assert data == encode(tuple(attempts))
    attempts[0].result["sessions"].clear()
    attempts.clear()
    out = replay(data)
    assert out == expected
    assert out["counts"]["retries"] == 3 and out["counts"]["extras"] == 30
    assert out["counts"]["flagged"] == 1 and out["counts"]["c1_applicable"] == 30
    public = json.dumps(out, allow_nan=False)
    for private in ("uid", "edits", "sessions", "910000", "session-emg/", "evidence_sha256"):
        assert private not in public


@pytest.mark.parametrize("cut,reason", [(0, "cap"), (2, "interruption"), (7, "cap"), (42, "interruption")])
def test_incomplete_round_trip(cut, reason):
    attempts = study()[:cut]
    out = replay(encode(attempts, reason))
    assert out == direct(attempts, reason)
    assert out["status"] == "incomplete" and out["reason"] == reason
    if cut == 2:
        assert out["pending"]["attempt"] == 1
    if cut == 7:
        assert out["pending"]["j"] == 2


def test_pin_precedes_parse_and_covers_changed_relation():
    data = encode(study()[:2], "cap")
    pin = sha256(data).hexdigest()
    doc = json.loads(data)
    rows = doc["attempts"][0][1]
    rows[0][6] += 1
    rows[1][6] -= 1  # same pooled CER, different pairing evidence
    with pytest.raises(ValueError):
        replay(canonical(doc))  # stale declared evidence digest
    for changed in (b"malformed", repack(doc), data.replace(b'"cap"', b'"interruption"')):
        with pytest.raises(ValueError, match="archive pin"):
            replay(changed, pin=pin)


@pytest.mark.parametrize("reason", [None, False, "done", "other"])
def test_false_completion_and_invalid_reason(reason):
    doc = json.loads(encode(study()[:2], "cap"))
    with pytest.raises(ValueError):
        replay(canonical(dict(doc, reason=reason)))


def test_complete_cannot_be_called_partial():
    with pytest.raises(ValueError, match="complete replay"):
        replay(encode(study(), "cap"))


def test_source_checked_even_without_transfer_rows():
    for cut in (0, 1, 2):
        with pytest.raises(ValueError):
            replay(encode(study()[:cut], "interruption"), source="b"*64)
    with pytest.raises(ValueError):
        archive.encode([], roster=ROSTER, source_sha256="short", reason="cap")


def test_canonical_only_even_under_matching_outer_pin():
    data = encode(study()[:1], "cap")
    doc = json.loads(data)
    for bad in (b"", b"null", b"[]", b"{}", b"\\xff", b"\\xef\\xbb\\xbf" + data, data + b"\\n",
                data.replace(b'"cap"', b'"ca\\u0070"'), b'{"reason":"cap",' + data[1:],
                data.replace(b'"arm":"R"', b'"arm":"R","arm":"R"'),
                canonical(dict(doc, format="v2")), canonical(dict(doc, extra=True)),
                data.replace(b'"prior_loss":3.0', b'"prior_loss":NaN'),
                data.replace(b'"prior_loss":3.0', b'"prior_loss":1e999')):
        with pytest.raises(ValueError):
            replay(bad)
    with pytest.raises(ValueError):
        replay(bytearray(data))


@pytest.mark.parametrize("i,field,value", [
    (0, "extra", True), (2, "source_sha256", "b"*64), (1, "steps", 799),
    (2, "prior_loss", 4.), (1, "trained", True), (0, "final_train_loss", -1.),
    (0, "test_cer_final", 0.61), (1, "c1_shuffled_cer", 0.84), (4, "test_cer_final", 0.96),
])
def test_result_drift_even_with_both_checksums_recomputed(i, field, value):
    doc = json.loads(encode(study()[:8], "cap"))
    doc["attempts"][i][0][field] = value
    with pytest.raises(ValueError):
        replay(repack(doc))


@pytest.mark.parametrize("i,group,field,value", [
    (0, 1, "ref", 101), (0, 1, "uid", 0), (0, 1, "index", False), (0, 1, "edits", 61),
    (2, 1, "attempt", 0), (6, 1, "draw", 0), (1, 2, "control", "normal"),
    (1, 2, "edits", 86), (4, 1, "edits", 98),
])
def test_trial_drift_even_with_both_checksums_recomputed(i, group, field, value):
    doc = json.loads(encode(study()[:8], "cap"))
    row = doc["attempts"][i][group][0]
    row[Row._fields.index(field)] = value
    with pytest.raises(ValueError):
        replay(repack(doc))


@pytest.mark.parametrize("issue", [
    "roster", "duplicate", "retry", "missing_draw", "reorder", "missing_field",
    "c1_missing", "c2_extra", "row_short", "row_long",
])
def test_wrong_structure_or_order(issue):
    doc = json.loads(encode(study()[:8], "cap"))
    a = doc["attempts"]
    if issue == "roster":
        doc["roster"].reverse()
    elif issue == "duplicate":
        a.insert(1, a[0])
    elif issue == "retry":
        a.pop(1)
    elif issue == "missing_draw":
        a.pop(6)
    elif issue == "reorder":
        a[0], a[1] = a[1], a[0]
    elif issue == "missing_field":
        del a[0][0]["arm"]
    elif issue == "c1_missing":
        a[1][2].clear()
    elif issue == "c2_extra":
        a[4][2] = a[0][2]
    elif issue == "row_short":
        a[0][1][0].pop()
    elif issue == "row_long":
        a[0][1][0].append(None)
    with pytest.raises(ValueError):
        replay(repack(doc))
