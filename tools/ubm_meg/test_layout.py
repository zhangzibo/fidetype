"""Synthetic controls in the repo environment. Run directly for the installed SDK check."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root), str(root / "src")]
from tools.ubm_meg import layout  # noqa: E402


class LayoutChecks(unittest.TestCase):
    def test_oracle_rejects_wrong_order_and_size(self):
        mag = np.arange(306) % 3 == 0
        with self.assertRaises(ValueError):
            layout._verify(np.zeros((1, 4896, 64)), mag)
        # Time-major with the correct token count must also fail.
        wrong = np.empty((16, 306, 768), np.float32)
        wrong[:, :, 0::3] = np.arange(1, 307)[None, :, None]
        wrong[:, :, 1::3] = np.arange(1, 17)[:, None, None]
        wrong[:, :, 2::3] = np.arange(99, 1600, 100)[:, None, None]
        with self.assertRaises(ValueError):
            layout._verify(wrong.reshape(1, -1, 768), mag)
        ordered = wrong.transpose(1, 0, 2).reshape(1, -1, 768)
        layout._verify(ordered, mag)
        pool = layout.study._pool
        with patch.object(layout.study, "_pool", lambda t, m, p: pool(t, ~m, p)):
            with self.assertRaises(ValueError):
                layout._verify(ordered, mag)

    def test_requires_offline_before_import(self):
        with patch.dict("os.environ", {"HF_HUB_OFFLINE": "0"}):
            with self.assertRaises(RuntimeError):
                layout.verify()


if __name__ == "__main__":
    # Dedicated, admitted CPU interpreter only. Do not set interop in a shared test runner.
    import torch

    torch.set_num_interop_threads(1)
    layout.verify()
    print("Installed MEG token and pooling layout passed")
