import numpy as np
import pytest

pytest.importorskip("cryptography")
from fidetype.ghost.io.pipeline import Consent, replay_marker


class Withheld:
    state = "error"
    sources = ("eeg",)
    channels = ("Cz",)
    window = (0., .8)
    model = "test"
    model_version = "0"
    calibration_id = "fixture"

    def predict(self, epoch):
        assert epoch.marker == "ai_action"
        assert epoch.data.shape == (1, 410)
        return self.p, True


@pytest.mark.parametrize("state", ["error", "surprise"])
@pytest.mark.parametrize("p", [0., .5, .999, 1.])
def test_abstention_has_priority(state, p):
    detector = Withheld()
    detector.p = p
    detector.state = state
    clean = np.random.default_rng(7).normal(0, 8, (1, 512))
    result = replay_marker(detector, clean, 512., ("Cz",), 0., 0,
                           "ai_action", Consent({"eeg"}), {"licence": "internal benchmark"})
    assert result.event.p == p and result.event.abstain
    assert result.decision == "ABSTAIN"
    assert result.marker_to_guard_ms == pytest.approx(800 + result.delay_ms)
    assert result.event.t_emit >= result.event.t1
