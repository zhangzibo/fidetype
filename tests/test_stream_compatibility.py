"""Generated examples for the RC4 stream compatibility guide."""
import json
from pathlib import Path

import pytest

from fidetype import open_stream
from fidetype.conformance import check_file
from fidetype.inprocess import InProcessStream, StreamLost


GUIDE = Path(__file__).resolve().parents[1] / "docs" / "stream-compatibility.md"


def test_guide_example():
    # Exercise the user-facing snippet itself so its imports and header stay in sync.
    _, code = GUIDE.read_text(encoding="utf-8").split("```python\n")
    exec(compile(code.split("\n```", 1)[0], str(GUIDE), "exec"), {})


@pytest.mark.parametrize(("version", "accepted"), [
    ("0.1", True), ("1.3", True), ("2.0", False), ("1.0.0", False),
    ("1.01", False), (1.0, False),
])
def test_file_and_inprocess_header_version(tmp_path, version, accepted):
    events = [
        {"type": "header", "spec_version": version, "vocab_type": "char",
         "vocab": ["_", "x"], "blank_id": 0, "source": "generated"},
        {"type": "frame", "t": 0.0, "log_probs": [None, 0.0]},
        {"type": "end"},
    ]
    path = tmp_path / "generated.jsonl"
    path.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")
    report = check_file(path)
    assert report.passes("core") == accepted
    channel = InProcessStream(capacity=len(events))
    if accepted:
        with channel.writer() as writer:
            for event in open_stream(path):
                writer.send(event)
        with channel.reader() as reader:
            assert list(reader) == events
    else:
        assert any(result.check_id == "NTS-VERSION" and result.status == "fail"
                   for result in report.results)
        with pytest.raises(ValueError):
            channel.send(events[0])
        with pytest.raises(StreamLost):
            next(channel)
