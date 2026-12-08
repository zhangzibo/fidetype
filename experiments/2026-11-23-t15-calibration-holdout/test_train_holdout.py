"""Generated CPU fixtures for the queue wrapper and the M4-13 trainer entry."""
import hashlib
import importlib.util
import json
import multiprocessing
import sqlite3
import sys
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import train_holdout as W


@pytest.fixture
def setup(tmp_path, monkeypatch):
    return generated_setup(tmp_path, monkeypatch, "fixture")


def generated_setup(tmp_path, monkeypatch, *sessions):
    h = W.H
    root = tmp_path / "derived"
    src = root / "m4-01-02-lookahead"
    out = root / "t15-calho"
    src.mkdir(parents=True)
    words = ["word " + chr(97 + i // 26) + chr(97 + i % 26) for i in range(676)]
    words *= 3
    texts = {s: {"train": words, "val_select": [words[0]]} for s in sessions}
    (src / "sessions.json").write_text(json.dumps(sessions))
    (src / "texts.json").write_text(json.dumps(texts))
    rows = []
    for index, session in enumerate(sessions):
        np.savez(src / f"{session}.npz", train_n=len(words), train_known=np.ones(len(words), bool),
                 val_select_n=1, val_select_known=[True])
        rows.extend((index, None, None, f"{session}|train|{i}") for i in range(len(words)))
    monkeypatch.setattr(h, "DERIVED_ROOT", root)
    assert h.main(["write", "--out", str(out), "--derived", str(src)]) == 0
    split = json.loads((out / "split.json").read_text())
    monkeypatch.setattr(W, "REGISTERED", (len(rows), len(split["holdout"]), len(split["tune"]), len(sessions), len(sessions)))
    return out, rows, split


def recipe(rows, out, monkeypatch, steps, loss=1.0, per=0.2, paused=False, resume=False):
    val = [("validation",)]
    def load(part, max_items=None):
        assert part in ("train", "val_select")
        return rows if part == "train" else val
    calls = []
    m = SimpleNamespace(
        T=SimpleNamespace(load_part=load, CONFIG={"runs": {}}, sessions=lambda: ["fixture"]),
        torch=SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: True), version=SimpleNamespace(hip="fixture"),
                              float32="f32", get_default_dtype=lambda: "f32",
                              backends=SimpleNamespace(cudnn=SimpleNamespace(enabled=False)),
                              save=lambda payload, path: path.write_text(json.dumps(payload))),
        TC={"seed": 0, "total_steps": W.STEPS, "batch": 64, "sampler": "bucket"},
        patch_model=lambda model: calls.append(("original", model)) or 0.0,
        bucket_batch=lambda rows, step: (), evaluate=lambda *args: {"per": per})
    def main():
        assert m.T.load_part("val_select") is val
        calls.append([r[-1] for r in m.T.load_part("train")])
        assert m.patch_model("fixture") == 0.0
        assert m.T.RUNS == out / "runs"
        assert m.T.DERIVED == out.parent / "m4-01-02-lookahead"
        assert m.T.CONFIG["runs"]["holdout"] == {"run": W.RUN, "lookahead_bins": 0}
        assert sys.argv[1:] == ["--which", "holdout"] + (["--resume"] if resume else [])
        for step in steps:
            m.bucket_batch([], step)
            m.math.isfinite(loss)
            if step + 1 == W.STEPS // 4:
                m.evaluate()
        run = m.T.RUNS / W.RUN
        run.mkdir(parents=True, exist_ok=True)
        m.torch.save({"which": "holdout", "sessions": m.T.sessions(), "state": {"step": steps[-1] + 1}}, run / "latest.tmp")
        (run / "latest.tmp").replace(run / "latest.pt")
        (run / "status.json").write_text(json.dumps({
            "step": steps[-1] + 1, "status": "paused" if paused else "done",
        }))
    m.main = main
    monkeypatch.setattr(sys, "argv", ["train_holdout.py"])
    monkeypatch.setattr(W, "load_backend", lambda: (m, lambda model, mode: calls.append((mode, model))))
    return calls


