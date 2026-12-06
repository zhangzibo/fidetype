"""Exercise the T15 all and summary commands against scratch inputs and output roots."""

import json
import multiprocessing
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_t15_inputs import cg2, inputs  # noqa: E402, F401 (shared masked CPU fixture)


def command(stage, out):
    return cg2.main([stage, "--out", str(out), "--device", "cpu", "--threads", "1"])


def summaries(out):
    return out / "summary.json", cg2.RESULTS / "results.json"


def historical_report(cfg, out, status="summary", reason="", hours=0):
    """Construct the pre-amendment aggregate for recovery tests from generated historical-format caches."""
    ctx = cg2.Ctx(cfg, out, "cpu", lambda message: None)
    published = {p.parent.name for p in (out / "runs").glob("*/result.json")}
    return cg2.E.jsonable(cg2.build_summary(ctx, status, hours, reason, "2026-12-05T12:00:00",
                                            published_runs=published))


def cache_run(out, seed, commits, arm="FB", identity=True):
    name = cg2.run_name(arm, "U1", seed)
    row = {"session": "S9", "items": 600, "commits": commits, "wrong": 0,
           "sens": {"block": [(None, False)], "c": []}}
    result = {"run": name, "arm": arm, "user": "U1", "seed": seed, "items": 600, "commits": commits, "wrong": 0,
              "true_rate": 0, "err_among_commits": 0, "right_words_per_item": commits / 600,
              "true_rate_cp_upper": cg2.cp_upper(0, 600), "err_among_commits_cp_upper": cg2.cp_upper(0, commits),
              "h_id": {"ledger_verify_ok": identity}, "h_id_pass": identity, "per_session": [row]}
    cg2.E.save_json(result, out / "runs" / name / "result.json")


