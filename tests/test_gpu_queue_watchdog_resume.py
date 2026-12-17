"""Fake cooperative jobs, generated state and CPU probes only."""

import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import pytest


HERE = Path(__file__).resolve().parents[1] / "tools" / "gpu_queue"
resume = SimpleNamespace(**runpy.run_path(str(HERE / "watchdog_resume.py")))
queue = SimpleNamespace(**runpy.run_path(str(HERE / "gpu_queue.py")))


class Probe:
    output = system = 200
    ram = (20, 64)

    def disk_free_gb(self, path):
        return self.output if path.name == "output" else self.system

    def ram_gb(self):
        return self.ram


@pytest.fixture
def case(tmp_path):
    out = tmp_path / "output"
    out.mkdir()
    marker = out / "pause"
    run = tmp_path / "attempt"
    run.mkdir()
    job = {"id": "fake", "approved": True, "command": ["fake", "--resume"],
           "log": "fake.log", "output_dir": str(out), "pause_file": str(marker),
           "done_marker": "done", "fail_marker": "failed"}
    runner = queue.Runner.__new__(queue.Runner)
    runner.repo = tmp_path
    runner.state_dir = tmp_path / "state"
    runner.queue = {"jobs": [job]}
    runner.res = dict(queue.DEFAULT_RESOURCES, system_drive=str(tmp_path / "system"))
    runner.probe = Probe()
    runner.say = lambda text: None
    runner.busy = lambda: None
    runner.state = runner.load_state()
    runner.jstate("fake").update(status="paused", last_exit=3, attempts=1)
    job[resume.KEY] = 2
    spec = {"id": "fake", "pause_file": str(marker), "resources": runner.res}
    resume.prepare(spec, job)
    return runner, job, run, spec, marker


def pause(case):
    runner, job, run, spec, marker = case
    resume.write_pause(run, spec, "watchdog: low disk\n")
    resume.arm(runner.jstate(job["id"]), run, "process")
    return runner, job, marker


def actions(runner):
    return [json.loads(row)["action"] for row in (runner.state_dir / "actions.log").read_text().splitlines()]


@pytest.mark.parametrize("invalid", [True, 1, 0, -1, "2", 2.0, None])
def test_explicit_policy(case, invalid):
    _, job, _, _, _ = case
    assert resume.policy_error(dict(job, watchdog_resume_checks=invalid))
    assert resume.policy_error(dict(job, timeout_s=1))
    assert resume.policy_error(dict(job, pause_file=None))
    assert resume.policy_error(dict(job, output_dir=None))
    assert resume.policy_error(job) is None


def test_legacy_and_operator_pause(case):
    runner, job, run, spec, marker = case
    job.pop(resume.KEY)
    spec.pop(resume.STATE)
    resume.prepare(spec, job)
    resume.write_pause(run, spec, "legacy\n")
    assert marker.read_text() == "legacy\n"
    assert not (run / resume.RECEIPT).exists()
    job[resume.KEY] = 2
    resume.prepare(spec, job)
    marker.write_text("operator")
    with pytest.raises(FileExistsError):
        resume.write_pause(run, spec, "low")
    resume.arm(runner.jstate("fake"), run, "process")
    assert not resume.advance(runner, job)
    assert marker.read_text() == "operator"


