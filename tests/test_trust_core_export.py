"""The trust-core bundle exporter (fidetype.trust.core_export) and the Rust golden vectors."""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

import pytest

from fidetype.trust.core_export import CORE_SCHEMA, core_bundle, export_core, main
from fidetype.trust.dropin import COMMIT_GATE, TrustGuard, _Codec
from fidetype.trust.frozen import FrozenTrustConfig

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("trust_core_vectors", ROOT / "tools" / "trust_core" / "make_vectors.py")
mv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mv)  # type: ignore[union-attr]


def _guard(**kw):
    cfg = FrozenTrustConfig(name="t", conformal_q=0.8, commit_gate=dict(COMMIT_GATE),
                            policy={"commit_p": 0.7, "offer_max_k": 3}, **kw)
    return TrustGuard(cfg, _Codec("nbest", {"name": "x", "version": "0", "modality": "other"}))


def test_disabled_guard_vector(tmp_path):
    from fidetype.trust.dropin import load

    vector = ROOT / "sdk/rust/tests/disabled-guard.json"
    bundle = json.loads(vector.read_text(encoding="utf-8"))
    cfg = FrozenTrustConfig(use_guard=bundle["use_guard"], policy=bundle["policy"],
                            commit_gate=bundle["commit_gate"])
    guard = TrustGuard(cfg, _guard()._codec)
    saved = guard.save(tmp_path / "disabled.json")
    out = tmp_path / "core.json"
    with pytest.raises(ValueError, match="use_guard"):
        load(saved)
    for source in (guard, saved):
        with pytest.raises(ValueError, match="use_guard"):
            export_core(source, out)
    with pytest.raises(SystemExit) as exc:
        main([str(saved), "-o", str(out)])
    assert exc.value.code == 2
    assert not out.exists()

    enabled = _guard()
    result = enabled.decide([{"text": "yes", "score": 0.0, "char_confidences": [0.0] * 3}])
    assert result.guard_risk == 1.0
    assert result.action != "commit"


@pytest.mark.parametrize("value", [None, "false", 0, 1])
def test_malformed_guard_flag_is_refused(tmp_path, value):
    from fidetype.trust.dropin import load

    guard = _guard(use_guard=value)
    with pytest.raises(ValueError, match="use_guard"):
        core_bundle(guard)
    with pytest.raises(ValueError, match="use_guard"):
        load(guard.save(tmp_path / "bad.json"))


def test_missing_guard_flag_defaults_to_enabled(tmp_path):
    from fidetype.trust.dropin import load

    path = _guard().save(tmp_path / "legacy.json")
    saved = json.loads(path.read_text(encoding="utf-8"))
    del saved["config"]["use_guard"]
    path.write_text(json.dumps(saved), encoding="utf-8")
    assert core_bundle(load(path))["use_guard"] is True


def test_bundle_fields_and_ids():
    g = _guard()
    b = core_bundle(g)
    assert b["schema"] == CORE_SCHEMA
    assert b["config_id"] == g.config_id == b["guard_id"]
    assert b["input_kind"] == "nbest"
    assert b["policy"]["commit_p"] == 0.7 and b["policy"]["commit_max_set"] is None
    assert b["commit_gate"] == {"min_chars": 1, "min_words": 0, "max_guard_risk": 1.0}
    assert b["commit_score"] is None and b["offer_gates"] == []
    json.dumps(b, allow_nan=False)  # no NaN or inf numbers


def test_non_finite_numbers_are_strings():
    codec = _Codec("nbest", {"name": "x", "version": "0", "modality": "other"})
    b = core_bundle(TrustGuard(FrozenTrustConfig(conformal_q=math.inf, commit_gate=dict(COMMIT_GATE),
                                                 policy={"commit_p": math.inf}), codec))
    assert b["conformal"]["q"] == "inf" and b["policy"]["commit_p"] == "inf"
    assert core_bundle(TrustGuard(FrozenTrustConfig(commit_gate=dict(COMMIT_GATE)), codec))["conformal"]["q"] == "nan"


