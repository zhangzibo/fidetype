import hashlib
from types import SimpleNamespace

import numpy as np
import pytest

import compare


@pytest.mark.parametrize(("name", "fs"), [("eeg-research", 160), ("wrist-semg", 2000)])
def test_identical_reference_and_chunk_invariance(name, fs):
    data = np.random.default_rng(8).normal(size=(7 * fs, 4))
    whole = compare.recording_scores(data, fs, "uV", name, chunk=len(data))
    chunks = compare.recording_scores(data[:6 * fs], fs, "uV", name, chunk=127)
    np.testing.assert_allclose(chunks, whole, atol=1e-10, rtol=1e-10)
    assert chunks.shape == (9, 2, 2)
    assert not np.allclose(chunks[0], chunks[-1])
    assert compare.recording_scores(data[:5 * fs], fs, "uV", name) is None


def test_paired_medians_and_short_recording_count(monkeypatch):
    def generated(index, *args):
        if index == 3:
            return None
        scores = np.full((9, 2, 2), (0, 5, 50)[index], dtype=float)
        scores[compare.CELLS.index(compare.REFERENCE)] = (9, 10, 100)[index]
        return scores

    monkeypatch.setattr(compare, "recording_scores", generated)
    summary = compare.summarize([(i, 160, "uV") for i in range(4)], "eeg-research")
    assert (summary["selected"], summary["analyzed"], summary["too_short"]) == (4, 3, 1)
    assert np.all(np.asarray(summary["cells"][0]["median"]) == 5)
    assert np.all(np.asarray(summary["cells"][0]["median_paired_difference"]) == -9)
    assert np.all(np.asarray(summary["cells"][4]["median_paired_difference"]) == 0)
    with pytest.raises(ValueError, match="no eligible"):
        compare.summarize([(3, 160, "uV")], "eeg-research")


def test_channelwise_metric():
    data = np.array([[-1, 8], [0, 9], [1, 10], [2, 11], [3, 12]])
    np.testing.assert_allclose(compare.metrics(data), [5.5, abs(2 / 1.349 - 1)])


def test_missing_selected_recording_stops_before_read(tmp_path, monkeypatch):
    clean = tmp_path / "raw/toronto-semg/extracted/CleanData"
    expected = []
    for person in range(1, 5):
        directory = clean / f"P{person}/T1/Data"
        directory.mkdir(parents=True)
        for i in range(9):
            path = directory / f"A_240101_0000{i:02d}.rhd"
            path.touch()
            if i in (0, 7):
                expected.append(path)
    keys = "".join(path.relative_to(clean).as_posix() + "\n" for path in expected)
    monkeypatch.setattr(compare, "TORONTO_ROSTER_SHA256", hashlib.sha256(keys.encode()).hexdigest())
    reads = []

    def read(path):
        reads.append(path)
        return SimpleNamespace(amplifier_uv=np.zeros((1, 1)), sample_rate=2000)

    monkeypatch.setattr(compare.toronto_semg, "read_rhd", read)
    assert len(list(compare.recordings(tmp_path, "Toronto sEMG"))) == 8
    assert reads == expected
    expected[-2].unlink()  # Eight files remain for this participant, enough to fill the stride.
    reads.clear()
    with pytest.raises(ValueError, match="archive roster"):
        list(compare.recordings(tmp_path, "Toronto sEMG"))
    assert reads == []
