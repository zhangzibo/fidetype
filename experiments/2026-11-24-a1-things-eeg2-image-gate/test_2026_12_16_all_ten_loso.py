"""Check the retrospective LOSO arithmetic without importing the A1 runner."""

import ast
from collections import Counter
from datetime import datetime
from fractions import Fraction
import json
from math import ceil, prod
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent


def test_generated_outer_folds_and_workload():
    users = set(range(10))
    folds = [(users - {target}, {target}) for target in sorted(users)]
    assert all(len(train) == 9 and train.isdisjoint(test) and not users - train - test
               for train, test in folds)
    counts = Counter(i for train, _ in folds for i in train)
    assert counts == {i: 9 for i in users}
    assert Counter(i for _, test in folds for i in test) == {i: 1 for i in users}
    assert all(len(a & b) == 8 for a, _ in folds for b, _ in folds if a != b)
    trials = (1654 - 200 - 300) * 10 * 4
    epochs = 40
    pooled = [len(train) * trials for train, _ in folds]
    assert sum(pooled) * epochs == 166_176_000 == 45 * 2 * trials * epochs
    assert sum(ceil(n / 1024) for n in pooled) * epochs == 162_400
    assert sum(counts.values()) * 2000 * epochs == 7_200_000
    assert [sum(counts.values()) * n for n in (1000, 2000)] == [90_000, 180_000]
    units = 200 * (80 // 4)
    assert units * len(folds) * (1 + 3) == 160_000
    assert units * 0.05 == 200


def test_certification_scale_and_original_denominators():
    # At zero errors the binomial tail is exact. The unit of analysis matters.
    first = next(n for n in range(1, 100) if Fraction(9, 10)**n <= Fraction(1, 10))
    assert first == 22
    assert [round(100 * (1 - 0.10**(1 / n)), 2) for n in (9, 10)] == [22.57, 20.57]
    summary = json.loads((HERE / "results/summary.json").read_text(encoding="utf-8"))
    assert summary["alpha"] == summary["delta"] == 0.10
    assert summary["outcome"] == "B"
    for name, accuracy in (("sub-01", 0.17), ("sub-02", 0.24)):
        row = summary["subjects"][name]
        assert row["avg80"]["top1"] == accuracy and row["verdict"]["V1"]
        assert row["real"]["commits"] == 0 and row["real"]["units"] == 4000


def test_measured_time_and_scenarios():
    report = (HERE / "results.md").read_text(encoding="utf-8")
    table = report.split("## Compute")[1].split("##")[0]
    intervals = re.findall(r"(\d\d:\d\d:\d\d) to (\d\d:\d\d:\d\d)", table)
    seconds = []
    for start, end in intervals:
        span = datetime.strptime(end, "%H:%M:%S") - datetime.strptime(start, "%H:%M:%S")
        seconds.append(span.total_seconds())
    assert seconds == [2629, 2583, 14]
    hours = sum(seconds) / 3600
    assert hours * 45 == 65.325
    assert round(hours * (45 * 0.8 + 5 * 0.2), 2) == 53.71
    assert round(hours * 45 / 2, 2) == 32.66


def test_storage_projection_from_public_source_constants():
    manifest = (HERE / "download.py").read_text(encoding="utf-8")
    sizes = [int(n) for n in re.findall(r'preprocessed_eeg_(?:training|test)\.npy", (\d+),', manifest)]
    assert sorted(sizes) == [2_016_003_002] * 2 + [8_336_163_007] * 2
    raw = sum(sizes) // 2
    tree = ast.parse((HERE / "a1data.py").read_text(encoding="utf-8"))
    shapes = {target.id: ast.literal_eval(node.value) for node in tree.body
              if isinstance(node, ast.Assign) for target in node.targets
              if isinstance(target, ast.Name) and target.id in ("TRAIN_SHAPE", "TEST_SHAPE")}
    converted = 4 * sum(prod(shape) for shape in shapes.values())
    assert converted == 5_176_080_000
    assert [round(n * raw / 1e9, 2) for n in (8, 10)] == [82.82, 103.52]
    assert round(10 * (raw + converted) / 1e9, 2) == 155.28
    assert round(9 * 46160 * 63 * 250 * 4 / 1e9, 2) == 26.17
