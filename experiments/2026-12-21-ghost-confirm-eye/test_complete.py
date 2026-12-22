"""Generated clocks and in-memory gestures for amendment 1. No real archive access."""

import hashlib
import importlib.util
import io
import json
from collections import Counter
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("_complete_eye", Path(__file__).with_name("run_complete.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
eye = run.original()
amendment, pin, _ = run.provenance()
tasks = pin["tasks"]


def tsv(times, dwell=False, closure=True, lids=True):
    fields = eye.GAZE + (eye.LID if lids else ())
    columns = [side + key for side in ("left_", "right_") for key in fields]
    lines = ["\t".join(["device_time_stamp", *columns])]
    for t in times:
        x = "0.50" if dwell and 1200000 <= t < 2500000 else "0.1"
        values = [x, "0.5", "True", "1"]
        if lids:
            shut = closure and 5000000 <= t < 5100000
            values += ["0" if shut else str(4 + (t // 10000) % 2), "true", "1"]
        lines.append("\t".join([str(t), *values, *values]))
    return "\n".join(lines)


EMPTY = tsv([])
SHORT = tsv([0, 10000, 20000, 10000, 30000, 40000])
VALID = tsv(range(0, 5000001, 10000))
FAULTS = {(0, 0): EMPTY, (1, 1): SHORT}


def fixture(tmp_path, faults, versions=None):
    path = tmp_path / "generated.zip"
    with ZipFile(path, "w", ZIP_DEFLATED) as z:
        for i in reversed(range(15)):
            for j, task in enumerate(tasks):
                body = faults.get((i, j), versions[i, j] if versions else VALID)
                if body is not None:
                    z.writestr(f"data/folder{i:02d}/{task}", body)
    return path, dict(pin, archive_md5=hashlib.md5(path.read_bytes()).hexdigest())


@pytest.mark.parametrize("empty", ["", EMPTY])
def test_exact_cohort_only_decodes_complete_people(tmp_path, empty, monkeypatch):
    archive, data = fixture(tmp_path, {**FAULTS, (0, 0): empty})
    decoded = []
    monkeypatch.setattr(eye, "decode", lambda stream: decoded.append(stream.read()))
    traces = run.load(archive, data, amendment, eye)
    assert list(traces) == [f"folder{i:02d}" for i in range(2, 15)]
    assert all(set(group) == set(tasks) for group in traces.values())
    assert decoded == [VALID] * 39
    with pytest.raises(ValueError):
        run.load(archive, dict(data, archive_md5="wrong"), amendment, eye)


@pytest.mark.parametrize("faults", [
    {}, {(0, 0): EMPTY}, {(1, 1): SHORT}, {(0, 0): EMPTY, (0, 1): SHORT},
    {**FAULTS, (0, 2): EMPTY}, {**FAULTS, (1, 0): SHORT}, {**FAULTS, (14, 0): None},
    {**FAULTS, (1, 1): tsv([0, 10000, 20000, 30000])},
    {**FAULTS, (1, 1): tsv([0, 10000, 20000, 10000, 10000, 20000])},
    {**FAULTS, (1, 1): tsv([0, 9000, 18000, 8000, 17000, 1000, 10000, 19000])},
    {**FAULTS, (1, 1): tsv([0, 1000, 2000, 1000, 3000])},
    {**FAULTS, (1, 1): tsv([0, 10000, 20000, 10000, 20000, 5000000])},
    {**FAULTS, (0, 0): tsv([0])}, {**FAULTS, (0, 0): EMPTY + "\n\n"},
    {**FAULTS, (1, 0): "bad header"}, {**FAULTS, (0, 1): VALID + "\nbad"},
    {**FAULTS, (13, 2): VALID.replace("10000\t", "oops\t", 1)},
])
def test_reject_any_other_pattern_before_decoding(tmp_path, faults, monkeypatch):
    archive, data = fixture(tmp_path, faults)
    monkeypatch.setattr(eye, "decode", lambda _: pytest.fail("premature decode"))
    with pytest.raises(ValueError):
        run.load(archive, data, amendment, eye)


def test_clock_boundaries():
    for spacing in (7000, 10000):
        samples = range(0, 5100000, spacing)
        assert run.clock(io.StringIO(tsv(samples)), eye) == "passing_clocks"
    for spacing in (6999, 10001):
        with pytest.raises(ValueError):
            run.clock(io.StringIO(tsv(range(0, 5100000, spacing))), eye)


def test_generated_replay_paired_bootstrap_and_no_identifiers(tmp_path, monkeypatch):
    times = range(0, 10000001, 10000)
    hit, miss = tsv(times, dwell=True), tsv(times)
    versions = {(i, j): hit if i < 7+j else miss for i in range(15) for j in range(3)}
    archive, data = fixture(tmp_path, FAULTS, versions)
    _, _, hashes = run.provenance()
    monkeypatch.setattr(run, "provenance", lambda: (amendment, data, hashes))
    report = run.replay(archive)
    assert report["original_verdict"] == "invalid" and report["amendment"] == 1
    assert report["inventory"]["included_files"] == 39
    assert "folder" not in json.dumps(report, allow_nan=False)
    idx = np.random.default_rng(413).integers(0, 13, size=(10000, 13))
    for key in ("dwell", "gaze_only_dwell"):
        track = report["tracks"][key]
        assert track["status"] == "assessable"
        groups = track["groups"]
        assert groups["pooled"]["matches"] == 18 and groups["pooled"]["attempts"] == 78
        assert groups["shifted"]["attempts"] == 39
        counts = [(idx < k).sum(axis=1) for k in (5, 6, 7)]
        for name, draws in zip([*tasks, "pooled"], [*(c / 26 for c in counts), sum(counts) / 78]):
            actual = groups[name]["rates"]["attempt"]["ci95"]
            np.testing.assert_allclose(actual, np.percentile(draws, [2.5, 97.5]))
    blink = report["tracks"]["double_blink"]["groups"]["pooled"]
    assert blink["matches"] == 0 and blink["rates"]["attempt"]["ci95"] is None


@pytest.mark.parametrize("hit", [True, False])
def test_five_person_closure_and_complementary_suppression(hit):
    times = range(0, 10000001, 10000)
    trace = eye.decode(io.StringIO(tsv(times)))
    if hit:
        t, state = trace[0], trace[4]
        state[(t >= 1200000) & (t < 2250000)] = "A"
        for start in (1500000, 1800000):
            state[(t >= start) & (t < start + 100000)] = "C"
    no_closure = eye.decode(io.StringIO(tsv(times, closure=False)))
    cohort = {i: dict.fromkeys(tasks, trace) for i in range(13)}
    for i in range(5, 13):
        cohort[i][tasks[0]] = no_closure
    assess = lambda: run.analyse(cohort, tasks, amendment["paired_bootstrap"], eye)
    before = assess()["double_blink"]
    assert before["status"] == "assessable"
    assert before["groups"]["pooled"]["matches"] == (31 if hit else 0)
    cohort[4][tasks[0]] = no_closure
    report = assess()
    blink = report["double_blink"]
    assert blink["status"] == "withheld" and blink["groups"]["pooled"]["gate"]
    assert not blink["groups"][tasks[0]]["closure_gate"]
    for group in blink["groups"].values():
        assert not {"valid_armed_seconds", "rates", "matches", "cancellations",
                    "people_with_attempts", "people_with_exposure"} & group.keys()
    assert report["dwell"]["status"] == "assessable"
    cohort[1][tasks[0]] = eye.decode(io.StringIO(tsv(times, lids=False)))
    result = assess()
    assert all(result[k]["status"] == "unassessable" for k in eye.ORIGINAL)
    assert all(result[k]["status"] == "assessable" for k in eye.PROXY)


def test_coverage_threshold_and_zero_pool_suppression():
    rows = [Counter(attempts=1, expiry=1, active=500000, coverage=2000000, open=2000000)
            for _ in range(13)]
    groups = {key: [row.copy() for row in rows] for key in [*tasks, "pooled", "shifted"]}
    groups["pooled"] = [sum(entries, Counter()) for entries in zip(*(groups[t] for t in tasks))]
    assert eye._group(rows, "dwell")["gate"]
    groups["shifted"][0]["open"] -= 1
    report = run.publish("dwell", groups, None, eye)
    assert report["status"] == "withheld"
    assert all("rates" not in group and "matches" not in group for group in report["groups"].values())
