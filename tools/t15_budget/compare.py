"""Read original aggregate trainer logs. No launcher, training imports or evaluation data."""
import argparse
from datetime import datetime
from hashlib import sha256
import importlib.util
import json
import math
from pathlib import Path
import re

EXP = Path(__file__).resolve().parents[2] / "experiments"
spec = importlib.util.spec_from_file_location("budget", EXP / "2026-12-17-t15-preparation/budget.py")
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
OLD = "m4-13-long0"
NEW = OLD + "-p1576-short"
CURVE = "a390216f2da4bd9421d765f0c9c178faa8e035fd"


def require(ok):
    if not ok:
        raise ValueError("invalid run evidence")


def parse(s):
    return json.loads(s, object_pairs_hook=b.unique)


def same(a, c):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(c, sort_keys=True, allow_nan=False)


def header(msg, name, recipe):
    step = b.schedule(recipe["train"])[0][0]
    start = (f"start dev=cuda which=dedicated_0 run={name} sessions=45 train=8065 train_days=45 "
             f"val_select=722 la=0 eval_every={step} fast_gru_maxdiff=")
    require(msg.startswith(start))
    diff, data = msg[len(start):].split(" model=", 1)
    require(0 <= float(diff) < 1e-4)
    model, train = data.split(" train=", 1)
    require(same(parse(model), dict(recipe["model"], n_sessions=45)))
    effective = {k: v for k, v in parse(train).items() if not k.endswith("_note")}
    require(same(effective, recipe["train"]))


def duration(log, metrics, steps):
    """Check log order, schedule and every validation against the recorded curve."""
    require(steps in (b.SHORT, b.ORIGINAL))
    short = steps == b.SHORT
    recipe = b.recipe(steps)
    cfg = recipe["train"]
    expected = iter(metrics.splitlines())
    progress = evaluations = paused_s = 0
    last = start = None
    state = "start"
    pause = None
    earliest = 0.0
    window_step = 0
    best = math.inf
    for line in log.decode("utf-8").splitlines():
        now = datetime.strptime(line[:19], "%Y-%m-%d %H:%M:%S")
        require(line[19:20] == " " and (last is None or now >= last))
        last = now
        msg = line[20:]
        if state in ("start", "paused"):
            header(msg, NEW if short else OLD, recipe)
            if start is None:
                start, state = now, "training"
            else:
                paused_s = int((now - pause).total_seconds())
                state = "resuming"
        elif state == "resuming":
            require(msg.startswith("resumed {'step': 1974, "))
            earliest, window_step = (now - start).total_seconds(), 1974
            state = "training"
        elif state == "training" and msg == "pause at step 1974: latest.pt written":
            require(not short and pause is None and progress == 1900)
            pause, state = now, "paused"
        elif state == "training" and msg == "done":
            require(progress == steps and evaluations == 20)
            state = "complete"
        else:
            require(state == "training" and msg.startswith("{"))
            raw, sep, suffix = msg.partition(" best ")
            record = parse(raw)
            if sep:
                require(same(record, parse(next(expected, b"null"))))
                require(record["step"] == b.schedule(cfg)[evaluations][0])
                require(progress == record["step"] // cfg["log_every"] * cfg["log_every"])
                # Evaluations are included in the next training window.
                # Check their lower bound here without counting them twice.
                require(earliest + max(0, b.number(record["eval_sec"]) - 0.05)
                        <= (now - start).total_seconds() + 1 + 1e-8)
                if record["score"] < best:
                    best, best_step = record["score"], record["step"]
                require(suffix == f"{best:.4f}@{best_step}")
                evaluations += 1
            else:
                progress += cfg["log_every"]
                require(set(record) == {"step", "train_loss", "lr", "s_per_step"})
                require(record["step"] == progress and b.number(record["s_per_step"]) > 0)
                # t_win resets at each progress message and on process resume.
                # Only 26 steps contribute to the window after step 1,974.
                # The stamp truncates to seconds. Carry the earliest possible
                # true time forward rather than granting an extra second on
                # each window. An exact resume starts a new segment.
                seconds = max(0, record["s_per_step"] - 0.0005) * (progress - window_step)
                stamp = (now - start).total_seconds()
                earliest = max(stamp, earliest + seconds)
                require(earliest <= stamp + 1 + 1e-8)
                window_step = progress
                require(b.number(record["train_loss"]) >= 0)
                require(math.isclose(b.number(record["lr"]), b.lr_at(progress, cfg), rel_tol=1e-10))
    require(state == "complete" and next(expected, None) is None)
    elapsed = int((last - start).total_seconds())
    if short:
        require(0 < elapsed <= 30 * 3600)
    else:
        require((elapsed, paused_s) == (152921, 6226))
    active = elapsed - paused_s
    b.validate(metrics, steps, active)
    return dict(elapsed_s=elapsed, paused_s=paused_s, active_s=active)


def decision(comparison):
    # Compare endpoints directly to avoid subtraction moving a boundary tie.
    delta_ok = comparison["short"][-1]["per"] <= comparison["original"][-1]["per"] + 0.003
    time_ok = comparison["short_wall_s"] * 5 <= comparison["original_wall_s"] * 3
    return dict(per_pass=delta_ok, time_pass=time_ok,
                exploratory_steps=b.SHORT if delta_ok and time_ok else b.ORIGINAL)


def inputs(path, pins=None):
    files = [path / s for s in ("train.log", "metrics.jsonl")]
    require(all(p.is_file() and p.stat().st_size <= 2_000_000 and not p.is_symlink() for p in files))
    data = [p.read_bytes() for p in files]
    if pins is not None:
        require(len(pins) == 2 and all(re.fullmatch("[a-f0-9]{64}", h) and
                sha256(raw).hexdigest() == h for raw, h in zip(data, pins, strict=True)))
    return data


def analyse(pins):
    cfg = parse(b.pinned(b.BASE / "config.json", "18cabd5b577a3b961b73bf584502f6de4091cb9f"))
    root = Path(cfg["runs_root"])
    original = b.pinned(b.BASE / "results/val_select_curve.jsonl", CURVE)
    log, historic = inputs(root / OLD)
    require(historic.replace(b"\r\n", b"\n") == original)
    wall = duration(log, original, b.ORIGINAL)
    result = dict(baseline=wall, quarters=b.validate(original, b.ORIGINAL, wall["active_s"]))
    if pins is not None:
        log, curve = inputs(root / NEW, pins)
        short = duration(log, curve, b.SHORT)
        evidence = dict(recipe=b.recipe(b.SHORT), metrics_sha256=sha256(curve).hexdigest(),
                        original_wall_s=wall["active_s"], short_wall_s=short["active_s"])
        comparison = b.compare(original, curve, evidence)
        result.update(short=short, comparison=comparison, decision=decision(comparison))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--short-pins", nargs=2)
    args = parser.parse_args()
    try:
        print(json.dumps(analyse(args.short_pins), allow_nan=False))
    except Exception:
        parser.exit(2, "Missing or inconsistent training evidence.\n")
