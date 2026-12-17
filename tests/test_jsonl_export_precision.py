"""Generated round trips through the batch JSON Lines exporter."""

import json

import numpy as np
import pytest

import fidetype
from fidetype.conformance.io import write_jsonl


@pytest.mark.parametrize("export", [fidetype.write_stream, write_jsonl])
def test_dense_normalization_round_trip(tmp_path, export):
    near = -np.log(2) + 0.0009999
    rows = [[near, near], [-np.log(2)] * 2, [0.00099999, -np.inf]]
    stream = fidetype.NeuralTextStream(rows, [0, 1, 2], ["_", "a"])
    path = tmp_path / "dense.jsonl"
    export(stream, path)

    restored = fidetype.read_stream(path)
    restored.validate()
    frames = [json.loads(line)["log_probs"] for line in path.read_text().splitlines()[1:-1]]
    assert frames[0] == stream.log_probs[0].tolist()
    assert frames[1] == [-0.693147, -0.693147]
    assert frames[2] == [float(stream.log_probs[2, 0]), None]


@pytest.mark.parametrize("export", [fidetype.write_stream, write_jsonl])
def test_dense_time_collisions_round_trip(tmp_path, export):
    times = [0.12345678912, 0.9999999996, 0.9999999997, 1.0000000001,
             1.0000000006, 1.0000000007, 2.12345678912]
    stream = fidetype.NeuralTextStream([[0, -np.inf]] * len(times), times, ["_", "a"])
    path = tmp_path / "times.jsonl"
    export(stream, path)

    restored = fidetype.read_stream(path)
    np.testing.assert_array_equal(restored.frame_times, [0.123456789, *times[1:-1], 2.123456789])
