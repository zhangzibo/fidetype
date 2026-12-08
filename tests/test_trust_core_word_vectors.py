"""Reproduce the shared word-offer fixture with the Python producer and final policy."""
from dataclasses import asdict, replace
import json
from pathlib import Path

import pytest

from fidetype.trust.core_export import OFFER_FEATURES, core_bundle, export_core
from fidetype.trust.dropin import COMMIT_GATE, TrustGuard, _Codec
from fidetype.trust.frozen import FrozenTrustConfig
from fidetype.trust.offer_gate import FEATURES, OfferGate

VECTORS = Path(__file__).resolve().parents[1] / "sdk/rust/tests/trust_core/words/aligned.json"


def reference(tmp_path):
    texts = ["we go home", "now we go home", "we go far home", "we home", "we go"]
    scenarios = [
        ("inserts-deletes", texts, {}, {}),
        ("unicode-ties", ["go café now", "go 猫 now", "go β now", "go now"], {}, {}),
        ("repeated-words", ["a b a b", "b a b a", "b a", "b a a b a"], {}, {}),
        ("truncated-posterior", ["say zero", "say one", "call one", "ask one"],
         {"offer_words_k": 1}, {"word_max_alternatives": 1}),
        ("none-highlighted", texts, {"word_conf_threshold": 0}, {}),
        ("threshold-equality", ["one word"], {"word_conf_threshold": 1, "offer_words_min_conf": 1}, {}),
        ("sentence-fallback", texts, {"offer_words_max_slots": 0, "offer_max_k": 2, "final_fallback": "offer"}, {}),
        ("commit-gate-downgrade", texts, {"commit_p": 0}, {"commit_gate": {**COMMIT_GATE, "min_chars": 100}}),
        ("mean-too-low", texts, {"offer_words_min_conf": 1.01}, {}),
        ("too-many-slots", texts, {"offer_words_max_slots": 0}, {}),
        ("offer-precedes-words", texts, {"offer_max_k": 8}, {}),
        ("commit-precedes-words", texts, {"commit_p": 0}, {}),
        ("guard-precedes-words", texts, {"abstain_risk": 0}, {}),
        ("blank", [""], {}, {}),
        ("gate-withholds", texts, {}, {}),
    ]
    result = []
    for name, candidates, policy, config in scenarios:
        frozen = FrozenTrustConfig(name=name, policy={
            "offer_words": True, "commit_p": 2, "offer_max_k": 0, "final_fallback": "abstain",
            "word_conf_threshold": 1.01, "offer_words_k": 5, **policy}, **{"commit_gate": dict(COMMIT_GATE), **config})
        gate = OfferGate("p_top1", 1.01) if name == "gate-withholds" else None
        guard = TrustGuard(frozen, _Codec("nbest", {"name": "test", "version": "1", "modality": "other"}),
                           offer_gate=gate)
        bundle = export_core(guard.save(tmp_path / "guard.json"), tmp_path / "bundle.json")
        nbest = [{"text": text, "score": 0 if i == 0 else -0.125} for i, text in enumerate(candidates)]
        decision = guard.decide(nbest)
        detail = guard._final(guard.nts_events(nbest)).decision
        assert detail.action.value == decision.raw_action
        result.append({"name": name, "core": json.loads(bundle.read_bytes()), "nbest": nbest,
                       "action": decision.action, "raw_action": decision.raw_action, "text": decision.text,
                       "choices": list(decision.choices), "slots": [asdict(slot) for slot in detail.word_choices]})
    return json.loads(json.dumps(result))


def test_python_matches_shared_word_vectors(tmp_path):
    expected = json.loads(VECTORS.read_bytes())
    actual = reference(tmp_path)
    assert len(actual) == len(expected)
    for got, want in zip(actual, expected):
        for a, b in zip(got["slots"], want["slots"]):
            assert a.pop("confidence") == pytest.approx(b.pop("confidence"), abs=1e-12, rel=0)
        assert got == want


@pytest.mark.parametrize("feature", sorted(set(FEATURES) - set(OFFER_FEATURES)))
def test_unavailable_offer_features_refused(feature):
    from types import SimpleNamespace

    guard = TrustGuard(FrozenTrustConfig(commit_gate=dict(COMMIT_GATE), policy={"offer_words": True}),
                       _Codec("nbest", {"name": "test", "version": "1", "modality": "other"}))
    guard.offer_gates = (SimpleNamespace(feature=feature, base=feature, threshold=0),)
    with pytest.raises(ValueError, match=feature):
        core_bundle(guard)


def test_refuses_stateful_attempts():
    guard = TrustGuard(FrozenTrustConfig(commit_gate=dict(COMMIT_GATE)),
                       _Codec("nbest", {"name": "test", "version": "1", "modality": "other"}))
    guard._layer.streaming = replace(guard._layer.streaming, max_attempts=2)
    with pytest.raises(ValueError, match="one final attempt"):
        core_bundle(guard)


def test_reference_word_boundaries():
    fixture = json.loads(VECTORS.with_name("boundary.json").read_bytes())
    for case in fixture["cases"]:
        for shift in (-1e-8, 0.0, 1e-8):
            key = case["key"]
            frozen = FrozenTrustConfig(commit_gate=dict(COMMIT_GATE), policy={
                "offer_words": True, "commit_p": 2, "offer_max_k": 0, "final_fallback": "abstain",
                "word_conf_threshold": 1.01, key: case["cutoff"] + shift})
            guard = TrustGuard(frozen, _Codec("nbest", {"name": "test", "version": "1", "modality": "other"}))
            d = guard._final(guard.nts_events(fixture["nbest"])).decision
            if shift == 0:
                # The recorded equality is specific to the producing NumPy build.
                # Other builds can be one ULP either side of this same cutoff.
                assert d.action.value in (case["python_raw_action"], "ABSTAIN")
            elif key == "offer_words_min_conf" and shift > 0:
                assert d.action.value == "ABSTAIN"
            else:
                assert d.action.value == "OFFER_WORDS"
                assert len(d.word_choices) == (3 if key == "offer_words_min_conf" else int(shift > 0))
