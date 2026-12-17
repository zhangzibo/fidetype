"""Check the lag note using aggregate counts only."""

import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def panel_bounds(counts, n):
    """Bound the maximum and number passing over a fixed panel of delays."""
    known = [c for c in counts if c is not None]
    missing = len(counts) - len(known)
    assert known and all(0 <= c <= n for c in known)
    passes = sum(20 * c <= n for c in known)
    return (max(known), n if missing else max(known)), (passes, passes + missing)


def test_published_lag_and_shuffle_scope():
    doc = (HERE.parents[1] / "docs/p300-speller.md").read_text(encoding="utf-8")
    assert "| Flash sequences per character | 7 (all) | 3 | 2 |" in doc
    assert "| Gate: lag of one flash (allowed 23) | 22 / 468, pass | not run | 10 / 468, pass |" in doc
    shuffle = json.loads((HERE / "aggregate.json").read_text(encoding="utf-8"))
    assert set(shuffle["commits_by_seed"]) == {"22", "23", "32", "33"}
    assert shuffle["allowed"] == shuffle["items_per_seed"] // 20 == 23


def test_missing_delays_and_generated_boundary_cases():
    assert panel_bounds([22, None, None], 468) == ((22, 468), (1, 3))
    assert panel_bounds([22, 23, 23], 468) == ((23, 23), (3, 3))
    assert panel_bounds([22, 23, 24], 468) == ((24, 24), (2, 2))
    assert panel_bounds([22, 468, 468], 468) == ((468, 468), (1, 1))
