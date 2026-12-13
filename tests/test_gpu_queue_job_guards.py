"""Check the production queue's checkpoint guards and bounded comparison settings without running jobs."""

from __future__ import annotations

import importlib.util
import json
import os
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("gpu_queue_jg", ROOT / "tools" / "gpu_queue" / "gpu_queue.py")
gq = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gq)

QUEUE = json.loads((ROOT / "tools" / "gpu_queue" / "queue.json").read_text(encoding="utf-8"))
JOBS = {j["id"]: j for j in QUEUE["jobs"]}
RESUME_COMPARISON = "p2-67-plan-b-resume-01"
GADDY_JOB = "p19-09-gaddy-f1g"
CONFIG_OF = {
    "p15-62": "experiments/2026-12-08-willett-stable-head/config.json",
    "p15-70-emg-seeds": "experiments/2026-11-28-f3-emg-vs-scratch-seeds/config.json",
    "f3-same-user": "experiments/2026-11-28-f3-same-user-pretraining/config.json",
    "p15-cg-commit-guard": "experiments/2026-11-29-commit-guard-safety/config.json",
    "p15-cg2": "experiments/2026-12-04-commit-guard-v2/config.json",
    "p19-05-multi-person": "experiments/2026-12-11-multi-person-decoder/config.json",
}


def norm(p: str) -> str:
    return os.path.normcase(os.path.normpath(os.path.expanduser(p.replace("\\", "/"))))


def test_every_job_is_covered():
    assert set(JOBS) == set(CONFIG_OF) | {RESUME_COMPARISON, GADDY_JOB}


def test_gaddy_job_uses_its_own_markers_without_pruning():
    job = JOBS[GADDY_JOB]
    output = "~/bci-data/derived/2026-12-11-gaddy-emg-path/gpu-f1g"
    assert job["output_dir"] == output
    for key, name in (("pause_file", "pause"), ("pid_file", "run.pid"),
                      ("done_marker", "DONE"), ("fail_marker", "FAILED")):
        assert job[key] == f"{output}/{name}"
    assert not job.get("prune", {}).get("enabled")


def test_resume_comparison_has_one_bounded_attempt():
    j = JOBS[RESUME_COMPARISON]
    assert j["mode"] == "foreground" and j["timeout_s"] == 600
    assert j["auto_restart"] is False
    assert not j.get("prune", {}).get("enabled")
    assert {"done_marker", "fail_marker", "pid_file"}.isdisjoint(j)
    output = f"~/bci-data/derived/{RESUME_COMPARISON}"
    assert j["output_dir"] == output
    assert j["command"][-2:] == ["--out", output]
    assert j["pause_file"] == f"~/bci-data/derived/gpu-queue/logs/{RESUME_COMPARISON}.cancel"
    assert "tools/gpu_queue/queue.json" in j["gate_files"]


@pytest.mark.parametrize("jid", sorted(CONFIG_OF))
def test_job_declares_output_dir_pause_file_and_dry_run_prune(jid, tmp_path, monkeypatch):
    # Use a different home so a machine-specific queue path cannot pass for a portable one.
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    j = JOBS[jid]
    out = json.loads((ROOT / CONFIG_OF[jid]).read_text(encoding="utf-8"))["out"]
    if out.startswith("<bci-data>/"):
        out = str(Path.home() / "bci-data" / out.removeprefix("<bci-data>/"))
    assert norm(j["output_dir"]) == norm(out)
    assert norm(j["pause_file"]) == norm(out + "/pause")
    for key, name in (("pid_file", "run.pid"), ("done_marker", "DONE"), ("fail_marker", "FAILED")):
        assert norm(j[key]) == norm(out + "/" + name), key
    pr = j["prune"]
    assert gq.prune_errors(pr) == []
    assert pr["enabled"] is True and pr["dry_run"] is True


def test_safety_job_approval_is_documented():
    # The safety run may be approved only with the owner's decision (D-04, 2026-12-03)
    # and a passed independent re-review, both recorded in the amendment.
    if JOBS["p15-cg-commit-guard"]["approved"] is not True:
        return
    root = Path(__file__).resolve().parents[1]
    am = (root / "experiments/2026-11-29-commit-guard-safety/amendment-2.md").read_text(encoding="utf-8")
    assert "### 6g. Re-review 2026-12-03 and approval" in am
    assert "D-04" in am


def _old(p: Path) -> None:
    t = time.time() - 7200
    os.utime(p, (t, t))


def test_f3_layout_gives_an_empty_dry_run(tmp_path):
    # f3s.train_loop: one latest.pt per run folder (s1/<run>/, s2/<run>/, pretrain-<arm>/) plus final.pt
    for sub in ("s1/E-lr0.001-b12-s0", "s2/E-b12-s0", "s2/R-b12-s1", "pretrain-I"):
        d = tmp_path / sub
        d.mkdir(parents=True)
        for name in ("latest.pt", "final.pt"):
            (d / name).write_bytes(b"x")
            _old(d / name)
    for jid in ("p15-70-emg-seeds", "f3-same-user"):
        plan = gq.prune_apply(JOBS[jid]["prune"], tmp_path)
        assert plan["error"] is None and plan["delete"] == [] and plan["deleted"] == []


@pytest.mark.parametrize("jid", ["p15-cg-commit-guard", "p15-cg2"])
def test_cg_layout_gives_an_empty_dry_run(tmp_path, jid):
    # Both commit-guard runners write ckpt-NNN directories with state.pt inside.
    for i in range(5):
        d = tmp_path / f"ckpt-{i:03d}"
        d.mkdir()
        (d / "state.pt").write_bytes(b"x")
        _old(d)
    plan = gq.prune_apply(JOBS[jid]["prune"], tmp_path)
    assert plan["error"] is None and plan["delete"] == [] and plan["deleted"] == []
