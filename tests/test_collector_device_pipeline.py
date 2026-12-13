"""Native device receiver through the public Collector CLI, using generated input."""

import json
import os

import numpy as np
import pytest

from fidetype.cli import main
from test_adapter_edf import _write_edf


def config(receiver):
    return {
        "service": {"log": "quiet", "metrics_file": "metrics.json"},
        "receivers": {"source": receiver},
        "exporters": {"events": {"type": "jsonl", "path": "events-{session}.jsonl",
                                 "types": ["header", "frame", "hypothesis", "segment_end", "end"]}},
        "pipelines": {"capture": {"receivers": ["source"], "exporters": ["events"]}},
    }


def test_generated_edf_through_cli(tmp_path):
    opts = {"path": "generated.edf", "model": "builtin:synthetic-keys", "segment_s": 0.8}
    cfg = config({"type": "device", "adapter": "edf", "options": opts, "stream_id": "fixture", "fan_out": True})
    cfg["exporters"]["ends"] = {"type": "jsonl", "path": "ends.jsonl", "types": ["segment_end", "end"]}
    cfg["pipelines"]["boundaries"] = {"receivers": ["source"], "exporters": ["ends"]}
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(cfg))
    argv = ["collector", "--config", str(path)]
    assert main([*argv, "--check"]) == 0  # acquisition and output opening are deferred
    assert list(tmp_path.iterdir()) == [path]
    _write_edf(tmp_path / opts["path"], np.random.default_rng(19).normal(size=(500, 16)), fs=250)
    assert main(argv) == 0
    rows = list(map(json.loads, (tmp_path / "events-fixture.jsonl").read_text().splitlines()))
    kinds = [row["type"] for row in rows]
    assert kinds[0] == "header" and kinds[-1] == "end"
    assert {"frame", "hypothesis", "segment_end"} <= set(kinds)
    boundaries = list(map(json.loads, (tmp_path / "ends.jsonl").read_text().splitlines()))
    assert boundaries == [row for row in rows if row["type"] in {"segment_end", "end"}]
    metrics = json.loads((tmp_path / "metrics.json").read_text())["pipelines"]
    for branch in metrics.values():
        counts = branch["receivers"]["source"]
        assert (counts["streams"], counts["ended_streams"], counts["cut_streams"]) == (1, 1, 0)


@pytest.mark.parametrize("fields", [
    {"adapter": "unknown", "options": {}},
    {"adapter": "synthetic-typist"},
    {"adapter": "synthetic-typist", "options": []},
    {"adapter": "synthetic-typist", "options": {"segment_s": 1}},
    {"adapter": "b2t25", "options": {"path": "generated.pkl", "trial": -1}},
    {"adapter": "synthetic-typist", "options": {"model": "builtin:synthetic-keys", "segment_s": 1}, "stream_id": " "},
])
def test_cli_rejects_invalid_device_config(tmp_path, capsys, fields):
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(config({"type": "device", **fields})))
    assert main(["collector", "--config", str(path), "--check"]) == 2
    assert "receivers.source" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == [path]


def edf_config():
    return config({"type": "device", "adapter": "edf", "stream_id": "fixture",
                   "options": {"path": "generated.edf", "model": "builtin:synthetic-keys", "segment_s": .8}})


def assert_protected(tmp_path, cfg, asset, capsys):
    before = asset.read_bytes()
    path = tmp_path / "collector.json"
    path.write_text(json.dumps(cfg))
    for flags in (["--check"], []):
        assert main(["collector", "--config", str(path), *flags]) == 2
        assert "aliases a device source file" in capsys.readouterr().err
        assert asset.read_bytes() == before
    assert not (tmp_path / "events-fixture.jsonl").exists()


@pytest.mark.parametrize("writer", ["metrics", "jsonl", "arrow", "parquet", "os_text", "provenance",
                                    "subject_index", "save_profile", "ledger", "anchor_tmp"])
def test_device_capture_preserved_from_writers(tmp_path, capsys, writer):
    asset = tmp_path / "generated.edf"
    _write_edf(asset, np.zeros((100, 16)), fs=250)
    cfg = edf_config()
    alias = "linked-file"
    if writer == "anchor_tmp":
        alias = "anchor-0000000001.json.tmp"
    (tmp_path / alias).hardlink_to(asset)
    if writer == "metrics":
        cfg["service"]["metrics_file"] = "./generated.edf"
    elif writer in ("jsonl", "arrow", "parquet", "os_text"):
        cfg["exporters"]["events"] = dict(type=writer, path=alias)
        if writer == "os_text":
            cfg["exporters"]["events"]["backend"] = "stub"
    else:
        cfg["processors"] = {"p": {
            "provenance": dict(type="provenance", path=alias),
            "subject_index": dict(type="privacy", policy="policy.json", key_env="UNUSED", subject_index=alias),
            "save_profile": dict(type="guard", profile=alias, save_profile=True),
            "ledger": dict(type="trust", config="guard.json", ledger=dict(path=alias)),
            "anchor_tmp": dict(type="trust", config="guard.json", ledger=dict(
                path="ledger.jsonl", anchor=dict(dir=".", key_env="UNUSED"))),
        }[writer]}
        if writer == "subject_index":
            (tmp_path / "policy.json").write_text("{}")
        cfg["pipelines"]["capture"]["processors"] = ["p"]
    assert_protected(tmp_path, cfg, asset, capsys)


