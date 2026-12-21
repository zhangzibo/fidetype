"""Ghost-layer state detectors (Claude lane). Each class satisfies ``contract.Detector``.

- :class:`ErrPDetector`: state ``"error"`` from EEG error-related potentials.
- :class:`P300Detector`: state ``"surprise"`` from the EEG P300 response.
- :class:`EmgConfirmDetector`: state ``"confirm"`` from wrist sEMG (C4 failed on held-out people; do not use as a confirm channel).
- :class:`WorkloadDetector`: state ``"workload"`` from EEG band power plus eye / muscle artefact features (read the C5 result first).
- :class:`MatteredDetector`: state ``"mattered"`` (item later remembered) from study-phase ERPs and band power plus eye / muscle artefact features (read the G2.2.3 result first).

Detectors ship without weights. Fit them on the user's own or licence-clean data.
"""

from fidetype.ghost.detectors.emg_confirm import EmgConfirmDetector
from fidetype.ghost.detectors.errp import ErrPDetector
from fidetype.ghost.detectors.mattered import MatteredDetector
from fidetype.ghost.detectors.p300 import P300Detector
from fidetype.ghost.detectors.workload import WorkloadDetector

__all__ = ["EmgConfirmDetector", "ErrPDetector", "MatteredDetector", "P300Detector", "WorkloadDetector"]
