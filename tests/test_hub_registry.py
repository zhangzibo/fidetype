"""Hub dataset registry (P13-01): the committed registry is valid and the checks catch bad entries."""

from __future__ import annotations

import copy
import json
import runpy

from fidetype.benchmark import hub
from fidetype.benchmark import tracks


def test_committed_registry_is_valid():
    reg = hub.load_registry()
    assert hub.check_registry(reg) == []
    roles = {d["hub_role"] for d in reg["datasets"]}
    assert {"meg", "implant", "emg"} <= roles  # P13 exit criterion: three tracks (MEG, implant, EMG)


def test_registered_dataset_fields_in_track_info(capsys):
    # Later registry versions may also list these tracks. A v0.2 track reports
    # the version used for its frozen split.
    versions = {"b2t25-t15": "dryad-2025-07-03", "b2t24-t12": "zenodo-8047896",
                "willett-hw": "dryad-v5-2021-10-15", "toronto-semg": "borealis-v1-file-836662",
                "kt-semg": "dataverse-v1.1", "spanishbcbl-meg": "hf-snapshot-2026-11-08",
                "emg2qwerty": "2021-08"}
    assert versions.keys() == tracks.TRACKS.keys()
    for slug, version in versions.items():
        assert tracks.main(["info", slug]) == 0
        info = json.loads(capsys.readouterr().out)
        d = hub.get_dataset(info["dataset"], version)
        assert {"track": slug, "split_version": "tracks-v0.2"} in d["tracks"]
        assert info["dataset_title"] == d["title"]
        assert info["citation"] == d["citation"]["text"]
        assert info["attribution"] == d["licence"]["attribution"]
        assert info["research_only"] == d["licence"]["research_only"]
        for name in ("url", "language", "modality"):
            assert info[name] == d[name]
        split = tracks.load_split(slug)
        assert (info["dataset"], info["licence"], info["research_only"], info["split_digest"]) == (
            split["dataset"], split["licence"], split["research_only"], split["digest"])


def test_checks_catch_bad_entries():
    good = hub.get_dataset("spanishbcbl")
    bad = copy.deepcopy(good)
    bad["licence"]["research_only"] = False          # NC licence must be research-only
    bad["personal_data"]["rehost"] = True             # the hub never re-hosts data
    bad["adapters"][0]["module"] = "brain2qwerty.x"   # only our own adapters
    bad["tracks"][0]["split_version"] = "v2"
    errs = " | ".join(hub.check_dataset(bad))
    for part in ("research_only must be true", "rehost", "fidetype module", "split_version"):
        assert part in errs
    assert hub.check_dataset(good) == []


def test_track_info_keeps_original_dataset_version(monkeypatch, capsys):
    registry = hub.load_registry()
    original = hub.get_dataset("brain-to-text-25", "dryad-2025-07-03")
    later = copy.deepcopy(original)
    later["version"] = "later-generated-version"
    later["citation"]["text"] = "Generated revised citation."
    registry["datasets"].append(later)
    assert hub.check_registry(registry) == []
    monkeypatch.setattr(hub, "load_registry", lambda: registry)
    # Construct the track table against the two-version registry in isolation.
    module = runpy.run_path(tracks.__file__, run_name="fidetype.benchmark._test_tracks")
    assert module["main"](["info", "b2t25-t15"]) == 0
    assert json.loads(capsys.readouterr().out)["citation"] == original["citation"]["text"]
