"""Generated P11 key-CTC streams. No recordings or decoder checkpoints."""

import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest
from fidetype.trust.update_hooks import TrustGuardUpdater

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p11_personal as P


@pytest.fixture
def inputs(request):
    users = [f"fixture-{i}" for i in range(8)]
    user = users[3]
    owners = {f"{u}-day-{d}": u for u in users for d in range(8)}
    days = sorted(s for s in owners if owners[s] == user)
    splits = dict(test_users=users, personal={user: dict(train=days[:-4], val=days[-4:-2], test=days[-2:])},
                  generic_train=[], generic_val=days[-4:-2], generic_test=days[-2:])
    exports, bindings, truths, controls = {}, {}, {}, {}
    weights = "a" * 64
    vocab = P.emg.key_ctc_vocab()
    for j, session in enumerate(days[-2:]):
        role = ("val", "test")[j]
        header = dict(type="header", source="p11-09/p11-01-crt", spec_version="1.0", vocab_type="char",
                      blank_id=0, frame_period=.01, vocab=vocab, latency=0., clock_domain="other", meta={
                          "decoder.name": "fidetype-p11-01-crt + emg2qwerty key-code writer (P11-09)",
                          "decoder.version": "1",
                          "device.modality": "emg", "decoder.causal": True, "decoder.lookahead_s": 0.,
                          "lm.name": "none", "decoder.weights_sha256": weights,
                          "data.licence": P.emg.LICENCE, "data.research_only": True})
        events, prompts, refs = [header], [], {}
        tick = 0
        n = getattr(request, "param", 26) if not j else 3
        for i in range(n):
            unit = f"{P.id_hash('emg2qwerty', session)}#{i}"
            codes = "KeyA Space KeyB" if not j else "KeyB Space KeyA"
            refs[unit] = codes
            row = dict(i=3, j=j, session=session, split=role, unit=unit, prompt_index=i,
                       lo=i*30, hi=i*30+3, end=i*30+23, codes=codes)
            prompts.append(row)
            x = np.full((23, len(vocab)), -8.)
            x[:, 0] = 0
            for t, ch in enumerate(P.emg.codes_to_key_text(codes)):
                x[1 + t*2, vocab.index(ch)] = 5
            x -= np.logaddexp.reduce(x, axis=1, keepdims=True)
            for frame in x:
                events.append(dict(type="frame", t=tick/100, log_probs=frame.round(4).tolist()))
                tick += 1
            events.append(dict(type="segment_end", t=(tick-1)/100, unit="utterance"))
            tick += 50
            if not j and i < 24:
                controls[unit] = np.full_like(x, -np.log(len(vocab)))
        raw = "\n".join(map(json.dumps, [*events, {"type": "end"}])).encode()
        exports[session] = P.Export(raw, tuple(prompts))
        truths[session] = refs
        bindings[session] = dict(sha256=hashlib.sha256(raw).hexdigest(), n_frames=n*30, units=list(refs))
        if not j:
            bindings[session]["shuffled_control"] = dict(
                session=session, weights_sha256=weights, source_end=prompts[23]["end"],
                source_range="session-start-to-prefix-end",
                window_sha256={u: hashlib.sha256(x.astype("<f4").tobytes()).hexdigest() for u, x in controls.items()})
    return dict(user=user, splits=splits, session_users=owners, weights_by_user={user: weights},
                track_roles=dict(zip(days[-2:], ("val", "test"))), exports=exports, bindings=bindings,
                truths=truths, shuffled_prefix=controls, initial_count=24, n_recal=20, arm="drift")


def test_personal_sdk_receives_only_selection_feedback(inputs, monkeypatch):
    feedback = P.PersonalTrust.feedback
    calls = []

    def observe(self, decision, truth):
        calls.append(truth)
        return feedback(self, decision, truth)

    monkeypatch.setattr(P.PersonalTrust, "feedback", observe)
    report = P.replay(**inputs)
    assert calls == [P.emg.codes_to_key_text("KeyA Space KeyB")] * 2
    assert report["held_items"] == report["commit"] + report["offer"] + report["withhold"] == 3
    assert report["adaptation_labels"] == 2 and report["data.research_only"]


def test_static_frozen_counts(inputs, monkeypatch):
    inputs["arm"] = "static"
    decisions = iter([("commit", "b_a"), ("commit", "ba"), ("offer", "")])
    def decide(x):
        action, text = next(decisions)
        return SimpleNamespace(action=action, text=text)
    monkeypatch.setattr(P.PersonalTrust, "from_calibration", lambda *a, **kw: SimpleNamespace(
        guard=SimpleNamespace(decide=decide)))
    report = P.replay(**inputs)
    assert report["precision"] == .5 and report["wrong_commit_rate"] == 1/3
    assert report["coverage"] == 2/3 and report["adaptation_labels"] == 0


