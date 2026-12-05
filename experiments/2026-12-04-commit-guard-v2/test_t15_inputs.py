"""Frozen-input checks through the T15 all entry point, using scratch files only."""

import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

os.environ["HIP_VISIBLE_DEVICES"] = "-1"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cg2  # noqa: E402
from fidetype.utils import power  # noqa: E402


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    monkeypatch.setenv("FIDETYPE_BCI_DATA", str(tmp_path))
    cfg = cg2.merged_config()
    grid = tmp_path / "grid.json"
    grid.write_text('{"chosen": {}}', encoding="utf-8")
    cfg["e2_grid"] = str(grid)
    for key in cfg["frozen"]["sha256"]:
        path = cg2.resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = ("fixture " + path.name).encode()
        path.write_bytes(data)
        cfg["frozen"]["sha256"][key] = hashlib.sha256(data).hexdigest()
    monkeypatch.setattr(cg2, "merged_config", lambda: cfg)
    monkeypatch.setattr(cg2, "code_committed", lambda files: (True, "ok"))
    monkeypatch.setattr(cg2, "library_cap_committed", lambda: (True, "ok"))
    out = tmp_path / "derived" / cg2.OWN
    monkeypatch.setattr(cg2, "OUT", out)
    monkeypatch.setattr(cg2, "DERIVED", out.parent)
    monkeypatch.setattr(cg2, "RESULTS", tmp_path / "public")
    monkeypatch.setattr(power, "set_keep_awake", lambda active: None)

    def unexpected(*args, **kwargs):
        pytest.fail("input loading or job execution before hash validation")

    monkeypatch.setattr(cg2.E, "Store", unexpected)
    monkeypatch.setattr(cg2.E.T, "load_cmudict", unexpected)
    monkeypatch.setattr(cg2.Ctx, "ensure_model", unexpected)
    monkeypatch.setattr(cg2, "stage_job", unexpected)
    return cfg, out


def run_all(out):
    return cg2.main(["all", "--device", "cpu", "--threads", "1", "--out", str(out)])


@pytest.mark.parametrize("name", ["start_guard.json", "guard.json", "sentence_guard.json", "final.pt"])
@pytest.mark.parametrize("damage", ["changed", "missing", "unreadable"])
def test_all_records_invalid_input(inputs, name, damage):
    cfg, out = inputs
    path = next(cg2.resolve(k) for k in cfg["frozen"]["sha256"] if Path(k).name == name)
    if damage == "changed":
        path.write_bytes(b"damaged")
    else:
        path.unlink()
        if damage == "unreadable":
            path.mkdir()  # Exists but cannot be read as a file, including on Windows.

    assert run_all(out) == cg2.DATA_STOP
    summary = json.loads((out / "summary.json").read_bytes())
    assert summary == json.loads((cg2.RESULTS / "results.json").read_bytes())
    assert summary["core"]["label"] == "X"
    assert summary["status"] == summary["stop"] == "fault"
    assert name in summary["fault"] and summary["fault"] in (out / "FAULT").read_text()
    assert summary["runs_done"] == []
    assert not any((out / f).exists() for f in ("DONE", "FAILED", "hashes.json"))


def test_all_checks_code_gate_before_inputs(inputs, monkeypatch):
    cfg, out = inputs
    cg2.resolve(cfg["frozen"]["base_ckpt"]).unlink()
    monkeypatch.setattr(cg2, "library_cap_committed", lambda: (False, "cap pending"))
    assert run_all(out) == cg2.WAITING
    assert not out.exists()


def test_check_refuses_missing_file_without_writing(inputs):
    cfg, out = inputs
    cg2.resolve(cfg["frozen"]["base_ckpt"]).unlink()
    assert cg2.main(["check", "--out", str(out)]) == cg2.REFUSED
    assert not out.exists()


def test_all_validates_every_digest_before_model_load(inputs, monkeypatch):
    cfg, out = inputs
    calls = []

    def model(ctx, path):
        assert path == cg2.resolve(cfg["frozen"]["base_ckpt"])
        hashes = json.loads((out / "hashes.json").read_bytes())
        assert hashes == {k: {"sha256": h, "ok": True} for k, h in cfg["frozen"]["sha256"].items()}
        calls.append("model")

    def job(ctx, clock, grid, speed=None):
        calls.append("job")
        return "futility", "synthetic stop"

    monkeypatch.setattr(cg2.Ctx, "ensure_model", model)
    monkeypatch.setattr(cg2, "stage_job", job)
    assert run_all(out) == cg2.DATA_STOP
    assert calls == ["model", "job"]
    assert (out / "DONE").is_file()
    assert not (out / "FAULT").exists()
