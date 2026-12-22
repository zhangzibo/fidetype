import json
from pathlib import Path
import runpy
import subprocess
import sys

import numpy as np
import pytest


TOOL = Path(__file__).parents[1] / "tools/ghost/session_timing.py"
align = runpy.run_path(str(TOOL))["align"]


def pulses(delay=8, jitter=0):
    ticks = np.arange(30000)
    marker = (ticks - 50) % 300 < 20
    light = np.zeros(len(marker))
    for i, onset in enumerate(range(50, 30000, 300)):
        index = onset + delay + (-1)**i * jitter
        light[index:index+20] = 1
    return ticks / 200, marker, light


@pytest.mark.parametrize("delay", [8, -8, 0])
def test_signed_correction_at_jitter_limit(delay):
    events = np.array([0.3, 11, 200.5])
    report, aligned = align(*pulses(delay, 2), events)
    assert report["jitter_ms"] == pytest.approx(10)
    assert report["status"] == "timing_pass"
    np.testing.assert_allclose(aligned, events + delay / 200)
    np.testing.assert_array_equal(events, [0.3, 11, 200.5])


def test_no_correction_when_block_fails():
    report, aligned = align(*pulses(jitter=3), [1])
    assert report["status"] == "timing_fail" and aligned is None
    t, m, light = pulses()
    with pytest.raises(ValueError):
        align(t[:-300], m[:-300], light[:-300], [])
    with pytest.raises(ValueError):
        align(t * 1.02, m, light, [])
    for invalid in ([1, np.nan], [2, 1], [[3]]):
        with pytest.raises(ValueError):
            align(t, m, light, invalid)


@pytest.mark.parametrize("origin", [1e6, 1.8e9])
def test_effect_of_large_clock_origin(origin):
    t, m, light = pulses(8, 2)
    report, corrected = align(t + origin, m, light, [origin])
    assert report["status"] == "timing_pass"
    assert abs(corrected[0] - origin - .04) < 1e-6
    # Increase each 50 ms lag by 10 microseconds without changing the sample grid order.
    t[60::600] += 0.00001
    report, corrected = align(t + origin, m, light, [origin])
    assert report["status"] == "timing_fail" and corrected is None


def test_cli(tmp_path):
    cli = [sys.executable, "-I", "-B", str(TOOL)]
    report = json.loads(subprocess.check_output(cli + ["--synthetic"]))
    assert report["synthetic"] and report["flashes"] == 100
    assert report["offset_ms"] == pytest.approx(40)
    path = tmp_path / "capture.csv"
    for jitter, code in [(1, 0), (3, 1)]:
        np.savetxt(path, np.array(pulses(jitter=jitter)).T, delimiter=",",
                   header="time_s,marker,light", comments="")
        result = subprocess.run(cli + ["--csv", str(path)], capture_output=True)
        data = json.loads(result.stdout)
        assert result.returncode == code and not data["synthetic"]
        assert data["jitter_ms"] == pytest.approx(jitter * 5)
    path.write_text("wrong header", encoding="utf8")
    result = subprocess.run(cli + ["--csv", str(path)], capture_output=True)
    assert result.returncode and json.loads(result.stdout)["reason"] == "invalid_capture"