def test_word_offers_export_slot_settings():
    g = TrustGuard(FrozenTrustConfig(commit_gate=dict(COMMIT_GATE), policy={"offer_words": True}),
                   _Codec("nbest", {"name": "x", "version": "0", "modality": "other"}))
    policy = core_bundle(g)["policy"]
    assert policy["offer_words"] is True
    assert (policy["word_conf_threshold"], policy["offer_words_k"], policy["word_max_alternatives"]) == (0.9, 3, 5)


def test_export_from_saved_guard_and_cli(tmp_path):
    g = _guard()
    gp = g.save(tmp_path / "guard.json")
    out = export_core(gp, tmp_path / "a.core.json")
    assert json.loads(out.read_text(encoding="utf-8")) == core_bundle(g)
    assert main([str(gp), "-o", str(tmp_path / "b.core.json")]) == 0
    assert (tmp_path / "b.core.json").read_text(encoding="utf-8") == out.read_text(encoding="utf-8")


def test_committed_vectors_match_the_python_reference():
    """The Rust parity vectors (sdk/rust/tests/trust_core) still equal TrustGuard.decide."""
    assert mv.main(["--check"]) == 0


def test_logits_guard_exports_its_decoder(tmp_path):
    from fidetype.adapters.ctc_logits import CTCVocab

    codec = _Codec("logits", {"name": "x", "version": "0", "modality": "other"}, CTCVocab(("<b>", "a", " "), 0))

    def my_decoder(lp):
        return ["a"]

    g = TrustGuard(FrozenTrustConfig(frame_temperature=1.3, commit_gate=dict(COMMIT_GATE)), codec, decode_fn=my_decoder)
    b = core_bundle(g)
    assert b["input_kind"] == "logits" and b["decoder"]["frame_temperature"] == 1.3
    assert b["decoder"]["name"].endswith("my_decoder")
    saved = json.loads(export_core(g.save(tmp_path / "g.json"), tmp_path / "g.core.json").read_text(encoding="utf-8"))
    assert saved["decoder"]["name"] == b["decoder"]["name"]  # the label in the guard file, not a placeholder


# --- what the trust core cannot apply: the export refuses it -------------------------------------

_CODEC = {"name": "x", "version": "0", "modality": "other"}


def test_commit_grounding_gate_is_refused():
    g = _guard()
    g.halluc_gate = object()  # a grounding gate needs logits and frames; the exporter checks the attribute
    with pytest.raises(ValueError, match="grounding gate"):
        core_bundle(g)


def test_external_prefix_score_is_refused():
    from types import SimpleNamespace

    g = _guard()
    g.commit_score = SimpleNamespace(unit="prefix", threshold=0.5)  # not a LearnedCommitScore (a frozen function)
    with pytest.raises(ValueError, match="learned sentence or prefix score only"):
        core_bundle(g)


def test_stream_prefix_score_is_refused():
    import dataclasses

    import numpy as np

    g = _guard()
    g.commit_score = dataclasses.replace(mv._score("prefix", np.random.default_rng(0), 0.5), unit="stream-prefix")
    with pytest.raises(ValueError, match="stream-prefix"):
        core_bundle(g)


@pytest.mark.parametrize("feature", ["coherence", "char_lm", "nb_share"])
def test_unsupported_offer_gate_features_are_refused(feature):
    from types import SimpleNamespace

    g = _guard()
    g.offer_gates = (SimpleNamespace(base=feature, feature=feature, threshold=0.1),)
    with pytest.raises(ValueError, match="offer-gate feature"):
        core_bundle(g)


