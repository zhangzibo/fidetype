"""Ghost-layer state detectors (Claude lane). Each class satisfies ``contract.Detector``.

- :class:`ErrPDetector`: state ``"error"`` from EEG error-related potentials.
- :class:`P300Detector`: state ``"surprise"`` from the EEG P300 response.
- :class:`EmgConfirmDetector`: state ``"confirm"`` from wrist sEMG (C4 failed on held-out people; do not use as a confirm channel).

Detectors ship without weights. Fit them on the user's own or licence-clean data.
"""

from fidetype.ghost.detectors.emg_confirm import EmgConfirmDetector
from fidetype.ghost.detectors.errp import ErrPDetector
from fidetype.ghost.detectors.p300 import P300Detector

__all__ = ["EmgConfirmDetector", "ErrPDetector", "P300Detector"]
