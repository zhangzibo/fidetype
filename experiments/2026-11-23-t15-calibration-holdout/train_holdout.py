"""Local P15-48 queue entry. Admit only after the registered scripts, tests and tune smoke.

Use --check to verify the split without importing torch. With no flag, start
the registered run. Use --resume for its latest checkpoint. At successful
completion latest.pt is the final-step checkpoint, regardless of best.pt.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sqlite3
import sys
import threading
import time
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import holdout as H

RUN = "m4-13-calho-s0"
STEPS = 115_000
CAP = 60 * 3600
REGISTERED = (8065, 2216, 250, 722, 45)


def verified_split(source, path):
    raw = path.read_bytes()
    saved = json.loads(raw)
    parts = H.load_parts(source, names=("train", "val_select"))
    rows, val = parts["train"], parts["val_select"]
    keys = {k for k, _, _ in rows}
    held = H.assign(rows)
    tune, cal = H.split_tune_groups([r for r in rows if r[0] in held],
                                    exclude=frozenset(H.pool_groups(val)))
    sizes = (len(keys), len(held), len(tune), len(val), len({s for _, s, _ in rows}))
    if len(keys) != len(rows) or sizes != REGISTERED:
        raise ValueError("split population differs from the registration")
    rule = saved["rule"]
    if (rule.get("tune_rule") != 5 or rule.get("salt") != H.SALT or rule.get("q") != H.Q
            or saved["holdout"] != sorted(held) or saved["tune"] != tune or saved["calibration_holdout"] != cal):
        raise ValueError("saved split differs from the amended assignment")
    return keys - held, keys, hashlib.sha256(raw).hexdigest()


def load_backend():
    sys.path.insert(0, str(HERE.parent / "2026-11-28-training-speed-bench"))
    import bench
    return bench.M, bench.set_gru_mode


def checkpoint_step(stream, db, signature):
    digest = hashlib.file_digest(stream, "sha256").hexdigest()
    row = db.execute("SELECT step FROM checkpoints WHERE digest=? AND run=? AND split=?",
                     (digest, RUN, signature)).fetchone()
    if row is None:
        raise ValueError("checkpoint is not bound to this holdout run and split")
    stream.seek(0)
    return row[0]


class CheckpointTorch:
    """Intercept only this trainer's serialization. Record latest.tmp before its atomic rename."""

    def __init__(self, torch, run, signature, db, sessions):
        self.torch = torch
        self.run = run
        self.signature = signature
        self.db = db
        self.sessions = sessions

    def __getattr__(self, name):
        return getattr(self.torch, name)

    def save(self, payload, path):
        if path not in (self.run / "latest.tmp", self.run / "best.tmp") or payload["which"] != "holdout":
            raise ValueError("unexpected checkpoint destination or recipe")
        if payload.get("sessions") != self.sessions:
            raise ValueError("checkpoint session order differs from the training loader")
        payload = dict(payload, holdout_run=RUN, split_sha256=self.signature)
        self.torch.save(payload, path)
        if path.name == "latest.tmp":
            step = payload["state"]["step"]
            if type(step) is not int or not 0 <= step <= STEPS:
                raise ValueError("invalid checkpoint step")
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            self.db.execute("INSERT OR IGNORE INTO checkpoints VALUES (?, ?, ?, ?)",
                            (digest, RUN, self.signature, step))

    def load(self, path, **kwargs):
        if path != self.run / "latest.pt":
            raise ValueError("unexpected resume checkpoint")
        with path.open("rb") as stream:
            checkpoint_step(stream, self.db, self.signature)
            payload = self.torch.load(stream, **kwargs)
        if payload.get("sessions") != self.sessions:
            raise ValueError("checkpoint session order differs from the training loader")
        return payload


