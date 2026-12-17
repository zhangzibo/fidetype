"""Exact arithmetic for coverage-limits.md. No guard, fitting or sampling."""

import json
import unittest
from fractions import Fraction
from math import comb
from pathlib import Path


def tail(n, k):
    """P[Binomial(n, 1/20) <= k]."""
    return Fraction(sum(comb(n, j) * 19 ** (n - j) for j in range(k + 1)), 20**n)


class CoverageLimits(unittest.TestCase):
    def test_exact_boundaries(self):
        for divisor, minima in [(10, (45, 77, 105)), (80, (86, 125, 160))]:
            for k, n in enumerate(minima):
                self.assertGreater(tail(n - 1, k), Fraction(1, divisor))
                self.assertLessEqual(tail(n, k), Fraction(1, divisor))

    def test_aggregate_constraints(self):
        path = Path(__file__).with_name("results") / "e2q.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["alpha"], 0.05)
        expected = {
            "E-S": (71, 0, 167, 35, 2, 1),
            "E-SL": (80, 2, 194, 31, 8, 2),
            "E-LFL": (108, 5, 285, 52, 8, 1),
        }
        self.assertEqual(data["arms"].keys(), expected.keys())
        for name, arm in data["arms"].items():
            e0, e1, e2 = arm["E0"], arm["E1"], arm["E2"]
            each, pooled = e2["each"], arm["pooled_test"]
            test = each["test"]
            self.assertEqual((e1["n_items"], e1["n_users"]), (459, 8))
            self.assertEqual((each["status"], each["level_per_user"],
                              each["n_min_per_user"], each["users_never"]), ("guard", 0.1, 45, 0))
            self.assertEqual(e2["all"]["status"], "refused")
            self.assertIn("86 LTT items per user", e2["all"]["reason"])
            self.assertIn("8 of 8 users have fewer", e2["all"]["reason"])
            self.assertEqual((e0["ltt_wrong"], each["ltt_wrong"], test["n"],
                              test["wrong"], test["users_rate_above_alpha"]), (16, 0, 1221, 0, 0))
            self.assertEqual((e0["ltt_commits"], each["ltt_commits"], pooled["commits"],
                              pooled["wrong"], test["commits"], pooled["users_rate_above_alpha"]),
                             expected[name])

    def test_joint_capacity(self):
        # Enumerate feasible totals by number of users, without reconstructing rows.
        capacity = {0: 0}
        for _ in range(8):
            previous, capacity = capacity, {}
            for total, losses in previous.items():
                for n in range(45, 86):
                    capacity[total + n] = max(capacity.get(total + n, 0), losses + (n >= 77))
        self.assertEqual(capacity[459], 3)
        self.assertEqual(round(5 * tail(57, 0) + 3 * tail(58, 0), 6), Fraction(421808, 10**6))

    def test_fixed_candidate_power_bound(self):
        for p, ceiling in [(Fraction(1, 100), 637), (Fraction(2, 100), 20)]:
            upper = (1 - p) ** 459 * (1 + 85 * p / (1 - p)) ** 3
            self.assertLess(upper, Fraction(ceiling, 10000))
            self.assertGreater(upper, Fraction(ceiling - 1, 10000))


if __name__ == "__main__":
    unittest.main()
