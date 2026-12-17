"""Generated fixtures only. No data root, historical result or model reads."""
import importlib.util
import math
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("resplit", Path(__file__).with_name("run.py"))
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)


def test_control_detects_missing_record_and_numeric_drift():
    original = {"metric": [1.0, None]}
    replay.verify(original, {"metric": [1 + 1e-14, None]})
    for changed in ({"metric": [1.0]}, {"metric": [1.01, None]}, {"metric": [1, 0]}):
        with pytest.raises(ValueError, match="control mismatch"):
            replay.verify(original, changed)


def test_threshold_inclusive_original_sd_and_undefined():
    old = {"x": {"mean": 0., "sd": 1., "n_finite": 4}, "y": 1., "p": 0.1}
    new = {"x": {"mean": .98, "sd": 3., "n_finite": 4}, "y": None, "p": 0.9}
    result = replay.compare(old, new, {})
    assert result["undefined"] == ["y"]
    assert result["primary"] == 1
    assert result["effects"][0]["path"] == "x/mean"
    assert result["largest"]["ratio"] == 1


def test_v3_uses_paired_differences():
    def split(speed):
        return {"test": {"rule": {"ewpm": speed + 1}},
                "selective": {"0.05": {"SGR": {"ewpm": speed}}}}

    old = {"a": {"rule - no commit": {"mean": 1}, "no commit eWPM mean": 2}}
    widths = replay.v3_widths(old, {"a": [split(1), split(3)]})
    assert widths["a", "rule - no commit", "mean"] == 0
    assert math.isclose(widths["a", "no commit eWPM mean"], 1.96)


def test_read_only_guard(monkeypatch):
    hooks = []
    monkeypatch.setattr(replay.sys, "addaudithook", hooks.append)
    root = Path("synthetic")
    replay.guard(root)
    check, = hooks
    check("open", (root / "derived/p14-18-19/tables/b2t-published-g1-001.json", "r", 0))
    with pytest.raises(PermissionError):
        check("open", (root / "raw/example.json", "r", 0))
    with pytest.raises(PermissionError):
        check("open", (replay.RS / "results/per_split.json", "w", replay.os.O_WRONLY))
    with pytest.raises(ImportError):
        check("import", ("torch",))
    with pytest.raises(PermissionError):
        check("os.mkdir", ())


def test_redirect_only_changed_b2t():
    q = replay.extract(replay.R4 / "common4.py", "split_path", TAB3=Path("original"))
    p = replay.extract(replay.P19 / "run.py", "patch_loader", DER1415=Path("retune"),
                       TABD=Path("rebuilt"), changed_splits=lambda: [{"r": 4}])
    assert p.patch_loader(q) == {4}
    assert q.split_path("b2t-ours", 4) == Path("retune/tables/b2t-ours-004.json")
    assert q.split_path("b2t-published", 4) == Path("rebuilt/b2t-published-g1-004.json")
    assert q.split_path("emg-calib", 4) == Path("original/emg-calib-004.json")
    assert q.split_path("b2t-ours", 3) == Path("original/b2t-ours-003.json")
