"""Generated paired replay through the same application sink used for public inputs."""
import importlib.util
from pathlib import Path


def test_generated_replay_counts_and_paired_intervals():
    path = Path(__file__).resolve().parents[1] / "tools/benchmark/paired_guard_replay.py"
    spec = importlib.util.spec_from_file_location("paired_replay", path)
    replay = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(replay)
    assert not replay.wrong_delivery("Hello!", "hello", True)
    assert not replay.wrong_delivery("HELLO", "hello again", False)
    assert replay.wrong_delivery("hello", "hello again", True)
    rows, decode, guard, source = replay.generated_inputs()
    report = replay.measure(rows, decode, guard, source, draws=40)
    metrics = report["metrics"]
    assert report["source"] == "generated smoke"
    assert report["trials"] == len(rows) and report["sessions"] == len(set(r[0].split("|")[0] for r in rows))
    assert replay.inventory_digest(rows[::-1]) != report["input_sha256"]
    assert metrics["unguarded_commits_per_uniform_trial"]["value"] == 1
    assert metrics["guarded_commits_per_uniform_trial"]["value"] == 0
    wrong = sum(decode(x)[0]["text"].split() != ref.split() for _, x, ref, _ in rows)
    assert metrics["unguarded_wrong_per_trial"]["value"] == wrong / len(rows)
    for arm in ("unguarded", "guarded"):
        assert 0 < metrics[arm+"_replay_p50_ms"]["value"] <= metrics[arm+"_replay_p95_ms"]["value"]
    for name in ("paired_overhead_p50_ms", "paired_overhead_p95_ms"):
        assert len(metrics[name]["ci"]) == 2 and metrics[name]["ci"][0] <= metrics[name]["ci"][1]
