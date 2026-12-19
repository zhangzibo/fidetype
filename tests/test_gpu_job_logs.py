"""Static queue inventory and generated log checks. No launcher or experiment imports."""

import json
import re
import runpy
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "tools/gpu_queue"
DOC = (QUEUE / "job-logs.md").read_text(encoding="utf-8")
CONFIG = json.loads((QUEUE / "queue.json").read_text(encoding="utf-8"))
JOBS = {job["id"]: job for job in CONFIG["jobs"]}


def entry(key):
    return ROOT / JOBS[key]["command"][2]


def config(key, filename="config.json"):
    return json.loads((entry(key).parent / filename).read_text(encoding="utf-8"))


def row(key):
    return next(line for line in DOC.splitlines() if line.startswith(f"| `{key}` |"))


def test_inventory_covers_every_command_including_disabled_entries():
    ids = re.findall(r"^\| `([a-z0-9-]+)` \|", DOC, re.M)
    assert sorted(ids) == sorted(job["id"] for job in CONFIG["jobs"])
    for key, job in JOBS.items():
        assert f"| {job['mode']} |" in row(key)
        assert job["log"] == f"~/bci-data/derived/gpu-queue/logs/{key}.log"
        script = entry(key)
        source = script.read_text(encoding="utf-8")
        for link in re.findall(r"\]\(([^)]+)\)", row(key)):
            target = (QUEUE / link).resolve()
            assert target.is_file() and target.parent == script.parent
        if job["mode"] == "detached":
            assert '"launcher.log", "a"' in source
            assert '"run.out", "ab"' in source and "stderr=subprocess.STDOUT" in source
        else:
            assert "run.out" not in source and "launcher.log" not in source


def test_progress_schedules():
    shared = ROOT / "experiments/2026-11-25-f3-small-data-falcon/f3s.py"
    source = shared.read_text(encoding="utf-8")
    assert 'self.out / "run.log", "a"' in source
    assert "if step % 100 == 0 or step == end:" in source
    key = "p15-70-emg-seeds"
    b = config(key)
    base = config(key, b["base_config"])
    assert b["caps"] == {"core_hours": 6, "total_hours": 11}
    rules = entry(key).with_name("emg_seeds_rules.py").read_text(encoding="utf-8")
    assert 'SEEDS = {"F": list(range(40, 52)), "O": list(range(40, 48))}' in rules
    slots = sum(1 + (j is not None) * base["rules"]["c2_extra"] for _, j in b["planb"]["slot_order"])
    steps = base["target"]["steps"][str(b["planb"]["budget"])]
    lines = (12 + 8) * slots * (1 + base["stability"]["max_reseeds"]) * ((steps + 99) // 100)
    assert lines == 4320 and f"**{lines}**" in row(key)

    key = "f3-same-user"
    a = config(key)
    assert a["caps"] == {"track_F_hours": 8, "total_hours": 20}
    rules = entry(key).with_name("same_user_rules.py").read_text(encoding="utf-8")
    assert 'BUDGETS = {"F": (3, 12), "O": (3, 12, 24)}' in rules
    stage = a["stage2"]
    slots = len(stage["normal_arms"]) + len(stage["deranged_arms"]) * (1 + a["rules"]["c2_extra"])
    per_seed = sum((a["target"]["steps"][k] + 99) // 100 for k in ("3", "12", "3", "12", "24"))
    lines = len(a["pretrain"]["order"]) * ((a["pretrain"]["steps"] + 99) // 100)
    lines += len(stage["seeds"]) * per_seed * slots * (1 + a["stability"]["max_reseeds"])
    assert lines == 7060 and f"**{lines}**" in row(key)
    assert lines * 1024 < 7 * 1024**2
    assert lines * 14 * 1024 < 100 * 1024**2


def test_replay_sessions_and_recovery_files():
    e2 = ROOT / "experiments/2026-11-23-e2-self-teaching-t15"
    sessions = json.loads((e2 / "config.json").read_text(encoding="utf-8"))["sessions"]["replay"]
    assert sessions == list(range(9, 45))
    key = "p15-cg-commit-guard"
    first = config(key)
    assert first["gpu_cap_hours"] == 30
    assert len(first["runs"]) * len(sessions) == 360 and "**360**" in row(key)
    key = "p15-cg2"
    second = config(key)
    assert second["arms_per_seed"] == ["F", "FB", "harm", "HX0", "HX", "HT"]
    assert second["branch"]["after"] == "S26" and second["gpu_cap_hours"] == 15
    seeds = len(second["seeds"])
    assert seeds * second["harm"]["max_attempts"] == 6
    count = seeds * (2 * len(sessions) + 3 * sum(s > 26 for s in sessions))
    assert count == 252 and "**252**" in row(key)
    for job, script in (("p15-cg-commit-guard", "cg.py"), ("p15-cg2", "cg2.py")):
        source = entry(job).with_name(script).read_text(encoding="utf-8")
        assert 'E.Log(out / "run.log")' in source
        assert '"ledger.jsonl"' in source and "E.save_items(" in source


def test_other_jobs_and_foreground_exceptions():
    key = "p19-09-gaddy-f1g"
    gaddy = config(key, "config-gpu.json")
    assert gaddy["budget"]["cap_hours"] == 5.5
    assert gaddy["train"]["epochs"] == 50 and "**50**" in row(key)
    source = entry(key).with_name("gpu_frontend.py").read_text(encoding="utf-8")
    assert 'self.out / "metrics.jsonl"' in source and 'json.loads(l)["epoch"] <= epoch' in source
    key = "p19-05-multi-person"
    core = config(key)
    assert core["cap_core_h"] == 10
    assert 2 + len(core["seeds"]) * (3 * len(core["ks"]) + 1) + 3 == 31 and "**31**" in row(key)
    # One retry at most, counted across restarts (49d3c013 persists broken_count).
    assert 'for attempt in range(progress["broken_count"], 2)' in entry(key).with_name("mpd.py").read_text(encoding="utf-8")
    key = "p2-67-plan-b-resume-01"
    probe = entry(key).with_name("check_resume.py").read_text(encoding="utf-8")
    assert "STEPS = 4" in probe and "fixture.f3s.slot_run(" in probe
    for name in ("control-a", "control-b", "interrupted"):
        assert f'"{name}"' in probe and f"{name}/run.log" in row(key)
    assert config("p15-62")["cap_hours"] == 45
    stable = entry("p15-62").read_text(encoding="utf-8")
    assert '"progress.json"' in stable and '"run.log"' not in stable


def test_synthetic_capture_rotation_leaves_worker_files_intact(tmp_path):
    policy = CONFIG["resources"]
    assert (policy["log_max_mb"], policy["log_backups"], policy["max_auto_restarts"]) == (100, 5, 1)
    rotate = runpy.run_path(str(QUEUE / "gpu_queue.py"))["rotate"]
    capture = tmp_path / "queue.log"
    outputs = tmp_path / "fake worker"
    outputs.mkdir()
    files = ("run.log", "run.out", "launcher.log", "metrics.jsonl", "ledger.jsonl")
    for name in files:
        (outputs / name).write_bytes(b"preserve\n" * 10)
    capture.write_bytes(b"x" * 99)
    assert not rotate(capture, 100, 5)
    for i in range(6):
        capture.write_bytes(bytes([i]) * 100)
        assert rotate(capture, 100, 5)
    assert sorted(p.read_bytes()[0] for p in tmp_path.glob("queue.log.*")) == [1, 2, 3, 4, 5]
    for name in files:
        assert (outputs / name).read_bytes() == b"preserve\n" * 10
