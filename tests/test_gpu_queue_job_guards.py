"""Per-job guard settings in the repo GPU queue file (P2-38, gap 324): every job declares output_dir, pause_file and a
prune block; output_dir is the job's own output folder (its config.json "out"); the pause file is the one the job's
runner watches; pruning stays a dry run and finds nothing to delete in the checkpoint layout that each runner writes.
CPU only; no job runs."""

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
CONFIG_OF = {
    "p15-70-emg-seeds": "experiments/2026-11-28-f3-emg-vs-scratch-seeds/config.json",
    "f3-same-user": "experiments/2026-11-28-f3-same-user-pretraining/config.json",
    "p15-cg-commit-guard": "experiments/2026-11-29-commit-guard-safety/config.json",
}


def norm(p: str) -> str:
    return os.path.normcase(os.path.normpath(p.replace("\\", "/")))


def test_every_job_is_covered():
    assert set(JOBS) == set(CONFIG_OF)


@pytest.mark.parametrize("jid", sorted(CONFIG_OF))
def test_job_declares_output_dir_pause_file_and_dry_run_prune(jid):
    j = JOBS[jid]
    out = json.loads((ROOT / CONFIG_OF[jid]).read_text(encoding="utf-8"))["out"]
    assert norm(j["output_dir"]) == norm(out)
    assert norm(j["pause_file"]) == norm(out + "/pause")
    for key in ("pid_file", "done_marker", "fail_marker"):
        assert norm(str(Path(j[key]).parent)) == norm(out), key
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


def test_cg_layout_gives_an_empty_dry_run(tmp_path):
    # cg.py CGRun.checkpoint: ckpt-NNN folders (state.pt inside) per run folder, older ones removed by cg.py itself
    for i in range(5):
        d = tmp_path / f"ckpt-{i:03d}"
        d.mkdir()
        (d / "state.pt").write_bytes(b"x")
        _old(d)
    plan = gq.prune_apply(JOBS["p15-cg-commit-guard"]["prune"], tmp_path)
    assert plan["error"] is None and plan["delete"] == [] and plan["deleted"] == []