def train(source, run, kept, keys, db, resume):
    # The imported recipe runs once in its own queue process.
    m, set_mode = load_backend()
    if not m.torch.cuda.is_available() or not m.torch.version.hip:
        raise ValueError("the registered local run requires ROCm")
    if m.torch.get_default_dtype() != m.torch.float32 or m.torch.backends.cudnn.enabled:
        raise ValueError("expected fp32 and cuDNN disabled")
    if (m.TC["total_steps"], m.TC["batch"], m.TC["seed"], m.TC["sampler"]) != (STEPS, 64, 0, "bucket"):
        raise ValueError("unexpected base training recipe")

    load = m.T.load_part
    def load_kept(part, max_items=None):
        if part != "train":
            return load(part, max_items)
        rows = load(part)
        if len(rows) != len(keys) or {r[-1] for r in rows} != keys:
            raise ValueError("training loader keys differ from the verified split")
        return [r for r in rows if r[-1] in kept][:max_items]

    patch = m.patch_model
    def hybrid(model):
        diff = patch(model)
        set_mode(model, "hybrid")
        return diff

    # The upstream recipe calls math.isfinite once on the complete step loss.
    # Keep bad step numbers across checkpoints, discarding any replayed suffix.
    sample = m.bucket_batch
    evaluate = m.evaluate
    step = None
    streak = 0

    def batch(rows, index):
        nonlocal step, streak
        if step is None:
            db.execute("DELETE FROM bad_steps WHERE step >= ?", (index,))
            recent = {r[0] for r in db.execute("SELECT step FROM bad_steps WHERE step >= ?", (index - 99,))}
            while index - streak - 1 in recent:
                streak += 1
        step = index
        return sample(rows, index)

    def finite(loss):
        nonlocal streak
        ok = math.isfinite(loss)
        streak = 0 if ok else streak + 1
        if not ok:
            db.execute("INSERT INTO bad_steps VALUES (?)", (step,))
        if streak >= 100:
            raise BrokenRun("100 consecutive non-finite training losses")
        return ok

    def monitored_eval(*args):
        result = evaluate(*args)
        if step + 1 == STEPS // 4 and not result["per"] <= 0.20:
            raise BrokenRun("quarter-budget validation PER exceeds 0.20 or is undefined")
        return result

    from types import SimpleNamespace
    m.math = SimpleNamespace(ceil=math.ceil, cos=math.cos, pi=math.pi, isfinite=finite)
    m.T.DERIVED, m.T.RUNS = source, run.parent
    # The model and both data partitions must use one session-to-day-layer mapping.
    sessions = m.T.sessions()
    m.T.sessions = sessions.copy
    m.T.CONFIG["runs"]["holdout"] = {"run": RUN, "lookahead_bins": 0}
    m.T.load_part, m.patch_model = load_kept, hybrid
    m.bucket_batch, m.evaluate = batch, monitored_eval
    signature, = db.execute("SELECT split FROM launches WHERE outcome='active' AND seconds IS NULL").fetchone()
    m.torch = CheckpointTorch(m.torch, run, signature, db, sessions)
    sys.argv = ["train.py", "--which", "holdout"] + (["--resume"] if resume else [])
    m.main()


class BrokenRun(RuntimeError):
    pass


def capped_exit(ledger, launch, remaining):
    # The watchdog knows this launch used the remaining allocation. A process
    # killed before the watchdog fires leaves its duration unknown.
    try:
        with closing(sqlite3.connect(ledger, isolation_level=None, timeout=0)) as db:
            updated = db.execute("UPDATE launches SET seconds=?, outcome='cap' WHERE rowid=? AND seconds IS NULL",
                                 (remaining, launch))
            if not updated.rowcount:
                return
    except sqlite3.Error:
        # Leave the duration unresolved if the ledger is busy. Still stop the job.
        pass
    try:
        print("not run (cap): cumulative 60-hour local GPU budget exhausted", file=sys.stderr, flush=True)
    finally:
        os._exit(4)


