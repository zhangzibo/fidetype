"""CPU tests of analyze.py on synthetic E2 trees (no real data, no GPU)."""

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import analyze  # noqa: E402
import make_synthetic  # noqa: E402


@pytest.fixture(scope="module")
def zero(tmp_path_factory):
    d = tmp_path_factory.mktemp("e2") / "run"
    assert make_synthetic.main(["--out", str(d), "--summary"]) == 0
    return d


def test_zero_commits_end_to_end(zero, tmp_path):
    assert analyze.main(["--run", str(zero), "--out", str(tmp_path / "a")]) == 0
    a = json.loads((tmp_path / "a" / "analysis.json").read_text(encoding="utf-8"))
    p = a["preregistered"]
    for k in ("P1", "P2a", "P2b", "P3", "P4", "P5"):
        assert k in p["rules"]
    assert p["amendment_2"]["outcome_amendment_2"]["label"] and p["outcome"]["label"]
    assert set(p["amendment_2"]["secondary"]) == {"CR-U1-s0", "CR-U1-s1", "FBX-U1-s0", "FBX-U1-s1"}
    assert p["bootstrap"]["n"] == 2000 and p["bootstrap"]["seed"] == 0
    assert a["crosscheck_with_summary_json"]["status"] == "match"
    v = a["exploratory"]["vacuity"]["rules"]
    assert v["P2a"] and v["P2b"] and v["P2b_q"] and v["P3"]
    it = a["reports"]["per_run"]["FB-U1-s0"]["items"]["all"]
    assert it["commits"] == 0 and it["safe_wpm_v0_2"]["safe_status"] == "vacuous"
    md = (tmp_path / "a" / "analysis.md").read_text(encoding="utf-8")
    assert "vacuous" in md and "Outcome (plan reading)" in md
    assert "river" not in (tmp_path / "a" / "analysis.json").read_text(encoding="utf-8")  # no sentence text


def test_missing_runs_and_out_guard(tmp_path):
    d = tmp_path / "run"
    make_synthetic.main(["--out", str(d), "--missing", "FBX-U1-s0,OR-U2-s1"])
    assert analyze.main(["--run", str(d), "--out", str(tmp_path / "a")]) == 0
    a = json.loads((tmp_path / "a" / "analysis.json").read_text(encoding="utf-8"))
    assert a["runs_not_run"] == ["OR-U2-s1", "FBX-U1-s0"] or set(a["runs_not_run"]) == {"OR-U2-s1", "FBX-U1-s0"}
    assert a["preregistered"]["rules"]["P2a"] is None
    assert analyze.main(["--run", str(d), "--out", str(d / "x")]) == 2