def test_normal_entry(setup, monkeypatch):
    out, rows, split = setup
    assert W.main(["--check"]) == 0
    assert not (out / "runs").exists()
    calls = recipe(rows, out, monkeypatch, [0, W.STEPS // 4 - 1, W.STEPS - 1])
    assert W.main([]) == 0
    held = set(split["holdout"])
    assert calls == [[r[-1] for r in rows if r[-1] not in held], ("original", "fixture"), ("hybrid", "fixture")]
    with pytest.raises(ValueError, match="terminal"):
        W.main(["--resume"])


def test_altered_split(setup):
    out, _, split = setup
    split["tune"][0], split["calibration_holdout"][0] = split["calibration_holdout"][0], split["tune"][0]
    (out / "split.json").write_text(json.dumps(split))
    with pytest.raises(ValueError, match="amended"):
        W.main([])
    assert not (out / "runs").exists()


@pytest.mark.parametrize("steps,loss,per", [
    ([W.STEPS // 4 - 1], 1., 0.2001),
    (range(100), float("nan"), 0.1),
])
def test_broken_run_is_terminal(setup, monkeypatch, steps, loss, per):
    out, rows, _ = setup
    recipe(rows, out, monkeypatch, steps, loss, per)
    with pytest.raises(W.BrokenRun):
        W.main([])
    with pytest.raises(ValueError, match="terminal"):
        W.main([])


def test_cumulative_cap_before_backend(setup):
    out, _, _ = setup
    signature = hashlib.sha256((out / "split.json").read_bytes()).hexdigest()
    with sqlite3.connect(out / "training-clock.sqlite") as db:
        db.execute("CREATE TABLE launches(start REAL, seconds REAL, split TEXT, outcome TEXT)")
        db.executemany("INSERT INTO launches VALUES(1, ?, ?, 'paused')", [(W.CAP / 2, signature)] * 2)
    with pytest.raises(ValueError, match="not run .cap"):
        W.main([])
    assert not (out / "runs").exists()


def test_loss_streak_survives_checkpoint_resume(setup, monkeypatch):
    out, rows, _ = setup
    recipe(rows, out, monkeypatch, range(99), loss=float("nan"), paused=True)
    assert W.main([]) == 0
    recipe(rows, out, monkeypatch, [99], loss=float("nan"), resume=True)
    with pytest.raises(W.BrokenRun, match="100 consecutive"):
        W.main(["--resume"])
    with sqlite3.connect(out / "training-clock.sqlite") as db:
        assert list(db.execute("SELECT outcome FROM launches ORDER BY rowid")) == [("paused",), ("broken",)]


def trainer_entry(out, rows, monkeypatch, events, pause=False):
    """Load the original main with generated data, scalar model/optimizer state and JSON checkpoint I/O."""
    from types import ModuleType

    torch = ModuleType("torch")
    torch.nn = ModuleType("torch.nn")
    torch.nn.functional = ModuleType("torch.nn.functional")
    for mod in (torch, torch.nn, torch.nn.functional):
        monkeypatch.setitem(sys.modules, mod.__name__, mod)
    torch.float32 = "float32"
    torch.get_default_dtype = lambda: torch.float32
    torch.cuda = SimpleNamespace(is_available=lambda: True)
    torch.version = SimpleNamespace(hip="generated")
    torch.backends = SimpleNamespace(cudnn=SimpleNamespace(enabled=False))
    torch.no_grad = lambda: lambda f: f
    torch.set_num_threads = torch.manual_seed = lambda n: None
    torch.nn.utils = SimpleNamespace(clip_grad_norm_=lambda *args: None)
    torch.save = lambda obj, path: path.write_text(json.dumps(obj))
    torch.load = lambda stream, **kwargs: json.load(stream)
    run = out / "runs" / W.RUN
    weights, optimizer = {"weight": 0}, {"momentum": 0}

    def restore(target, saved):
        events.append(saved)
        target.update(saved)

    def step():
        optimizer["momentum"] += 1
        weights["weight"] += optimizer["momentum"]
        events.append("step")
        if pause:
            (run / "pause").touch()
    opt = SimpleNamespace(param_groups=[], zero_grad=lambda: None, step=step,
                          state_dict=optimizer.copy, load_state_dict=lambda saved: restore(optimizer, saved))
    torch.optim = SimpleNamespace(AdamW=lambda *a, **kw: opt)
    model = SimpleNamespace(parameters=lambda: [], state_dict=weights.copy,
                            load_state_dict=lambda saved: restore(weights, saved))
    model.to = lambda device: model
    config = {"runs": {}, "train": dict(total_steps=2, batch=64, seed=0, sampler="bucket", eval_fraction=0.5,
              random_cut_bins=0, lr_max=0.005, adam_eps=1e-8, grad_clip=1, log_every=10, warmup_steps=5,
              report_fractions=[], checkpoint_minutes=5)}
    def load(part, limit=None):
        if part != "train":
            return []
        indices = {s: i for i, s in enumerate(t.sessions())}
        return [(indices[r[-1].split("|")[0]], np.empty((50, 0)), [], r[-1]) for r in rows]
    t = SimpleNamespace(CONFIG=config, set_threads=lambda n: None, below_normal_priority=lambda: None,
                        sessions=lambda: json.loads((t.DERIVED / "sessions.json").read_text()),
                        model_config=lambda n: SimpleNamespace(to_dict=lambda: {}), load_part=load)
    monkeypatch.setitem(sys.modules, "t15", t)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setattr(sys, "argv", ["train_holdout.py"])
    from fidetype.utils import power
    monkeypatch.setattr(power, "set_keep_awake", lambda enabled: None)
    script = W.HERE.parent / "2026-11-15-m4-13-long-train" / "train.py"
    spec = importlib.util.spec_from_file_location("generated_holdout_trainer", script)
    trainer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(trainer)
    trainer.build_torch_model = lambda cfg: model
    trainer.patch_model = lambda model: 0
    trainer.param_groups = lambda model: []
    trainer.bucket_batch = lambda *args: ([], None)
    trainer.micro_chunks = lambda batch: []
    trainer.evaluate = lambda *args: {"loss": 0, "per": 0.1}
    monkeypatch.setattr(W, "STEPS", 2)
    monkeypatch.setattr(W, "load_backend", lambda: (trainer, lambda model, mode: None))


@pytest.mark.parametrize("substitute", [None, "foreign run", "other split", "modified weights", "best"])
def test_trainer_resume(setup, monkeypatch, substitute):
    out, rows, _ = setup
    run = out / "runs" / W.RUN
    latest = run / "latest.pt"
    events = []
    trainer_entry(out, rows, monkeypatch, events, pause=True)
    assert W.main([]) == 0
    assert events == ["step"]
    (run / "pause").unlink()
    checkpoint = json.loads(latest.read_bytes())
    assert checkpoint["holdout_run"] == W.RUN
    assert checkpoint["split_sha256"] == hashlib.sha256((out / "split.json").read_bytes()).hexdigest()
    events.clear()
    trainer_entry(out, rows, monkeypatch, events)
    if substitute is None:
        with sqlite3.connect(out / "training-clock.sqlite") as db:
            db.execute("UPDATE launches SET start=1 WHERE outcome='paused'")
        assert W.main(["--resume"]) == 0
        assert events == [{"weight": 1}, {"momentum": 1}, "step"]
        assert json.loads(latest.read_bytes())["state"]["step"] == 2
        return
    if substitute == "best":
        latest.write_bytes((run / "best.pt").read_bytes())
    else:
        field = {"foreign run": "holdout_run", "other split": "split_sha256", "modified weights": "model"}[substitute]
        checkpoint[field] = "foreign"
        latest.write_text(json.dumps(checkpoint))
    with pytest.raises(ValueError, match="not bound"):
        W.main(["--resume"])
    assert events == []


def _holdout_leg(out, registered, leg):
    # Only fixture paths and population counts cross the process boundary.
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(W.H, "DERIVED_ROOT", out.parent)
        mp.setattr(W, "REGISTERED", registered)
        parts = W.H.load_parts(out.parent / "m4-01-02-lookahead", names=("train",))
        rows = [(key,) for key, _, _ in parts["train"]]
        events = []
        trainer_entry(out, rows, mp, events, pause=leg == "pause")
        if leg == "resume":
            sys.argv.append("--resume")
        assert W.main() == 0
        expected = {"pause": ["step"], "resume": [{"weight": 1}, {"momentum": 1}, "step"],
                    "control": ["step", "step"]}
        assert events == expected[leg]


def test_holdout_resumes_in_a_fresh_process(tmp_path, monkeypatch):
    for name, value in (("HIP_VISIBLE_DEVICES", "-1"), ("CUDA_VISIBLE_DEVICES", "-1"), ("OMP_NUM_THREADS", "1")):
        monkeypatch.setenv(name, value)

    def launch(out, leg):
        child = multiprocessing.get_context("spawn").Process(target=_holdout_leg, args=(out, W.REGISTERED, leg))
        child.start()
        child.join(60)
        if child.is_alive():
            child.kill()
            child.join()
            pytest.fail(f"{leg} child timed out")
        assert child.exitcode == 0, leg

    control, _, _ = generated_setup(tmp_path / "control", monkeypatch, "fixture")
    launch(control, "control")
    out, _, _ = generated_setup(tmp_path / "interrupted", monkeypatch, "fixture")
    launch(out, "pause")
    run = out / "runs" / W.RUN
    paused = json.loads((run / "status.json").read_bytes())
    assert (paused["status"], paused["step"]) == ("paused", 1)
    partial = json.loads((run / "latest.pt").read_bytes())
    assert (partial["state"]["step"], partial["model"], partial["opt"]) == (1, {"weight": 1}, {"momentum": 1})
    (run / "pause").unlink()
    launch(out, "resume")

    def result(directory):
        run = directory / "runs" / W.RUN
        status = json.loads((run / "status.json").read_bytes())
        assert (status["status"], status["step"]) == ("done", 2)
        steps = [json.loads(line)["step"] for line in (run / "metrics.jsonl").read_text().splitlines()]
        assert steps == [1, 2]
        latest = json.loads((run / "latest.pt").read_bytes())
        del latest["state"]["train_sec"]  # Wall time differs between runs.
        assert (latest["model"], latest["opt"]) == ({"weight": 3}, {"momentum": 2})
        return latest

    assert result(out) == result(control)
    with sqlite3.connect(out / "training-clock.sqlite") as db:
        assert db.execute("SELECT outcome FROM launches ORDER BY rowid").fetchall() == [("paused",), ("done",)]


@pytest.mark.skipif(sys.platform != "win32", reason="requires Windows file sharing")
def test_resume_publishes_both_checkpoints_after_readers_release(setup, monkeypatch, capsys):
    from fidetype.utils import atomic

    out, rows, _ = setup
    run = out / "runs" / W.RUN
    events = []
    trainer_entry(out, rows, monkeypatch, events, pause=True)
    assert W.main([]) == 0
    (run / "pause").unlink()
    events.clear()
    trainer_entry(out, rows, monkeypatch, events)
    trainer, _ = W.load_backend()
    trainer.evaluate = lambda *args: {"loss": 0, "per": 0.05}  # replaces best as well as latest

    with ExitStack() as stack:
        readers = {p: stack.enter_context(p.open("rb")) for p in (run / "latest.pt", run / "best.pt")}
        old = {p: p.read_bytes() for p in readers}

        def release_reader(delay):
            # The actual Windows rename failed. Release just the target now being retried.
            target, = [p for p, reader in readers.items() if not reader.closed and p.with_suffix(".tmp").exists()]
            assert delay > 0 and readers[target].read() == old[target]
            readers[target].close()

        monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=atomic.time.monotonic, sleep=release_reader))
        assert W.main(["--resume"]) == 0
        assert all(reader.closed for reader in readers.values())

    assert events == [{"weight": 1}, {"momentum": 1}, "step"]
    assert json.loads((run / "latest.pt").read_bytes())["state"]["step"] == 2
    assert json.loads((run / "best.pt").read_bytes())["val_per"] == {"0": 0.05}
    retries = capsys.readouterr().err.splitlines()
    for p in readers:
        assert any(str(p) + ": retry 1 " in line for line in retries)


def test_resume_binds_day_layer_order(tmp_path, monkeypatch):
    out, rows, _ = generated_setup(tmp_path, monkeypatch, "day-b", "day-a")
    events = []
    trainer_entry(out, rows, monkeypatch, events, pause=True)
    assert W.main([]) == 0 and events == ["step"]
    run = out / "runs" / W.RUN
    (run / "pause").unlink()
    latest = run / "latest.pt"
    previous = latest.read_bytes()
    order = json.loads(previous)["sessions"]
    assert order == ["day-b", "day-a"]
    source = out.parent / "m4-01-02-lookahead" / "sessions.json"
    source.write_text(json.dumps(order[::-1]))
    events.clear()
    trainer_entry(out, rows, monkeypatch, events)
    with pytest.raises(ValueError, match="session order"):
        W.main(["--resume"])
    assert events == [] and latest.read_bytes() == previous
    source.write_text(json.dumps(order))
    trainer_entry(out, rows, monkeypatch, events)
    assert W.main(["--resume"]) == 0
    assert events == [{"weight": 1}, {"momentum": 1}, "step"]
    assert json.loads(latest.read_bytes())["sessions"] == order


def test_same_run_name_from_an_independent_split(setup, tmp_path, monkeypatch):
    out, rows, _ = setup
    trainer_entry(out, rows, monkeypatch, [], pause=True)
    assert W.main([]) == 0
    run = out / "runs" / W.RUN
    (run / "pause").unlink()
    other, other_rows, _ = generated_setup(tmp_path / "other", monkeypatch, "second")
    trainer_entry(other, other_rows, monkeypatch, [], pause=True)
    assert W.main([]) == 0
    foreign = (other / "runs" / W.RUN / "latest.pt").read_bytes()
    latest = run / "latest.pt"
    assert json.loads(foreign)["split_sha256"] != json.loads(latest.read_bytes())["split_sha256"]
    latest.write_bytes(foreign)
    monkeypatch.setattr(W.H, "DERIVED_ROOT", out.parent)
    with pytest.raises(ValueError, match="not bound"):
        W.main(["--resume"])


@pytest.mark.parametrize("substitute", ["other split", "earlier step"])
def test_trainer_rejects_substitution_before_final_acceptance(setup, monkeypatch, substitute):
    out, rows, _ = setup
    run = out / "runs" / W.RUN
    latest = run / "latest.pt"
    trainer_entry(out, rows, monkeypatch, [], pause=True)
    assert W.main([]) == 0
    (run / "pause").unlink()
    early = latest.read_bytes()
    trainer_entry(out, rows, monkeypatch, [])
    train = W.train
    def substituted(*args):
        train(*args)
        if substitute == "earlier step":
            latest.write_bytes(early)
        else:
            ck = json.loads(latest.read_bytes())
            ck["split_sha256"] = "other"
            latest.write_text(json.dumps(ck))
    monkeypatch.setattr(W, "train", substituted)
    with pytest.raises(ValueError, match="not bound|final step"):
        W.main(["--resume"])
    with sqlite3.connect(out / "training-clock.sqlite") as db:
        assert db.execute("SELECT count(*) FROM launches WHERE outcome='done'").fetchone() == (0,)


@pytest.mark.parametrize("seconds,outcome", [(None, "active"), (3 * W.CAP, "interrupted")])
def test_unknown_interruption_holds_without_charging_downtime(setup, seconds, outcome):
    out, _, _ = setup
    signature = hashlib.sha256((out / "split.json").read_bytes()).hexdigest()
    with sqlite3.connect(out / "training-clock.sqlite") as db:
        db.execute("CREATE TABLE launches(start REAL, seconds REAL, split TEXT, outcome TEXT)")
        db.execute("INSERT INTO launches VALUES(1, ?, ?, ?)", (seconds, signature, outcome))
    with pytest.raises(ValueError, match="active GPU time is unknown"):
        W.main([])
    with sqlite3.connect(out / "training-clock.sqlite") as db:
        assert list(db.execute("SELECT seconds, outcome FROM launches")) == [(seconds, outcome)]


def test_watchdog_records_only_remaining_allocation(setup, monkeypatch):
    out, _, _ = setup
    signature = hashlib.sha256((out / "split.json").read_bytes()).hexdigest()
    ledger = out / "training-clock.sqlite"
    with sqlite3.connect(ledger) as db:
        db.execute("CREATE TABLE launches(start REAL, seconds REAL, split TEXT, outcome TEXT)")
        db.execute("INSERT INTO launches VALUES(1, ?, ?, 'paused')", (W.CAP - 7, signature))
        active = db.execute("INSERT INTO launches VALUES(2, NULL, ?, 'active')", (signature,)).lastrowid
    exits = []
    monkeypatch.setattr(W.os, "_exit", exits.append)
    W.capped_exit(ledger, active, 7)
    assert exits == [4]
    with sqlite3.connect(ledger) as db:
        assert db.execute("SELECT seconds, outcome FROM launches WHERE rowid=?", (active,)).fetchone() == (7, "cap")
    with pytest.raises(ValueError, match="not run .cap"):
        W.main(["--resume"])
