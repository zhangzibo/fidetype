"""P15-76 static preflight for M4-13 at 2edf6fd2. Source only.

The unchanged trainer applies index k-1 on update k and logs index k.
Compatibility with compare.py does not imply an exact applied endpoint.
Before registration clarify whether the minimum is the logged endpoint.
An exact applied minimum requires a separately reviewed schedule change.
The trainer logs nonfinite losses and continues. Stopping on them and
enforcing the wall cap need independent supervision before any real run.
"""
import ast
from datetime import datetime, timedelta
import json
import math

from . import compare as c


def _recipe():
    # Check the local source against the Git blobs without executing it.
    b = c.b
    trainer = b.pinned(b.BASE / "train.py", "2fd3ce2fa185f1a002154674254aefac0f614a56")
    b.pinned(b.BASE / "t15.py", "1afcaa237eb58f078094d7696789a5cdf8450718")
    b.pinned(c.EXP.parent / "src/fidetype/decoders/lookahead_gru.py",
             "0b16616b0c814d8c88a586a636e44d4409a50c42")
    config = c.parse(b.pinned(b.BASE / "config.json", "18cabd5b577a3b961b73bf584502f6de4091cb9f"))
    spec = config["runs"]["dedicated_0"]
    name = spec["run"] + "-p1576-short"
    train = dict(config["train"], total_steps=57500)
    c.require(name == c.NEW == "m4-13-long0-p1576-short" and spec["lookahead_bins"] == 0)
    c.require(train["sampler"] == "bucket" and train["seed"] == 0 and train["batch"] == 64
              and train["warmup_steps"] == 1000 and train["log_every"] == 100)
    # Line anchors belong to this exact blob. Inspect expressions only.
    nodes = {n.lineno: n for n in ast.walk(ast.parse(trainer)) if isinstance(n, ast.stmt)}
    c.require(ast.unparse(nodes[311]) == "run = T.RUNS / (spec['run'] + args.run_suffix)"
              and ast.unparse(nodes[315]) == "TC['total_steps'] = args.steps"
              and ast.unparse(nodes[342]) == "va = T.load_part('val_select', args.limit_val)"
              and ast.unparse(nodes[371]) == "g['lr'] = lr_at(state['step'])"
              and ast.unparse(nodes[383]) == "opt.step()"
              and ast.unparse(nodes[438]) == "lv = train_step(b, b_rng)"
              and ast.unparse(nodes[441]) == "state['step'] += 1")
    progress = nodes[446].value.args[0].args[0]
    metrics = nodes[454].value
    for record, expected in (
        (progress, "step train_loss lr s_per_step"),
        (metrics, "step fraction val_per val_loss score lr eval_sec train_hours report_point"),
    ):
        c.require([k.value for k in record.keys] == expected.split())
        c.require(ast.unparse(record.values[expected.split().index("lr")]) == "lr_at(state['step'])")
    c.require(ast.unparse(nodes[452]) == "ev = evaluate(model, va, dev, la)"
              and ast.unparse(nodes[483]) == "log('done')")
    return name, dict(config["model"], n_sessions=45), train


def _rate(index, train):
    # train.py:363-367, including the warmup's one-based numerator.
    warm = train["warmup_steps"]
    if index < warm:
        return train["lr_max"] * (index + 1) / warm
    q = min(1., (index - warm) / max(1, train["total_steps"] - warm))
    return train["lr_min"] + (train["lr_max"] - train["lr_min"]) * .5 * (1 + math.cos(math.pi * q))


def _generated(name, model, train):
    """Exercise the consumer with invented times and a non-final best PER."""
    total = train["total_steps"]
    every = max(1, int(round(total * train["eval_fraction"])))
    c.require(every == 2875)
    lines, metrics = [], []
    origin = datetime(2000, 1, 1)

    def log(step, message):
        stamp = origin + timedelta(seconds=step + len(metrics))
        lines.append(f"{stamp} {message}\n")

    log(0, f"start dev=cuda which=dedicated_0 run={name} sessions=45 train=8065 train_days=45 "
        f"val_select=722 la=0 eval_every={every} fast_gru_maxdiff=0.00e+00 "
        f"model={json.dumps(model)} train={json.dumps(train)}")
    best = math.inf
    last = 0
    for step in range(1, total + 1):
        lr = _rate(step, train)
        if step % train["log_every"] == 0:
            seconds = step + len(metrics)
            log(step, json.dumps(dict(step=step, train_loss=1., lr=lr,
                                      s_per_step=round((seconds - last) / train["log_every"], 3))))
            last = seconds
        if step % every == 0 or step == total:
            frac = step / total
            per = .25 if step == total else .125
            row = dict(step=step, fraction=round(frac, 4), val_per={"0": per}, val_loss={"0": 1.},
                       score=per, lr=lr, eval_sec=1., train_hours=round(step / 3600, 3),
                       report_point=any(abs(frac - r) < 1e-9 for r in train["report_fractions"]))
            metrics.append(json.dumps(row))
            if per < best:
                best, best_step = per, step
            log(step, f"{metrics[-1]} best {best:.4f}@{best_step}")
    log(total, "done")
    return "".join(lines).encode(), ("\n".join(metrics) + "\n").encode()


def check():
    """Return schedule facts only. Synthetic parser checks grant no admission."""
    name, model, train = _recipe()
    total = train["total_steps"]
    c.require(total == c.b.SHORT and all(_rate(i, train) == c.b.lr_at(i, train)
                                        for i in range(total + 1)))
    log, metrics = _generated(name, model, train)
    wall = c.duration(log, metrics, total)
    quarters = c.b.validate(metrics, total, wall["active_s"])
    steps = [r["step"] for r in quarters]
    c.require(steps == [14375, 28750, 43125, 57500] and quarters[-1]["per"] == .25)
    applied, logged = _rate(total - 1, train), _rate(total, train)
    return dict(run=name, updates=total, validations=len(metrics.splitlines()), quarters=steps,
                final_applied_lr=applied, final_logged_lr=logged, excess=applied - train["lr_min"],
                applied_minimum_met=applied == train["lr_min"])
