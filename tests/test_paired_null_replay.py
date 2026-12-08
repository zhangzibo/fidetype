"""Exercise the matched false-activation measurement with generated local inputs."""

import copy
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from fidetype.benchmark import paired_null
from fidetype.trust.personal import UserProfile


script = Path(__file__).resolve().parents[1] / "tools/benchmark/paired_guard_replay.py"
spec = importlib.util.spec_from_file_location("paired_replay_cli", script)
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


@pytest.fixture(scope="module")
def setup_bank():
    return paired_null.generated_bank()


def test_local_candidate_bank_through_cli(setup_bank, tmp_path, capsys, monkeypatch):
    for name, value in (("HIP_VISIBLE_DEVICES", "-1"), ("CUDA_VISIBLE_DEVICES", "-1"), ("OMP_NUM_THREADS", "1")):
        monkeypatch.setenv(name, value)
    template, guard = setup_bank
    profile = tmp_path / "profile.json"
    UserProfile.new("fixture", guard).save(profile)
    bank = {**template, "profile_sha256": hashlib.sha256(profile.read_bytes()).hexdigest(), "windows": []}
    for session, width, active in (("private-a", 5000, [True, True]), ("private-b", 10000, [True, False, False])):
        for i, hit in enumerate(active):
            candidates = [{"text": "fixture phrase", "score": 0.0}] if hit else []
            bank["windows"].append(dict(session=session, start_ms=i * width, end_ms=(i + 1) * width,
                                        no_text_intended=True, nbest=candidates))
    path = tmp_path / "generated.json"
    path.write_text(json.dumps(bank), encoding="utf8")
    args = ["--null-bank", str(path), "--null-profile", str(profile), "--expect-input-sha256"]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    cli.main(args + [digest])
    stdout = capsys.readouterr().out
    report = json.loads(stdout)
    assert report["source"] == "generated" and report["input_sha256"] == digest
    assert report["exposure_ms"] == 40000 and report["windows"] == 5
    top = report["rates"]["unguarded"]
    assert top["commits"] == 3
    assert top["per_window"] == {"value": 0.6, "ci95": [1/3, 1]}
    assert top["per_exposure_hour"] == {"value": 270, "ci95": [120, 720]}
    assert report["guarded_only"] - report["unguarded_only"] == report["rates"]["guarded_minus_unguarded"]["commits"]
    assert "private-a" not in stdout and "fixture phrase" not in stdout
    with pytest.raises(ValueError, match="inventory differs"):
        cli.main(args + ["0" * 64])
    profile.write_bytes(profile.read_bytes() + b" ")
    with pytest.raises(ValueError, match="profile differs"):
        cli.main(args + [digest])


@pytest.mark.parametrize(("change", "message"), [
    ({"no_text_intended": False}, "annotation"),
    ({"start_ms": 0}, "nonoverlapping"),
    ({"end_ms": 0}, "positive durations"),
    ({"nbest": None}, "final n-best"),
    ({"nbest": [{"text": "a", "score": 0}, {"text": "b", "score": 1}]}, "ranked"),
])
def test_invalid_window(setup_bank, change, message):
    template, guard = setup_bank
    bank = copy.deepcopy(template)
    bank["windows"][1].update(change)
    with pytest.raises(ValueError, match=message):
        paired_null.measure(bank, guard, cli.deliver)


def test_unbound_recording_and_guard_refused(setup_bank):
    bank, guard = setup_bank
    with pytest.raises(ValueError, match="recording_inventory_sha256"):
        paired_null.measure(dict(bank, source="recorded"), guard, cli.deliver)
    with pytest.raises(ValueError, match="matching n-best guard"):
        paired_null.measure(dict(bank, guard_config_id="different"), guard, cli.deliver)
