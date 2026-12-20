"""Frozen interface between ghost-layer detectors and the pipeline (contract v1, 2026-12-19).

Both lanes import this module. Neither lane edits it. A change needs a new contract
version agreed in ``wiki/questions/ghost-layer-work-split.md``.

Data flow::

    sensor streams + marker stream -> pipeline epochs a window -> Detector.predict(epoch)
    -> StateEvent -> trust guard / storage / apps

Rules:

- Derived events only. A StateEvent never carries raw signal samples.
- ``p`` is a calibrated probability that ``state`` is present in the window.
- ``abstain`` is True when the detector does not trust its own output. Then ``p`` is
  still reported, and consumers must not act on it.
- No state is named "emotion" (EU AI Act Art. 5(1)(f)).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Protocol, Sequence, runtime_checkable

import numpy as np

CONTRACT_VERSION = "1"

#: Closed list of state names. Add a name only through a contract version change.
STATE_NAMES: tuple[str, ...] = (
    "error",  # error-related potential while watching an AI or machine act
    "surprise",  # P300 / oddball response to an event
    "confirm",  # explicit "yes" (EMG micro-gesture or similar)
    "workload",  # sustained mental workload
    "attention",  # attention on the current content
    "mattered",  # "this moment mattered" (memory-encoding proxy)
)

#: Sensor kinds a StateEvent can name in ``sources``.
SOURCE_KINDS: tuple[str, ...] = ("eeg", "emg", "gaze", "face", "behaviour", "ai", "synthetic")


@dataclass(frozen=True)
class Epoch:
    """One analysis window handed to a detector.

    ``data`` has shape (n_channels, n_samples), in microvolts for EEG/EMG.
    ``t0`` and ``t1`` are LSL clock seconds. ``marker`` is the event that opened the
    window (for example ``"ai_action"``), or None for sliding windows.
    """

    data: np.ndarray
    fs: float
    channels: Sequence[str]
    t0: float
    t1: float
    marker: str | None = None
    extra: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class StateEvent:
    """One derived state signal. This is what apps and the trust guard consume."""

    state: str
    p: float
    abstain: bool
    calibration_id: str
    sources: tuple[str, ...]
    t0: float
    t1: float
    t_emit: float
    model: str
    model_version: str
    provenance: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.state not in STATE_NAMES:
            raise ValueError(f"unknown state {self.state!r}; allowed: {STATE_NAMES}")
        if not (0.0 <= self.p <= 1.0) or self.p != self.p:
            raise ValueError(f"p must be a probability in [0, 1], got {self.p!r}")
        bad = [s for s in self.sources if s not in SOURCE_KINDS]
        if not self.sources or bad:
            raise ValueError(f"sources must be non-empty and in {SOURCE_KINDS}, got {self.sources!r}")
        if self.t1 < self.t0:
            raise ValueError("t1 must not be before t0")

    def to_dict(self) -> dict:
        return {
            "contract": CONTRACT_VERSION,
            "state": self.state,
            "p": float(self.p),
            "abstain": bool(self.abstain),
            "calibration_id": self.calibration_id,
            "sources": list(self.sources),
            "t0": float(self.t0),
            "t1": float(self.t1),
            "t_emit": float(self.t_emit),
            "model": self.model,
            "model_version": self.model_version,
            "provenance": dict(self.provenance),
        }

    @classmethod
    def from_dict(cls, d: Mapping) -> "StateEvent":
        if str(d.get("contract")) != CONTRACT_VERSION:
            raise ValueError(f"contract version {d.get('contract')!r} != {CONTRACT_VERSION!r}")
        return cls(
            state=d["state"],
            p=float(d["p"]),
            abstain=bool(d["abstain"]),
            calibration_id=str(d["calibration_id"]),
            sources=tuple(d["sources"]),
            t0=float(d["t0"]),
            t1=float(d["t1"]),
            t_emit=float(d["t_emit"]),
            model=str(d["model"]),
            model_version=str(d["model_version"]),
            provenance=dict(d.get("provenance", {})),
        )


@runtime_checkable
class Detector(Protocol):
    """What every detector exposes. The pipeline only calls these members."""

    state: str  # one of STATE_NAMES
    sources: tuple[str, ...]  # sensor kinds it needs
    window: tuple[float, float]  # seconds relative to the marker, e.g. (0.0, 0.8)
    channels: Sequence[str]  # channel names it expects (empty = any)
    model: str
    model_version: str
    calibration_id: str

    def predict(self, epoch: Epoch) -> tuple[float, bool]:
        """Return (calibrated probability, abstain)."""
        ...


class ConstantDetector:
    """Stub detector for pipeline tests before real detectors land. Never ship it."""

    def __init__(self, state: str = "error", p: float = 0.5, abstain: bool = True) -> None:
        if state not in STATE_NAMES:
            raise ValueError(state)
        self.state = state
        self.sources = ("synthetic",)
        self.window = (0.0, 0.8)
        self.channels: Sequence[str] = ()
        self.model = "constant-stub"
        self.model_version = "0"
        self.calibration_id = "none"
        self._p = p
        self._abstain = abstain

    def predict(self, epoch: Epoch) -> tuple[float, bool]:
        return self._p, self._abstain


def emit(detector: Detector, epoch: Epoch, t_emit: float, provenance: Mapping[str, str] | None = None) -> StateEvent:
    """Run one detector on one epoch and wrap the result as a StateEvent."""
    p, abstain = detector.predict(epoch)
    return StateEvent(
        state=detector.state,
        p=float(p),
        abstain=bool(abstain),
        calibration_id=detector.calibration_id,
        sources=tuple(detector.sources),
        t0=epoch.t0,
        t1=epoch.t1,
        t_emit=t_emit,
        model=detector.model,
        model_version=detector.model_version,
        provenance=dict(provenance or {}),
    )
