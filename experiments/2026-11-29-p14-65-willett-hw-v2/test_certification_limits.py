"""Reproduce the post-hoc count audit without fitting or loading recordings."""

import json
import unittest
from collections import Counter
from fractions import Fraction
from itertools import accumulate, permutations
from math import comb
from pathlib import Path

from fidetype.trust.dropin import _split


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def tail(n, errors):
    return Fraction(sum(comb(n, j) * 19 ** (n - j) for j in range(errors + 1)), 20**n)


class CertificationLimits(unittest.TestCase):
    def test_exact_lower_tail(self):
        for errors, minimum in enumerate((45, 77, 105)):
            self.assertGreater(tail(minimum - 1, errors), Fraction(1, 10))
            self.assertLessEqual(tail(minimum, errors), Fraction(1, 10))
        self.assertEqual(_split(106), (26, 40, 40))
        self.assertEqual(_split(119), (30, 45, 44))
        self.assertEqual(_split(120), (30, 45, 45))
        self.assertEqual(max(_split(n)[2] for n in range(4, 120)), 44)

    def test_group_size_envelope(self):
        audit = read(HERE.parent / "2026-11-22-p5-37-fixed-threshold/results/data-audit.json")
        sizes = sorted(x["val_ok"] for x in audit["per_session"].values())
        self.assertEqual(sizes, [5] + [10] * 7 + [12, 19])
        fit, grid, _ = _split(sum(sizes))
        # Every distinct size order has 7! labelings. As in _group_split,
        # choose the earlier boundary on ties and keep all three parts nonempty.
        counts = Counter()
        for i, j, k in permutations(range(10), 3):
            order = [10] * 10
            order[i], order[j], order[k] = 5, 12, 19
            cuts = list(accumulate(order))[:-1]
            first = min(cuts[:-1], key=lambda x: abs(x - fit))
            second = min((x for x in cuts if x > first), key=lambda x: abs(x - fit - grid))
            counts[sum(sizes) - second] += 1
        self.assertEqual(sum(counts.values()), 720)
        self.assertEqual(min(counts), 32)
        self.assertEqual({n: c for n, c in counts.items() if n >= 45}, {45: 80, 46: 12, 49: 30})

    def test_packaged_guards(self):
        original = read(HERE.parent / "2026-11-20-p14-41-willett-guard/results/results.json")
        self.assertFalse(original["guard"]["sheet"]["feasible"])
        self.assertEqual(original["score"]["safe_wpm"]["status"], "vacuous")
        results = read(HERE / "results/results.json")
        copies = read(HERE / "results/release-guards.json")["guards"]
        for suffix in ("", "-v2"):
            model = read(ROOT / f"src/fidetype/pretrained/manifests/willett-hw{suffix}.json")
            for arm, block in (("builtin", model), ("lm", model["readouts"]["lm"])):
                guard = block["trust"]
                self.assertEqual((guard["alpha"], guard["delta"]), (0.05, 0.1))
                self.assertIn("feasible: false", guard["commits"])
                self.assertIn("0 commits", guard["commits"])
                self.assertIn("0.00 (vacuous)", guard["commits"])
                control = guard["offer_control"]
                self.assertEqual((control["verdict"], control["ltt_commits"]), ("pass", 0))
                self.assertEqual([(x["n"], x["n_offer"]) for x in control["controls"]],
                                 [(300, 0), (300, 0), (106, 0)])
                if not suffix:
                    continue
                row = results[arm]
                self.assertIn((row["config_id"], guard["config_id"]),
                              [(x["old_config_id"], x["new_config_id"]) for x in copies.values()])
                for rule in ("R-cal", "R-OC", "R-null", "R-off"):
                    self.assertTrue(row["rules"][rule]["pass"])
                cert = row["p14_47"]
                self.assertFalse(cert["feasible"])
                self.assertEqual((cert["n_ltt"], cert["n_ltt_min"], cert["ltt_commits"]), (40, 45, 0))
                real = row["test"]["real"]
                self.assertEqual((real["n"], real["commit"], real["wrong_commit"]), (80, 0, 0))
                self.assertEqual(real["wrong_commit_cp95"], [0, 0.0451])
                self.assertEqual((cert["ltt_right_top1"]["right_top1"], real["offer_top1_exact"],
                                  real["offer"]), (2, 1, 77) if arm == "builtin" else (12, 21, 75))

    def test_distinct_benchmark(self):
        track = read(ROOT / "src/fidetype/benchmark/splits/tracks-v0.2/willett-hw.json")
        self.assertEqual(track["counts"]["trial"], dict(train=527, val=62, cal=124, test=254))
        self.assertEqual([_split(n)[2] for n in (62, 124, 195)], [23, 46, 73])
        row = read(ROOT / "benchmark/results/v0.2/willett-hw__rnn-published__guard.json")
        self.assertEqual(row["guarantee"]["n_cal"], 73)
        self.assertEqual((row["n_trials"], row["decisions"]["commit"]), (81, 0))
        self.assertEqual(row["safe_wpm"]["status"], "vacuous")

    def test_original_direction_gate_exposure(self):
        folder = HERE.parent / "2026-11-22-p5-37-fixed-threshold/results"
        total = read(folder / "data-audit.json")["total"]
        used = sum(total[key + "_ok"] for key in ("pool", "val", "test"))
        excluded = sum(total["excluded_" + key] for key in ("pool", "val", "test"))
        self.assertEqual((used, excluded, total["n"] - used - excluded), (967, 33, 0))
        original = read(folder / "results.json")
        wiring = read(HERE.parent / "2026-11-23-p14-60-ship-direction-gate/results/wiring.json")["builtin"]
        self.assertEqual(original["objects"]["config_id"]["builtin"], wiring["config_id"])
        self.assertEqual(original["objects"]["tau"], 0)
        for key, metric in (("P1", "rev_out_offers"), ("P2", "real_offers_removed")):
            check = original["builtin"][key]
            self.assertEqual((check["n"], check["limit"], check[metric]), (781, 781 // 20, 1))
        self.assertEqual((wiring["rev_out"]["offers_shipped_gates"], wiring["real"]["removed_by_direction_gate"]),
                         (1, 1))
        later = read(HERE / "results/pool-builtin.json")
        self.assertEqual((later["n"], later["P1_rev_out_offers_both"], later["P2_real_offers_removed"]),
                         (781, 0, 0))


if __name__ == "__main__":
    unittest.main()
