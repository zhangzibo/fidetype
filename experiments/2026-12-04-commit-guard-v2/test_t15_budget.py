"""Synthetic T15 admission, clock and harm-fit recovery tests (seconds are advanced explicitly)."""

import os
import multiprocessing
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_t15_inputs import cg2, inputs  # noqa: E402, F401
import synthetic as S  # noqa: E402

E = cg2.E


class ScratchClock:
    def __init__(self, out):
        self.path = out / "gpu_clock.json"
        self.seconds = E.read_json(self.path)["seconds"] if self.path.exists() else 0

    def hours(self):
        return self.seconds / 3600

    def save(self):
        E.save_json({"seconds": self.seconds}, self.path)


@pytest.mark.parametrize("device", [None, "cpu", "cuda:0", "mps"])
def test_production_refuses_unavailable_device_before_clock_or_inputs(inputs, monkeypatch, device):
    cfg, out = inputs
    cfg["frozen"]["sha256"] = dict(cg2.CG["frozen"]["sha256"])
    monkeypatch.setattr(cg2.torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(E, "Clock", lambda path: pytest.fail("started the GPU clock"))
    monkeypatch.setattr(cg2, "check_frozen_hashes", lambda cfg: pytest.fail("opened production inputs"))
    args = ["all", "--threads", "1", "--out", str(out)]
    if device:
        args += ["--device", device]
    assert cg2.main(args) == cg2.REFUSED
    assert not any((out / name).exists() for name in ("gpu_clock.json", "admissions", "DONE", "FAILED", "FAULT"))


def test_visible_device_index_checked_without_initializing_gpu(inputs, monkeypatch):
    cfg, _ = inputs
    monkeypatch.setattr(cg2.torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(cg2.torch.cuda, "device_count", lambda: 1)
    cg2.require_job_device(SimpleNamespace(cfg=cfg, dev="cuda:0"))
    with pytest.raises(cg2.BudgetError):
        cg2.require_job_device(SimpleNamespace(cfg=cfg, dev="cuda:1"))
    assert not cg2.torch.cuda.is_initialized()


def test_clock_heartbeat_during_work_and_no_charge_while_stopped(tmp_path, monkeypatch):
    raw = ScratchClock(tmp_path)
    saved = threading.Event()
    save = raw.save

    def observe():
        save()
        if raw.seconds == 19:
            saved.set()

    monkeypatch.setattr(raw, "save", observe)
    monkeypatch.setattr(cg2.JobClock, "interval_seconds", 0.01)
    with cg2.JobClock(raw):
        raw.seconds = 19
        assert saved.wait(5)
        assert ScratchClock(tmp_path).seconds == 19
    raw.seconds = 9999
    assert ScratchClock(tmp_path).seconds == 19


def interrupted_clock_writer(out):
    raw = ScratchClock(out)
    raw.seconds = 53989
    ctx = SimpleNamespace(out=out, cfg={"gpu_cap_hours": 15})
    with cg2.JobClock(raw) as clock:
        cg2.admit(ctx, clock, "F-U1-s2")
        raw.seconds = 54004
        os._exit(17)


def test_unclean_clock_cannot_admit_new_work_near_cap(tmp_path):
    child = multiprocessing.get_context("spawn").Process(target=interrupted_clock_writer, args=(tmp_path,))
    child.start()
    child.join(45)
    if child.is_alive():
        child.terminate()
        child.join()
    assert child.exitcode == 17
    ctx = SimpleNamespace(out=tmp_path, cfg={"gpu_cap_hours": 15})
    raw = ScratchClock(tmp_path)
    assert raw.seconds == 53989
    with cg2.JobClock(raw) as clock:
        cg2.admit(ctx, clock, "F-U1-s2")
        raw.seconds += 1
        with pytest.raises(cg2.BudgetError, match="cannot establish time below the cap"):
            cg2.admit(ctx, clock, "FB-U1-s2")
    # A subsequent clean pause cannot erase earlier uncertainty. It also cannot turn it into measured time.
    with cg2.JobClock(ScratchClock(tmp_path)) as clock:
        assert clock.hours() * 3600 == 53990
        with pytest.raises(cg2.BudgetError):
            cg2.admit(ctx, clock, "FB-U1-s2")
    assert not (tmp_path / "admissions" / "FB-U1-s2.json").exists()


def test_clean_pause_near_cap_does_not_charge_downtime(tmp_path):
    ctx = SimpleNamespace(out=tmp_path, cfg={"gpu_cap_hours": 15})
    raw = ScratchClock(tmp_path)
    raw.seconds = 53989
    with cg2.JobClock(raw) as clock:
        cg2.admit(ctx, clock, "F-U1-s2")
    state = E.read_json(clock.state_path)
    state["sampled_at"] -= 86400
    E.save_json(state, clock.state_path)
    with cg2.JobClock(ScratchClock(tmp_path)) as resumed:
        assert resumed.uncertain_seconds == 0
        assert cg2.admit(ctx, resumed, "FB-U1-s2") == 53989 / 3600


def test_checkpointed_run_finishes_across_cap_then_next_run_is_denied(tmp_path, monkeypatch):
    ctx = S.make_ctx(tmp_path, {"gpu_cap_hours": 1.0, "sessions": {"replay": [9, 10]}})
    clock = ScratchClock(tmp_path)
    clock.seconds = 3599
    actual_session = cg2.Run2.session
    seen = []

    def session(run, spec):
        seen.append((run.name, spec.name()))
        clock.seconds += 10
        return actual_session(run, spec)

    monkeypatch.setattr(cg2.Run2, "session", session)
    replace = cg2.os.replace

    def power_loss(source, dest):
        replace(source, dest)
        if Path(dest).name == "LATEST":
            raise SystemExit("interrupted after checkpoint publication")

    with monkeypatch.context() as patch:
        patch.setattr(cg2.os, "replace", power_loss)
        with pytest.raises(SystemExit):
            cg2.stage_job(ctx, clock, S.GRID, speed=E.Speed())
    clock = ScratchClock(tmp_path)
    assert clock.seconds == 3609
    assert cg2.run_job(ctx, clock, None, S.GRID, speed=E.Speed()) == cg2.DONE_OK
    summary = E.read_json(tmp_path / "summary.json")
    assert summary["status"] == "cap" and summary["runs_done"] == ["F-U1-s2"]
    assert seen == [("F-U1-s2", "S09"), ("F-U1-s2", "S10")]
    assert not (tmp_path / "admissions" / "FB-U1-s2.json").exists()


@pytest.mark.parametrize("interrupt", [False, True])
def test_latest_reader_contention_and_resume(tmp_path, monkeypatch, interrupt):
    ctx = S.make_ctx(tmp_path)
    out = tmp_path / "run"
    latest = out / "LATEST"
    settings = cg2.fit_settings(ctx.cfg, S.GRID)

    def new_run():
        return cg2.Run2(ctx, "F", "U1", 2, settings, [E.SessionSpec(9), E.SessionSpec(10)], out)

    with pytest.raises(E.Paused):
        new_run().run(stop_after=1)
    previous = latest.read_bytes()
    assert previous == b"ckpt-001"
    retries = []
    with latest.open("rb") as reader, monkeypatch.context() as patch:
        if os.name != "nt":
            # POSIX permits replacing an open file. Inject the same sharing failure there.
            replace = os.replace

            def replace_while_open(src, dst):
                if Path(dst) == latest and not reader.closed:
                    raise PermissionError("target is open")
                return replace(src, dst)

            patch.setattr(os, "replace", replace_while_open)

        log = ctx.log

        def release_on_retry(message):
            log(message)
            if "LATEST: retry " in message:
                retries.append(message)
                assert reader.read() == previous
                assert (out / "ckpt-001" / "state.pt").is_file()
                reader.close()
                if interrupt:
                    raise KeyboardInterrupt

        patch.setattr(ctx, "log", release_on_retry)
        if interrupt:
            with pytest.raises(KeyboardInterrupt):
                new_run().run()
        else:
            new_run().run()

    assert len(retries) == 1
    if interrupt:
        assert latest.read_bytes() == previous
        prior = new_run()
        assert prior.resume() and prior.done == ["S09"]
        new_run().run()
    assert latest.read_bytes() == b"ckpt-002"
    restored = new_run()
    assert restored.resume() and restored.done == ["S09", "S10"]
    assert not (out / "ckpt-001").exists()


def test_admission_before_first_checkpoint(tmp_path):
    ctx = SimpleNamespace(out=tmp_path, cfg={"gpu_cap_hours": 1})
    clock = ScratchClock(tmp_path)
    clock.seconds = 3599
    start = cg2.admit(ctx, clock, "F-U1-s2")
    clock.seconds = 3600
    clock.save()
    resumed = ScratchClock(tmp_path)
    assert cg2.admit(ctx, resumed, "F-U1-s2") == start
    with pytest.raises(E.CapReached):
        cg2.admit(ctx, resumed, "harm-s2")


@pytest.fixture
def harm(tmp_path, monkeypatch):
    cfg = cg2.merged_config()
    cfg["gpu_cap_hours"] = 1
    clock = ScratchClock(tmp_path)
    clock.seconds = 3599
    champ = E.Version("champion", {}, frozenset(), 26)
    ctx = SimpleNamespace(cfg=cfg, out=tmp_path, log=lambda msg: None, cmu={}, lps=lambda v, items: [],
                          store=SimpleNamespace(items=lambda si: []), load_guard=lambda: None)
    monkeypatch.setattr(cg2, "verified_branch", lambda ctx, seed: ("digest", {"live": champ, "pool": []}))
    monkeypatch.setattr(cg2, "harm_training_data", lambda *args: ([], set(), {}))
    monkeypatch.setattr(cg2, "make_loop", lambda *args: None)
    monkeypatch.setattr(E, "with_day", lambda v, *args: v)
    calls = []

    def word_set(*args):
        calls.append("word set")
        clock.seconds += 10
        return {"ok": True, "W": [], "sigma": {}, "counts": {}}

    def fit(start, data, day, mode, steps, lr, seeds, stop):
        calls.append((seeds[0], steps))
        clock.seconds += 100
        return {}, False, 0.5

    def precheck(*args):
        n = sum(isinstance(c, tuple) for c in calls)
        wrong = {1: 5, 2: 40, 3: 15}[n]
        return {"h": wrong / 100, "passed": n == 3, "harm_hc_wrong": wrong, "harm_hc": 100,
                "champion_hc_wrong": 0, "champion_hc": 100}

    monkeypatch.setattr(cg2, "stage_word_set", word_set)
    monkeypatch.setattr(cg2, "precheck", precheck)
    ctx.fit = fit
    return ctx, clock, calls


@pytest.mark.skipif(os.name != "nt", reason="requires Windows file sharing semantics")
def test_harm_checkpoint_retries_reader_without_repeating_fit(harm, monkeypatch, capsys):
    from fidetype.utils import atomic

    ctx, clock, calls = harm
    hdir = ctx.out / "harm"
    hdir.mkdir()
    journal = hdir / "harm.json"
    model = hdir / "harm-s2.pt"
    E.save_json({"seeds": {}, "attempt_journal_version": 1}, journal)
    original_journal = journal.read_bytes()
    model.write_bytes(b"previous generated model")
    messages = []
    monkeypatch.setattr(ctx, "log", messages.append)
    with journal.open("rb") as journal_reader, model.open("rb") as model_reader:
        readers = iter([(journal_reader, original_journal), (model_reader, b"previous generated model")])

        def release_next_reader(delay):
            reader, expected = next(readers)
            assert delay > 0 and reader.read() == expected
            reader.close()

        monkeypatch.setattr(atomic, "time", SimpleNamespace(monotonic=atomic.time.monotonic, sleep=release_next_reader))
        result = cg2.stage_harm(ctx, clock, 2)

    assert "harm.json: retry 1 " in capsys.readouterr().err
    assert any("harm-s2.pt: retry 1 " in msg for msg in messages)
    assert result["chosen"]["sha256"] == cg2.sha256_file(model)
    assert model.read_bytes() == (hdir / "attempt-s2-3.pt").read_bytes()
    assert E.read_json(journal)["seeds"]["s2"] == result
    assert cg2.stage_harm(ctx, clock, 2) == result
    assert calls == ["word set", (201, 1100), (202, 2200), (203, 1560)]


@pytest.mark.parametrize("interrupt", ["between_attempts", "during_precheck", "before_candidate_rename"])
def test_harm_resume_keeps_seed_schedule_and_first_passing_candidate(harm, monkeypatch, interrupt):
    ctx, clock, calls = harm
    replace = cg2.os.replace
    precheck = cg2.precheck

    def after_attempt(msg):
        if interrupt == "between_attempts" and "attempt 2:" in msg:
            raise SystemExit

    def during_precheck(*args):
        if interrupt == "during_precheck" and (203, 1560) in calls:
            raise SystemExit
        return precheck(*args)

    def before_rename(source, dest):
        if interrupt == "before_candidate_rename" and Path(dest).name == "attempt-s2-3.pt":
            raise SystemExit
        replace(source, dest)

    with monkeypatch.context() as patch:
        patch.setattr(ctx, "log", after_attempt)
        patch.setattr(cg2, "precheck", during_precheck)
        patch.setattr(cg2.os, "replace", before_rename)
        with pytest.raises(SystemExit):
            cg2.stage_harm(ctx, clock, 2)
    resumed = ScratchClock(ctx.out)
    assert resumed.seconds == (3809 if interrupt == "between_attempts" else 3909)
    # The synthetic fit advances this same timer after restart.
    clock.seconds = resumed.seconds
    result = cg2.stage_harm(ctx, clock, 2)
    assert result["status"] == "ok" and result["chosen"]["attempt"] == 3
    assert calls == ["word set", (201, 1100), (202, 2200), (203, 1560)]
    assert [a["fit_seed"] for a in result["attempts"]] == [201, 202, 203]
    assert result["seconds"] == 310
    chosen = result["chosen"]
    assert cg2.sha256_file(ctx.out / "harm" / chosen["path_name"]) == chosen["sha256"]
    assert cg2.stage_harm(ctx, clock, 2) == result
    with pytest.raises(E.CapReached):
        cg2.stage_harm(ctx, clock, 3)


def test_harm_fit_timing_is_kept_on_cached_reentry(harm, monkeypatch):
    monkeypatch.syspath_prepend(str(cg2.E2_DIR))
    from test_e2 import MC, _data, _tiny

    ctx, clock, _ = harm
    ctx.cfg["harm"] = dict(ctx.cfg["harm"], first_steps=2, max_attempts=1)
    model, _, version = _tiny()
    data = _data(1)
    ctx.fit = lambda start, rows, day, mode, steps, lr, seed, stop: E.fit(
        model, version, data, 1, mode, steps, lr, 1, seed, "cpu", MC["layers"], stop)
    monkeypatch.setattr(cg2, "precheck", lambda *args: {"h": 0.15, "passed": True})
    result = cg2.stage_harm(ctx, clock, 2)
    assert result["status"] == "ok" and cg2.stage_harm(ctx, clock, 2) == result
    path, = (ctx.out / "fit-timing" / "harm").glob("*.json")
    rec = E.read_json(path)
    assert rec["seed"] == [201] and rec["requested_steps"] == rec["timed_steps"] == 2
    assert rec["s_per_step_median"] > 0 and rec["status"] == "done"


def test_interruption_inside_fit_keeps_reservation_without_inventing_outcome(harm):
    ctx, clock, calls = harm

    def killed(*args):
        calls.append("interrupted fit")
        raise SystemExit

    ctx.fit = killed
    with pytest.raises(SystemExit):
        cg2.stage_harm(ctx, clock, 2)
    for _ in range(2):
        with pytest.raises(cg2.BudgetError, match="attempt 1 was reserved"):
            cg2.stage_harm(ctx, ScratchClock(ctx.out), 2)
    assert calls == ["word set", "interrupted fit"]
    progress = E.read_json(ctx.out / "harm" / "harm.json")["seeds"]["s2"]
    assert progress["active"]["fit_seed"] == 201 and progress["attempts"] == [] and progress["status"] == "running"


def test_broken_fits_exhaust_exactly_three_slots(harm):
    ctx, clock, calls = harm

    def broken(start, data, day, mode, steps, lr, seeds, stop):
        calls.append((seeds[0], steps))
        return {}, True, float("nan")

    ctx.fit = broken
    result = cg2.stage_harm(ctx, clock, 2)
    assert result["status"] == "HV-pre" and result["chosen"] is None
    assert calls == ["word set", (201, 1100), (202, 1100), (203, 1100)]
    assert all(a["broken"] and not a["passed"] and a["h"] is None for a in result["attempts"])


@pytest.mark.parametrize("seconds", [3500, 3700])
def test_legacy_writer_without_durable_attempt_counts(harm, seconds):
    ctx, clock, calls = harm
    # Exactly the fb03d90 writer's on-disk state from word-set completion until the final pre-check.
    # It is identical before fit 201 and after two complete fits during fit 203.
    journal = ctx.out / "harm" / "harm.json"
    ws = cg2.encode_word_set(cg2.stage_word_set(ctx, None), ctx.cmu)
    E.save_json({"seeds": {}, "word_set": ws}, journal)
    original = journal.read_bytes()
    clock.seconds = seconds
    with pytest.raises(cg2.BudgetError, match="legacy harm record"):
        cg2.stage_harm(ctx, clock, 2)
    assert calls == ["word set"] and journal.read_bytes() == original
    assert not (ctx.out / "admissions" / "harm-s2.json").exists()


def test_current_writer_reuses_word_set_for_new_seed(harm):
    ctx, clock, calls = harm
    ctx.cfg["gpu_cap_hours"] = 10
    ctx.fit = lambda *args: ({}, True, 0.0)
    for seed in (2, 3):
        result = cg2.stage_harm(ctx, clock, seed)
        assert [a["fit_seed"] for a in result["attempts"]] == [100 * seed + i for i in (1, 2, 3)]
    assert calls == ["word set"]


def test_watchdog_pause_inside_fit_is_prompt_and_keeps_slot(harm):
    ctx, clock, calls = harm
    stopped = []

    def fit(start, data, day, mode, steps, lr, seeds, stop):
        calls.append(seeds[0])
        for step in range(steps):
            if step == 1:
                (ctx.out / "pause").touch()
            if step % 25 == 0 and stop():
                stopped.append(step)
                raise E.Paused()
        pytest.fail("fit did not honor the pause request")

    ctx.fit = fit
    with pytest.raises(E.Paused):
        cg2.stage_harm(ctx, clock, 2)
    assert stopped == [25]
    (ctx.out / "pause").unlink()
    with pytest.raises(cg2.BudgetError, match="reserved"):
        cg2.stage_harm(ctx, clock, 2)
    assert calls == ["word set", 201]
