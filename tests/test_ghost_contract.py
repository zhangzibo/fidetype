"""Contract v1 of the ghost layer (src/fidetype/ghost/contract.py)."""

import numpy as np
import pytest

from fidetype.ghost.contract import (
    CONTRACT_VERSION,
    STATE_NAMES,
    ConstantDetector,
    Detector,
    Epoch,
    StateEvent,
    emit,
)


def _epoch() -> Epoch:
    return Epoch(data=np.zeros((4, 200)), fs=250.0, channels=("Fz", "FCz", "Cz", "Pz"), t0=10.0, t1=10.8, marker="ai_action")


def test_contract_is_frozen_at_v1() -> None:
    assert CONTRACT_VERSION == "1"
    assert STATE_NAMES == ("error", "surprise", "confirm", "workload", "attention", "mattered")
    assert "emotion" not in STATE_NAMES


def test_stub_satisfies_protocol_and_round_trips() -> None:
    det = ConstantDetector("error", p=0.7, abstain=False)
    assert isinstance(det, Detector)
    ev = emit(det, _epoch(), t_emit=10.85, provenance={"run": "test"})
    back = StateEvent.from_dict(ev.to_dict())
    assert back == ev
    assert ev.to_dict()["contract"] == "1"
    assert "data" not in ev.to_dict()  # derived events only


@pytest.mark.parametrize(
    "kw",
    [
        {"state": "emotion"},
        {"p": 1.5},
        {"p": float("nan")},
        {"sources": ()},
        {"sources": ("camera_raw",)},
        {"t1": 9.0},
    ],
)
def test_invalid_events_are_refused(kw: dict) -> None:
    base = dict(state="error", p=0.5, abstain=True, calibration_id="c", sources=("eeg",), t0=10.0, t1=10.8,
                t_emit=10.9, model="m", model_version="1")
    base.update(kw)
    with pytest.raises(ValueError):
        StateEvent(**base)


def test_other_contract_version_is_refused() -> None:
    d = emit(ConstantDetector(), _epoch(), t_emit=11.0).to_dict()
    d["contract"] = "2"
    with pytest.raises(ValueError):
        StateEvent.from_dict(d)
