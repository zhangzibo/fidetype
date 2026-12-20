import json
from pathlib import Path
import runpy
import subprocess
import sys

import numpy as np
import pytest

TOOL = Path(__file__).parents[1] / "tools/ghost/photodiode.py"
tool = runpy.run_path(str(TOOL))
measure = tool["measure"]


def test_synthetic_and_csv(tmp_path):
    cli = [sys.executable, "-I", "-B", str(TOOL)]
    observed = json.loads(subprocess.check_output(cli + ["--synthetic"]))
    assert observed == dict(flashes=10, offset_ms=37, jitter_ms=0, sample_ms=1)
    t, marker, light = tool["square_wave"]()
    sensor = light.reshape(10, -1).copy()
    sensor[::2] = np.roll(sensor[::2], 10, axis=1)
    path = tmp_path / "pulses.csv"
    np.savetxt(path, np.array([t, marker, 8 + 2 * sensor.ravel()]).T,
               header="time_s,marker,light", comments="", delimiter=",")
    result = json.loads(subprocess.check_output(cli + ["--csv", str(path)]))
    assert result == dict(flashes=10, offset_ms=42, jitter_ms=5, sample_ms=1)
    assert measure(t, light, marker)["offset_ms"] == pytest.approx(-37)


def test_unmatched_ambiguous_and_discontinuous():
    t, marker, light = tool["square_wave"]()
    for args in [(t, marker, light, 10), (t, marker, light, 250),
                 (t, marker, light * (t > .5)), (t, marker, light * 0),
                 (t + (t > 1) / 100, marker, light)]:
        with pytest.raises(ValueError):
            measure(*args)
