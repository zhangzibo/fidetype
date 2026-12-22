"""Generated traces and archives only. Never call the real replay entry point."""

import hashlib
import importlib.util
import io
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("_confirm_eye", Path(__file__).with_name("run.py"))
eye = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eye)


def sequence(*parts):
    """Transitions at exact millisecond boundaries and a final sample on the last hold."""
    t, states = [], []
    start = 0
    for label, duration in parts:
        end = start + duration * 1000
        samples = list(range(start, end, 50000))
        t.extend(samples)
        states.extend([label] * len(samples))
        start = end
    return np.array(t + [start]), np.array(states + [label])


def test_dwell_reset_final_hold_and_cancel_priority():
    t, s = sequence(("N", 200), ("A", 1200))
    run = lambda **kw: eye.attempt("dwell", t, s, **kw)
    assert run(arm=None) == ("disarmed", 0)
    assert run(arm=0) == ("match", 1400000)
    assert run(arm=0, cancel=1400000) == ("external", 1350000)
    assert run(arm=1)[0] == "sequence"
    assert eye.attempt("dwell", t + 50000, s, 0) == ("match", 1400000)
    assert eye.attempt("dwell", t + 50001, s, 0) == ("gap", 0)
    s[-1] = "B"
    assert run(arm=0) == ("sequence", 1400000)
    s[-1] = "?"
    assert run(arm=0) == ("invalid", 1350000)
    assert run(arm=0, cancel=1400000)[0] == "external"
    t, s = sequence(("N", 2800), ("A", 1200))
    assert run(arm=0, cancel=4000000) == ("expiry", 3950000)


@pytest.mark.parametrize("out,back", [(0, 0), (400, 0), (0, 400), (400, 400), (401, 0), (0, 401)])
def test_crossing(out, back):
    t, s = sequence(("N", 200), ("A", 300), ("N", out), ("B", 300), ("N", back), ("A", 400))
    result, v = eye.attempt("return", t, s, 0)
    if max(out, back) > 400:
        assert result == "sequence"
    else:
        assert (result, v) == ("match", (1200 + out + back) * 1000)


@pytest.mark.parametrize("closed,between,ok", [(100, 150, True), (350, 500, True), (99, 150, False),
                                               (351, 150, False), (100, 149, False), (100, 501, False)])
def test_double_blink_bounds_and_measured_closure_without_gaze(closed, between, ok):
    t, s = sequence(("N", 200), ("A", 300), ("c", closed), ("A", between), ("C", 100), ("A", 300))
    reason, v = eye.attempt("double_blink", t, s, 0)
    assert (reason == "match") is ok
    if ok:
        assert v == t[-1]
    assert eye.attempt("dwell", t, s, 0)[0] == "invalid"
    s[s == "c"] = "?"
    assert eye.attempt("double_blink", t, s, 0)[0] == "invalid"
    assert not eye.has_closure(t, np.where(s == "C", "?", s))


def test_one_shot_gap_empty_and_clock():
    # Stay in A for the sample at 1,400 ms before leaving to start another pattern.
    t, s = sequence(("N", 200), ("A", 1250), ("N", 300), ("A", 1200))
    assert eye.attempt("dwell", t, s, 0) == ("match", 1400000)
    assert eye.attempt("dwell", [], [], 0) == ("gap", 0)
    assert eye.attempt("dwell", [], [], 0, 50001) == ("external", 0)
    t[3] += 1
    assert eye.attempt("dwell", t, s, 0) == ("gap", 100000)
    t[3] = t[2]
    with pytest.raises(ValueError):
        eye.attempt("dwell", t, s, 0)


def table(lids=True, change=None):
    suffixes = eye.GAZE + (eye.LID if lids else ())
    fields = [side + key for side in ("left_", "right_") for key in suffixes]
    header = ["device_time_stamp", "ignored", *fields]
    rows = ["\t".join(header)]
    for i in range(601):
        row = {key: "True" for key in fields}
        for side in ("left_", "right_"):
            row[side + eye.GAZE[0]] = "0.50" if i >= 144 else "0.1"
            row[side + eye.GAZE[1]] = "0.5"
            row[side + eye.LID[0]] = str(4 + i % 2)
        row["ignored"] = ""
        row["device_time_stamp"] = str(100000 + round(i * 1e6 / 120))
        if change:
            change(i, row)
        rows.append("\t".join(row[key] for key in header))
    return "\n".join(rows)


