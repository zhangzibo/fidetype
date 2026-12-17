"""Generated decisions only, through the public SDK exporters and log reader."""

import json
from dataclasses import replace

import pytest

import fidetype
from fidetype.trust.control import ControlDecision
from fidetype.trust.intent import IntentDecision
from fidetype.trust.policy import Action, Decision, PolicyInputs


def text(seq=0, word="ok"):
    return fidetype.StreamDecision(
        "s", seq, 0, True, "text", Decision(Action.COMMIT, (word,)),
        PolicyInputs((word,), 0.95, (0,)), None, 1, True,
    )


def intent(seq=1, unit=0):
    return IntentDecision("s", seq, unit, True, Action.COMMIT, 0.95, "safe", 0.9, "selected",
                          intent="intent.next", role="action")


def control(seq=2, tick=0, engagement=2):
    return ControlDecision("s", seq, tick, 1.0, "act", (1.,), (1.,), 1., ("ok",),
                           None, None, 1., engagement, 2., 0.1, "mm/s")


def stop(seq=0, engagement=2):
    return replace(control(seq, engagement=engagement), state="stop", velocity=(0.,), gain=0.)


def test_mixed_log_round_trip(tmp_path):
    path = tmp_path / "generated.jsonl"
    rows = [text(), intent(), control(), replace(text(), session_id="other")]
    for row in rows:
        legacy = row.to_event()
        assert "spec_version" not in legacy
        assert row.to_event(spec_version="1.0") == dict(legacy, spec_version="1.0")
        with pytest.raises(ValueError, match="spec_version"):
            row.to_event(spec_version="1.1")
    fidetype.write_decisions(rows, path)
    assert fidetype.read_decisions(path) == [row.to_event() for row in rows]
    fidetype.write_decisions(iter(rows), path, spec_version="1.0")
    assert fidetype.read_decisions(path) == [row.to_event(spec_version="1.0") for row in rows]
    assert len(path.read_text().splitlines()) == len(rows)


def test_privacy_and_blank_commit():
    assert "shown" not in text().to_event(False, spec_version="1.0")
    blank = text(word=" \t")
    assert blank.to_event()["shown"] == [" \t"]
    for show in (True, False):
        with pytest.raises(ValueError, match="rule 9"):
            blank.to_event(show, spec_version="1.0")


def test_intent_rounding_cannot_change_threshold_verdict():
    below = replace(intent(), p_top1=0.8999999, threshold=0.9)
    assert below.to_event()["p_top1"] == 0.9  # Legacy serialization.
    with pytest.raises(ValueError, match="below"):
        below.to_event(spec_version="1.0")
    above = replace(intent(), p_top1=0.9000002, threshold=0.9000001)
    assert above.to_event(spec_version="1.0")["p_top1"] == above.p_top1


def test_cli_text_version_and_privacy(tmp_path, capsys):
    from fidetype.cli import main

    path = tmp_path / "generated.jsonl"
    config = tmp_path / "generated.json"
    fidetype.FrozenTrustConfig(name="generated").save(config)
    with fidetype.open_stream(path, "w", vocab=[], blank_id=None, source="test", spec_version="1.0") as w:
        w.hypothesis(["hello"], is_final=True)
    args = ["trust", "--config", str(config), "--no-text", str(path)]
    assert main(args) == 0
    legacy = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert legacy and all("spec_version" not in row and "shown" not in row for row in legacy)
    assert main(args + ["--spec-version", "1.0"]) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert rows and all(row["spec_version"] == "1.0" and "shown" not in row for row in rows)


@pytest.mark.parametrize("rows,reason", [
    ([text(), intent(0)], "seq"),
    ([intent(), control(1)], "seq"),
    ([control(), text(1)], "seq"),
    ([text(), replace(text(1), final=False)], "after its final"),
    ([intent(), intent(2)], "second final"),
    ([control(), control(3)], "second moving"),
    ([stop(), control(1, 1, 1)], "stop"),
    ([stop(), stop(1, 1), control(2, 1, 2)], "stop"),
    ([stop(), intent()], "not engaged"),
    ([replace(intent(), role="null")], "null intent"),
    ([replace(intent(), threshold=0.99)], "below"),
    ([replace(intent(), risk_class="irreversible", provenance={"no_signal_reference": 2})], "confirmation_of"),
    ([replace(intent(), role="undo")], "undo_of"),
    ([replace(intent(), role="undo", undo_of=0)], "earlier final"),
    ([replace(control(), reasons=("no_signal",))], "no-motion"),
    ([replace(control(), raw=(0.,))], "faster"),
    ([replace(control(), velocity=(1e300,))], "speed"),
    ([replace(control(), velocity=(1e-300,))], "zero velocity"),
])
def test_unsafe_logs_refused_on_both_paths(tmp_path, rows, reason):
    path = tmp_path / "generated.jsonl"
    raw = [row.to_event() for row in rows]
    original = "\n".join(map(json.dumps, raw)).encode()
    path.write_bytes(original)
    with pytest.raises(ValueError, match=reason):
        fidetype.read_decisions(path)
    with pytest.raises(ValueError, match=reason):
        next(fidetype.open_stream(path))
    with pytest.raises(ValueError, match=reason):
        fidetype.write_decisions(rows, path, spec_version="1.0")
    assert path.read_bytes() == original


