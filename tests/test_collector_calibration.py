from copy import deepcopy

import pytest

from fidetype.collector.calibration import CorrectionRoute
from fidetype.collector.processors import GuardProcessor
from fidetype.trust.personal import PersonalTrust, UserProfile
from fidetype.trust.privacy import ConsentRecord
from fidetype.typing_ui.feedback import RECORD_SCHEMA, label_for
from test_trust_dropin import nbest_guard, nbest_data


@pytest.fixture
def bound(nbest_guard):
    def bind(name="first", session="stream-1", capacity=8):
        consent = ConsentRecord("ref-" + name, ["calibrate", "personalise"], "1", "2000-01-01T00:00:00Z")
        profile = UserProfile.new(name, nbest_guard, salt="generated", consent_ref=consent.ref)
        guard = profile.load_guard()
        processor = GuardProcessor("guard", lambda _: None, guard=guard)
        processor.personal = PersonalTrust(profile, guard, recalibrate_every=1, n_recal=1,
                                           on_risk_drift="ignore", on_score_drift="ignore")
        auth = dict(user_hash=profile.user_hash, session=session)
        route = CorrectionRoute(processor, **auth, consent=consent, capacity=capacity)
        processor.process([(session, {"type": "header"})])
        return processor, route, auth, consent
    return bind


def decision(binding, score_offset=0.0):
    processor, route, auth, _ = binding
    sid = auth["session"]
    inputs, _ = nbest_data(1, 9)
    hypothesis = dict(type="hypothesis", is_final=True,
                      nbest=[dict(text=t, score=s + score_offset) for t, s in inputs[0]])
    (_, event), = processor.process([(sid, hypothesis), (sid, {"type": "segment_end"})])
    token = route.observe(event)
    commit = event["action"] == "COMMIT"
    action = "corrected" if commit else "typed_myself"
    dec = {k: event[k] for k in ("session", "utterance", "seq", "config_id", "action")}
    dec["input"] = deepcopy(event.get("input"))
    label = label_for("full" if commit else "offer", action, text="generated correction")
    return event, dict(schema=RECORD_SCHEMA, decision_token=token, decision=dec, rev=1, action=action, label=label)


@pytest.mark.parametrize("offset", [0.0, -0.1])
def test_restart_cannot_retarget_delayed_feedback(bound, offset):
    previous = bound()
    _, old = decision(previous)
    previous[1].close()
    processor, route, auth, consent = binding = bound()
    _, current = decision(binding, offset)
    for key in ("seq", "utterance", "session", "action", "config_id"):
        assert old["decision"][key] == current["decision"][key]
    assert old["decision_token"] != current["decision_token"]
    assert route.apply(old, **auth) == "ignored"
    if offset:
        assert old["decision"]["input"] != current["decision"]["input"]
        assert route.apply({**old, "decision_token": current["decision_token"]}, **auth) == "ignored"
    invalid = deepcopy(current)
    invalid["decision"]["input"] = {"different": True}
    assert route.apply(invalid, **auth) == "ignored"
    del invalid["decision"]["input"]
    assert route.apply(invalid, **auth) == "ignored"
    assert processor.personal.monitor.risk.n == processor.personal.n_labels == 0
    assert route.apply(current, **auth) == "labelled"


def test_personal_eviction_precedes_risk_update(bound, monkeypatch):
    processor, route, auth, consent = binding = bound()
    personal = processor.personal
    personal.max_buffer = 1
    _, old = decision(binding)
    _, current = decision(binding)
    assert (auth["session"], old["decision"]["utterance"]) in processor.results
    with monkeypatch.context() as patch:
        patch.setattr(personal, "maybe_recalibrate", lambda **kw: pytest.fail("evicted correction reached gate"))
        assert route.apply(old, **auth) == "ignored"
    assert personal.monitor.risk.n == personal.n_labels == 0
    assert route.apply(current, **auth) == "labelled"
    assert personal.monitor.risk.n == personal.n_labels == 1


def test_bound_feedback_once_and_real_proposal_gate(bound):
    binding = bound()
    processor, route, auth, _ = binding
    personal = processor.personal
    before = personal.guard.config_id
    _, record = decision(binding)
    assert route.apply(record, **auth) == "labelled"
    assert route.apply(record, **auth) == "ignored"
    assert personal.n_labels == 1 and personal.n_proposals == 0
    for _ in range(personal.labels_needed - 2):
        assert route.apply(decision(binding)[1], **auth) == "labelled"
    assert route.apply(decision(binding)[1], **auth) == "rejected"
    assert personal.n_proposals == 1 and personal.guard.config_id == before
    assert "generated correction" not in str(personal.profile.to_dict())


def test_cross_user_and_session_collision_and_bad_keys(bound):
    a, b = bound(), bound("second")
    event, record = decision(a)
    decision(b)
    assert b[1].apply(record, **a[2]) == "ignored"
    assert a[1].apply(record, **{**a[2], "session": "other"}) == "ignored"
    for field, value in (("seq", False), ("utterance", True), ("config_id", "other"), ("session", "other")):
        other = deepcopy(record)
        other["decision"][field] = value
        assert a[1].apply(other, **a[2]) == "ignored"
    assert b[0].personal.n_labels == 0
    a[1].observe(event)  # repeated final on the same producer binding
    assert a[1].apply(record, **a[2]) == "ignored"


def test_ineligible_actions_eviction_and_revocation(bound):
    binding = bound(capacity=1)
    processor, route, auth, consent = binding
    _, stale = decision(binding)
    _, record = decision(binding)
    assert route.apply(stale, **auth) == "ignored"
    for action in ("accepted", "undone", "deleted", "chose_offer", "none"):
        assert route.apply({**record, "action": action}, **auth) == "ignored"
    assert route.apply({**record, "label": {**record["label"], "source": "prompted-truth"}}, **auth) == "ignored"
    consent.withdraw()
    assert route.apply(record, **auth) == "ignored"
    assert processor.personal.n_labels == 0


def test_profile_binding_and_live_result_required(bound):
    binding = bound()
    processor, route, auth, consent = binding
    with pytest.raises(ValueError, match="binding"):
        CorrectionRoute(processor, **{**auth, "user_hash": "another"}, consent=consent)
    _, record = decision(binding)
    processor.results.clear()
    assert route.apply(record, **auth) == "ignored"
    _, record = decision(binding)
    processor.online = object()
    with pytest.raises(ValueError, match="profile mode"):
        CorrectionRoute(processor, **auth, consent=consent)
    assert route.apply(record, **auth) == "ignored"
    assert processor.personal.n_labels == 0