@pytest.mark.parametrize(("field", "low"), [
    ("output", 149), ("system", 99), ("ram", (15, 64)), ("ram", (7, 16)),
    ("ram", None), ("output", None), ("system", float("nan")), ("ram", (20, float("inf"))),
])
def test_sustained_start_checks_and_checkpoint(case, field, low):
    runner, job, marker = pause(case)
    checkpoint = marker.with_name("checkpoint")
    checkpoint.write_text("17")
    assert not resume.advance(runner, job)
    setattr(runner.probe, field, low)
    assert not resume.advance(runner, job)
    runner.probe = Probe()
    assert not resume.advance(runner, job)
    assert marker.exists()
    runner.state = runner.load_state()
    assert resume.advance(runner, job)
    assert not marker.exists()
    assert runner.load_state()["jobs"]["fake"]["status"] == "paused"
    assert actions(runner) == ["watchdog_recovery_check"] * 4 + ["watchdog_resume_request", "watchdog_requeued"]
    assert "REQUEUE" in (runner.state_dir / "status.log").read_text()
    action, selected, _ = runner.next_action()
    assert action == "start" and selected["command"] == ["fake", "--resume"]
    assert int(checkpoint.read_text()) == 17
    assert not resume.advance(runner, job)


@pytest.mark.parametrize("change", [
    "operator", "copy", "stop", "done", "failed", "policy", "command", "approval", "receipt", "missing",
])
def test_refuse_changed_pause_or_policy(case, change):
    runner, job, marker = pause(case)
    assert not resume.advance(runner, job)
    if change == "operator":
        marker.write_text("manual pause")
    elif change == "copy":
        other = marker.with_name("copy")
        other.write_bytes(marker.read_bytes())
        other.replace(marker)
    elif change == "stop":
        marker.with_name("stop").touch()
    elif change in ("done", "failed"):
        (runner.repo / change).touch()
    elif change == "policy":
        job.pop(resume.KEY)
    elif change == "command":
        job["command"].append("--fresh")
    elif change == "approval":
        job["approved"] = False
    elif change == "receipt":
        (case[2] / resume.RECEIPT).write_text("{}")
    else:
        marker.unlink()
    assert not resume.advance(runner, job)
    assert marker.exists() == (change != "missing")
    assert runner.jstate("fake")["status"] == "paused"
    assert resume.STATE not in runner.jstate("fake")
    assert actions(runner)[-1] == "watchdog_resume_blocked"


def test_busy_and_concurrent_operator(case):
    runner, job, marker = pause(case)
    assert not resume.advance(runner, job)
    runner.busy = lambda: "busy"
    assert not resume.advance(runner, job)
    runner.busy = lambda: None
    assert not resume.advance(runner, job)
    log = runner.log

    def intervene(event, **kwargs):
        log(event, **kwargs)
        if event == "watchdog_resume_request":
            marker.write_text("operator")

    runner.log = intervene
    assert not resume.advance(runner, job)
    assert marker.read_text() == "operator"


def test_only_cooperative_exit_and_no_running_job(case):
    runner, job, marker = pause(case)
    js = runner.jstate("fake")
    runner.state["current"] = {"id": "fake"}
    assert not resume.advance(runner, job)
    assert js[resume.STATE]["checks"] == 0
    runner.state["current"] = None
    for status, code in [("cancelled", 3), ("paused", None), ("failed", 1), ("waiting_at_gate", 4)]:
        js.update(status=status, last_exit=code)
        resume.arm(js, case[2], "process")
        assert resume.STATE not in js
        assert not resume.advance(runner, job)
    assert marker.exists()


def test_secondary_output_disk_resets_counter(case):
    runner, job, _, spec, marker = case
    job["output_dirs"] = ["cache"]
    resume.prepare(spec, job)
    pause(case)
    assert not resume.advance(runner, job)
    runner.probe.disk_free_gb = lambda path: 149 if path.name == "cache" else 200
    assert not resume.advance(runner, job)
    assert runner.load_state()["jobs"]["fake"][resume.STATE]["checks"] == 0
    assert marker.exists()


def test_swap_at_final_removal(case, monkeypatch):
    runner, job, marker = pause(case)
    original = resume._remove

    def replace(path, receipt):
        other = marker.with_name("other")
        other.write_text("manual")
        other.replace(path)
        original(path, receipt)

    monkeypatch.setitem(resume.advance.__globals__, "_remove", replace)
    assert not resume.advance(runner, job)
    assert not resume.advance(runner, job)
    assert marker.read_text() == "manual"
    assert runner.load_state()["jobs"]["fake"]["status"] == "paused"


