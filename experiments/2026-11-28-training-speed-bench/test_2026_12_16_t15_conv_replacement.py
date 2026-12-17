"""Reproduce the December 16 cost screen from public aggregates only."""

import json
from datetime import datetime
from math import ceil, isclose
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GRU = ROOT / "2026-11-15-m4-13-long-train"
F3 = ROOT / "2026-11-25-f3-small-data-falcon"
BENCH = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_speech_source_records():
    cfg = read(F3 / "config.json")
    p = cfg["pretrain"]
    assert p["I"] == {"n_in": 512, "vocab": 41, "hold": 2, "part": "train"}
    trunk = cfg["trunk"]
    assert trunk["d"] == 512
    assert 1 + (trunk["kernel"] - 1) * sum(trunk["dilations"]) == 121
    rec = read(F3 / "results/summary.json")["pretrain"]["I"]
    assert rec["steps"] == p["steps"] == 10_000
    assert (rec["skipped"], rec["n_trials"], rec["n_sessions"], rec["blank_bias"]) == (0, 8065, 45, 7.9)
    launch = "2026-11-27 22:47:59"
    assert launch in (F3 / "results.md").read_text(encoding="utf-8")
    assert (datetime.fromisoformat(rec["time"]) - datetime.fromisoformat(launch)).total_seconds() == 5389
    prior = read(ROOT / "2026-11-23-f3-full-data-controls/results/summary.json")["pretrain_I"]
    assert (prior["steps"], prior["n_trials"], prior["skipped"]) == (30_000, 8065, 0)
    for row in (prior, rec):
        assert not any("per" in key.lower() for key in row)


def test_reference_quality_and_cost():
    cfg = read(GRU / "config.json")
    assert cfg["train"]["sampler"] == "bucket"
    assert (cfg["train"]["batch"], cfg["train"]["max_batch_bins"]) == (64, 86400)
    assert [cfg["model"][k] for k in ("hidden", "layers", "patch", "stride")] == [768, 5, 14, 4]
    curve = [json.loads(line) for line in (GRU / "results/val_select_curve.jsonl").read_text().splitlines()]
    result = read(GRU / "results/eval.json")
    assert len(curve) == 20
    assert curve[-1]["step"] == cfg["train"]["total_steps"] == result["step"] == 115000
    assert curve[-1]["train_hours"] == 40.56
    assert min(row["val_per"]["0"] for row in curve) == result["val_select_per"]["0"] == curve[-1]["val_per"]["0"]
    assert [round(100 * curve[i]["val_per"]["0"], 2) for i in (9, 19)] == [12.52, 12.04]
    g = result["greedy"]
    assert (result["n"], g["n_edits"], g["n_symbols"]) == (701, 2392, 19765)
    assert isclose(g["per"], 2392 / 19765)
    assert 98 / g["n_symbols"] < 0.005 < 99 / g["n_symbols"]


def exposure():
    prep = read(ROOT / "2026-11-13-m4-01-02-lookahead/results/prep.json")
    assert (prep["n_train_used"], prep["n_val_select_used"], prep["n_val_eval_used"]) == (8065, 722, 701)
    bins = round(prep["speech_rate_train"]["seconds"] / 0.02)
    assert bins == 7_055_264
    p = read(F3 / "config.json")["pretrain"]
    cap = p["max_frames"] // p["I"]["hold"]
    assert prep["train_bins"]["max"] == 2475 < cap == 12000
    passes = round(read(GRU / "config.json")["train"]["total_steps"] / 133)
    assert passes == 865 and passes * prep["n_train_used"] == 6_976_225
    assert round(cap * p["steps"] / bins, 2) == 17.01
    assert round(100 * cap * p["steps"] / (bins * passes), 3) == 1.966
    return bins * passes, cap


def medians(folder):
    rows = read(folder / "results.json")["variants"]
    return {r["name"]: round(r["s_per_step_median"], 3) for r in rows if r["status"] == "done"}


def test_matched_exposure_sensitivity():
    target, cap = exposure()
    assert target == 6_102_803_360
    rates = medians(ROOT / "2026-11-29-conv-speed-bench/results")
    assert (rates["B_prefetch"], rates["F_best_bf16"]) == (0.296, 0.222)
    hybrid = medians(BENCH / "results/nosync2")["G_hybrid_sync"]
    assert hybrid == 0.781
    hybrid_hours = hybrid * 115000 / 3600
    assert round(hybrid_hours, 2) == 24.95
    assert round(target / (40.56 * 3600)) == 41795
    rows = []
    for useful in (cap, cap * 8 // 10, cap * 6 // 10):
        steps = ceil(target / useful)
        rows.append((steps, round(40.56 * 3600 / steps, 3), round(hybrid_hours * 3600 / steps, 3),
                     round(steps * 0.33 / 3600, 2)))
    assert rows == [(508567, 0.287, 0.177, 46.62), (635709, 0.230, 0.141, 58.27),
                    (847612, 0.172, 0.106, 77.70)]
    assert round(rows[0][0] * rates["B_prefetch"] / 3600, 2) == 41.82
    for row, hours, fits in zip(rows[:2], (31.36, 39.20), (8, 59)):
        candidate = row[0] * rates["F_best_bf16"] / 3600
        assert round(candidate, 2) == hours
        assert hybrid_hours < candidate < 40.56
        assert ceil((40.56 + candidate) / (40.56 - candidate)) == fits
