"""Public build artifacts and generated thresholds only. No runner or item imports."""

import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
BUILD = HERE.parent / "2026-11-17-p6-02b-v02-entries" / "results"
# da2981a0:src/fidetype/trust/policy.py, DEFAULT_GRID (not the LTT grid).
GRID = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 0.98, 1.01)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_public_build_is_many_to_one():
    guard = read(BUILD / "guard-t15-m4-13.json")
    stage = read(BUILD / "stages.json")["t15-m4-13"]
    config, sheet = guard["config"], guard["sheet"]
    assert config["name"] == "p6-02b-t15-m4-13"
    assert config["recipe"]["split"] == {"fit": 154, "policy_grid": 231, "ltt": 231, "seed": 0}
    assert stage["n_cal_used"] == 616
    assert config["risk_control"]["combine"] == "max"
    lam = sheet["lambda_hat"]
    shipped = config["policy"]["commit_p"]
    assert lam == config["risk_control"]["threshold"] == 0.51
    assert shipped == stage["sheet"]["commit_threshold"] == sheet["commit_threshold"] == 0.51
    candidates = [p for p in GRID if max(p, lam) == shipped]
    assert candidates == [0.3, 0.4, 0.5]
    for p in candidates:
        policy = {**config["policy"], "commit_p": max(p, lam)}
        payload = json.dumps({**config, "policy": policy}, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False)
        tag = "tcfg-" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
        assert tag == stage["config_id"] == sheet["config_id"] == "tcfg-995e4aad89eb96aa"


def test_all_recorded_primary_null_thresholds_are_invariant():
    summary = read(HERE / "results" / "summary.json")
    row = summary["guards"]["S-T15"]
    assert row["reproduction"]["config_id"] == "tcfg-995e4aad89eb96aa"
    assert row["null_step"] == "ltt-guard" and row["grid_floor"] == "-inf"
    assert row["lambda_real"] == 0.51
    assert row["real"] == {"threshold": 0.51, "commits": 28, "wrong": 6}
    assert summary["seeds"] == 20
    seen = row["nulls"]["thresholds_seen"]
    assert {k: min(v) for k, v in seen.items()} == {"NX": 0.58, "NW": 0.51, "NP": 0.55}
    for thresholds in seen.values():
        for lam in thresholds:
            for floor in GRID:
                if max(floor, row["lambda_real"]) == row["real"]["threshold"]:
                    assert max(floor, lam) == lam


def test_unreported_thresholds_need_separate_evidence():
    # A hypothetical lower lambda can separate two otherwise compatible floors.
    scores = [0.44, 0.45, 0.49, 0.50]
    assert [sum(s >= max(p, 0.45) for s in scores) for p in (0.3, 0.4, 0.5)] == [3, 3, 1]
