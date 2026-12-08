"""Verify the Rust CTC frame fixture using the original saved Python guard."""
import json
from pathlib import Path

import numpy as np
import pytest

from fidetype.trust import load
from fidetype.trust.core_export import export_core


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "sdk/rust/tests/trust_core/logits/builtin-ctc-reference.json"


def test_frame_vectors_replay_original_decoder(tmp_path):
    vectors = json.loads(FIXTURE.read_bytes())
    source = ROOT / vectors["source"]
    original = json.loads(source.read_bytes())
    assert vectors["blank_id"] == original["input"]["blank_id"]
    assert vectors["vocab"] == original["input"]["vocab"]
    assert vectors["core"] == json.loads(export_core(source, tmp_path / "core.json").read_bytes())
    guard = load(source)
    for case in vectors["cases"]:
        frames = np.array([vectors["log_prob_rows"][key] for key in case["frames"]])
        decision = guard.decide(frames)
        # The guard captures exactly the hypotheses passed to its calibrated policy.
        for hyp, ref in zip(guard._last_nb.candidates, case["nbest"], strict=True):
            assert hyp.text == ref["text"]
            for key in ("score", "logp_acoustic", "logp_lm", "char_confidences"):
                assert getattr(hyp, key) == pytest.approx(ref[key], abs=1e-12, rel=0)
        ref = case["expect"]
        for key in ("action", "raw_action", "text", "complete", "n_words_committed", "commit_score"):
            assert getattr(decision, key) == ref[key]
        assert list(decision.choices) == ref["choices"]
        for key in ("p_top1", "guard_risk"):
            assert getattr(decision, key) == pytest.approx(ref[key], abs=1e-12, rel=0)
