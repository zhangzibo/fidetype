"""Prospective M4-13 schedule and aggregate validation only. No trainer imports."""

import argparse
import hashlib
import json
import math
from decimal import Decimal
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "2026-11-15-m4-13-long-train"
ORIGINAL = 115_000
SHORT = ORIGINAL // 2


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def pinned(path, blob):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    digest = hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
    require(digest == blob, "historical input changed")
    return raw


def recipe(steps):
    cfg = json.loads(pinned(BASE / "config.json", "18cabd5b577a3b961b73bf584502f6de4091cb9f"))
    require(type(steps) is int and steps in (SHORT, ORIGINAL), "unexpected budget")
    train = {k: v for k, v in cfg["train"].items() if not k.endswith("_note")}
    return dict(train=dict(train, total_steps=steps), model=cfg["model"],
                lookahead_bins=cfg["runs"]["dedicated_0"]["lookahead_bins"],
                split="val_select", trials=722)


def lr_at(step, train):
    # train.py logs lr_at(completed_steps), one index after the last update.
    warm = train["warmup_steps"]
    if step < warm:
        return train["lr_max"] * (step + 1) / warm
    q = (step - warm) / (train["total_steps"] - warm)
    return train["lr_min"] + (train["lr_max"] - train["lr_min"]) * 0.5 * (1 + math.cos(math.pi * q))


def schedule(train):
    total = train["total_steps"]
    stride = round(total * train["eval_fraction"])
    return [(i, lr_at(i, train)) for i in range(stride, total + 1, stride)]


def number(value):
    require(type(value) in (int, float) and math.isfinite(value) and value >= 0, "invalid measurement")
    return value


def validate(raw, steps, wall_s):
    train = recipe(steps)["train"]
    rows = [json.loads(line, object_pairs_hook=unique) for line in raw.splitlines()]
    expected = schedule(train)
    require(len(rows) == len(expected), "incomplete or repeated evaluation series")
    points = []
    train_hours = Decimal(0)
    eval_floor = Decimal(0)
    for r, (step, lr) in zip(rows, expected):
        require(set(r) == {"step", "fraction", "val_per", "val_loss", "score", "lr", "eval_sec",
                           "train_hours", "report_point"}, "unexpected metric fields")
        require(type(r["step"]) is int and r["step"] == step and number(r["fraction"]) == step / steps,
                "wrong evaluation step or fraction")
        require(math.isclose(number(r["lr"]), lr, rel_tol=1e-10), "wrong cosine schedule")
        require(set(r["val_per"]) == set(r["val_loss"]) == {"0"}, "expected causal validation")
        per = number(r["val_per"]["0"])
        require(number(r["score"]) == per, "inconsistent PER")
        number(r["val_loss"]["0"])
        hours = Decimal(str(number(r["train_hours"])))
        require(hours >= train_hours, "decreasing cumulative train_hours")
        train_hours = hours
        # Each evaluation is separate from the cumulative training counter.
        seconds = Decimal(str(number(r["eval_sec"])))
        eval_floor += max(Decimal(0), seconds - Decimal("0.05"))
        report = step / steps in train["report_fractions"]
        require(r["report_point"] is report, "wrong reporting point")
        if report:
            points.append(dict(step=step, per=per))
    # Only the final cumulative counter contributes a 0.0005 h rounding allowance.
    train_floor = max(Decimal(0), train_hours * 3600 - Decimal("1.8"))
    require(Decimal(str(wall_s)) >= train_floor + eval_floor, "wall shorter than training plus evaluations")
    return points


def compare(original, shorter, evidence):
    require(set(evidence) == {"recipe", "metrics_sha256", "original_wall_s", "short_wall_s"},
            "expected recipe, digest and both wall durations")
    require(evidence["metrics_sha256"] == hashlib.sha256(shorter).hexdigest(), "short curve mismatch")
    require(json.dumps(evidence["recipe"], sort_keys=True) == json.dumps(recipe(SHORT), sort_keys=True),
            "changed recipe or validation population")
    a, b = number(evidence["original_wall_s"]), number(evidence["short_wall_s"])
    require(min(a, b) > 0, "missing wall duration")
    old, new = validate(original, ORIGINAL, a), validate(shorter, SHORT, b)
    return dict(original=old, short=new, final_per_delta=new[-1]["per"] - old[-1]["per"],
                original_wall_s=a, short_wall_s=b, wall_s_saved=a - b, wall_ratio=b / a)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("METRICS", "EVIDENCE"))
    args = parser.parse_args()
    try:
        if args.compare:
            metrics, evidence = args.compare
            original = pinned(BASE / "results/val_select_curve.jsonl",
                              "a390216f2da4bd9421d765f0c9c178faa8e035fd")
            result = compare(original, metrics.read_bytes(),
                             json.loads(evidence.read_bytes(), object_pairs_hook=unique))
        else:
            spec = recipe(SHORT)
            result = dict(recipe=spec, evaluation_step_lr=schedule(spec["train"]))
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        parser.error(str(exc) if type(exc) is ValueError else "invalid or missing aggregate input")


if __name__ == "__main__":
    main()
