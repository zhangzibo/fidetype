"""Exercise the writer with generated study reports and temporary directories."""

import json
import os

import pytest

import admission
import cards_v2
import output_v2
from study_v2 import run_study
from test_study_v2 import resources


@pytest.mark.parametrize("resources", ["t15", "t12"], indirect=True)
def test_study_round_trip(resources, tmp_path):
    name = resources["set_name"]
    report = run_study(**resources)
    path = tmp_path / "one-draft"
    assert output_v2.write_draft(name, report, destination=path) == path
    manifest = json.loads((path / "draft-manifest.json").read_bytes())
    assert manifest["failures"] == report["failures"] and manifest["provenance"] == "draft"
    assert manifest["systems"] == sorted(report["systems"])
    assert set(manifest["files"]) == {f.name for f in path.iterdir()} - {"draft-manifest.json"}
    assert len(manifest["files"]) == 8
    for name_on_disk in manifest["files"]:
        doc = json.loads((path / name_on_disk).read_bytes())
        kind = "outcomes" if name_on_disk.endswith("outcomes.json") else "cards"
        assert doc == report["systems"][doc["system"]][kind][doc["fluency"]["mode"]]
    before = {f.name: f.read_bytes() for f in path.iterdir()}
    with pytest.raises(FileExistsError):
        output_v2.write_draft(name, report, destination=path)
    assert before == {f.name: f.read_bytes() for f in path.iterdir()}


@pytest.mark.parametrize("mutation", ["rule", "flag", "identifier", "blob", "guard", "roster",
                                      "reason", "overlap", "commit", "digest", "count"])
def test_rejects_before_creating_directory(resources, tmp_path, mutation):
    report = run_study(**resources)
    a0, b0, b1 = cards_v2.BASE_SYSTEMS
    artifact = report["systems"][b0]
    doc = artifact["outcomes"]["llm-table"]
    card = artifact["cards"]["llm-table"]
    if mutation == "rule":
        card["rules"]["extra"] = "generated-private"
    elif mutation == "flag":
        doc["tracks"]["noise_mix_5"]["fluent"] = "text"
    elif mutation == "identifier":
        doc["tracks"]["noise_mix_10"]["item"] = 1
    elif mutation == "blob":
        doc["meta"]["historical_blobs"]["conservative"]["card"] = "a" * 40
    elif mutation == "guard":
        for group in artifact.values():
            for item in group.values():
                item["meta"]["guard_config_id"] = report["systems"][a0]["cards"]["llm-table"]["meta"]["guard_config_id"]
    elif mutation == "roster":
        del report["failures"][b1]
    elif mutation == "reason":
        report["failures"][b1] = "generated-private"
    elif mutation == "overlap":
        report["failures"][a0] = "missing guard"
    elif mutation == "commit":
        card["meta"]["source_commit"] = "a" * 40
    elif mutation == "digest":
        for group in artifact.values():
            for item in group.values():
                item["meta"]["signal_digest"] = "a" * 64
    else:
        card["tracks"]["noise_mix_5"]["wrong_commits"] = False
    dest = tmp_path / "invalid-draft"
    with pytest.raises(ValueError, match="^invalid draft report or historical evidence$"):
        output_v2.write_draft("t15", report, destination=dest)
    assert not dest.exists()


def test_failed_roster_and_destination(resources, tmp_path):
    failures = dict.fromkeys(cards_v2.BASE_SYSTEMS, "guard loading failed")
    report = dict(provenance="draft", systems={}, failures=failures)
    path = output_v2.write_draft("t15", report, destination=tmp_path / "empty-draft")
    assert [f.name for f in path.iterdir()] == ["draft-manifest.json"]
    assert json.loads((path / "draft-manifest.json").read_bytes())["failures"] == failures
    for invalid in ("relative-draft", tmp_path / "signal-v0.2", resources["repo_root"] / "one-draft"):
        with pytest.raises(ValueError):
            output_v2.write_draft("t15", report, destination=invalid)


def test_single_guard_has_separate_failure_slot(tmp_path, monkeypatch):
    monkeypatch.setattr(admission, "ROOT", tmp_path / "repo")
    dataset, decoder, n = admission.SETS["m413"]
    _, roster = cards_v2.ROSTER[dataset, decoder]
    summary = dict(dataset=dataset, decoder=decoder, n=n, systems=dict.fromkeys(roster))

    def generated_source(commit, path):
        data = {} if commit == admission.REGISTRATION else {"m413": summary}
        return json.dumps(data).encode(), "b" * 40, b""

    monkeypatch.setattr(output_v2.pipeline_v2, "_source", generated_source)
    report = dict(provenance="draft", systems={}, failures=dict.fromkeys(roster, "guard loading failed"))
    dest = tmp_path / "m413-draft"
    single = next(name for name in roster if name.endswith("@single"))
    del report["failures"][single]
    with pytest.raises(ValueError):
        output_v2.write_draft("m413", report, destination=dest)
    assert not dest.exists()
    report["failures"][single] = "guard identity mismatch"
    output_v2.write_draft("m413", report, destination=dest)
    assert json.loads((dest / "draft-manifest.json").read_bytes())["failures"] == report["failures"]


@pytest.mark.skipif(os.name != "nt", reason="Windows directory alias")
def test_reserved_windows_alias(resources, tmp_path):
    reserved = tmp_path / "signal-v0.2"
    reserved.mkdir()
    report = run_study(**resources)
    alias = tmp_path / "signal-v0.2."
    assert alias.samefile(reserved)
    with pytest.raises(ValueError):
        output_v2.write_draft("t15", report, destination=alias / "case-draft")
    assert not list(reserved.iterdir())


def test_consistent_card_cannot_override_conservative_rule(resources, tmp_path):
    report = run_study(**resources)
    artifact = report["systems"][cards_v2.BASE_SYSTEMS[1]]
    track = "noise_mix_5"
    row = artifact["outcomes"]["conservative"]["tracks"][track]
    assert row["unsupported"] == row["fluent"] == "1111"
    row["fluent"] = "0000"
    artifact["cards"]["conservative"]["tracks"][track]["fluent_unsupported"] = 0
    dest = tmp_path / "invalid-draft"
    with pytest.raises(ValueError, match="^invalid draft report or historical evidence$"):
        output_v2.write_draft("t15", report, destination=dest)
    assert not dest.exists()


def test_missing_historical_file_has_fixed_private_error(resources, tmp_path):
    report = run_study(**resources)
    (resources["repo_root"] / admission.RESULTS / "results.json").unlink()
    dest = tmp_path / "missing-draft"
    with pytest.raises(ValueError, match="^invalid draft report or historical evidence$") as caught:
        output_v2.write_draft("t15", report, destination=dest)
    assert caught.value.__cause__ is None and caught.value.__context__ is None
    assert not dest.exists()