def test_supported_offer_gates_are_exported():
    from fidetype.trust.offer_gate import OfferGate

    g = TrustGuard(FrozenTrustConfig(commit_gate=dict(COMMIT_GATE)), _Codec("nbest", dict(_CODEC)),
                   offer_gate=[OfferGate("margin", 0.05), OfferGate("-safety", -0.9)])
    assert core_bundle(g)["offer_gates"] == [{"feature": "margin", "threshold": 0.05},
                                             {"feature": "-safety", "threshold": -0.9}]


def test_other_policy_class_is_refused():
    g = TrustGuard(FrozenTrustConfig(commit_gate=dict(COMMIT_GATE), policy_class="always_commit"),
                   _Codec("nbest", dict(_CODEC)))
    with pytest.raises(ValueError, match="policy_class"):
        core_bundle(g)


@pytest.mark.parametrize("gate,match", [({"min_chars": 0, "min_words": 0, "max_guard_risk": 1.0}, "min_chars"),
                                        ({"min_chars": 1, "min_words": 0, "max_guard_risk": None}, "max_guard_risk"),
                                        ({"min_chars": 1, "min_words": 0}, "max_guard_risk")])
def test_unsafe_commit_gate_is_refused(gate, match):
    g = TrustGuard(FrozenTrustConfig(commit_gate=gate), _Codec("nbest", dict(_CODEC)))
    with pytest.raises(ValueError, match=match):
        core_bundle(g)


def test_vectors_list_inputs_that_python_refuses():
    """Each vector file lists refused n-best inputs; the Rust test checks that the core refuses them too."""
    for p in sorted(mv.OUT.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        assert len(d["refused"]) == len(mv.refused_inputs(d["name"]))
        assert all(r["python_error"] for r in d["refused"])


def test_unicode_vectors_straddle_the_three_character_commit_gate():
    vectors = json.loads((mv.OUT / "aps-marginal-mean.json").read_text(encoding="utf-8"))
    actions = {c["id"]: c["expect"]["raw_action"] for c in vectors["cases"] if c["id"].startswith("unicode-")}
    assert actions == {
        "unicode-composed": "ABSTAIN", "unicode-combining": "COMMIT",
        "unicode-emoji": "ABSTAIN", "unicode-zwj": "COMMIT",
        "unicode-supplementary-cjk": "ABSTAIN", "unicode-cjk": "COMMIT",
    }


def _vector_file():
    return json.loads(sorted(mv.OUT.glob("calibrated-offer-gates.json"))[0].read_text(encoding="utf-8"))


def test_check_tolerates_platform_last_bits_and_names_the_case():
    """macOS NumPy gives other last bits: the content id changes, the decisions do not (CI failure on macOS)."""
    import copy

    old = _vector_file()
    new = copy.deepcopy(old)
    new["core"]["sentence_temperature"] = old["core"]["sentence_temperature"] * (1 + 1e-15)
    suffix = old["core"]["guard_id"].partition("+")[2]
    new["core"]["config_id"] = "tcfg-0123456789abcdef"
    new["core"]["guard_id"] = "tcfg-0123456789abcdef+" + suffix
    new["cases"][3]["expect"]["p_top1"] += 5e-13
    errs, notes = [], []
    mv.compare_file("x", old, new, errs, notes)
    assert errs == [] and len(notes) == 2 and "last bits" in notes[0]
    # a different offer-gate part, a number beyond 1e-12 and a different action are errors that name the case
    bad = copy.deepcopy(new)
    bad["core"]["guard_id"] = "tcfg-0123456789abcdef+ogate-ffffffffffffffff"
    bad["cases"][5]["expect"]["guard_risk"] += 1e-9
    bad["cases"][7]["expect"]["action"] = "commit" if old["cases"][7]["expect"]["action"] != "commit" else "offer"
    errs, notes = [], []
    mv.compare_file("x", old, bad, errs, notes)
    assert any("guard_id" in e for e in errs)
    assert any(e.startswith(f"case {old['cases'][5]['id']} ") and "guard_risk" in e for e in errs)
    assert any(e.startswith(f"case {old['cases'][7]['id']} ") and "action" in e for e in errs)
