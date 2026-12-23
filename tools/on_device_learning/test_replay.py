"""Small generated sessions. No recordings, file-backed profiles or network."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().with_name("replay.py")
spec = importlib.util.spec_from_file_location("on_device_replay", SCRIPT)
assert spec and spec.loader
r = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = r
spec.loader.exec_module(r)


def test_cli_offline_accept_then_refuse_without_disk_writes():
    # Install the denial before importing the SDK, including on the error path.
    script = """
import os, runpy, sys
blocked = []
def forbid(event, args):
    if (event.startswith('socket.') or event in ('subprocess.Popen', 'os.system', 'os.mkdir', 'os.remove')
            or event == 'open' and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)):
        blocked.append(event)
        raise PermissionError(event)
sys.addaudithook(forbid)
try:
    runpy.run_path(sys.argv.pop(1), run_name='__main__')
except SystemExit:
    if blocked:
        raise RuntimeError(blocked)
    raise
"""
    cmd = [sys.executable, "-I", "-B", "-c", script, str(SCRIPT), "--stdin"]
    payload = b"".join(
        json.dumps(row).encode() + b"\n" for row in r.example(True, sessions=2)
    )
    for data, code in ((payload, 0), (b'{"label":"private-sentinel"}\n', 2)):
        out = subprocess.run(
            cmd, input=data, capture_output=True, timeout=90, check=False
        )
        assert out.returncode == code and not out.stderr
        assert b"private-sentinel" not in out.stdout
        report = json.loads(out.stdout)
        if code:
            assert report == {"status": "incomplete"}
        else:
            assert (
                report["ledger_verified"] and report["proposals"]["null_refused"] == 1
            )
            assert (
                report["accepted_controls_checked"]
                == report["proposals"]["accepted"]
                == 1
            )
            assert report["sessions"] == len(report["adaptation_cpu_s"]) == 2
            assert report["before"]["commits"] == 20
            assert report["after"]["commits"] == 40 and report["after"]["wrong"] == 0


def test_causal_guard_swap_then_fresh_evaluation(monkeypatch):
    proposal = r.PersonalTrust.maybe_recalibrate
    feedback = r.PersonalTrust.feedback
    seen, swaps = [], []

    def observe(self, result, truth):
        assert not swaps
        seen.append(result.seq)
        return feedback(self, result, truth)

    def update(self, **kwargs):
        assert len(seen) == r.FIT + r.CHECK
        before = self.guard.config_id
        outcome = proposal(self, **kwargs)
        assert outcome.accepted and self.guard.config_id != before
        assert outcome.record.challenger_test.rule == "recalibration"
        assert outcome.record.n_check == r.CHECK and r.controls_ok(
            outcome.record.controls
        )
        swaps.append(outcome.accepted)
        return outcome

    def rows():
        for row in r.example():
            if row.get("role") == "evaluate":
                assert swaps == [
                    True
                ]  # No request for even the first evaluation item before the swap.
                if row["index"] < r.FIT + r.CHECK + 2:
                    row["truth"] = "independent-sentinel"
            elif row.get("session") == 1:
                row["label_source"] = "correction"
            yield row

    monkeypatch.setattr(r.PersonalTrust, "maybe_recalibrate", update)
    monkeypatch.setattr(r.PersonalTrust, "feedback", observe)
    report = r.replay(rows())
    assert swaps == [True] and report["accepted_controls_checked"] == 1
    assert report["ledger_verified"] and report["proposals"]["accepted"] == 1
    assert (
        report["before"]["commits"] == 0 and report["before"]["fewer_than_ten_commits"]
    )
    assert report["before"]["precision"] is None
    after = report["after"]
    assert after["commits"] == after["items"] == 20 and after["wrong"] == 2
    assert not after["point_within_bound"] and after["wrong_commit_rate"] == 0.1
    assert after["cp95"][0] < 0.1 < after["cp95"][1]
    assert 0 <= report["adaptation_cpu_s"][0] <= report["cpu_budget_s"] == 600
    public = json.dumps(report, allow_nan=False)
    assert (
        "sentinel" not in public
        and "config_id" not in public
        and "sha256" not in public
    )


def test_all_item_denominator_and_boundary():
    counts = r.Totals(items=20, wrong=1, commits=2)
    result = counts.report()
    assert result["point_within_bound"] and result["wrong_commit_rate"] == 0.05
    assert result["precision"] == 0.5 and result["coverage"] == 0.1
    assert result["fewer_than_ten_commits"]


@pytest.mark.parametrize(
    "fault", ["accept", "unit", "index", "role", "null", "nan", "unknown", "tie"]
)
def test_reject_bad_input_before_training(fault):
    rows = iter(r.example())
    header, a, b = next(rows), next(rows), next(rows)
    if fault == "accept":
        b["label_source"] = "accepted"
    elif fault == "unit":
        b["unit"] = a["unit"]
    elif fault == "index":
        b["index"] = 3
    elif fault == "role":
        b["role"] = "evaluate"
    elif fault == "null":
        b["shuffled"] = []
    elif fault == "nan":
        b["nbest"][0]["score"] = float("nan")
    elif fault == "unknown":
        b["truth"] = None
    else:
        b["nbest"][1] = b["nbest"][0]
    with pytest.raises(ValueError):
        r.replay([header, a, b])


def test_duplicate_fields():
    with pytest.raises(ValueError):
        list(r.read_rows([b'{"index":1,"index":2}']))


def test_producer_cannot_shrink_evaluation_after_header():
    def shortened():
        rows = r.example()
        header = next(rows)
        yield header
        header["held"][0] = 1
        for row in rows:
            yield row
            if row["role"] == "evaluate":
                return

    with pytest.raises(StopIteration):
        r.replay(shortened())


@pytest.mark.parametrize("setup", [True, False])
def test_budget_stops_before_holdout(monkeypatch, setup):
    ticks = iter([0.0, 601.0] if setup else [0.0, 1.0, 1.0, 602.0])
    monkeypatch.setattr(r, "time", SimpleNamespace(process_time=lambda: next(ticks)))
    guard = SimpleNamespace(config_id="synthetic")
    monkeypatch.setattr(r, "initial", lambda *_: SimpleNamespace(guard=guard))
    monkeypatch.setattr(r, "snapshot", lambda guard: guard)
    monkeypatch.setattr(r, "adapt", lambda *_: "gate_refused")
    report = r.replay([next(r.example())])
    assert report["status"] == "budget_exceeded" and "after" not in report


def _stream(key):
    x = np.log(np.random.default_rng(8).dirichlet(np.ones(3), size=12))
    return r.NeuralTextStream(
        x,
        np.arange(len(x)) * 0.02,
        ["_", "a", "b"],
        meta={
            "benchmark.track": "toronto-semg",
            "benchmark.unit_hash": key,
            "decoder.name": "toy",
            "decoder.version": "1",
        },
    )


@pytest.mark.parametrize("field", ["decoder.name", "decoder.version"])
@pytest.mark.parametrize("value", [None, " ", "unknown", ["mutable"]])
def test_decoder_identity_required_at_calibration(field, value):
    key = "a" * 16
    stream = _stream(key)
    stream.meta[field] = value
    rows = r.public_rows(
        [stream],
        [(0, 0, key, "a")],
        held=[1],
        decoder_sha256="1" * 64,
        decode=lambda _: pytest.fail("unidentified decoder"),
    )
    with pytest.raises(ValueError, match="invalid replay evidence"):
        r.Reader(rows).item(0, 0, "fit")


@pytest.mark.parametrize("field", ["decoder.name", "decoder.version"])
def test_decoder_drift_refused_before_adaptation_decode(field):
    first, second = "a" * 16, "b" * 16
    changed = _stream(second)
    changed.meta[field] = "changed"
    calls = []

    def decode(frames):
        calls.append(1)
        return [{"text": "a", "score": 0.0}]

    rows = r.public_rows(
        [_stream(first), changed],
        [(0, 0, first, "a"), (1, 0, second, "a")],
        held=[1],
        decoder_sha256="1" * 64,
        decode=decode,
    )
    reader = r.Reader(rows)
    reader.item(0, 0, "fit")
    with pytest.raises(ValueError, match="invalid replay evidence"):
        reader.item(1, 0, "fit")
    assert len(calls) == 2  # Only calibration and its shuffled control.


def test_public_stream_adapter_checks_identity_and_local_shuffle():
    key = "a" * 16
    stream = _stream(key)
    calls = []

    def decode(frames):
        calls.append(frames.copy())
        frames.fill(0.0)
        return [{"text": "a", "score": 0.0}, {"text": "b", "score": -1.0}]

    def convert(source):
        return list(
            r.public_rows(
                [stream], source, held=[1], decoder_sha256="1" * 64, decode=decode
            )
        )

    header, row = convert([(0, 0, key, "a")])
    assert r.Reader([header, row]).item(0, 0, "fit")[1] == "a"
    assert len(calls) == 2
    np.testing.assert_array_equal(calls[0], stream.log_probs)
    np.testing.assert_array_equal(
        calls[1], calls[0][np.random.default_rng(0).permutation(12)]
    )
    with pytest.raises(ValueError):
        convert([(0, 0, "b" * 16, "a")])
    with pytest.raises(ValueError):
        convert([])
