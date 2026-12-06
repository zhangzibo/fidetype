"""Pair a generated typing-page correction with its original CTC frame scores.

Run from the repository root: python examples/join_frame_feedback.py
"""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import numpy as np

from fidetype import open_stream
from fidetype.lm.beam import ctc_prefix_beam_search
from fidetype.streams.vocab import VOCAB
from fidetype.typing_ui.feedback import FeedbackWriter, export_calibration
from fidetype.typing_ui.feedback_join import join, stream_source
from fidetype.typing_ui.session import TypingSession


def decode_frames(log_probs):
    """The app's CTC search, with the same vocabulary and settings used for display."""
    hypotheses = ctc_prefix_beam_search(log_probs, beam=4, n_best=3, align=False)
    return [(h.text, h.score) for h in hypotheses]


def record_example(feedback_path: Path, stream_path: Path) -> None:
    # Four frames with peaks on c, c, a, t in Fidetype's character vocabulary (blank at 0).
    peaks = [VOCAB.index(char) for char in "ccat"]
    probs = np.full((len(peaks), len(VOCAB)), 0.01 / (len(VOCAB) - 1))
    probs[np.arange(len(peaks)), peaks] = 0.99
    log_probs = np.log(probs)
    times = [0.00, 0.04, 0.08, 0.12]
    stream_id = str(uuid4())
    with open_stream(stream_path, "w", source="generated-ctc", vocab=VOCAB,
                     blank_id=0, meta={"stream.id": stream_id}) as writer:
        for t, row in zip(times, log_probs):
            writer.frame(t, row)
        writer.segment_end(times[-1])

    # Simulate one full commit from the app and a person typing a different word.
    shown = decode_frames(log_probs)[0][0]
    with closing(FeedbackWriter(feedback_path)) as feedback:
        page = TypingSession(feedback=feedback)
        entry = page.add_decision({
            "type": "trust_decision", "is_final": True, "action": "COMMIT", "complete": True,
            "session": "demo", "seq": 0, "utterance": 0, "shown": [shown],
            "input": {"kind": "frames", "stream_id": stream_id, "frame_range": [0, len(times)],
                      "t_range": [times[0], times[-1]]},
        })
        page.act("correct", entry.id, text="cap")


def main() -> None:
    with TemporaryDirectory() as tmp:
        feedback, frames = Path(tmp) / "feedback.jsonl", Path(tmp) / "frames.jsonl"
        record_example(feedback, frames)
        result = join(export_calibration(feedback), stream_source(frames),
                      kind="logits", decode_fn=decode_frames)
        if result.report["joined"] != 1:
            raise RuntimeError(f"Expected one joined correction: {result.report['refused_by_reason']}")
        print(f"Joined {result.inputs[0].shape} frame scores with correction {result.texts[0]!r}.")


if __name__ == "__main__":
    main()