def forbid_execution(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("a terminal run tried to start a clock or inspect frozen inputs")

    monkeypatch.setattr(cg2.E, "Clock", unexpected)
    monkeypatch.setattr(cg2, "check_frozen_hashes", unexpected)
    monkeypatch.setattr(cg2.Ctx, "ensure_model", unexpected)
    monkeypatch.setattr(cg2, "stage_job", unexpected)


def cache_completed_runs(out):
    for seed in (2, 3):
        for arm in ("F", "FB", "HX0"):
            cache_run(out, seed, 500, arm=arm)
    cg2.E.save_json({"seeds": {"s2": {"status": "HV-pre"}, "s3": {"status": "HV-pre"}}},
                    out / "harm" / "harm.json")


@pytest.mark.parametrize("status", ["fault", "futility", "cap", "done"])
def test_terminal_commands_preserve_original(inputs, monkeypatch, status):
    _, out = inputs
    why = "branch digest changed" if status == "fault" else "FB-U1-s2 has 299 commits < 300"

    def job(ctx, clock, grid, speed=None):
        if status == "cap":
            raise cg2.E.CapReached()
        cache_run(out, 2, 299 if status == "futility" else 500)
        if status == "futility":
            return status, why
        cache_run(out, 3, 500)
        if status == "fault":
            raise cg2.HashFault(why)
        cache_completed_runs(out)
        return None, ""

    monkeypatch.setattr(cg2.Ctx, "ensure_model", lambda ctx, path: None)
    monkeypatch.setattr(cg2, "stage_job", job)
    expected = cg2.DATA_STOP if status in ("fault", "futility") else cg2.DONE_OK
    assert command("all", out) == expected
    private, public = summaries(out)
    original = private.read_bytes()
    agg = json.loads(original)
    assert agg["status"] == status
    assert agg["core"]["label"] == {"fault": "X", "futility": "N", "done": "P", "cap": "N"}[status]
    if status in ("fault", "futility"):
        assert agg.get("fault", agg.get("stop_reason")) == why
    marker = out / ("FAULT" if status == "fault" else "DONE")
    marked = marker.read_bytes()
    forbid_execution(monkeypatch)
    # A terminal snapshot also survives loss of the mutable inputs to summary reconstruction.
    (out / "gpu_clock.json").write_text("partial", encoding="utf-8")
    for cached in (out / "runs").glob("*/result.json"):
        cached.write_text("partial", encoding="utf-8")
    private.unlink()
    public.unlink()
    assert command("summary", out) == cg2.DONE_OK
    assert command("all", out) == expected
    assert private.read_bytes() == public.read_bytes() == original
    assert marker.read_bytes() == marked


@pytest.mark.parametrize("stage", ["all", "summary"])
@pytest.mark.parametrize("missing", ["private", "public"])
def test_legacy_summary_without_marker(inputs, monkeypatch, stage, missing):
    cfg, out = inputs
    cg2.resolve(cfg["frozen"]["base_ckpt"]).unlink()
    assert command("all", out) == cg2.DATA_STOP
    private, public = summaries(out)
    original = private.read_bytes()
    (out / "FAULT").unlink()
    (out / "terminal.json").unlink()
    (private if missing == "private" else public).unlink()
    forbid_execution(monkeypatch)
    assert command(stage, out) == (cg2.DATA_STOP if stage == "all" else cg2.DONE_OK)
    assert json.loads(original)["fault"] in (out / "FAULT").read_text(encoding="utf-8")
    assert private.read_bytes() == public.read_bytes() == original


@pytest.mark.parametrize("failed_write", ["summary.json", "results.json", "DONE"])
@pytest.mark.parametrize("recovery", ["summary", "all"])
def test_interrupted_publication(inputs, monkeypatch, failed_write, recovery):
    _, out = inputs

    def futile(ctx, clock, grid, speed=None):
        cache_run(out, 2, 299, identity=False)
        return "futility", "FB-U1-s2 has 299 commits < 300"

    monkeypatch.setattr(cg2.Ctx, "ensure_model", lambda ctx, path: None)
    monkeypatch.setattr(cg2, "stage_job", futile)
    monkeypatch.setattr(cg2.E.Clock, "hours", lambda self: 1.25)
    replace = cg2.os.replace

    def interrupt(src, dest):
        if Path(dest).name == failed_write:
            raise KeyboardInterrupt
        replace(src, dest)

    with monkeypatch.context() as patch:
        patch.setattr(cg2.os, "replace", interrupt)
        with pytest.raises(KeyboardInterrupt):
            command("all", out)
    assert not (out / "DONE").exists()
    original = (out / "terminal.json").read_bytes()
    agg = json.loads(original)
    assert agg["status"] == "futility" and agg["core"]["label"] == "X" and agg["gpu_hours_wall"] == 1.25
    cache_run(out, 2, 299, identity=True)
    cg2.E.save_json({"seconds": 0}, out / "gpu_clock.json")
    forbid_execution(monkeypatch)
    assert command(recovery, out) == (cg2.DATA_STOP if recovery == "all" else cg2.DONE_OK)
    private, public = summaries(out)
    assert private.read_bytes() == public.read_bytes() == original
    assert (out / "DONE").exists()


@pytest.mark.parametrize("status", ["fault", "futility"])
def test_legacy_marker_after_provisional_summary(inputs, monkeypatch, status):
    _, out = inputs
    assert command("summary", out) == cg2.DONE_OK
    stamp = "2026-12-05T12:34:56"
    if status == "fault":
        (out / "FAULT").write_text(f"{stamp} digest changed", encoding="utf-8")
        cache_run(out, 2, 500)
        cache_run(out, 3, 500)
    else:
        (out / "DONE").write_text(f"{stamp} futility", encoding="utf-8")
        cache_run(out, 2, 350, arm="F")
        cache_run(out, 2, 299)
    forbid_execution(monkeypatch)
    assert command("all", out) == cg2.DATA_STOP
    assert command("summary", out) == cg2.DONE_OK
    private, public = summaries(out)
    agg = json.loads(private.read_bytes())
    assert private.read_bytes() == public.read_bytes()
    assert agg["stop"] == agg["status"] == status
    assert agg["gpu_hours_wall"] is None and "legacy marker" in agg["recovery_note"]
    if status == "fault":
        assert agg["core"]["label"] == "X" and agg["fault"] == "digest changed"
    else:
        assert agg["core"]["label"] == "N" and "futility" in agg["core"]["why"]
        assert agg["runs"]["FB-U1-s2"]["commits"] == 299


def test_interrupted_immediately_after_futile_fb(inputs, monkeypatch):
    _, out = inputs
    cache_run(out, 2, 350, arm="F")
    cache_run(out, 2, 299)
    forbid_execution(monkeypatch)
    assert command("summary", out) == cg2.DONE_OK
    assert command("all", out) == cg2.DATA_STOP
    agg = json.loads(summaries(out)[0].read_bytes())
    assert agg["stop"] == "futility"
    assert agg["stop_reason"] == "FB-U1-s2 has 299 commits < 300"


@pytest.mark.parametrize("conflict", ["different", "malformed", "markers", "reason"])
def test_conflict_preserves_existing_records(inputs, monkeypatch, conflict):
    cfg, out = inputs
    cg2.resolve(cfg["frozen"]["base_ckpt"]).unlink()
    assert command("all", out) == cg2.DATA_STOP
    private, public = summaries(out)
    if conflict == "different":
        changed = json.loads(public.read_bytes())
        changed["gpu_hours_wall"] += 1
        cg2.E.save_json(changed, public)
    elif conflict == "malformed":
        private.write_text("{", encoding="utf-8")
    elif conflict == "markers":
        (out / "DONE").write_text("2026-12-05T12:34:56", encoding="utf-8")
    else:
        (out / "FAULT").write_text("2026-12-05T12:34:56 different fault", encoding="utf-8")
    evidence = {p: p.read_bytes() for p in (private, public, out / "FAULT", out / "DONE") if p.exists()}
    forbid_execution(monkeypatch)
    for stage in ("summary", "all"):
        assert command(stage, out) == cg2.REFUSED
        assert all(path.read_bytes() == content for path, content in evidence.items())


@pytest.mark.parametrize("damage", ["minimal", "unsupported_pass", "unsupported_bound", "inventory", "harm_label"])
def test_invalid_legacy_result_cannot_publish_done(inputs, monkeypatch, damage):
    _, out = inputs
    cache_run(out, 2, 500)
    assert command("summary", out) == cg2.DONE_OK
    private, public = summaries(out)
    agg = json.loads(public.read_bytes())
    agg["stop"] = agg["status"] = "cap"
    if damage == "minimal":
        agg = {"status": "done", "stop": None, "core": {"label": "P"}, "runs": {}, "time": agg["time"]}
    elif damage == "unsupported_pass":
        agg["core"]["label"] = "P"
    elif damage == "unsupported_bound":
        agg["runs"]["FB-U1-s2"]["err_among_commits_cp_upper"] = 0
    elif damage == "inventory":
        agg["runs_done"] = []
    else:
        agg["harm"]["per_arm"]["HX"]["label"] = "HA"
    cg2.E.save_json(agg, public)
    private.unlink()
    original = public.read_bytes()
    forbid_execution(monkeypatch)
    for stage in ("summary", "all"):
        assert command(stage, out) == cg2.REFUSED
        assert public.read_bytes() == original
        assert not any((out / name).exists() for name in ("summary.json", "terminal.json", "DONE", "FAULT"))


@pytest.mark.parametrize("incoming", ["done", "different fault"])
def test_competing_terminal_publication(inputs, monkeypatch, incoming):
    _, out = inputs
    monkeypatch.setattr(cg2.Ctx, "ensure_model", lambda ctx, path: None)
    original = []

    def job(ctx, clock, grid, speed=None):
        # Simulate a publisher that predates the execution lock.
        cg2.stage_summary(ctx, cg2.RESULTS, "fault", "original fault", 1.25)
        original.append((out / "terminal.json").read_bytes())
        if incoming == "different fault":
            raise cg2.HashFault(incoming)
        return None, ""

    monkeypatch.setattr(cg2, "stage_job", job)
    assert command("all", out) == cg2.REFUSED
    private, public = summaries(out)
    assert private.read_bytes() == public.read_bytes() == original[0]
    assert json.loads(original[0])["core"]["label"] == "X"
    assert "ALL DONE" not in (out / "run.log").read_text(encoding="utf-8")
    assert (out / "FAULT").exists() and not (out / "DONE").exists()


def test_legacy_futility_marker_without_run_evidence(inputs, monkeypatch):
    _, out = inputs
    out.mkdir(parents=True)
    (out / "DONE").write_text("2026-12-05T12:34:56 futility", encoding="utf-8")
    forbid_execution(monkeypatch)
    for stage in ("all", "summary"):
        assert command(stage, out) == cg2.REFUSED
        assert not any(p.exists() for p in summaries(out))


def hold_live_job(cfg, out, repo, ready, release, crash):
    """Child process at the interval between writing FB's result and returning the stop."""
    from fidetype.utils import power

    def job(ctx, clock, grid, speed=None):
        cache_run(out, 2, 350, arm="F")
        cache_run(out, 2, 299)
        cg2.E.save_json({"seconds": 3600}, out / "gpu_clock.json")
        ready.set()
        assert release.wait(45)
        if crash:
            os._exit(17)  # No finally blocks or explicit lock release.
        return "futility", "FB-U1-s2 has 299 commits < 300"

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cg2, "merged_config", lambda: cfg)
        patch.setattr(cg2, "OUT", out)
        patch.setattr(cg2, "RESULTS", repo)
        patch.setattr(cg2, "code_committed", lambda files: (True, "scratch"))
        patch.setattr(cg2, "library_cap_committed", lambda: (True, "scratch"))
        patch.setattr(cg2.Ctx, "ensure_model", lambda ctx, path: None)
        patch.setattr(cg2, "stage_job", job)
        patch.setattr(cg2.E.Clock, "hours", lambda clock: 1.25)
        patch.setattr(power, "set_keep_awake", lambda active: None)
        raise SystemExit(command("all", out))


