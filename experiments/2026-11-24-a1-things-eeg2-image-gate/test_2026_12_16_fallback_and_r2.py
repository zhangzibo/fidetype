"""Retrospective arithmetic only. No experiment imports or private inputs."""

import json
import re
from datetime import datetime
from pathlib import Path


HERE = Path(__file__).resolve().parent


def test_a1_validity_and_silent_gates():
    summary = json.loads((HERE / "results/summary.json").read_text(encoding="utf-8"))
    assert summary["outcome"] == "B"
    assert summary["alpha"] == summary["delta"] == 0.10
    assert 0.9**21 > 0.10 >= 0.9**22
    for subject, avg, unit in (("sub-01", 0.17, 0.1225), ("sub-02", 0.24, 0.14)):
        row = summary["subjects"][subject]
        assert row["avg80"]["top1"] == avg >= 0.10
        assert row["unit_acc"]["top1"] == unit
        assert row["verdict"]["V1"] and row["verdict"]["outcome"] == "B"
        assert not row["verdict"]["ii_commits"]
        assert row["real"]["commits"] == row["real"]["offer_rate"] == 0
        assert row["real"]["units"] * 0.05 == 200
        gates = json.loads((HERE / "results" / f"gate_{subject}.json").read_text(encoding="utf-8"))
        assert gates["gate"]["ltt"]["n_tested"] == 1
        folds = gates["r2_gates"]
        assert set(folds) == set(map(str, range(8)))
        sizes = [g["ltt"]["n_test"] for g in folds.values()]
        assert (min(sizes), max(sizes), sum(sizes)) == (1490, 1970, 7 * 2000)
        for g in [gates["gate"], *folds.values()]:
            assert g["commit_p"] is None and g["ltt"]["n_certified"] == 0
        pooled = row["R2"]["pooled"]
        assert row["R2"]["pass"] and pooled["units"] == 4000
        assert pooled["commits"] == 0 and pooled["wrong_rate_precision_cp95_upper"] == 1.0


def test_r2_work_and_timing_scenarios():
    # Unequal generated groups. No assumption about the real cluster sizes.
    sizes = [10, 60, 100, 200, 40, 300, 400, 44]
    assert sum(sizes) == 1154
    presentations = 10 * 4 * 40 * 2
    full = sum(sizes) * presentations
    retained = sum((sum(sizes) - held_out) * presentations for held_out in sizes)
    assert full == 3_692_800 and retained == 7 * full == 25_849_600

    table = (HERE / "results.md").read_text(encoding="utf-8").split("## Compute")[1].split("##")[0]
    # The failed launch has only an upper bound, written as "to before".
    pairs = re.findall(r"(\d\d:\d\d:\d\d) to (\d\d:\d\d:\d\d)", table)
    spans = []
    for start, end in pairs:
        duration = datetime.strptime(end, "%H:%M:%S") - datetime.strptime(start, "%H:%M:%S")
        spans.append(duration.total_seconds())
    assert spans == [2629, 2583, 14]
    hours = sum(spans) / 3600
    estimates = [hours * retained / full, hours * len(sizes)]
    assert [round(h, 2) for h in estimates] == [10.16, 11.61]
    assert [round(h / 6, 3) for h in estimates] == [1.694, 1.936]
    assert round(estimates[0] / 2, 2) == 5.08
