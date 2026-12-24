"""Fast generated refusals by default. Direct execution checks the installed CPU SDK."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root), str(root / "src")]
from tools.ubm_meg import alignment as a  # noqa: E402


class AlignmentChecks(unittest.TestCase):
    def setUp(self):
        i = np.arange(306)
        self.names = tuple(map(str, i))
        self.pos = np.zeros((1, 306, 8), np.float32)
        self.pos[0, :, 0] = i / 1000
        self.pos[0, :, 6] = i % 3 == 1
        self.pos[0, :, 7] = i % 3 != 1
        self.x = np.zeros((1, 306, 1600), np.float32)
        self.x[0, i, 2 * i] = 1

    def check(self, *, names=None, pos=None, x=None):
        a._verify(self.names if names is None else names, self.names,
                  self.pos if pos is None else pos, self.pos, self.x if x is None else x,
                  800, np.arange(306))

    def test_order_and_geometry(self):
        self.check()
        with self.assertRaises(ValueError):
            self.check(names=self.names[::-1])
        for col in (0, 3, 6):
            pos = self.pos.copy()
            pos[0, 5, col] += .01
            with self.assertRaises(ValueError):
                self.check(pos=pos)
        wrong = self.pos.copy()
        wrong[:, [0, 3]] = wrong[:, [3, 0]]
        with self.assertRaises(ValueError):
            self.check(pos=wrong)

    def test_signal_and_clock(self):
        self.check(x=self.x[:, :, :-1])
        self.check(x=np.pad(self.x, ((0, 0), (0, 0), (0, 1))))
        swapped = self.x.copy()
        swapped[:, [0, 3]] = swapped[:, [3, 0]]
        for x in (swapped, np.roll(self.x, 1, axis=2), self.x[:, :, :-2], self.x[:, :-1]):
            with self.assertRaises(ValueError):
                self.check(x=x)

    def test_offline_guard_before_sdk(self):
        with patch.dict(os.environ, HF_HUB_OFFLINE="0"), self.assertRaises(RuntimeError):
            list(a.verify(None, None))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as scratch:
        tempfile.tempdir = scratch
        for k in ("_MNE_FAKE_HOME_DIR", "MPLCONFIGDIR", "NUMBA_CACHE_DIR", "TORCH_HOME", "HF_HOME"):
            os.environ[k] = scratch
        import torch

        torch.set_num_interop_threads(1)
        for result in a.verify(sys.argv[1], scratch):
            print("rate, first sample, cache length, Base length", *result, flush=True)
