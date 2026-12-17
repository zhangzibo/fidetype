"""Generated queues and fake readings only. Never launch a job or use machine queue state."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


MODULE = Path(__file__).resolve().parents[1] / "tools" / "gpu_queue" / "gpu_queue.py"
_spec = importlib.util.spec_from_file_location("queue_output_guards", MODULE)
gq = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gq)


def job(name="example", **kwargs):
    return dict(id=name, approved=True, command=["never-run"], cwd="work", log="job.log", **kwargs)


def fixture_file(tmp_path, *jobs):
    path = tmp_path / "synthetic.json"
    path.write_text(json.dumps({"jobs": jobs, "resources": {"system_drive": str(tmp_path / "system")}}),
                    encoding="utf-8")
    return path


@pytest.mark.parametrize("key", ["dir", "pattern"])
@pytest.mark.parametrize("bad", ["  ", "x\0y"])
def test_enabled_pruning_requires_usable_fields(key, bad):
    prune = dict(enabled=True, dir=".", pattern="ckpt_*.pt", keep_last=3)
    prune[key] = bad
    errors = gq.validate_queue({"jobs": [job(output_dir="out", pause_file="pause", prune=prune)]})
    assert any(f"prune.{key}" in error for error in errors)


class Probe:
    def __init__(self):
        self.free = {}
        self.calls = []

    def disk_free_gb(self, path):
        self.calls.append(path)
        return self.free.get(path, 500.)

    def ram_gb(self):
        return 24., 32.


def test_validation_and_status_warn_for_all_approved_jobs_only(tmp_path, capsys):
    full = dict(output_dir="out", pause_file="out/pause")
    prune = dict(enabled=True, dry_run=True, dir=".", pattern="ckpt_*.pt")
    jobs = [dict(job("waiting"), approved=False), job("incomplete"),
            job("defaults", **full, prune=prune), job("complete", **full, prune=dict(prune, keep_last=2)),
            job("disabled", **full, prune={"enabled": False})]
    path = fixture_file(tmp_path, *jobs)
    assert gq.main(["--queue", str(path), "validate"]) == 0
    out, warnings = capsys.readouterr()
    assert out.strip() == "ok"
    assert "waiting" not in warnings and "job complete " not in warnings
    assert "incomplete missing guard declarations: output_dir, pause_file, prune" in warnings
    assert "defaults missing guard declarations: prune.keep_last" in warnings
    assert "disabled missing guard declarations: prune" in warnings
    runner = gq.Runner(path, tmp_path / "state", tmp_path, probe=Probe())
    assert runner.status(as_json=True) == 0
    out, err = capsys.readouterr()
    assert err == warnings
    assert json.loads(out)["next"]["action"] == "wait"
    assert not (tmp_path / "state").exists()


@pytest.mark.parametrize("name", ["p19-09-gaddy-f1g", "p2-67-plan-b-resume-01"])
def test_nonrotating_exceptions_still_require_paths(name, capsys):
    gq.warn_missing_guards({"jobs": [job(name, output_dir="out", pause_file="cancel")]})
    assert not capsys.readouterr().err
    gq.warn_missing_guards({"jobs": [job(name)]})
    assert capsys.readouterr().err.endswith("output_dir, pause_file\n")


@pytest.mark.parametrize("bad", [None, False, "cache", [], [None], [42], ["ok", "  "], ["a\0b"]])
def test_invalid_output_dirs(bad):
    assert any("output_dirs" in e for e in gq.validate_queue({"jobs": [job(output_dirs=bad)]}))


def test_disk_guards_through_saved_supervisor_spec(tmp_path, monkeypatch):
    probe = Probe()
    cwd = tmp_path / "work"
    cwd.mkdir()
    primary, cache, extra, system = cwd / "out", cwd / "cache", tmp_path / "extra", tmp_path / "system"
    j = job(output_dir="out", output_dirs=["cache", str(extra), "out", "cache"], pause_file="out/pause",
            prune=dict(enabled=True, dry_run=True, dir=".", pattern="ckpt_*.pt", keep_last=3))
    runner = gq.Runner(fixture_file(tmp_path, j), tmp_path / "state", tmp_path, probe=probe)
    for path in (primary, cache, extra, system):
        for value in (None, 0.):
            probe.free = {path: value}
            probe.calls.clear()
            action, _, reason = runner.next_action()
            assert action == "wait" and "start checks failed" in reason
            assert probe.calls == [primary, cache, extra, system]
            if path != system:
                assert str(path) in reason

    probe.free = dict.fromkeys([primary, cache, extra], 150.)
    probe.free[system] = 100.
    assert runner.next_action()[0] == "start"
    monkeypatch.setattr(gq, "hidden_popen", lambda *a, **kw: SimpleNamespace(pid=123))
    monkeypatch.setattr(gq, "proc_identity", lambda pid: 42)
    monkeypatch.setattr(runner, "register_viewer", lambda *a: None)
    monkeypatch.setattr(gq, "rotate", lambda *a: None)
    runner.start(j)
    primary.mkdir()  # the generated job's pause-file directory
    run = Path(runner.state["current"]["run_dir"])
    spec = gq.read_json(run / "job.json")
    assert spec["output_dir"] == str(primary)
    assert spec["pause_file"] == str(primary / "pause")
    assert spec["prune"] == j["prune"]
    assert set(spec["output_dirs"]) >= {str(cache), str(extra)}
    probe.free = {primary: 75., cache: None, extra: 75., system: 50.}
    assert gq.watch_once(run, spec, probe, {}) == []  # preserve unreadable watch policy
    assert not (primary / "pause").exists()
    probe.free.update({cache: 74., extra: 1.})
    probe.calls.clear()
    runner.watch_current()
    assert probe.calls == [primary, cache, extra, system]
    report = gq.read_json(run / "watchdog.json")
    assert report["out_disk_free_gb"] == 75. and report["system_disk_free_gb"] == 50.
    assert report["output_free_gb"] == {str(primary): 75., str(cache): 74., str(extra): 1.}
    assert len(report["low"]) == 2
    assert all(str(path) in (primary / "pause").read_text() for path in (cache, extra))
    runner.watch_current()
    actions = (runner.state_dir / "actions.log").read_text().splitlines()
    assert sum(json.loads(line)["action"] == "watchdog_pause" for line in actions) == 1


def test_supervisor_pauses_for_last_extra_disk_alone(tmp_path):
    probe = Probe()
    pause = tmp_path / "pause"
    extra = tmp_path / "export"
    spec = dict(id="fake", state_dir=str(tmp_path), pause_file=str(pause),
                output_dir=str(tmp_path), output_dirs=[str(tmp_path / "cache"), str(extra)],
                resources={"system_drive": str(tmp_path / "system")})
    probe.free[extra] = 74.99
    waits = iter([False, True])
    gq.watchdog_loop(tmp_path, spec, SimpleNamespace(wait=lambda seconds: next(waits)), probe)
    assert str(extra) in pause.read_text(encoding="utf-8")
    assert len(gq.read_json(tmp_path / "watchdog.json")["low"]) == 1


def test_legacy_fallback_and_additional_disk(tmp_path):
    j = job(done_marker="old/DONE", output_dirs=["cache"])
    probe = Probe()
    runner = gq.Runner(fixture_file(tmp_path, j), tmp_path / "state", tmp_path, probe=probe)
    primary = tmp_path / "work" / "old"
    assert runner.pause_file(j) == primary / "pause"
    probe.free[primary] = 0
    assert runner.next_action()[0] == "wait"
    assert tmp_path / "work" / "cache" in probe.calls