@pytest.mark.parametrize("inputs", [92], indirect=True)
def test_real_sdk_fits_candidate_and_checks_next_48(inputs, monkeypatch):
    create = P.PersonalTrust.from_calibration.__func__
    propose = TrustGuardUpdater.propose
    checked = []

    def scheduled(cls, *args, **kwargs):
        return create(cls, *args, recalibrate_every=1, **kwargs)

    def observe(self, candidate, check_inputs, check_texts, **kwargs):
        # This hook is reached only after the real SDK calibrate returns a candidate.
        assert candidate.input_kind == "logits"
        assert len(kwargs["trained_on"]) == 20 and len(check_inputs) == len(check_texts) == 48
        outcome = propose(self, candidate, check_inputs, check_texts, **kwargs)
        checked.append(outcome.accepted)
        return outcome

    monkeypatch.setattr(P.PersonalTrust, "from_calibration", classmethod(scheduled))
    monkeypatch.setattr(TrustGuardUpdater, "propose", observe)
    report = P.replay(**inputs)
    assert len(checked) == 1
    assert (report["accepted"], report["rejected"]) == (int(checked[0]), int(not checked[0]))


@pytest.mark.parametrize("inputs", [92], indirect=True)
@pytest.mark.parametrize("boundary", [24, 44])
def test_refuses_one_shared_source_frame(inputs, boundary, monkeypatch):
    val = inputs["splits"]["personal"][inputs["user"]]["test"][0]
    prompts = inputs["exports"][val].prompts
    shift = prompts[boundary]["lo"] - prompts[boundary - 1]["end"] + 1
    for key in ("lo", "hi", "end"):
        prompts[boundary][key] -= shift
    monkeypatch.setattr(P.PersonalTrust, "from_calibration", lambda *a, **kw: pytest.fail("unexpected fit"))
    with pytest.raises(ValueError, match="overlaps"):
        P.replay(**inputs)


@pytest.mark.parametrize("problem", ["historical", "late", "unbound", "altered"])
def test_refuses_ineligible_controls_before_fit(inputs, problem, monkeypatch):
    val = inputs["splits"]["personal"][inputs["user"]]["test"][0]
    evidence = inputs["bindings"][val]["shuffled_control"]
    if problem == "historical":
        evidence["source_range"] = "whole-session"
    elif problem == "late":
        evidence["source_end"] += 1
    elif problem == "unbound":
        del inputs["bindings"][val]["shuffled_control"]
    else:
        unit = next(iter(inputs["shuffled_prefix"]))
        row = inputs["shuffled_prefix"][unit][0]
        row[:] = np.log(.5 / (len(row) - 1))
        row[0] = np.log(.5)
    monkeypatch.setattr(P.PersonalTrust, "from_calibration", lambda *a, **kw: pytest.fail("unexpected fit"))
    with pytest.raises(ValueError, match="control"):
        P.replay(**inputs)


@pytest.mark.parametrize("problem", ["user", "overlap", "selection", "role", "weights", "subset", "order",
                                     "tail", "reference", "null"])
def test_reject_before_fit(inputs, problem, monkeypatch):
    user = inputs["user"]
    personal = inputs["splits"]["personal"][user]
    val, test = personal["test"]
    if problem == "user":
        inputs["session_users"][test] = "different fixture"
    elif problem == "overlap":
        personal["test"][1] = val
    elif problem == "selection":
        inputs["splits"]["generic_val"].append(test)
    elif problem == "role":
        inputs["track_roles"][test] = "val"
    elif problem == "weights":
        inputs["weights_by_user"][user] = "b" * 64
    elif problem == "subset":
        inputs["bindings"][test]["units"].pop()
    elif problem == "order":
        inputs["exports"][test].prompts[1]["prompt_index"] = 0
    elif problem == "tail":
        inputs["exports"][test].prompts[0]["end"] -= 1
    elif problem == "reference":
        inputs["exports"][test].prompts[0]["codes"] = "KeyC KeyC KeyC"
    else:
        inputs["shuffled_prefix"].popitem()
    monkeypatch.setattr(P.PersonalTrust, "from_calibration", lambda *a, **kw: pytest.fail("unexpected fit"))
    with pytest.raises(ValueError):
        P.replay(**inputs)