def test_different_attempt_cannot_claim_receipt(case):
    runner, job, marker = pause(case)
    stale = case[2] / resume.RECEIPT
    other = runner.repo / "different-attempt"
    other.mkdir()
    (other / resume.RECEIPT).write_bytes(stale.read_bytes())
    resume.arm(runner.jstate("fake"), other, "process")
    assert not resume.advance(runner, job)
    assert actions(runner) == ["watchdog_resume_blocked"]
    assert marker.exists()


def test_fake_checkpoint_continuation(case):
    runner, job, marker = pause(case)
    job_state = runner.jstate("fake")
    checkpoint = marker.with_name("step")
    checkpoint.write_text("41")
    executed = []

    def fake_start(selected):
        assert selected == job and selected["command"] == ["fake", "--resume"]
        assert not marker.exists()
        executed.append(int(checkpoint.read_text()) + 1)
        job_state["status"] = "running"

    runner.start = fake_start
    for _ in range(3):
        if resume.advance(runner, job):
            action, selected, _ = runner.next_action()
            assert action == "start"
            runner.start(selected)
    assert executed == [42]


def exited_attempt(case, source="process"):
    runner, job, run, spec, marker = case
    job["mode"] = "detached"
    resume.prepare(spec, job)
    resume.write_pause(run, spec, "low disk")
    (run / "exit.json").write_text(json.dumps({"source": source, "code": 3}))
    runner.state["current"] = {"id": "fake", "run_dir": str(run)}
    runner.jstate("fake").update(status="running", last_exit=None)
    runner.save()
    launches = []

    def start(selected):
        assert runner.load_state()["jobs"]["fake"]["status"] == "paused"
        assert not marker.exists()
        launches.append(selected["command"])
        runner.jstate("fake")["status"] = "running"
        runner.save()

    runner.start = start
    return runner, job, marker, launches


@pytest.mark.parametrize("source", ["process", "launcher", "launcher-no-pid", "none", None, "unknown"])
def test_tick_requires_worker_exit(case, source):
    runner, _, marker, launches = exited_attempt(case, source)
    assert runner.tick() == 0
    assert runner.status_of("fake") == "paused" and marker.exists()
    assert runner.tick(dry_run=True) == 0
    assert runner.tick() == 0
    if source == "process":
        assert launches == [["fake", "--resume"]]
    else:
        assert not launches and marker.exists()
        assert resume.STATE not in runner.jstate("fake")
        assert runner.status_of("fake") == "paused"


@pytest.mark.parametrize("last", [149, float("nan"), None])
def test_tick_failed_final_resource_check_needs_manual_recovery(case, last):
    runner, _, marker, launches = exited_attempt(case)
    samples = iter([200, 200, last])
    runner.probe.disk_free_gb = lambda p: next(samples) if p.name == "output" else 200
    runner.tick()
    runner.tick()
    assert not marker.exists()
    assert "watchdog_resume_blocked" in actions(runner)
    runner.probe = Probe()
    runner.tick()
    assert not launches
    assert runner.load_state()["jobs"]["fake"]["status"] == "paused"
    assert resume.STATE not in runner.jstate("fake")


def test_tick_late_operator_pause_survives_policy_removal(case):
    runner, job, marker, launches = exited_attempt(case)
    log = runner.log

    def intervene(event, **kwargs):
        log(event, **kwargs)
        if event == "watchdog_requeued":
            marker.write_text("operator")

    runner.log = intervene
    runner.tick()
    runner.tick()
    job.pop(resume.KEY)
    job["command"] = ["fake", "--fresh"]
    runner.tick()
    assert not launches and marker.read_text() == "operator"
    assert runner.load_state()["jobs"]["fake"]["status"] == "paused"
    assert resume.STATE not in runner.jstate("fake")
