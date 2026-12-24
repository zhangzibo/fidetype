"""Generated vectors only. The separate publication check reads committed aggregates."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import supplement as s


class Protocol(unittest.TestCase):
    def test_published_grid_only(self):
        self.assertEqual(set(s.published()), {(i, j) for i, j, _ in s.grid()})

    def test_derangement_schedule(self):
        h = sha256()
        for seed in range(5):
            for j in range(3):
                p = s.assignment(seed, j)
                self.assertEqual(sorted(p), list(range(781)))
                self.assertTrue(all(i != k for i, k in enumerate(p)))
                h.update(np.asarray(p, dtype="<u2").tobytes())
        self.assertEqual(h.hexdigest(), "932618bc1cf2df6ffe4862e4b9777b1fa13e5a6cf0c154dfb9ef20267bca07ab")

    def test_boundaries_and_distinct_rules(self):
        def passes(d, low=.1, normal=.5):
            return s.decision(dict(normal_cer=normal, deranged_cers=d, ci95=[low, .5]))["supplement_pass"]

        self.assertTrue(passes([.75, .75, .75]))
        self.assertTrue(passes([.74, .75, .8]))
        self.assertFalse(passes([.74, .74, .9]))    # only one reaches threshold
        self.assertFalse(passes([.65, .75, .75]))   # mean below absolute floor
        self.assertFalse(passes([.81] * 3, normal=.73))
        self.assertFalse(passes([.8] * 3, low=.099999))
        with self.assertRaises(ValueError):
            passes([.8] * 3, low=float("nan"))


class GeneratedStudy(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, FIDETYPE_BCI_DATA=str(home)))
        self.root = home / "derived" / "p15-50"
        self.expected = {}
        self.files = {}
        for seed in range(5):
            for tag in ("normal", "d0", "d1", "d2"):
                normal = tag == "normal"
                name = f"E-ball-s{seed}" + ("" if normal else "-labelshuf")
                path = self.root / "s2" / ("E" if normal else "E-" + tag) / "runs" / name / "result.json"
                path.parent.mkdir(parents=True, exist_ok=True)
                ref = [40] * 72 + [71] * 8
                if normal:
                    edits = [32 if seed == 0 else 6] * 80
                else:
                    edits = [37 + int(tag[-1]) + (16 * (-1)**i if seed == 0 else 0) for i in range(80)]
                cer = sum(edits) / sum(ref)
                self.expected[seed, tag] = cer
                self.files[seed, tag] = path
                row = dict(run=name, arm="E", seed=seed, budget="all", steps=6000, skipped=0,
                           n_train=781, minutes=506.027, label_shuffle=not normal, test_ref=ref,
                           test_edits_final=edits, test_cer_final=cer, test_edits_bestval=[0]*80)
                path.write_text(json.dumps(row), encoding="utf-8")
        self.enterContext(patch.object(s, "published", return_value=self.expected))

    def test_real_scorer_generated_grid(self):
        report = s.measure(self.root)
        rows = report["per_seed"]
        self.assertTrue(all(r["original_pass"] for r in rows))
        self.assertEqual([r["supplement_pass"] for r in rows], [False, True, True, True, True])
        self.assertFalse(report["supplement_pass"])
        # Independent paired ratio-of-sums check on the high-variance seed.
        rng = np.random.default_rng(0)
        idx = rng.integers(0, 80, (10000, 80))
        samples = (6 + 16 * (-1)**idx).sum(axis=1) / np.where(idx < 72, 40, 71).sum(axis=1)
        np.testing.assert_allclose(rows[0]["ci95"], np.percentile(samples, [2.5, 97.5]))
        self.assertAlmostEqual(rows[0]["gap"], 480 / 3448)
        self.assertEqual(report["bootstrap_n"], 10000)
        self.assertEqual(report["bootstrap_seed"], 0)

    def test_aggregate_only(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(s.main(["measure"]), 0)
        self.assertEqual(len(json.loads(out.getvalue())["per_seed"]), 5)
        for private in ("test_edits", "test_ref", "sentence_ids", str(self.root), "result.json"):
            self.assertNotIn(private, out.getvalue())

    def test_swapped_derangements_same_internal_name(self):
        a, b = self.files[1, "d1"], self.files[1, "d2"]
        left, right = a.read_bytes(), b.read_bytes()
        a.write_bytes(right)
        b.write_bytes(left)
        with self.assertRaises(ValueError):
            s.measure(self.root)

    def test_same_total_scrambled_reference(self):
        p = self.files[2, "d2"]
        row = json.loads(p.read_bytes())
        row["test_ref"].reverse()
        p.write_text(json.dumps(row))
        with self.assertRaises(ValueError):
            s.measure(self.root)

    def test_invalid_or_wrong_recipe(self):
        p = self.files[3, "d0"]
        row = json.loads(p.read_bytes())
        for field, value in (("arm", "R"), ("budget", "30"), ("steps", 3000), ("seed", 1),
                             ("label_shuffle", 1), ("skipped", 1), ("skipped", False), ("n_train", 780),
                             ("minutes", 506), ("test_cer_final", .1), ("test_ref", [43] * 80),
                             ("test_edits_final", [1] * 80), ("test_edits_final", [True] * 80)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                p.write_text(json.dumps(dict(row, **{field: value})))
                s.measure(self.root)

    def test_incomplete_grid_no_partial_output(self):
        self.files[4, "d2"].unlink()
        err, out = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(s.main(["measure"]), 1)
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn(str(self.root), err.getvalue())

    def test_no_default_measurement_and_cpu_masks_required(self):
        with patch.object(s, "measure") as score, redirect_stderr(io.StringIO()):
            self.assertEqual(s.main([]), 2)
            with patch.dict(os.environ, OMP_NUM_THREADS="2"):
                self.assertEqual(s.main(["measure"]), 1)
            score.assert_not_called()

    def test_duplicate_field(self):
        p = self.files[0, "normal"]
        p.write_bytes(b'{"seed":0,' + p.read_bytes()[1:])
        with self.assertRaises(ValueError):
            s.measure(self.root)


if __name__ == "__main__":
    unittest.main()
