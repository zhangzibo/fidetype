"""Exercise the documented frame decoder on generated typing feedback."""

import json
import runpy
from pathlib import Path

import numpy as np

from fidetype.streams.vocab import VOCAB
from fidetype.typing_ui.feedback import export_calibration
from fidetype.typing_ui.feedback_join import join, stream_source


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "join_frame_feedback.py"


def test_documented_example_runs(capsys):
    runpy.run_path(str(EXAMPLE), run_name="__main__")
    assert capsys.readouterr().out.strip() == "Joined (4, 28) frame scores with correction 'cap'."


def test_typed_label_is_paired_with_archived_scores_and_checked_against_shown_text(tmp_path):
    example = runpy.run_path(str(EXAMPLE))
    feedback, frames = tmp_path / "feedback.jsonl", tmp_path / "frames.jsonl"
    example["record_example"](feedback, frames)
    decode_frames = example["decode_frames"]
    rows = export_calibration(feedback)
    assert len(rows) == 1 and rows[0]["committed_text"] == "cat" and rows[0]["text"] == "cap"
    events = [json.loads(line) for line in frames.read_text(encoding="utf-8").splitlines()]
    original = np.array([e["log_probs"] for e in events if e["type"] == "frame"])
    assert rows[0]["ref"]["input"]["stream_id"] == events[0]["meta"]["stream.id"]
    decoded = decode_frames(original)
    assert decoded[0][0] == "cat" and all(text != "cap" and np.isfinite(score) for text, score in decoded)

    source = stream_source(frames)
    result = join(rows, source, kind="logits", decode_fn=decode_frames)
    assert result.report["joined_by_key"] == {"frames+stream": 1}
    assert result.rows[0]["join"]["text_check"] == "passed" and result.texts == ["cap"]
    np.testing.assert_array_equal(result.inputs[0], original)

    def different_vocabulary(matrix):
        # Exchanging two token columns makes the decoder read the correction as its top candidate.
        columns = np.arange(len(VOCAB))
        p, t = VOCAB.index("p"), VOCAB.index("t")
        columns[[p, t]] = columns[[t, p]]
        return decode_frames(matrix[:, columns])

    assert different_vocabulary(original)[0][0] == "cap"
    refused = join(rows, source, kind="logits", decode_fn=different_vocabulary)
    assert refused.report["refused_by_reason"] == {"text_mismatch": 1}
    assert refused.inputs == [] and refused.texts == []
