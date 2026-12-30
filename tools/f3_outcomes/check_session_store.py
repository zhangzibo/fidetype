"""Opt-in P15-67 store checks. Only small generated records in private scratch."""

from hashlib import sha256
import os
from pathlib import Path
import runpy
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class Store(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "state"
        self.assertFalse(self.path.resolve().is_relative_to(root))

    def save(self, record, old=None, replace=None):
        return store.save(self.path, record, previous_sha256=old, replace_retry=replace or retry)

    def load(self, pin):
        return store.load(self.path, expected_sha256=pin)

    def test_snapshot_round_trip(self):
        x = torch.arange(9, dtype=torch.float32)[1:].view(2, 4).requires_grad_()
        record = dict(model={"a.b": x, "empty": torch.empty(0, 3)},
                      adam=dict(step=torch.tensor(799.), exp_avg=torch.zeros_like(x)),
                      groups=[dict(betas=(0.9, 0.999), params=["a.b"], fused=False)],
                      losses=[0., None, 1.5], extra=("f32", [2, 3], (), {}, 2**80))
        pin = self.save(record)
        self.assertEqual(pin, sha256(self.path.read_bytes()).hexdigest())
        with torch.inference_mode():
            got = self.load(pin)
        for key in ("extra", "groups", "losses"):
            self.assertEqual(got[key], record[key])
        for group in ("adam", "model"):
            for key, value in record[group].items():
                other = got[group][key]
                self.assertEqual(other.shape, value.shape)
                self.assertTrue(torch.equal(other, value))
                self.assertFalse(other.requires_grad or other.is_inference())
        self.assertEqual(self.save(got, pin), pin)
        got["model"]["a.b"].zero_()
        self.assertTrue(torch.equal(x, self.load(pin)["model"]["a.b"]))

    def test_invalid_records(self):
        loop = []
        loop.append(loop)
        x = torch.zeros(2, 3)
        for value in (loop, object(), {1: "x"}, float("nan"), float("inf"),
                      x.double(), x.T, x.to_sparse(), torch.tensor(float("-inf"))):
            with self.assertRaises(ValueError):
                self.save({"x": value})
        with self.assertRaises(ValueError):
            self.save([])
        self.assertFalse(self.path.exists())

    def test_oversized_empty_extent_preserves_predecessor(self):
        old = self.save({"step": 5})
        with self.assertRaisesRegex(ValueError, "tensor extent"):
            self.save({"x": torch.empty((0, 2**31, 2**30))}, old)
        self.assertEqual(self.load(old), {"step": 5})

    def test_rank_65_preserves_predecessor(self):
        old = self.save({"step": 5})
        with self.assertRaisesRegex(ValueError, "tensor extent"):
            self.save({"x": torch.zeros((1,) * 65)}, old)
        self.assertEqual(self.load(old), {"step": 5})

    def test_surrogates_preserve_predecessor(self):
        point, pair = "\U0001f600", "\ud83d\ude00"
        valid = {point: [point, "literal \\ud83d\\ude00"]}
        old = self.save(valid)
        for bad in ({"x": (pair,)}, {pair: 1}, {point: 1, pair: 2}, {"x": "\ud800"}):
            with self.assertRaisesRegex(ValueError, "checkpoint string"):
                self.save(bad, old)
            self.assertEqual(self.load(old), valid)

    def test_aliasing(self):
        x = torch.zeros(4)
        buf = bytearray(16)
        left = torch.frombuffer(buf, dtype=torch.float32, count=2)
        right = torch.frombuffer(buf, dtype=torch.float32, offset=4)
        shared = {}
        for a, b in ((shared, shared), (x, x), (x, x.detach()), (x[:2], x[2:]), (left, right)):
            with self.assertRaises(ValueError):
                self.save(dict(model=a, adam=dict(step=b)))

    def test_prior_and_whole_file_pins(self):
        with self.assertRaises(ValueError):
            self.save(dict(step=1), "0" * 64)
        old = self.save(dict(step=1))
        with self.assertRaises(ValueError):
            self.save(dict(step=2))
        pin = self.save(dict(step=2), old)
        with self.assertRaises(ValueError):
            self.save(dict(step=3), old)
        with self.assertRaises(ValueError):
            self.load(old)
        changed = self.path.read_bytes() + b"x"
        self.path.write_bytes(changed)
        with patch.object(store.json, "loads", side_effect=AssertionError):
            with self.assertRaises(ValueError):
                self.load(pin)
        with self.assertRaises(ValueError):
            self.save(dict(step=3), pin)
        self.assertEqual(self.path.read_bytes(), changed)

    def test_malformed_even_if_repinned(self):
        def frame(header, data=b""):
            return store._MAGIC + struct.pack("<I", len(header)) + header + data

        scalar = b'{"x":["f32",[]]}'
        for data in (b"", store._MAGIC + b"\xff" * 4, frame(b'{"x":0,"x":1}'),
                     frame(b'{"x":1e400}'), frame(b'{"x":["list",{}]}'), frame(b'[]'),
                     frame(b'{"x":["unknown",[]]}'), frame(b'{"x":["f32",[true]]}'),
                     frame(b'{"x":["f32",[-1]]}'), frame(b'{"x":["f32",[999999999]]}'),
                     frame(b'{"x":["f32",[0,2147483648,1073741824]]}'),
                     frame(br'{"x":"\ud800"}'), frame(br'{"\udc00":1}'),
                     frame(scalar, b"abc"), frame(scalar, b"extra"),
                     frame(scalar, struct.pack("<f", float("nan")))):
            self.path.write_bytes(data)
            with self.assertRaises(ValueError):
                self.load(sha256(data).hexdigest())

    def test_interruption_preserves_predecessor(self):
        old = self.save({"k": 1})

        def interrupt(src, dst, *, log):
            self.assertIsNone(log)
            self.assertEqual(src.parent, dst.parent)
            self.assertEqual(self.load(old), {"k": 1})
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            self.save({"k": 2}, old, interrupt)
        with patch.object(os, "fsync", side_effect=OSError), self.assertRaises(OSError):
            self.save({"k": 2}, old)
        self.assertEqual(self.load(old), {"k": 1})
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_corrupted_staging_file_never_replaces_previous(self):
        old = self.save({"k": 1})

        def truncate(fd):
            os.ftruncate(fd, 1)

        with patch.object(os, "fsync", side_effect=truncate), self.assertRaises(ValueError):
            self.save({"k": 2}, old)
        self.assertEqual(self.load(old), {"k": 1})
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_retry_and_post_replace_verification(self):
        real = os.replace

        def once(src, dst):
            if rename.call_count == 1:
                raise PermissionError
            real(src, dst)

        with patch.object(os, "replace", side_effect=once) as rename:
            pin = self.save({"k": 1})
            self.assertEqual(rename.call_count, 2)
        self.assertEqual(self.load(pin), {"k": 1})

        def corrupt(src, dst, *, log):
            real(src, dst)
            dst.write_bytes(b"short")

        with self.assertRaises(ValueError):
            self.save({"k": 2}, pin, corrupt)


if __name__ == "__main__":
    if (any(os.environ.get(k) != "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"))
            or any(os.environ.get(k) != "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"))):
        raise SystemExit("require masked single-thread environment")
    import torch

    if (torch.__version__ != "2.9.1+cpu" or torch.version.cuda or torch.version.hip
            or torch.get_num_threads() != 1 or torch.get_num_interop_threads() != 1):
        raise SystemExit("require single-thread CPU Torch 2.9.1")
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    from tools.f3_outcomes import session_store as store

    retry = runpy.run_path(str(root / "src/fidetype/utils/atomic.py"))["replace_retry"]
    unittest.main(argv=["check_session_store"])
