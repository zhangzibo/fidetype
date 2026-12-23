"""Exercise the offline practice generator without writing a recording."""
import json
from pathlib import Path
import runpy

import pytest

APP = Path(__file__).resolve().parents[1] / "apps/ghost-assistant"
api = runpy.run_path(str(APP / "app.py"))


def test_practice_exercises_both_modes_and_keeps_event_details_private():
    payload = api["render"](api["TOKEN"], 25)
    assert payload == api["render"](api["TOKEN"], 25)
    assert payload != api["render"](api["TOKEN"], 27)
    assert not any(k in payload for k in ("t_emit", "sources", "provenance", "calibration_id"))
    batches = json.loads(payload)["batches"]
    assert len(batches) == 3
    for b in batches:
        assert len(b["orders"]) == 20
        assert all(min(x["requested"], x["packed"]) >= 1 for x in b["orders"])
        assert [s["index"] for s in b["fixed"]] == [2, 7, 12, 17]
        assert all(not s["pause"] and s["reminder"] is None for s in b["fixed"])
        picks = b["adaptive"]
        assert [s["index"] for s in picks] == sorted({s["index"] for s in picks})
        assert len(picks) == 4
        assert picks[1]["reminder"] == picks[0]["index"] and picks[1]["pause"]


def test_only_one_payload_and_no_script_injection(monkeypatch):
    with pytest.raises(ValueError):
        api["render"](api["TOKEN"] * 2, 1)
    monkeypatch.setitem(api["render"].__globals__, "PRODUCTS", ["</script>"] * 20)
    payload = api["render"](api["TOKEN"], 1)
    assert "<" not in payload and "</script>" in json.loads(payload)["batches"][0]["orders"][0]["item"]


def test_generate_once_and_open_offline(tmp_path):
    path = tmp_path / "desk.html"
    args = ["--output", str(path)]
    api["main"](args)
    page = path.read_text(encoding="utf8")
    assert api["TOKEN"] not in page and api["render"](api["TOKEN"], 25) in page
    assert 'id="desk-data"' in page
    with pytest.raises(SystemExit):
        api["main"](args + ["--seed", "99"])
    assert path.read_text(encoding="utf8") == page
    with pytest.raises(SystemExit):
        api["main"](["--output", str(path.with_suffix(".txt"))])