def test_confirmation_expires_and_stop_clears(tmp_path):
    path = tmp_path / "generated.jsonl"
    fit = {"no_signal_reference": 2}
    offer = replace(intent(0), action=Action.OFFER, intent=None, offered=("intent.next",),
                    risk_class="irreversible", confirm_required=True, provenance=fit)
    confirmed = replace(intent(2, 1), risk_class="irreversible", confirmation_of=0, confirmed_via="intent",
                        provenance=fit)
    fidetype.write_decisions([offer, text(1), confirmed], path, spec_version="1.0")
    with pytest.raises(ValueError, match="INT-S3"):
        replace(offer, p_top1=0.2).to_event(spec_version="1.0")
    with pytest.raises(ValueError, match="expired"):
        fidetype.write_decisions([offer, intent(1, 1), replace(confirmed, unit=2)], path)
    fidetype.write_decisions([stop(), control(1, 1, 3), intent(2)], path, spec_version="1.0")
    assert len(fidetype.read_decisions(path)) == 3


@pytest.mark.parametrize("key,value", [("threshold", float("inf")), ("p_top1", float("nan"))])
def test_typed_commit_rejects_nonfinite_before_redaction(tmp_path, key, value):
    decision = replace(intent(), **{key: value})
    assert decision.to_event()[key] is None
    with pytest.raises(ValueError, match=key):
        decision.to_event(spec_version="1.0")
    with pytest.raises(ValueError, match=key):
        fidetype.write_decisions([decision], tmp_path / "bad.jsonl", spec_version="1.0")


@pytest.mark.parametrize("armed,score", [(False, 0.85), (False, 0.99), (True, 0.85)])
def test_log_requires_an_armed_offer_at_threshold(tmp_path, armed, score):
    offer = dict(intent(0).to_event(), action="OFFER", offered=["intent.next"], risk_class="irreversible",
                 confirm_required=armed, p_top1=score, threshold=0.95, spec_version="1.0")
    commit = dict(intent(1, 1).to_event(), risk_class="irreversible", confirmed_via="feedback",
                  confirmation_of=0, p_top1=None, threshold=None, spec_version="1.0")
    path = tmp_path / "bad.jsonl"
    path.write_text("\n".join(map(json.dumps, [offer, commit])), encoding="utf-8")
    with pytest.raises(ValueError, match="INT-S[34]"):
        fidetype.read_decisions(path)
    with pytest.raises(ValueError, match="INT-S[34]"):
        next(fidetype.open_stream(path))
    with pytest.raises(ValueError, match="INT-S[34]"):
        fidetype.write_decisions([offer, commit], path, spec_version="1.0")


@pytest.mark.parametrize("score", [0.0, 0.01, 0.99])
def test_feedback_commit_score_must_be_null_in_1x(tmp_path, score):
    fit = {"no_signal_reference": 2}
    arm = replace(intent(0), action=Action.OFFER, offered=("intent.next",), p_top1=0.99,
                  risk_class="irreversible", confirm_required=True, provenance=fit)
    commit = replace(intent(1, 1), risk_class="irreversible", confirmation_of=0,
                     confirmed_via="feedback", p_top1=score, provenance=fit)
    path = tmp_path / "feedback.jsonl"
    for version in (None, "0.1"):
        fidetype.write_decisions([arm, commit], path, spec_version=version)
        assert fidetype.read_decisions(path)[1]["p_top1"] == score
    with pytest.raises(ValueError, match="p_top1"):
        commit.to_event(spec_version="1.0")
    with pytest.raises(ValueError, match="p_top1"):
        fidetype.write_decisions([arm, commit], path, spec_version="1.0")
    for version in ("1.0", "1.1"):
        rows = [arm.to_event(spec_version="1.0"), dict(commit.to_event(), spec_version=version)]
        path.write_text("\n".join(map(json.dumps, rows)), encoding="utf8")
        with pytest.raises(ValueError, match="p_top1"):
            fidetype.read_decisions(path)
        with pytest.raises(ValueError, match="p_top1"):
            next(fidetype.open_stream(path))
        with pytest.raises(ValueError, match="p_top1"):
            fidetype.write_decisions(rows, path)
    valid = replace(commit, p_top1=None, threshold=None)
    fidetype.write_decisions([arm, valid], path, spec_version="1.0")
    assert list(fidetype.open_stream(path))[1]["p_top1"] is None


def test_raw_log_never_truncated_at_end(tmp_path):
    path = tmp_path / "generated.jsonl"
    event = text().to_event()
    for bad in ({"type": "end"}, dict(event, seq=2**53), dict(event, profile="bad")):
        path.write_text("\n".join(map(json.dumps, [event, bad])), encoding="utf8")
        with pytest.raises(ValueError):
            fidetype.read_decisions(path)
        with pytest.raises(ValueError):
            next(fidetype.open_stream(path))
        with pytest.raises(ValueError):
            fidetype.write_decisions([event, bad], path)


def test_public_log_io_matches_generated_profile_vectors(tmp_path):
    from fidetype.conformance.profiles import get_profile

    for name in ("fep-0001", "fep-0003", "fep-0005"):
        folder = tmp_path / name
        manifest = get_profile(name).write_vectors(folder)
        verdicts = set()
        for vector in manifest["vectors"]:
            path = folder / vector["file"]
            first = path.read_text(encoding="utf8").splitlines()[0]
            if json.loads(first).get("type") != "trust_decision":
                continue
            verdicts.add(vector["expect"])
            if vector["expect"] == "reject":
                with pytest.raises(ValueError):
                    fidetype.read_decisions(path)
                with pytest.raises(ValueError):
                    next(fidetype.open_stream(path))
            else:
                rows = fidetype.read_decisions(path)
                assert list(fidetype.open_stream(path)) == rows
                out = fidetype.write_decisions(rows, tmp_path / "checked.jsonl")
                assert fidetype.read_decisions(out) == rows
        assert verdicts == {"accept", "reject"}