@pytest.mark.parametrize("kind", ["recording", "card", "weights", "checkpoint"])
def test_per_session_output_aliases_input(tmp_path, capsys, kind):
    cfg = edf_config()
    opts = cfg["receivers"]["source"]["options"]
    cards = tmp_path / "models"
    cards.mkdir()
    opts["model"] = "models/card.json"
    (cards/"card.json").write_text(json.dumps({"weights": "../weights.json"}))
    (tmp_path/"weights.json").write_bytes(b"generated weights fixture")
    asset = {"recording": tmp_path/"generated.edf", "card": cards/"card.json",
             "weights": tmp_path/"weights.json", "checkpoint": tmp_path/"checkpoint.bin"}[kind]
    if kind == "checkpoint":
        cfg["receivers"]["source"].update(adapter="spanishbcbl-meg", options=dict(
            path="generated.npy", subject="s", session="1", run_name="run", frame_period_s=.02,
            checkpoint=asset.name))
    if not asset.exists():
        asset.write_bytes(b"generated source")
    subdir = tmp_path / "capture-fixture"
    subdir.mkdir()
    os.link(asset, subdir/"fixture.jsonl")
    cfg["exporters"]["events"]["path"] = "capture-{session}/{session}.jsonl"
    assert_protected(tmp_path, cfg, asset, capsys)


@pytest.mark.parametrize("after_build", [False, True])
def test_link_created_after_config_check(tmp_path, after_build):
    from fidetype.collector.config import ConfigError, parse
    from fidetype.collector.service import Collector

    asset = tmp_path / "generated.edf"
    asset.write_bytes(b"generated")
    parsed = parse(edf_config(), base_dir=tmp_path)
    collector = Collector(parsed) if after_build else None
    (tmp_path / "metrics.json").hardlink_to(asset)
    with pytest.raises(ConfigError, match="aliases a device source file"):
        if after_build:
            collector.start()
        else:
            Collector(parsed)
    assert asset.read_bytes() == b"generated"


def test_linked_output_directory(tmp_path, capsys):
    directory = tmp_path / "inputs"
    directory.mkdir()
    asset = directory / "generated.edf"
    asset.write_bytes(b"generated")
    link = tmp_path / "capture-fixture"
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(directory), str(link))
    else:
        link.symlink_to(directory, target_is_directory=True)
    cfg = edf_config()
    cfg["receivers"]["source"]["options"]["path"] = "inputs/generated.edf"
    cfg["exporters"]["events"]["path"] = "capture-{session}/generated.edf"
    assert_protected(tmp_path, cfg, asset, capsys)


def test_split_fif_member_protected_before_start(tmp_path, capsys):
    mne = pytest.importorskip("mne")
    info = mne.create_info(["generated"], 1000, "eeg")
    raw = mne.io.RawArray(np.zeros((1, 400_000)), info, verbose=False)
    path = tmp_path / "generated_raw.fif"
    raw.save(path, split_size="2MB", verbose=False)
    part = tmp_path / "generated_raw-1.fif"
    cfg = edf_config()
    cfg["receivers"]["source"]["adapter"] = "mne-raw"
    cfg["receivers"]["source"]["options"]["path"] = path.name
    (tmp_path / "metrics.json").hardlink_to(part)
    assert_protected(tmp_path, cfg, part, capsys)


def test_hdf5_external_storage_existing_output_preserved(tmp_path, capsys):
    h5py = pytest.importorskip("h5py")
    raw = tmp_path / "recording.bin"
    raw.write_bytes(b"synthetic")
    src = tmp_path / "session.h5"
    with h5py.File(src, "w") as f:
        f.create_dataset("emg2qwerty/timeseries", (9,), dtype="u1", external=[(str(raw), 0, 9)])
    cfg = edf_config()
    cfg["receivers"]["source"].update(adapter="emg2qwerty")
    cfg["receivers"]["source"]["options"]["path"] = src.name
    conf = tmp_path / "collector.json"
    conf.write_text(json.dumps(cfg))
    assert main(["collector", "--config", str(conf), "--check"]) == 0
    (tmp_path/"metrics.json").hardlink_to(raw)
    for flags in (["--check"], []):
        assert main(["collector", "--config", str(conf), *flags]) == 2
        assert "aliases a device source file" in capsys.readouterr().err
        assert raw.read_bytes() == b"synthetic"


def test_separate_pipeline_template_cannot_alias_device_input(tmp_path, capsys):
    cfg = edf_config()
    asset = tmp_path / "generated.edf"
    asset.write_bytes(b"generated")
    cfg["receivers"]["other"] = dict(type="file", paths=["other.jsonl"])
    cfg["pipelines"]["other"] = dict(receivers=["other"], exporters=["other"])
    cfg["exporters"]["other"] = dict(type="jsonl", path="other-{session}.jsonl", types=["end"])
    (tmp_path/"other-other-0.jsonl").hardlink_to(asset)
    assert_protected(tmp_path, cfg, asset, capsys)


def test_distinct_device_output_with_same_template_prefix_is_allowed(tmp_path):
    cfg = edf_config()
    cfg["receivers"]["source"]["options"]["path"] = "events-original.jsonl"
    from fidetype.collector.config import parse

    parse(cfg, base_dir=tmp_path)  # The native receiver writes events-fixture.jsonl.