def test_decode_edges_flags_and_lid_availability():
    def change(i, row):
        for side in ("left_", "right_"):
            if i < 4:
                row[side + eye.GAZE[0]] = str([0.45, 0.55, 0.75, 0.85][i])
            if i in (4, 5):
                row[side + eye.GAZE[1]] = str(0.4 if i == 4 else 0.6)
                row[side + eye.GAZE[0]] = "0.5"
            if i in (6, 7, 8):
                row[side + eye.LID[0]] = "1"
        if i in (6, 9):
            row["right_gaze_point_valid"] = "0"
        if i == 8:
            row["left_eye_openness_diameter"] = "1.01"
        if i == 10:
            row["left_eye_openness_available"] = "false"
        if i == 11:
            row["right_eye_openness_valid"] = ""
        if i == 12:
            row["left_gaze_point_on_display_area_x"] = "-0.1"
            row["right_gaze_point_on_display_area_x"] = "1"
        if i == 13:
            row["left_gaze_point_on_display_area_x"] = "0.9"
            row["left_gaze_point_valid"] = "1.0"
    t, _, _, gaze, original, _ = eye.decode(io.StringIO(table(change=change)))
    assert t[0] == 0 and t[-1] == eye.CYCLE
    assert "".join(gaze[:14]) == "ANBNAN?NN?NN?A"
    assert "".join(original[:14]) == "ANBNANcC?????A"


def test_bad_schema_clock_and_constant_lids():
    content = table()
    for bad in (content.replace("left_gaze_point_valid", "bad"),
                content.replace("ignored", "device_time_stamp"),
                content.replace("108333\t", "100000\t")):
        with pytest.raises(ValueError):
            eye.decode(io.StringIO(bad))
    def constant(i, row):
        row["left_eye_openness_diameter"] = "0"
    trace = eye.decode(io.StringIO(table(change=constant)))
    assert np.all(trace[4] == "?")


def test_timing_control_and_exposure_stop_at_match():
    t = np.arange(0, 13000001, 50000)
    states = np.where(t % eye.CYCLE < 1200000, "N", "A")
    trace = (t, int(t[-1]), 0, states, states, [])
    main = eye.tally(trace, "dwell", 0)
    shifted = eye.tally(trace, "dwell", 2500000)
    assert main["attempts"] == main["match"] == shifted["sequence"] == 2
    assert main["tail"] == 3000000 and shifted["tail"] == 500000
    assert main["coverage"] == shifted["coverage"] == 7900000
    assert main["active"] == 2800000 and shifted["active"] == 0


@pytest.mark.parametrize("mode", ["absent", "invalid"])
def test_archive_and_no_lid_fallback(tmp_path, mode):
    archive = tmp_path / "generated.zip"
    tasks = ["news.tsv", "shopping.tsv", "video.tsv"]
    def missing(i, row):
        row["left_eye_openness_valid"] = "0"
    content = table(mode != "absent", missing)
    with ZipFile(archive, "w") as z:
        for p in range(15):
            for task in tasks:
                z.writestr(f"data/group{p:02d}/{task}", content)
        z.writestr("unrelated.tsv", "not a recording")
    pin = dict(tasks=tasks, people=15, files=45, archive_md5=hashlib.md5(archive.read_bytes()).hexdigest())
    with pytest.raises(ValueError):
        eye.load(archive, dict(pin, archive_md5="wrong"))
    traces = eye.load(archive, pin)
    result = eye.analyse(traces, tasks)
    for track in eye.ORIGINAL:
        assert result[track]["status"] == "unassessable" and result[track]["matches"] is None
    assert result[eye.PROXY[0]]["groups"]["pooled"]["attempts"] == 45
    assert "group00" not in json.dumps(result, allow_nan=False)


def groups(nonzero):
    data = {}
    for task in ("news", "shopping", "video"):
        data[task] = []
        for i in range(15):
            m = int(nonzero and i < 5)
            data[task].append(Counter(attempts=2, match=m, expiry=2-m, closure=int(i < 5),
                                      active=3000000, coverage=6000000, open=5000000))
    pooled = [sum(entries, Counter()) for entries in zip(*data.values())]
    return dict(data, pooled=pooled, shifted=[r.copy() for r in pooled])