@pytest.mark.parametrize("crash", [False, True])
def test_interprocess_live_and_interrupted_futility(inputs, monkeypatch, crash):
    cfg, out = inputs
    mp = multiprocessing.get_context("spawn")
    ready, release = mp.Event(), mp.Event()
    child = mp.Process(target=hold_live_job, args=(cfg, out, cg2.RESULTS, ready, release, crash))
    child.start()
    try:
        assert ready.wait(45), f"runner did not reach FB (exit {child.exitcode})"
        forbid_execution(monkeypatch)
        for stage in ("summary", "all"):
            assert command(stage, out) == cg2.REFUSED
        assert not any(p.exists() for p in (*summaries(out), out / "terminal.json", out / "DONE"))
        assert json.loads((out / "gpu_clock.json").read_bytes()) == {"seconds": 3600}
    finally:
        release.set()
        child.join(45)
        if child.is_alive():
            child.terminate()
            child.join()
    assert child.exitcode == (17 if crash else cg2.DATA_STOP)
    assert command("summary", out) == cg2.DONE_OK
    assert command("all", out) == cg2.DATA_STOP
    original = (out / "terminal.json").read_bytes()
    assert all(p.read_bytes() == original for p in summaries(out))
    agg = json.loads(original)
    assert agg["status"] == "futility" and agg["core"]["label"] == "N"
    assert agg["gpu_hours_wall"] == (1.0 if crash else 1.25)
    assert ("recovery_note" in agg) == crash


