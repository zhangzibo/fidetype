"""Exercise the documented command and verify what a downstream consumer reads."""

import subprocess
import sys
from pathlib import Path

import numpy as np

import fidetype


def test_generated_decoder_stream(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "generated-decoder.jsonl"
    command = [sys.executable, "-I", "-B", "examples/tutorial_decoder_adapter.py", str(output)]
    run = subprocess.run(command, cwd=root, capture_output=True, text=True, check=True)
    assert "3 frames written; conformance: trust-ready" in run.stdout
    assert fidetype.validate(output, level="trust-ready").level == "trust-ready"

    header, *frames, boundary, end = fidetype.open_stream(output)
    assert header["vocab"] == ["<blank>", "a", "b"] and header["blank_id"] == 0
    assert header["frame_period"] == 0.04
    assert [frame["type"] for frame in frames] == ["frame"] * 3
    assert [frame["t"] for frame in frames] == [0.04, 0.08, 0.12]
    probs = np.exp([frame["log_probs"] for frame in frames])
    np.testing.assert_allclose(probs.sum(axis=1), 1, atol=1e-6)
    assert probs.argmax(axis=1).tolist() == [1, 0, 2]
    assert boundary == {"type": "segment_end", "t": 0.12, "unit": "utterance"}
    assert end == {"type": "end"}

    original = output.read_bytes()
    retry = subprocess.run(command, cwd=root, capture_output=True)
    assert retry.returncode != 0 and output.read_bytes() == original