@pytest.mark.parametrize("nonzero", [True, False])
def test_complementary_suppression_covers_every_output(nonzero):
    source = groups(nonzero)
    source["news"][0]["closure"] = 0
    public = eye.publish("double_blink", source, np.empty(0))
    assert public["status"] == "withheld"
    assert not public["groups"]["news"]["gate"] and public["groups"]["pooled"]["gate"]
    for g in public["groups"].values():
        assert set(g) == {"attempts", "scheduled_seconds", "nominal_arm_seconds", "span_seconds",
                          "beyond_cap_seconds", "tail_seconds", "coverage", "open_coverage",
                          "closure_gate", "gate"}
    assert public == eye.publish("double_blink", {**groups(not nonzero), "news": source["news"]},
                                 np.empty(0))


def test_weighted_rates_bootstrap_and_zero_handling():
    idx = np.random.default_rng(413).integers(0, 15, size=(10000, 15))
    public = eye.publish("double_blink", groups(True), idx)
    pooled = public["groups"]["pooled"]
    assert pooled["matches"] == 15 and pooled["attempts"] == 90
    assert pooled["valid_armed_seconds"] == 135
    assert pooled["cancellations"]["expiry"]["fraction"] == 75 / 90
    assert pooled["rates"]["scheduled_hour"]["estimate"] == 120
    assert pooled["rates"]["valid_armed_hour"]["estimate"] == 400
    expected = np.percentile((idx < 5).sum(axis=1)/30, [2.5, 97.5])
    for group in public["groups"].values():
        np.testing.assert_allclose(group["rates"]["attempt"]["ci95"], expected)
    zero = eye.publish("double_blink", groups(False), idx)
    assert zero["groups"]["pooled"]["rates"]["attempt"]["ci95"] is None
    assert zero["groups"]["pooled"]["matches"] == 0
    json.dumps(public, allow_nan=False)


def test_full_generated_tracks_hand_count():
    # Four cycles. One dwell, one return, one double blink, then silence of movement.
    t = np.arange(0, 20000001, 50000)
    s = np.full(len(t), "N")
    for start, stop, state in [(1200, 2450, "A"), (6200, 6500, "A"), (6500, 6800, "B"),
                               (6800, 7250, "A"), (11200, 11500, "A"), (11500, 11600, "c"),
                               (11600, 11800, "A"), (11800, 11900, "c"), (11900, 12250, "A")]:
        s[(t >= start*1000) & (t < stop*1000)] = state
    assert eye.has_closure(t, s)
    trace = (t, 20000000, 0, np.where(s == "c", "?", s), s, [(0, 4), (0, 5)])
    tasks = ["news", "shopping", "video"]
    traces = {str(i): dict.fromkeys(tasks, trace) for i in range(15)}
    report = eye.analyse(traces, tasks)
    for track in eye.PROXY + eye.ORIGINAL:
        assert report[track]["status"] == "assessable"
        pooled = report[track]["groups"]["pooled"]
        assert pooled["attempts"] == 180 and pooled["matches"] == 45
        assert pooled["rates"]["scheduled_hour"]["estimate"] == 180
        assert pooled["rates"]["attempt"]["estimate"] == 0.25
        assert pooled["cancellations"]["expiry"]["count"] == 45
        assert report[track]["groups"]["shifted"]["attempts"] == 135
    json.dumps(report, allow_nan=False)


def test_failed_shift_and_zero_resampled_exposure():
    source = groups(True)
    for row in source["shifted"]:
        row["open"] = 12000000
    assert eye._group(source["shifted"], "dwell")["gate"]
    source["shifted"][0]["open"] -= 1
    assert eye.publish("dwell", source, None)["status"] == "withheld"
    rows = source["news"]
    rows[-1]["active"] = 0
    draws = np.full((10000, 15), 14)
    rates = eye._outcomes(rows, draws)["rates"]
    assert rates["valid_armed_hour"]["interval"] == "undefined_denominator"
    assert rates["valid_armed_hour"]["ci95"] is None
    assert rates["attempt"]["ci95"] == [0, 0]
