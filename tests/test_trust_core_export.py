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


def test_word_offers_are_refused():
    g = TrustGuard(FrozenTrustConfig(commit_gate=dict(COMMIT_GATE), policy={"offer_words": True}),
                   _Codec("nbest", {"name": "x", "version": "0", "modality": "other"}))
    with pytest.raises(ValueError, match="offer_words"):
        core_bundle(g)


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
