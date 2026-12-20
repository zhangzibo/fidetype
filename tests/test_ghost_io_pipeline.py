import numpy as np
import pytest

pytest.importorskip("cryptography")
from fidetype.ghost.contract import ConstantDetector, Detector
from fidetype.ghost.io.pipeline import epoch_for, evaluate, guard
from fidetype.ghost.io.privacy import Consent


class Swap:
    state = "confirm"
    sources = ("emg",)
    channels = ("right", "left")
    window = (-.2, .3)
    model = "probe"
    model_version = "1"
    calibration_id = "fixture"

    def predict(self, epoch):
        assert epoch.marker == "key_press"
        assert epoch.channels == self.channels
        assert (epoch.t0, epoch.t1) == (10.3, 10.8)
        assert epoch.data.tolist() == [[13, 14, 15, 16, 17], [3, 4, 5, 6, 7]]
        return .99, False


def test_swap_and_guard():
    d = Swap()
    assert isinstance(d, Detector)
    epoch = epoch_for(d, np.arange(20).reshape(2, 10), 10, ["left", "right"], 10., 5, "key_press")
    with pytest.raises(PermissionError):
        evaluate(d, epoch, Consent(), lambda: 11.)
    result = evaluate(d, epoch, Consent({"emg"}), lambda: 11.)
    assert result.state == "confirm" and result.t_emit == 11. and guard(result) == "OFFER"
    withheld = evaluate(ConstantDetector(p=1), epoch, Consent({"synthetic"}), lambda: 11.)
    assert guard(withheld) == "ABSTAIN"


@pytest.mark.parametrize("index", [0, 9])
def test_no_clipped_window(index):
    with pytest.raises(ValueError):
        epoch_for(Swap(), np.zeros((2, 10)), 10, ["left", "right"], 0., index, "key_press")


def test_generated_replay_command():
    import importlib.util
    import json
    from pathlib import Path
    import subprocess
    import sys

    if not all(importlib.util.find_spec(pkg) for pkg in ("pylsl", "brainflow")):
        pytest.skip("requires lsl and brainflow extras")
    tool = Path(__file__).resolve().parents[1] / "tools/ghost/replay.py"
    result = subprocess.run([sys.executable, "-I", "-B", str(tool)], check=True, timeout=45,
                            stdout=subprocess.PIPE, text=True)
    reports = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    assert reports
    for row in reports:
        assert row["decision"] == "ABSTAIN" and row["abstain"] is True
        assert row["model"] == "constant-stub" and row["delay_ms"] >= 0
