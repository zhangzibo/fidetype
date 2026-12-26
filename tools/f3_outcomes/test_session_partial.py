"""Generated, incomplete P15-67 study prefixes only."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.f3_outcomes import session_partial as partial  # noqa: E402
from tools.f3_outcomes.test_session_report import (  # noqa: E402
    ROSTER, SOURCE, controls, rules, study, replay, evidence_digest,
)


def stopped(attempts, reason="cap", roster=ROSTER, source=SOURCE, pin=None, module=controls):
    expected = evidence_digest(roster, attempts) if pin is None else pin
    result = partial.report(attempts, roster=roster, expected_sha256=expected,
                            source_sha256=source, controls=module, rules=rules, reason=reason)
    assert result["status"] == "incomplete" and result["reason"] == reason
    assert not {"primary", "coverage", "d_core", "d_all"}.intersection(result)
    assert len(result["controls"]) == 9 and len(result["cells"]) == 6
    assert sum(len(c["missing"]) for c in result["controls"].values()) == len(result["unfinished"])
    for key, cell in result["cells"].items():
        if cell["verdict"] == "incomplete":
            assert key not in result["comparisons"] and cell["raw"] is None
            assert reason in cell["reasons"]
        else:
            assert result["comparisons"][key]["verdict"] == cell["verdict"]
            assert reason not in cell["reasons"]
    raw = json.dumps(result, allow_nan=False)
    for private in ("uid", "edits", "test_ref", "sessions", "910000", "session-emg/", "trial"):
        assert private not in raw
    return result


def test_empty_and_mid_retry_never_retain_unfinished_slot():
    empty = stopped([])
    assert empty["pending"] == dict(arm="R", budget=12, seed=60, j=None, attempt=0)
    assert len(empty["unfinished"]) == 90
    assert all(s["j"] in (None, 0) for s in empty["unfinished"])
    assert all(c["qualifier"] == "R-not-tested" for c in empty["cells"].values())
    out = stopped(study()[:2], "interruption")
    assert out["pending"] == dict(arm="E0", budget=12, seed=60, j=None, attempt=1)
    assert out["counts"]["normals"] == 1 and out["counts"]["retries"] == 0
    assert not out["controls"]["E0_12"]["unstable"]
    assert out["controls"]["E0_12"]["seeds"][60]["normal"] is None


def test_conditional_slots_only_after_retention():
    attempts = study()
    start = next(i for i, a in enumerate(attempts) if a.result["budget"] == 3 and a.result["j"] == 0
                 and a.result["arm"] == "E0")
    for n, j, retry, extras in [(2, 0, 2, []), (3, 1, 0, [1, 2]), (4, 2, 0, [2])]:
        out = stopped(attempts[:start+n])
        assert out["pending"] == dict(arm="E0", budget=3, seed=60, j=j, attempt=retry)
        assert [s["j"] for s in out["unfinished"] if s["j"] in (1, 2)] == extras
        d = out["controls"]["E0_3"]["seeds"][60]
        assert d["triggered"] is (None if n == 2 else True)
        assert d["flagged_draws"] == ([] if n == 2 else [0])
        for draw in extras:
            assert f"E0_3: 60 C2[{draw}] missing" in out["cells"]["E0_3"]["reasons"]


def test_last_baseline_triggers_extras_blocking_both_transfers():
    attempts = study()
    i = next(i for i, a in enumerate(attempts) if a.result["arm"] == "R" and a.result["budget"] == 24
             and a.result["seed"] == 64 and a.result["j"] == 0)
    first = attempts[i]
    attempts[i] = first._replace(result=dict(first.result, test_cer_final=0.75),
                                 trials=tuple(r._replace(edits=3*r.ref//4) for r in first.trials))
    out = stopped(attempts[:i+1])
    assert out["pending"] == dict(arm="R", budget=24, seed=64, j=1, attempt=0)
    assert [(s["arm"], s["j"]) for s in out["unfinished"]] == [("R", 1), ("R", 2), ("E0", 0), ("E", 0)]
    for key in ("E0_24", "E_24"):
        cell = out["cells"][key]
        assert cell["qualifier"] == "R-not-tested" and cell["raw"] is None
        assert "R_24: 64 C2[2] missing" in cell["reasons"]


def test_last_draw_keeps_five_exact_comparisons_including_invalid_win():
    attempts = study()
    full = replay(attempts)
    out = stopped(attempts[:-1])
    assert out["unfinished"] == [dict(arm="E", budget=24, seed=64, j=0)]
    assert out["cells"]["E0_3"]["verdict"] == "invalid-win"
    assert out["cells"]["E_24"]["qualifier"] == "R-reads"
    assert set(out["comparisons"]) == set(full["comparisons"]) - {"E_24"}
    for key, pair in out["comparisons"].items():
        assert pair == full["comparisons"][key] and out["cells"][key] == full["cells"][key]


def test_flagged_baseline_preserves_both_incomplete_and_unstable_reasons():
    out = stopped(study("unstable")[:-1])
    assert out["cells"]["E0_24"]["verdict"] == "unstable"
    assert out["comparisons"]["E0_24"]["raw_verdict"] == "WIN"
    cell = out["cells"]["E_24"]
    assert cell["verdict"] == "incomplete" and "R_24: unstable normal" in cell["reasons"]
    assert "E_24: 64 C2[0] missing" in cell["reasons"]


def test_snapshot_and_independent_digest(monkeypatch):
    attempts = study()[:4]
    roster = list(ROSTER)

    def mutate(cer):
        attempts[0].result["sessions"].clear()
        attempts.clear()
        roster.clear()
        yield from controls.required_slots(cer)

    module = SimpleNamespace(required_slots=mutate, schedule=controls.schedule)
    assert stopped(attempts, roster=roster, module=module)["counts"]["attempts"] == 4
    original = partial.prefix

    def change(rows, **kwargs):
        result = original(rows, **kwargs)
        rows[-1]["test_cer_final"] = 0.6
        return result

    monkeypatch.setattr(partial, "prefix", change)
    with pytest.raises(ValueError, match="changed attempt"):
        stopped(study()[:2])


@pytest.mark.parametrize("issue", ["complete", "gap", "duplicate", "extra", "role", "attempt", "c1",
                                   "cer", "source", "roster", "pin", "reason", "empty_source", "empty_roster"])
def test_refuse_tampering_and_wrong_scope(issue):
    attempts = study()
    if issue != "complete":
        attempts = attempts[:9]
    kwargs = {}
    if issue == "gap":
        del attempts[2]
    elif issue == "duplicate":
        attempts.append(attempts[-1])
    elif issue == "extra":
        attempts[4].result["unexpected"] = 0
    elif issue == "role":
        attempts[-1].result["sessions"] = []
    elif issue == "attempt":
        attempts[1].result["attempt"] = 1
    elif issue == "c1":
        attempts[1] = attempts[1]._replace(c1=())
    elif issue == "cer":
        attempts[-1].result["test_cer_final"] = 0.6
    elif issue == "source":
        kwargs["source"] = "b" * 64
    elif issue == "roster":
        kwargs["roster"] = ROSTER[::-1]
    elif issue == "pin":
        kwargs["pin"] = evidence_digest(ROSTER, attempts)
        a, b, *tail = attempts[1].trials
        rows = (a._replace(edits=a.edits+1), b._replace(edits=b.edits-1), *tail)
        attempts[1] = attempts[1]._replace(trials=rows)
    elif issue == "reason":
        kwargs["reason"] = "other"
    elif issue == "empty_source":
        attempts = []
        kwargs["source"] = "bad"
    elif issue == "empty_roster":
        attempts = []
        kwargs["roster"] = ROSTER[:-1] + (ROSTER[0],)
    with pytest.raises(ValueError):
        stopped(attempts, **kwargs)
