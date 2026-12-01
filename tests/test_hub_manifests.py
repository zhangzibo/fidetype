"""Hub registry: entries for all seven v0.2 datasets, archive checksums and per-file manifests (2026-11-30)."""

from __future__ import annotations

import copy
import hashlib
import json

import pytest

from fidetype.benchmark import hub
from fidetype.benchmark.hub import cli as H
from fidetype.benchmark.tracks import TRACKS


def test_every_v02_track_has_a_registered_dataset():
    reg = hub.load_registry()
    tracks = {t["track"] for d in reg["datasets"] if d["status"] == "registered" for t in d["tracks"]}
    v02 = {k for k, t in TRACKS.items() if getattr(t, "slug", k) == k}
    assert v02 <= tracks, sorted(v02 - tracks)


def test_no_form_is_left_without_a_checksum_or_manifest():
    for d in hub.load_registry()["datasets"]:
        for f in d["forms"]:
            for fl in f.get("files", []):
                assert not (set("*?[") & set(fl["name"])), (d["id"], fl["name"])  # no unverifiable pattern
                assert fl.get("sha256") or d["id"] == "-", (d["id"], fl["name"])


def test_b2t25_hdf5_zip_has_a_checksum():
    d = hub.get_dataset("brain-to-text-25")
    (z,) = next(f for f in d["forms"] if f["form"] == "hdf5")["files"]
    assert z["bytes"] == 11051034483 and len(z["sha256"]) == 64


@pytest.mark.parametrize("dataset,form,n", [("spanishbcbl", "fif", 315), ("kt-semg", "files", 88),
                                            ("emg2qwerty", "extracted", 1136)])
def test_manifests_are_valid(dataset, form, n):
    f = next(x for x in hub.get_dataset(dataset)["forms"] if x["form"] == form)
    m = hub.load_manifest(f["manifest"])
    assert hub.check_manifest(m) == [] and m["n_files"] == len(m["files"]) == n
    assert m["dataset"] == dataset and m["form"] == form
    if dataset == "spanishbcbl":
        assert all(x["sha256"] for x in m["files"])
        assert sum(x["name"].endswith(".fif") for x in m["files"]) == 231


def test_manifest_checks_catch_problems():
    m = hub.load_manifest("manifests/kt-semg-dataverse-v1.1.json")
    bad = copy.deepcopy(m)
    bad["files"][0]["name"] = "../x"
    bad["files"][1]["sha256"] = "XYZ"
    bad["files"][2]["sha256"] = None  # no note at manifest level
    bad["n_files"] = 1
    errs = " | ".join(hub.check_manifest(bad))
    for part in ("relative path", "64 lower-case hex", "a note must say", "n_files"):
        assert part in errs
    with pytest.raises(ValueError):
        hub.load_manifest("../datasets-0.1.json")
    e = copy.deepcopy(hub.get_dataset("kt-semg"))
    e["forms"][0]["manifest"] = "manifests/does-not-exist.json"
    assert any("manifest" in x for x in hub.check_dataset(e))


def test_verify_with_a_manifest(monkeypatch, tmp_path):
    data = tmp_path / "root"
    (data / "sub").mkdir(parents=True)
    (data / "sub" / "a.bin").write_bytes(b"abc" * 100)
    (data / "b.bin").write_bytes(b"xyz")
    man = {"schema": hub.MANIFEST_SCHEMA, "note": "sizes only for b",
           "files": [{"name": "sub/a.bin", "bytes": 300, "sha256": hashlib.sha256(b"abc" * 100).hexdigest()},
                     {"name": "b.bin", "bytes": 3, "sha256": None},
                     {"name": "c.bin", "bytes": 1, "sha256": None}]}
    assert hub.check_manifest(man) == []
    monkeypatch.setattr(hub, "load_manifest", lambda name: man)
    entry = copy.deepcopy(hub.get_dataset("kt-semg"))
    rows = {r["name"]: r for r in H.verify_files(entry, data)}
    assert rows["sub/a.bin"]["status"] == "ok" and rows["b.bin"]["status"] == "no-checksum"
    assert rows["c.bin"]["status"] == "missing"
    assert {r["status"] for r in H.verify_files(entry, data, sizes_only=True)} == {"size-ok", "missing"}
    one = H.verify_files(entry, data / "sub" / "a.bin")
    assert [(r["name"], r["status"]) for r in one] == [("sub/a.bin", "ok")]
    (data / "sub" / "a.bin").write_bytes(b"abd" * 100)
    assert H.verify_files(entry, data)[0]["status"] == "sha256-mismatch"


def test_show_lists_the_manifest(capsys):
    assert H.main(["show", "spanishbcbl"]) == 0
    out = capsys.readouterr().out
    assert "per-file manifest manifests/spanishbcbl-hf-snapshot-2026-11-08.json: 315 files" in out
    assert H.main(["show", "emg2qwerty", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["licence"]["share_alike"] is True
