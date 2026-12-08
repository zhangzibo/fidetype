import importlib.util
import io
from pathlib import Path

import pytest


spec = importlib.util.spec_from_file_location("p300_sequence_comparison", Path(__file__).with_name("compare.py"))
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)


def test_only_calibration_files_are_opened(monkeypatch, tmp_path):
    # Keep the published manifest real. Substitute every recording byte and reader.
    import json
    records = json.loads(compare.MANIFEST.read_text())["files"]
    expected = {tmp_path / row["name"]: row["sha256"] for row in records if "/Train/" in row["name"]}
    opened, decoded = [], []
    original_open = Path.open

    def fake_open(path, *args, **kwargs):
        if path == compare.MANIFEST:
            return original_open(path, *args, **kwargs)
        assert path in expected
        opened.append(path)
        stream = io.BytesIO()
        stream.hexdigest = lambda: expected[path]
        return stream

    monkeypatch.setattr(Path, "open", fake_open)
    monkeypatch.setattr(compare.hashlib, "file_digest", lambda stream, algorithm: stream)
    monkeypatch.setattr(compare.bigp3bci, "read_run", decoded.append)
    subjects = list(compare.calibration_subjects(tmp_path))
    assert opened == decoded == sorted(expected)
    assert len(subjects) == 13 and all(len(s.train) == 5 and not s.test for s in subjects)


def test_refusal_counts_candidate_commits():
    # Highly informative generated calibration and a null that is equally sharp.
    labels = ["A", "B"] * 240
    real = [[(t, -0.01), ("C", -5.0)] for t in labels]
    count, other_failures = compare.control(real, labels, ["generated"] * len(labels), real)
    assert count == len(labels) and not other_failures


def test_pairing_and_full_vocabulary_scores():
    counts = {"22": [2, 3], "23": [7, 4], "32": [3, 4], "33": [10, 7]}
    delta = compare.contrasts(counts)
    assert delta["interaction"] == {"min": 2, "median": 2, "max": 2}
    assert delta["null_3_minus_2_at_fit_2"]["median"] == 3
    scores = compare.distribution([[("", -1), ("A", -2)], [("B", -1), ("", -4)]])
    assert scores["top_posterior_quartiles"] == pytest.approx([compare.math.exp(-1)] * 3)
    assert scores["top_two_log_margin_quartiles"] == [1.5, 2, 2.5]
    assert scores["no_selection_first"] == 1
