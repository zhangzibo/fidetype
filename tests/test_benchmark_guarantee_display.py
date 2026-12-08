"""The normal board command displays evidence from current and older aggregate cards."""

import json

from fidetype.benchmark.__main__ import main
from fidetype.benchmark.reporting import guarantee_text


def test_guarantees_and_controls_on_each_board(tmp_path):
    folder = tmp_path / "cards"
    folder.mkdir()
    card = {
        "schema": "fidetype.benchmark.result/0.2", "track": "b2t25-t15", "entry_id": "generated",
        "decoder": {"name": "Generated"}, "metrics": {"wrong_commit_rate": {"value": 0.12, "ci": [0.04, 0.20]}},
        "guarantee": {"method": "ltt", "alpha": 0.1, "delta": 0.05, "n_cal": 72,
                      "calibration_split": "test (all scored units)", "scope": "pooled generated sessions"},
        "controls": {"shuffled": {"status": "pass", "cer_control": 0.75, "basis": "input-level shuffle"},
                     "zeros": {"status": "fail", "cer_control": 0.25},
                     "basis": {"zeros": "decoder-output stand-in"},
                     "null_commit": {"status": "fail", "commit_rate_zeros": 0.5}},
    }
    files = {"complete": card, "older": {**card, "entry_id": "older", "controls": {},
                                          "guarantee": {"method": "none"},
                                          "metrics": {"wrong_commit_rate": {"value": 0}}}}
    for name, data in files.items():
        (folder / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    site = tmp_path / "board"
    assert main(["leaderboard", "--results", str(folder), "--out", str(site)]) == 0
    for name in ("index.html", "tracks/b2t25-t15.html", "leaderboard.md"):
        page = (site / name).read_text(encoding="utf-8")
        for fact in ("LTT", "alpha=0.1", "delta=0.05", "calibration items=72", "pooled generated sessions",
                     "WARNING: declared calibration split is the test split", "above-alpha",
                     "0.120 [0.040, 0.200]", "shuffled pass, CER 0.750, input-level shuffle",
                     "zeros fail, CER 0.250, decoder-output stand-in", "null-commit fail, commit rate 0.500",
                     "not-certified", "shuffled missing", "zeros missing", "0.000 (CI not reported)"):
            assert fact in page
    for name, data in files.items():
        assert json.loads((folder / f"{name}.json").read_text(encoding="utf-8")) == data


def test_crc_at_alpha_and_incomplete_declaration():
    g = {"method": "crc", "alpha": 0.05, "calibration_split": "val minus every test trial"}
    display = guarantee_text(g, 0.05)
    assert "above-alpha" not in display and "WARNING" not in display
    assert "delta not applicable" in display and "calibration items=not reported" in display
    assert "scope=not reported" in display