def admitted_run(source, run, split, db, resume):
    kept, keys, signature = split
    db.execute("CREATE TABLE IF NOT EXISTS launches (start REAL, seconds REAL, split TEXT, outcome TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS bad_steps (step INTEGER PRIMARY KEY)")
    now = time.time()
    spent = 0.0
    for seconds, previous_split, outcome in db.execute("SELECT seconds, split, outcome FROM launches"):
        if previous_split != signature or outcome in ("broken", "done"):
            raise ValueError("incompatible split or terminal run")
        # Legacy 'interrupted' rows may include downtime charged on a later admission.
        if seconds is None or outcome == "interrupted":
            raise ValueError("admission held: active GPU time is unknown for an interrupted launch")
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("invalid cumulative launch time")
        spent += seconds
    if spent >= CAP:
        raise ValueError("not run (cap): cumulative local GPU budget exhausted")
    if (run / "latest.pt").is_file() != resume:
        raise ValueError("resume requires the existing latest checkpoint; fresh runs cannot overwrite it")
    db.execute("CREATE TABLE IF NOT EXISTS checkpoints (digest TEXT PRIMARY KEY, run TEXT, split TEXT, step INTEGER)")
    if resume:
        if not db.execute("SELECT 1 FROM launches LIMIT 1").fetchone():
            raise ValueError("checkpoint has no launch provenance")
        with (run / "latest.pt").open("rb") as stream:
            checkpoint_step(stream, db, signature)
    if any((run / name).exists() for name in ("stop", "pause")):
        raise ValueError("run has an active stop or pause request")

    tick = time.monotonic()
    launch = db.execute("INSERT INTO launches VALUES (?, NULL, ?, 'active')", (now, signature)).lastrowid
    ledger = db.execute("PRAGMA database_list").fetchone()[2]
    timer = threading.Timer(CAP - spent, capped_exit, args=(ledger, launch, CAP - spent))
    timer.daemon = True
    timer.start()
    outcome = "interrupted-accounted"
    try:
        train(source, run, kept, keys, db, resume)
        status = json.loads((run / "status.json").read_text(encoding="utf-8"))
        if status["status"] == "done" and status["step"] == STEPS and (run / "latest.pt").is_file():
            with (run / "latest.pt").open("rb") as stream:
                if checkpoint_step(stream, db, signature) != STEPS:
                    raise ValueError("checkpoint did not reach the registered final step")
            outcome = "done"
            print(f"final checkpoint: {RUN}/latest.pt")
        elif status["status"] in ("paused", "stopped"):
            outcome = status["status"]
        else:
            raise ValueError("missing registered final step or checkpoint")
    except BrokenRun:
        outcome = "broken"
        raise
    finally:
        timer.cancel()
        db.execute("UPDATE launches SET seconds=?, outcome=? WHERE rowid=? AND seconds IS NULL",
                   (time.monotonic() - tick, outcome, launch))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true")
    actions.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    root = H.DERIVED_ROOT.resolve()
    out = root / "t15-calho"
    run = out / "runs" / RUN
    source = root / "m4-01-02-lookahead"
    split_path = out / "split.json"
    ledger = out / "training-clock.sqlite"
    # Reject redirected run directories and pre-existing linked output files.
    paths = [split_path, run, ledger, out / "timing.lock", out / "timing.owner.json"]
    paths.extend(out.glob("training-clock.sqlite-*"))
    if run.is_dir():
        paths.extend(run.iterdir())
    for path in paths:
        if path.resolve() != path or (path.is_file() and path.stat().st_nlink > 1):
            raise ValueError("output path escapes the experiment or aliases another file")
    split = verified_split(source, split_path)
    if args.check:
        print(f"rule 5 verified: {len(split[0])} kept before the recipe length filter")
        return 0

    from fidetype.utils.isolation import TimingLock
    lock = TimingLock(out)
    lock.acquire(label="holdout-training")
    try:
        if run.exists() and any(run.iterdir()) and not ledger.is_file():
            raise ValueError("run artifacts exist without a budget ledger")
        with closing(sqlite3.connect(ledger, isolation_level=None)) as db:
            admitted_run(source, run, split, db, args.resume)
    finally:
        lock.release()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
