"""Generated archive round trips only. No writes or model dependencies."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.f3_outcomes import session_archive as archive, session_summary as summary  # noqa: E402
from tools.f3_outcomes.test_session_report import ROSTER, SOURCE, controls, rules, study  # noqa: E402


def render(attempts, reason=None):
    data = archive.encode(attempts, roster=ROSTER, source_sha256=SOURCE, reason=reason)
    pin = sha256(data).hexdigest()
    args = dict(expected_sha256=pin, source_sha256=SOURCE, controls=controls, rules=rules)
    replay = archive.replay
    expected = {}

    def observe(*a, **kw):
        report = replay(*a, **kw)
        expected.update(json.loads(json.dumps(report)))
        return report

    with patch.object(archive, "replay", side_effect=observe) as checked:
        raw, md = summary.render(data, **args)
        checked.assert_called_once_with(data, **args)
    doc = json.loads(raw)
    assert "plan §4](plan.md#4-target-fits-and-controls)" in md
    assert f"Initial C2 draws {doc['counts']['first_draws']}" in md
    for k in expected.keys() - {"pending", "unfinished"}:
        assert doc[k] == expected[k]
    assert doc["generated_only"] is True
    assert len(doc["cells"]) == 6 and len(doc["controls"]) == 9
    assert not {"pending", "unfinished", "roster", "evidence_sha256"} & doc.keys()
    for text in (raw, md):
        assert "Synthetic evidence only" in text and "plan §4" in text
        assert "one reused target split" in text and SOURCE in text
        for private in (pin, json.loads(data)["evidence_sha256"], "uid", "910000", "test_ref",
                        "edits", "session-emg/", "20220603", "sessions", "trial", "weights"):
            assert private not in text
    if doc["status"] != "complete":
        assert {"primary", "coverage", "d_core", "d_all"}.isdisjoint(doc)
        assert "withheld" in md and "**Primary" not in md and "**D-core" not in md
    return doc, md


def test_complete_preserves_qualified_decisions_and_margins():
    doc, md = render(study())
    plan = Path(__file__).resolve().parents[2] / "experiments/2026-12-16-f3-session-emg/plan.md"
    assert "## 4. Target fits and controls" in plan.read_text(encoding="utf8").splitlines()
    assert doc["primary"] == "success" and doc["coverage"] in md
    assert doc["counts"]["extras"] == 30 and doc["counts"]["retries"] == 3
    assert doc["comparisons"]["E0_12"]["ci95"] == [0.2, 0.2]
    assert doc["comparisons"]["E0_3"]["verdict"] == "invalid-win"
    assert "| WIN | pass | fail | R-reads | invalid-win |" in md
    assert "| NEG | pass | pass | R-reads | neg |" in md
    seed = doc["controls"]["E0_3"]["seeds"]["60"]
    assert seed["flagged_draws"] == [0] and seed["triggered"]
    assert seed["margins"] == [v - seed["need"] for v in seed["draws"]]
    assert seed["margin"] == seed["mean"] - seed["need"]
    assert doc["c1_margins"]["E0_12"]["60"] == 0
    assert doc["c1_margins"]["E_12"]["60"] is None


def test_coverage_d_keeps_c1_failure():
    attempts = study("tie")
    a = attempts[2]
    attempts[2] = a._replace(result=dict(a.result, c1_shuffled_cer=0.84),
                             c1=tuple(r._replace(edits=84*r.ref//100) for r in a.c1))
    doc, md = render(attempts)
    assert doc["d_core"] is doc["d_all"] is True and doc["coverage"] == "D"
    assert doc["controls"]["E0_12"]["failed"] == 1
    assert doc["c1_margins"]["E0_12"]["60"] == 0.84 - 0.85
    assert "| NULL | fail | pass | R-reads | NULL |" in md
    assert "D does not establish equivalence" in md


def test_unstable_withholds_study_but_keeps_raw_and_other_cells():
    doc, md = render(study("unstable_primary"))
    assert doc["status"] == "unstable" and doc["cells"]["E_12"]["verdict"] == "neg"
    assert doc["cells"]["E0_12"]["reasons"] == ["E0_12: unstable normal"]
    assert "| WIN | pass | pass | R-reads | unstable |" in md


def test_cap_keeps_completed_comparisons_and_all_gap_reasons():
    doc, md = render(study("unstable")[:-1], "cap")
    assert "incomplete (cap)" in md and doc["counts"]["unfinished"] == 1
    assert len(doc["comparisons"]) == 5 and "E_24" not in doc["comparisons"]
    assert doc["cells"]["E0_24"]["verdict"] == "unstable"
    gaps = doc["cells"]["E_24"]["reasons"]
    assert {"cap", "missing decision", "R_24: unstable normal", "E_24: 64 C2[0] missing"} <= set(gaps)


@pytest.mark.parametrize("cut", [0, 2])
def test_interrupted_before_retention(cut):
    doc, md = render(study()[:cut], "interruption")
    assert doc["counts"]["unfinished"] == (90 if cut == 0 else 89)
    assert not doc["comparisons"] and "R-not-tested" in md and "interruption" in md
    assert doc["controls"]["E0_12"]["seeds"]["60"]["normal"] is None
    assert all(c["verdict"] == "incomplete" for c in doc["cells"].values())


def test_refuses_tamper_wrong_source_and_free_text():
    data = archive.encode([], roster=ROSTER, source_sha256=SOURCE, reason="cap")
    pin = sha256(data).hexdigest()
    changed = data.replace(b'"cap"', b'"private-message"')
    for payload, digest, source in ((data + b" ", pin, SOURCE), (data, pin, "b"*64),
                                    (changed, sha256(changed).hexdigest(), SOURCE)):
        with pytest.raises(ValueError):
            summary.render(payload, expected_sha256=digest, source_sha256=source, controls=controls, rules=rules)
