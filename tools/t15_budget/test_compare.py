"""Deterministic aggregate fixtures. Never import the model or a private run."""
import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("steps", Path(__file__).with_name("compare.py"))
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


def fixture():
    b = c.b
    recipe = b.recipe(b.SHORT)
    cfg = recipe["train"]
    lines, metrics = [], []
    origin = datetime(2026, 12, 28)

    def line(step, message):
        lines.append(str(origin + timedelta(seconds=step)) + " " + message)

    model = dict(recipe["model"], n_sessions=45)
    line(0, f"start dev=cuda which=dedicated_0 run={c.NEW} sessions=45 train=8065 train_days=45 "
            f"val_select=722 la=0 eval_every=2875 fast_gru_maxdiff=0 model={json.dumps(model)} train={json.dumps(cfg)}")
    best = 1
    for i in sorted(set(range(100, 57501, 100)) | set(dict(b.schedule(cfg)))):
        lr = b.lr_at(i, cfg)
        if i % 100 == 0:
            line(i, json.dumps(dict(step=i, lr=lr, train_loss=0.2, s_per_step=0.9)))
        if i % 2875 == 0:
            frac = i / 57500
            best = 0.20 - 0.08 * frac
            row = dict(step=i, lr=lr, fraction=frac, score=best, val_per={"0": best}, val_loss={"0": 0.1},
                       train_hours=i / 4000, eval_sec=1., report_point=i % 14375 == 0)
            metrics.append(json.dumps(row))
            line(i, f"{metrics[-1]} best {best:.4f}@{i}")
    line(57500, "done")
    return ("\n".join(lines) + "\n").encode(), ("\n".join(metrics) + "\n").encode()


def test_fresh_schedule():
    log, metrics = fixture()
    assert c.duration(log, metrics, 57500) == dict(elapsed_s=57500, active_s=57500, paused_s=0)


@pytest.mark.parametrize("before,after", [
    (b"val_select=722", b"val_select=721"), (b"run=m4-13-long0-p1576-short", b"run=old"),
    (b'"batch": 64', b'"batch": 32'), (b'"train_loss": 0.2', b'"train_loss": NaN'),
    (b'best 0.1960', b'best 0.1959'), (b'"step": 100,', b'"step": 200,'),
    (b'"eval_sec": 1.0', b'"eval_sec": 2.0'), (b"done", b"pause at step 1974: latest.pt written"),
    (b"done", b"done\n2026-12-29 00:00:00 done"), (b"2026-12-28 00:01:40", b"2026-12-27 23:59:59"),
])
def test_mismatch(before, after):
    log, metrics = fixture()
    assert before in log
    with pytest.raises(ValueError):
        c.duration(log.replace(before, after, 1), metrics, 57500)


@pytest.mark.parametrize("per,seconds,steps", [
    (0.123, 88017, 57500), (0.12300001, 88017, 115000), (0.119, 88018, 115000)])
def test_rule(per, seconds, steps):
    result = c.decision(dict(short=[dict(per=per)], original=[dict(per=0.12)],
                             short_wall_s=seconds, original_wall_s=146695))
    assert result["exploratory_steps"] == steps


def test_independent_pins(tmp_path):
    log, metrics = fixture()
    (tmp_path / "train.log").write_bytes(log)
    (tmp_path / "metrics.jsonl").write_bytes(metrics)
    pins = [c.sha256(a).hexdigest() for a in (log, metrics)]
    assert c.inputs(tmp_path, pins) == [log, metrics]
    with pytest.raises(ValueError):
        c.inputs(tmp_path, pins[::-1])


def test_short_window_timestamps():
    log, metrics = fixture()
    bad = log.replace(b'"s_per_step": 0.9', b'"s_per_step": 1.53', 1)
    bad = bad.replace(b"00:01:40", b"00:01:03", 1)
    with pytest.raises(ValueError):
        c.duration(bad, metrics, 57500)


def test_evaluation_longer_than_log_interval():
    log, metrics = fixture()
    before, after = b'"eval_sec": 1.0', b'"eval_sec": 80.0'
    with pytest.raises(ValueError):
        c.duration(log.replace(before, after, 1), metrics.replace(before, after, 1), 57500)


def test_rounding_allowance_not_repeated_each_window():
    log, metrics = fixture()
    # Each 100-step window can fit its own end stamp if checked separately,
    # but 100.15 seconds per window cannot sustain 100-second spacing.
    bad = log.replace(b'"s_per_step": 0.9', b'"s_per_step": 1.002')
    with pytest.raises(ValueError):
        c.duration(bad, metrics, 57500)
