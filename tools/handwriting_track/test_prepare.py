"""Generated 10 ms counts on the public hash roster. No SDK reader or trainer."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.handwriting_track import prepare as p  # noqa: E402


class Preparation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = json.loads(p._SPLIT.read_bytes())["entries"]
        cls.rows, cls.features = [], {}
        groups = {}
        for j, entry in enumerate(cls.entries):
            i = groups.setdefault(entry["g"], len(groups))
            row = p.VerifiedTrial(**entry, session_index=i)
            if row.s == "train":
                n = 1 + j % 5
                length = n + (100 if j == 0 else i % 3)
                x = np.full((length, 192), 8 * i + 2, np.uint8)
                x[:, 0] = 255
                x[:, 1] = np.arange(length) + j % 30
                x[:, 2] = (j % 2) * 255
                cls.features[row.h] = np.asfortranarray(x)
                row = replace(row, n_write=n, frames=length, sha256=sha256(x.tobytes()).hexdigest())
            cls.rows.append(row)

    def test_roles_sessions_and_no_held_access(self):
        seen = []

        def load(h):
            seen.append(h)
            return h, self.features[h]  # held roles have no feature storage

        out = p.prepare(reversed(self.rows), load)
        self.assertEqual([len(out.roles[k]) for k in ("train", "val", "cal", "test")], [527, 62, 124, 254])
        self.assertTrue(tuple(seen) == out.roles["train"] and len(set(seen)) == 527)
        self.assertEqual(len(out.session), 967)
        self.assertEqual(len(out.groups), 10)
        for role, keys in out.roles.items():
            self.assertTrue(keys == tuple(e["h"] for e in self.entries if e["s"] == role))
        for row in self.rows:
            self.assertEqual(out.session[row.h], row.session_index)
            self.assertTrue(out.groups[row.session_index] == row.g)

    def test_e1_population_buffers_and_frame_weighted_fallback(self):
        out = p.prepare(self.rows, lambda h: (h, self.features[h]))
        for a in (out.mean, out.std):
            self.assertEqual(a.shape, (10, 192))
            self.assertEqual(a.dtype, np.float32)
            self.assertTrue(np.isfinite(a).all())
        for i in range(10):
            cuts = [self.features[r.h] for r in self.rows if r.s == "train" and r.session_index == i]
            self.assertEqual(out.train_frames[i], sum(map(len, cuts)))
            self.assertEqual(bool(cuts), i < 7)
            ref = np.concatenate(cuts or list(self.features.values())).astype(np.float64)
            np.testing.assert_array_equal(out.mean[i], ref.mean(0).astype(np.float32))
            np.testing.assert_array_equal(out.std[i], np.maximum(ref.std(0), .1).astype(np.float32))
        self.assertTrue(np.all(out.std[:, 0] == np.float32(.1)))
        self.assertTrue(np.all(out.std[7:, 3] > 1))  # constant per session, varying between sessions
        self.assertNotAlmostEqual(float(out.mean[7, 3]), float(out.mean[:7, 3].mean()))

    def test_split_pin_covers_order(self):
        changed = json.loads(p._SPLIT.read_bytes())
        changed["entries"].reverse()
        with patch.object(Path, "read_bytes", return_value=json.dumps(changed).encode()):
            with self.assertRaisesRegex(ValueError, "changed"):
                p.prepare(self.rows, self.fail)

    def test_complete_join_before_first_lookup(self):
        first, last = self.rows[0], self.rows[-1]
        for bad in (self.rows[:-1], self.rows + [first], self.rows + [replace(first, h="0" * 16)],
                    self.rows[:-1] + [first], self.rows + [replace(first, s="test")]):
            with self.assertRaises(ValueError):
                p.prepare(bad, self.fail)
        for change in (dict(u="other"), dict(g=first.g), dict(s="train"), dict(fp=first.fp),
                       dict(session_index=0), dict(h=last.h.upper())):
            with self.assertRaises(ValueError):
                p.prepare(self.rows[:-1] + [replace(last, **change)], self.fail)
        for change in (dict(session_index=False), dict(n_write=True), dict(n_write=0), dict(frames=0),
                       dict(frames=102), dict(frames=1.5), dict(sha256=None), dict(sha256="a")):
            with self.assertRaises(ValueError):
                p.prepare([replace(first, **change), *self.rows[1:]], self.fail)

    def test_wrong_trial_even_with_identical_shape(self):
        held = self.rows[-1].h
        with self.assertRaisesRegex(ValueError, "wrong training"):
            p.prepare(self.rows, lambda h: (held, self.features[h]))

    def test_bad_counts_fail_before_next_trial(self):
        first = self.rows[0].h
        x = self.features[first]
        for bad in (x[:-1], x[:, :-1], x.T, x[None], x.astype(bool), x.astype(np.int16),
                    x / 255., np.full(x.shape, np.inf), np.full(x.shape, np.nan), x[:, ::-1]):
            def load(h):
                self.assertTrue(h == first)
                return h, bad

            with self.assertRaises(ValueError):
                p.prepare(self.rows, load)


if __name__ == "__main__":
    unittest.main()