@pytest.mark.parametrize("stage", ["all", "summary"])
def test_done_with_legacy_provisional_copies(inputs, monkeypatch, stage):
    _, out = inputs
    cache_completed_runs(out)
    cg2.E.save_json({"seconds": 4500}, out / "gpu_clock.json")
    assert command("summary", out) == cg2.DONE_OK
    private, public = summaries(out)
    provisional = json.loads(private.read_bytes())
    assert provisional["status"] == "summary" and provisional["core"]["label"] == "P"
    marker = out / "DONE"
    marker.write_text("2026-12-05T12:34:56", encoding="utf-8")
    (out / "gpu_clock.json").write_text("unavailable", encoding="utf-8")
    forbid_execution(monkeypatch)
    assert command(stage, out) == cg2.DONE_OK
    original = (out / "terminal.json").read_bytes()
    assert command("summary", out) == command("all", out) == cg2.DONE_OK
    assert private.read_bytes() == public.read_bytes() == original
    agg = json.loads(original)
    assert agg["status"] == "done" and agg["gpu_hours_wall"] == 1.25
    assert "original terminal wall time is unverified" in agg["recovery_note"]
    assert agg == dict(provisional, status="done", time=agg["time"], recovery_note=agg["recovery_note"])
    assert marker.read_text(encoding="utf-8") == "2026-12-05T12:34:56"


@pytest.mark.parametrize("damage", ["missing_run", "conflicting_copies", "changed_harm", "both_incomplete"])
def test_unverified_legacy_completion_is_refused(inputs, monkeypatch, damage):
    _, out = inputs
    cache_completed_runs(out)
    if damage == "both_incomplete":
        (out / "runs" / "HX0-U1-s3" / "result.json").unlink()
    assert command("summary", out) == cg2.DONE_OK
    private, public = summaries(out)
    if damage == "missing_run":
        (out / "runs" / "F-U1-s2" / "result.json").unlink()
    elif damage == "conflicting_copies":
        modified = json.loads(public.read_bytes())
        modified["gpu_hours_wall"] += 1
        cg2.E.save_json(modified, public)
    elif damage == "changed_harm":
        harm = out / "harm" / "harm.json"
        modified = json.loads(harm.read_bytes())
        modified["seeds"]["s3"]["why"] = "different reason"
        cg2.E.save_json(modified, harm)
    (out / "DONE").write_text("2026-12-05T12:34:56", encoding="utf-8")
    evidence = [p.read_bytes() for p in (private, public)]
    forbid_execution(monkeypatch)
    for stage in ("summary", "all"):
        assert command(stage, out) == cg2.REFUSED
        assert [p.read_bytes() for p in (private, public)] == evidence
        assert not (out / "terminal.json").exists()
