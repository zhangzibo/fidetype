"""Check the shared Rust vectors against a saved logits guard and its public Python entry point."""
import json
from pathlib import Path

import numpy as np
import pytest

from fidetype.trust import load
from fidetype.trust.core_export import export_core


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "sdk/rust/tests/trust_core/logits/calibrated.json"


def test_calibrated_logits_frame_counts(tmp_path):
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    source = ROOT / fixture["source"]
    bundle = json.loads(export_core(source, tmp_path / "core.json").read_text(encoding="utf-8"))
    assert fixture["core"] == bundle
    assert bundle["input_kind"] == "logits" and "frames_per_char" in bundle["commit_score"]["features"]
    width = len(json.loads(source.read_text(encoding="utf-8"))["input"]["vocab"])
    # Replay one generated decoder output. Only the frame count changes between cases.
    guard = load(source, decode_fn=lambda frames: fixture["nbest"])
    actions = set()
    for case in fixture["cases"]:
        frames = np.full((case["n_frames"], width), -np.log(width))
        result = guard.decide(frames)
        expected = case["expect"]
        assert list(result.choices) == expected["choices"]
        for field in ("action", "raw_action", "text", "n_words_committed", "complete"):
            assert getattr(result, field) == expected[field]
        for field in ("p_top1", "guard_risk", "commit_score"):
            assert getattr(result, field) == pytest.approx(expected[field], abs=1e-12, rel=0)
        actions.add(result.action)
    assert actions == {"commit", "offer"}
