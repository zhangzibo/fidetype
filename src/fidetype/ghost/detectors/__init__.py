"""Ghost-layer state detectors (Claude lane). Each class satisfies ``contract.Detector``.

- :class:`ErrPDetector`: state ``"error"`` from EEG error-related potentials.
- :class:`P300Detector`: state ``"surprise"`` from the EEG P300 response.

Detectors ship without weights. Fit them on the user's own or licence-clean data.
"""

from fidetype.ghost.detectors.errp import ErrPDetector
from fidetype.ghost.detectors.p300 import P300Detector

__all__ = ["ErrPDetector", "P300Detector"]
