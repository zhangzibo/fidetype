"""Published counts and generated sets only. No study or replay imports."""

from itertools import combinations
from pathlib import Path


def overlap_bounds(n, errors, marks, observed, moves):
    return (max(0, marks + errors - n, observed - moves),
            min(marks, errors, observed + moves))


def test_all_small_retargetings():
    # Moving one mark removes it from one slot and inserts it at another.
    for n in range(1, 7):
        for m in range(n + 1):
            placements = [set(p) for p in combinations(range(n), m)]
            for e in range(n + 1):
                errors = set(range(e))
                for old in placements:
                    for k in range(m + 1):
                        hits = [len(new & errors) for new in placements if len(old - new) <= k]
                        assert (min(hits), max(hits)) == overlap_bounds(n, e, m, len(old & errors), k)


def test_published_word_counts():
    report = Path(__file__).with_name("results.md").read_text(encoding="utf-8")
    rows = [line.split("|")[2:6] for line in report.splitlines()
            if line.startswith(("| At least one effective", "| Backspace followed"))]
    cells = [tuple(int(c.replace(",", "")) for c in row) for row in rows]
    assert cells == [(204, 109, 1493, 2533), (198, 106, 1499, 2536)]
    rates = []
    for tp, fp, fn, tn in cells:
        n, e, m = tp + fp + fn + tn, tp + fn, tp + fp
        assert (n, e, n - e) == (4339, 1697, 2642)
        assert overlap_bounds(n, e, m, tp, m) == (0, m)
        rates.append(tuple(round(100 * x, 2) for x in (tp / m, tp / e, fn / (fn + tn), m / e)))
    assert rates == [(65.18, 12.02, 37.08, 18.44), (65.13, 11.67, 37.15, 17.91)]
    limits = overlap_bounds(4339, 1697, 313, 204, 10)
    assert limits == (194, 214)
    assert [round(100 * x / d, 2) for d in (313, 1697) for x in limits] == [
        61.98, 68.37, 11.43, 12.61]


def test_published_inventory():
    here = Path(__file__).parent
    report = (here / "results.md").read_text(encoding="utf-8")
    draft = (here / "replay-preregistration-draft.md").read_text(encoding="utf-8")
    for phrase in ("1,221 paired prompts", "1,061 met", "85 for ambiguous",
                   "60 because", "15 for unsupported"):
        assert phrase in report
    for phrase in ("1,135 distinct sessions from 108 typists", "Eight typists supplied",
                   "1,036 sessions from the other 100 typists", "at least eight disjoint typists",
                   "at least 16 sessions"):
        assert phrase in draft
    assert 1221 - 85 - 60 - 15 == 1061
    assert 1135 - 1036 == 99
    eligible = 108 - 100 - 8
    assert eligible == 0
    assert (8 - eligible) * 2 == 16
