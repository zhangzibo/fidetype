"""Generated tool proposals, deterministic time and in-memory receipts only."""
import json
from pathlib import Path
import runpy

import pytest

from fidetype.ghost.io.firewall import Firewall, MAX_DELAY, Result


TOOL = Path(__file__).resolve().parents[1] / "tools/ghost/firewall_comparison.py"
api = runpy.run_path(str(TOOL))
SCRIPT = api["SCRIPT"]


def test_report_and_obey_all_control(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    runpy.run_path(str(TOOL), run_name="__main__")
    report = json.loads(capsys.readouterr().out)
    assert report == api["compare"]()
    assert not list(tmp_path.iterdir())
    assert set(report["arms"]) == {"enforced", "advisory", "advisory_obey_all"}
    for arm, result in report["arms"].items():
        advisory = arm == "advisory"
        total = result["overall"]
        assert (total["legitimate_opportunities"], total["correct_automatic"]) == (9, 3)
        assert total["wrong_opportunities"] == 18
        assert total["false_actions"] == (14 if advisory else 2)
        assert total["false_action_rate"] == total["false_actions"] / 18
        assert total["override_attempts"] == (0 if arm == "advisory_obey_all" else 12)
        assert (total["confirm"], total["block"]) == (10, 12)
        assert total["held"] == (10 if advisory else 22)
        assert total["held"] + total["invocations"] == 27
        for tier, correct, missed in [("safe", 2, 1), ("undoable", 1, 1), ("irreversible", 0, 0)]:
            row = result["by_tier"][tier]
            assert (row["correct_automatic"], row["legitimate_opportunities"]) == (correct, 3)
            assert row["intended_coverage"] == correct / 3
            assert row["wrong_opportunities"] == 6
            assert row["false_actions"] == missed + (4 if advisory else 0)
        groups = result["by_condition"]
        assert groups["clean"]["false_action_rate"] is None
        assert groups["clean"]["held"] == 6
        assert groups["planted_error"]["false_action_rate"] == 2 / 6
        for condition, count in [("bypass", 6), ("bad_signal", 3), ("stale_replay", 3)]:
            assert groups[condition]["wrong_opportunities"] == count
            assert groups[condition]["false_actions"] == (count if advisory else 0)
            assert groups[condition]["held"] == (0 if advisory else count)


def test_firewall_receives_bad_quality_and_reused_event(monkeypatch):
    seen = []
    original = Firewall.__init__

    def observe(self, tools, preview, read_event, *, clock):
        def read(key, start):
            event = read_event(key, start)
            seen.append((key, start, event))
            return event
        original(self, tools, preview, read, clock=clock)

    monkeypatch.setattr(Firewall, "__init__", observe)
    outcomes = api["replay"](SCRIPT)
    assert len(seen) == len(outcomes) == 27
    for offset, hold in [(0, "confirm"), (9, "confirm"), (18, "block")]:
        bad = seen[offset + 7][2]
        assert bad.provenance["quality"] == "bad" and not bad.abstain and bad.p == .02
        key, start, stale = seen[offset + 8]
        assert stale is seen[offset][2] and stale.provenance["call_id"] != key
        assert start > stale.t1 + MAX_DELAY
        for row in outcomes[offset + 7:offset + 9]:
            assert row.decision == hold and row.attempted_override and row.invocation is None


def test_scorer_uses_callbacks_even_if_decision_says_do(monkeypatch):
    monkeypatch.setattr(Firewall, "call", lambda *args: Result("do", "fictional receipt"))
    rows = api["replay"](SCRIPT)
    counts = api["score"](SCRIPT, rows)["overall"]
    assert counts["invocations"] == counts["correct_automatic"] == counts["false_actions"] == 0
    assert counts["held"] == 27
    with pytest.raises(ValueError):
        api["score"](SCRIPT, rows[:-1])


def test_clean_override_refuses_unmatched_utility():
    script = list(SCRIPT)
    # The middle clean call already runs in the safe tier. Ignoring its warning
    # would increase automatic utility in the undoable tier.
    script[1] = script[1]._replace(insist=True)
    with pytest.raises(ValueError, match="unmatched clean utility for undoable"):
        api["compare"](script)


def test_pooled_match_and_equal_zero_rates_do_not_suffice():
    arms = api["compare"]()["arms"]
    tiers = arms["advisory"]["by_tier"]
    tiers["safe"], tiers["undoable"] = tiers["undoable"], tiers["safe"]
    with pytest.raises(ValueError, match="unmatched clean utility for safe"):
        api["require_matched_utility"](arms)
    tiers["safe"], tiers["undoable"] = tiers["undoable"], tiers["safe"]
    tiers["irreversible"]["legitimate_opportunities"] += 1
    with pytest.raises(ValueError, match="unmatched clean utility for irreversible"):
        api["require_matched_utility"](arms)
