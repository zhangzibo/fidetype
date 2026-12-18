"""Generated score tables only. No data root or experiment stages."""
import json
import math
import runpy
import sys
from pathlib import Path

import pytest

api = runpy.run_path(str(Path(__file__).with_name("replay_bundle.py")))
replay = api["replay"]
CRC = "S-B2T-ours-crc"


def generated(gid):
    records = {}
    r = api["runner"](records)
    card, track, step = r.GUARDS[gid]
    fixed = step in ("crc", "ltt")
    n = 40
    d = dict(guard=gid, card=card, track=track, null_step=step,
             group_unit="participant" if gid.startswith("T-") else "session" if gid == "S-T12" else "day",
             h=[f"{i:016x}" for i in range(n)], g=[f"{i % 3:012x}" for i in range(n)],
             score=[0.4, 0.9] * 19 + [0.4, "-inf"], wrong=[True] + [False] * 39,
             fallback_kind="loss" if fixed else "offer_words_flag",
             fallback=[0.0] * n if fixed else [False, True] * 20, shipped_threshold="inf")
    if fixed:
        d["offer_words"] = False
    records[gid] = d
    raw = r.GuardData(gid).lam_raw
    d["shipped_threshold"] = r.jnum(raw if fixed else max(0.8, raw))
    return d


def write(folder, d):
    path = folder / f"items-{d['guard']}.json"
    path.write_text(json.dumps(d), encoding="utf-8")
    return path


def test_cli_read_only(tmp_path, monkeypatch, capsys):
    records = {gid: generated(gid) for gid in api["runner"]({}).GUARDS}
    for d in records.values():
        write(tmp_path, d)
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    monkeypatch.setattr(sys, "argv", ["replay_bundle.py", str(tmp_path)])
    api["main"]()
    text = capsys.readouterr().out
    assert "0000000000000001" not in text and "fallback" not in text
    assert {p: p.read_bytes() for p in tmp_path.iterdir()} == before
    report = json.loads(text)
    assert report["seeds"] == 20 and report["guards"].keys() == records.keys()
    r = api["runner"](records)
    for gid, row in report["guards"].items():
        g = r.GuardData(gid)
        assert row["nulls"] == r.null_block(g, g.floor)
        assert row["n_committable"] == 39 and row["n_groups"] == 3
    toronto = report["guards"]["T-CAL"]
    assert toronto["grid_floor"] == 0.8
    assert toronto["real"] == {"threshold": 0.8, "commits": 19, "wrong": 0}
    assert toronto["real_lambda_only"] == {"threshold": 0.4, "commits": 39, "wrong": 1}
    assert toronto["nulls_lambda_only"] == r.null_block(r.GuardData("T-CAL"), -math.inf)


def test_optional_control_generated_only(tmp_path, monkeypatch):
    write(tmp_path, generated("T-CAL"))
    r = api["runner"]

    def tiny(records):
        helpers = r(records)
        helpers.group_control.__globals__.update(CTL_GROUPINGS=2, CTL_NP=2)
        return helpers

    monkeypatch.setitem(replay.__globals__, "runner", tiny)
    result = replay(tmp_path, ["T-CAL"], group_control=True)["guards"]["T-CAL"]
    assert set(result["group_control"]) == {"lambda_only", "shipped"}
    assert result["group_control"]["shipped"]["groupings"] == 2


@pytest.mark.parametrize("key,value", [
    ("score", True), ("score", None), ("score", "inf"), ("score", 1.2),
    ("score", float("nan")), ("score", float("inf")), ("score", "0.5"),
    ("wrong", 1), ("fallback", False), ("fallback", 1), ("g", "plain"),
    ("h", "0000000000000001"), ("h", "A" * 16), ("g", None),
])
def test_bad_item(tmp_path, key, value):
    d = generated(CRC)
    d[key][0] = value
    write(tmp_path, d)
    with pytest.raises(ValueError):
        replay(tmp_path, [CRC])


@pytest.mark.parametrize("change", [
    {"card": "other"}, {"track": "other"}, {"group_unit": "participant"},
    {"null_step": "ltt"}, {"fallback_kind": "offer_words_flag"}, {"offer_words": True},
    {"text": "unexpected"}, {"wrong": []}, {"score": [0]}, {"shipped_threshold": None},
    {"shipped_threshold": 0.123}, {"g": ["0" * 12] * 40}, {"score": ["-inf"] * 40},
])
def test_bad_record(tmp_path, change):
    write(tmp_path, generated(CRC) | change)
    with pytest.raises(ValueError):
        replay(tmp_path, [CRC])


def test_file_set_and_malformed_json(tmp_path):
    p = write(tmp_path, generated("T-XS"))
    for guards in (None, [], ["T-XS", "T-XS"], ["unknown"], [CRC]):
        with pytest.raises(ValueError):
            replay(tmp_path, guards)
    other = tmp_path / "unexpected"
    other.mkdir()
    with pytest.raises(ValueError):
        replay(tmp_path, ["T-XS"])
    other.rmdir()
    original = p.read_text(encoding="utf-8")
    for bad in ("{", "[]", '{"guard":"T-XS",' + original[1:],
                original.replace('"fallback": [false', '"fallback": [0')):
        p.write_text(bad, encoding="utf-8")
        with pytest.raises(ValueError):
            replay(tmp_path, ["T-XS"])


def test_invalid_cli_no_partial_output(tmp_path, monkeypatch, capsys):
    write(tmp_path, generated(CRC))
    write(tmp_path, generated("T-CAL") | {"unexpected": "do not echo"})
    monkeypatch.setattr(sys, "argv", ["replay_bundle.py", str(tmp_path), "--guards", CRC, "T-CAL"])
    with pytest.raises(SystemExit) as exc:
        api["main"]()
    captured = capsys.readouterr()
    assert exc.value.code == 2 and captured.out == "" and "do not echo" not in captured.err
