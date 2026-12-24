"""Generated local windows only. Run the CLI under a Python network and write denial."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().with_name("decoder.py")
sys.path.insert(0, str(SCRIPT.parents[2]))
from tools.on_device_learning import decoder as d  # noqa: E402


def offline(*args, data=b"", expected=0):
    audit = """
import os, runpy, sys
blocked = []
def deny(event, args):
    if (event.startswith('socket.') or event in ('subprocess.Popen', 'os.system', 'os.mkdir',
            'os.remove', 'os.rename') or
            event == 'open' and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)):
        blocked.append(event)
        raise PermissionError(event)
sys.addaudithook(deny)
try:
    runpy.run_path(sys.argv.pop(1), run_name='__main__')
finally:
    if blocked:
        raise RuntimeError(blocked)
"""
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", audit, str(SCRIPT), *args],
        input=data, capture_output=True, check=False, timeout=60,
    )
    assert result.returncode == expected and not result.stderr
    assert not any(word in result.stdout for word in (b"KeyA", b"KeyB", b"private-sentinel"))
    return json.loads(result.stdout)


@pytest.mark.parametrize("demo", ["accept", "refuse"])
def test_offline_demo(demo):
    result = offline("--demo", demo)
    assert result["input"] == "generated"
    assert result["status"] == "complete" and result["ledger_verified"]
    assert result["cpu_budget_s"] == 600 and result["initial_cpu_s"] <= 600
    assert all(0 <= s["adaptation_cpu_s"] <= 600 for s in result["sessions"])
    good = result["sessions"][0]
    assert good["promoted"] and good["better_only"] == d.CHECK
    assert good["candidate_null_commits"] == {"uniform": 0, "shuffled": 0}
    assert result["before"]["key_errors"] == 20
    if demo == "refuse":
        bad = result["sessions"][1]
        assert not bad["promoted"] and bad["comparison_refused"] and bad["worse_only"] == d.CHECK
        assert bad["active_gate_accepted"] and bad["active_threshold_feasible"]
        assert bad["active_null_commits"] == {"uniform": 0, "shuffled": 0}
        assert result["before"]["commits"] == 20
    live = result["after"]
    assert live["items"] == result["active_aci_observed"] == (40 if demo == "refuse" else 20)
    assert live["commits"] == live["items"] - 1 and live["wrong"] == live["key_errors"] == 0
    assert live["coverage"] == live["commits"] / live["items"]
    assert live["point_within_bound"] and not live["fewer_than_ten_commits"]


def test_stdin_wrong_commits_and_privacy():
    def payload():
        for row in d.example(False):
            if "held" in row:
                row = {**row, "held": [10]}
            if row.get("role") == "evaluate":
                if row["index"] == d.FIT + d.CHECK + 10:
                    break
                row["key"] = "KeyB" if row["key"] == "KeyA" else "KeyA"
            yield json.dumps(row).encode() + b"\n"

    result = offline("--stdin", data=b"".join(payload()))
    assert result["input"] == "stdin"
    live = result["after"]
    assert result["sessions"][0]["promoted"] and live["key_errors"] == live["items"] == 10
    assert live["commits"] == live["wrong"] == 1
    assert live["wrong_commit_rate"] == live["wrong"] / live["items"]
    assert not live["point_within_bound"] and live["precision"] == 0
    assert offline("--stdin", data=b'{"private-sentinel":1}\n', expected=2) == {"status": "incomplete"}


def test_fit_uses_only_prefix_and_gate_precedes_evaluation(monkeypatch):
    fitted = []
    decided = []
    fit = d.LdaKeyDecoder.fit
    finish = d.GuardedUpdateLoop.finish_update

    def capture(x, y):
        fitted.append((x.copy(), y.copy()))
        return fit(x, y)

    def observe(loop):
        result = finish(loop)
        if loop.ledger is not None:
            decided.append((result.accepted, result.version, result.active_version))
        return result

    monkeypatch.setattr(d.LdaKeyDecoder, "fit", staticmethod(capture))
    monkeypatch.setattr(d.GuardedUpdateLoop, "finish_update", observe)

    def source():
        samples = []
        labels = []
        for row in d.example(True):
            if row.get("role") in ("base", "fit"):
                samples.append(d.features(np.array(row["window"])))
                labels.append(d.KEY_VOCAB.index(row["key"]))
            elif row.get("role") == "check" and row["index"] == d.FIT:
                assert len(fitted) == row["session"] + 1
                np.testing.assert_array_equal(np.vstack([x for x, _ in fitted]), samples)
                np.testing.assert_array_equal(np.concatenate([y for _, y in fitted]), labels)
            elif row.get("role") == "evaluate":
                assert len(decided) == (1 if row["session"] == 1 else 3)
            yield row

    d.replay(source())
    assert len(fitted) == 3
    first, rejected, fallback = decided
    assert first[0] and first[1] == first[2]
    assert not rejected[0] and rejected[1] != rejected[2] == first[1]
    assert fallback == (True, first[1], first[1])


def test_shuffled_control_can_refuse_even_a_better_decoder():
    # A single impulse preserves strong temporal contrast under a frame permutation.
    def impulses():
        for row in d.example(False):
            if "window" in row:
                channel = int(row["key"] == "KeyA") ^ int(row["session"] == 0)
                window = np.zeros((d.FRAMES, 2), dtype=int)
                window[0, channel] = 10000 + row["index"] * 2 + row["session"]
                window[0, 1 - channel] = 10 + row["index"] % 4
                row["window"] = window.tolist()
            yield row

    result = d.replay(impulses())
    proposal = result["sessions"][0]
    assert proposal["better_only"] == d.CHECK and not proposal["comparison_refused"]
    assert proposal["candidate_null_commits"]["shuffled"] > int(d.FIT * d.ALPHA)
    assert not proposal["promoted"] and not proposal["active_threshold_feasible"]
    assert result["after"]["commits"] == 0 and result["active_aci_certificate"] is None


def test_no_evidence_no_commits():
    def weak():
        for row in d.example(False):
            if row.get("role") == "evaluate":
                row["window"] = np.random.default_rng(row["index"]).permutation(row["window"]).tolist()
            yield row

    after = d.replay(weak())["after"]
    assert after["coverage"] == 0 and after["precision"] is None and after["fewer_than_ten_commits"]


@pytest.mark.parametrize("fault", ["unit", "overlap", "window", "role", "key", "source", "nan", "bool", "shape"])
def test_invalid_input(fault):
    rows = d.example(False)
    header, first, second = next(rows), next(rows), next(rows)
    if fault == "unit":
        second["unit"] = first["unit"]
    elif fault == "overlap":
        second["start"] -= 1
    elif fault == "window":
        second["window"] = first["window"]
    elif fault == "role":
        second["role"] = "fit"
    elif fault == "key":
        second["key"] = "private-sentinel"
    elif fault == "source":
        second["label_source"] = "correction"
    elif fault == "shape":
        second["window"][0].pop()
    else:
        second["window"][0][0] = True if fault == "bool" else float("nan")
    reader = d.Reader([header, first, second])
    reader.item(0, 0, "base")
    with pytest.raises(ValueError):
        reader.item(0, 1, "base")


def test_shortened_suffix_rejected():
    def truncated():
        rows = d.example(False)
        header = next(rows)
        yield header
        header["held"][0] = 1
        for row in rows:
            yield row
            if row["role"] == "evaluate":
                break

    with pytest.raises(StopIteration):
        d.replay(truncated())


def test_budget_stops_before_evaluation(monkeypatch):
    times = iter([0.0, 1.0, 2.0, d.BUDGET + 3.0])
    monkeypatch.setattr(d.time, "process_time", lambda: next(times))

    def prefix():
        for row in d.example(False):
            assert row.get("role") != "evaluate"
            yield row

    result = d.replay(prefix())
    assert result["status"] == "budget_exceeded" and result["adaptation_cpu_s"] > d.BUDGET
    assert "after" not in result
