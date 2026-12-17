"""P15-77 arithmetic from public aggregate files. No training imports."""

import json
from math import ceil, isclose
from pathlib import Path

BENCH = Path(__file__).resolve().parent
LONG = BENCH.parent / "2026-11-15-m4-13-long-train"
TRAIN = json.loads((LONG / "config.json").read_text(encoding="utf-8"))["train"]
FULL = TRAIN["total_steps"]
HALF = FULL // 2
NATIVE, HYBRID, FUSED = 1248, 734, 674  # Run 3 milliseconds per step


def test_historical_midpoint_is_on_long_schedule():
    curve = LONG / "results/val_select_curve.jsonl"
    rows = [json.loads(line) for line in curve.read_text(encoding="utf-8").splitlines()]
    points = {row["step"]: row for row in rows}
    mid, end = points[HALF], points[FULL]
    assert (FULL, TRAIN["warmup_steps"]) == (115000, 1000)
    assert (mid["train_hours"], end["train_hours"]) == (20.296, 40.56)
    assert round(sum(row["eval_sec"] for row in rows), 1) == 234.8
    assert mid["lr"] > end["lr"] == TRAIN["lr_min"]
    assert round(100 * (mid["val_per"]["0"] - end["val_per"]["0"]), 4) == 0.4780


def test_component_evidence():
    report = (BENCH / "README.md").read_text(encoding="utf-8")
    for name, ms in zip(("A_base", "G_hybrid_sync", "I_fused_sync"), (NATIVE, HYBRID, FUSED)):
        assert f"| `{name}` | {ms / 1000:.3f} |" in report
    assert "| `E_best_b96` | 1.311 | 0.98 | none | 98 / 100 |" in report
    assert "| `F_best_bf16` | - | - | - | - | HIP out of memory" in report
    assert round(96 * 1.287 / (64 * 1.311), 2) == 1.47
    assert round(1.29 * 1.311 / 1.287, 2) == 1.31
    assert round(100 * (1 - 5.55 / 7.86), 1) == 29.4
    assert (round(NATIVE / FUSED, 2), round(HYBRID / FUSED, 2)) == (1.85, 1.09)
    summary = json.loads((BENCH / "results/nosync2/results.json").read_text(encoding="utf-8"))
    variants = {row["name"]: row for row in summary["variants"]}
    assert variants["B2_nosync_fixed"]["nonfinite"] == 129
    assert variants["H2_hybrid_nosync_fixed"]["nonfinite"] == 287
    for name in ("A_base", "G_hybrid_sync"):
        row = variants[name]
        assert row["nonfinite"] == 0
        assert isclose(row["trials_per_s"] * row["s_per_step_median"], 59.75)


def test_presentations_and_bin_cap():
    assert TRAIN["batch"] == 64 and TRAIN["sampler"] == "bucket"
    assert [(n * 64, n * 96) for n in (FULL, HALF, 76667, 38334)] == [
        (7360000, 11040000), (3680000, 5520000), (4906688, 7360032), (2453376, 3680064)
    ]
    assert ceil(HALF * 64 / 96) == 38334
    for padded, expected in [(900, 76667), (1200, 102223), (1500, 115000)]:
        capacity = TRAIN["max_batch_bins"] // padded
        assert ceil(FULL * min(64, capacity) / min(96, capacity)) == expected


def payback(cost, saving):
    return ceil(cost / saving) if saving > 0 else None


def test_training_hours_and_payback():
    hour = 3600000
    native, hybrid = FULL * NATIVE, FULL * HYBRID
    hours = [
        round(n * rate / hour, 2)
        for rate in (NATIVE, HYBRID, FUSED)
        for n in (FULL, HALF)
    ]
    assert hours == [39.87, 19.93, 23.45, 11.72, 21.53, 10.77]
    assert [round(hybrid / n) for n in (HALF, 76667, FULL)] == [1468, 1101, 734]
    rows = []
    for steps in (HALF, 76667):
        for rate in (FUSED, FUSED * 3 // 2):
            candidate = steps * rate
            pair = native + candidate
            rows.append((
                round(candidate / hour, 2), round(pair / hour, 2),
                payback(pair, native - candidate), payback(pair, hybrid - candidate),
            ))
    assert rows == [
        (10.77, 50.63, 2, 4), (16.15, 56.01, 3, 8),
        (14.35, 54.22, 3, 6), (21.53, 61.40, 4, 33),
    ]
    slow = 76667 * 1011
    assert payback(native + slow, hybrid - slow - 1.92 * hour) is None
    short = HALF * FUSED
    assert payback(native + short, HALF * HYBRID - short) == 53
    controls = (FULL + 2 * HALF) * FUSED
    total = native + short + controls
    assert (round(controls / hour, 2), round(total / hour, 2)) == (43.06, 93.69)
    assert payback(total, hybrid - short) == 8
