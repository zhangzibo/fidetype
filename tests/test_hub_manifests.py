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
    assert z["name"] == "t15_copyTask_neuralData.zip"
    assert z["bytes"] == 11051034483
    assert z["sha256"] == "fb828fa7ef937aca405d6912addc876f6747f75a8a1711f6d2052aacf34ec5b5"
    assert z["md5"] == "36fab40bd4748afca6a4d81cf7dd5456"
    assert z["dryad_metadata"] == "https://datadryad.org/api/v2/files/4150350"
    assert z["dryad_sha256"] == z["sha256"]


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


def _fake_root(monkeypatch, tmp_path):
    data = tmp_path / "root"
    (data / "sub").mkdir(parents=True)
    (data / "sub" / "a.bin").write_bytes(b"abc")
    (data / "sub" / "stray.bin").write_bytes(b"?")
    man = {"schema": hub.MANIFEST_SCHEMA, "dataset": "kt-semg", "version": "dataverse-v1.1", "form": "files",
           "files": [{"name": "sub/a.bin", "bytes": 3, "sha256": hashlib.sha256(b"abc").hexdigest()},
                     {"name": "sub/b.bin", "bytes": 1, "sha256": hashlib.sha256(b"b").hexdigest()},
                     {"name": "c.bin", "bytes": 1, "sha256": hashlib.sha256(b"c").hexdigest()}]}
    monkeypatch.setattr(hub, "load_manifest", lambda name: man)
    return data


def test_verify_fails_on_missing_manifest_files_by_default(monkeypatch, tmp_path, capsys):
    data = _fake_root(monkeypatch, tmp_path)
    assert H.main(["verify", "kt-semg", "--data", str(data)]) == 1  # 2 of 3 files missing: complete mode
    assert "missing (complete mode" in capsys.readouterr().err
    assert H.main(["verify", "kt-semg", "--data", str(data), "--partial"]) == 0
    assert H.main(["verify", "kt-semg", "--data", str(data), "--complete"]) == 1
    (data / "sub" / "b.bin").write_bytes(b"b")
    (data / "c.bin").write_bytes(b"c")
    assert H.main(["verify", "kt-semg", "--data", str(data)]) == 0
    # one file given: not a folder, so not complete mode
    assert H.main(["verify", "kt-semg", "--data", str(data / "sub" / "a.bin")]) == 0


def test_verify_reports_extra_local_files(monkeypatch, tmp_path, capsys):
    data = _fake_root(monkeypatch, tmp_path)
    (tmp_path / "root" / "other").mkdir()
    (tmp_path / "root" / "other" / "x.bin").write_bytes(b"x")  # not a manifest folder: not reported
    extra = H.extra_files(hub.get_dataset("kt-semg"), data)
    assert [r["name"] for r in extra] == ["sub/stray.bin"] and extra[0]["status"] == "extra"
    capsys.readouterr()
    H.main(["verify", "kt-semg", "--data", str(data), "--partial", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert [r["name"] for r in out["extra"]] == ["sub/stray.bin"] and out["complete_mode"] is False


def test_manifest_must_match_the_entry_that_references_it():
    assert hub.check_registry(hub.load_registry()) == []
    for dataset, form in (("spanishbcbl", "fif"), ("kt-semg", "files"), ("emg2qwerty", "extracted")):
        e = hub.get_dataset(dataset)
        f = next(x for x in e["forms"] if x["form"] == form)
        m = hub.load_manifest(f["manifest"])
        assert hub.check_manifest(m, entry=e, form=form) == []
        for k, v in (("dataset", "other"), ("version", "v0"), ("form", "zip")):
            bad = {**m, k: v}
            assert any(f".{k}:" in x and "does not match" in x for x in hub.check_manifest(bad, entry=e, form=form))
    e = copy.deepcopy(hub.get_dataset("kt-semg"))
    e["version"] = "dataverse-v9"  # the entry now disagrees with its manifest
    assert any("version" in x and "does not match" in x for x in hub.check_dataset(e))


def test_emg2qwerty_manifest_has_a_sha256_per_file():
    m = hub.load_manifest("manifests/emg2qwerty-2021-08.json")
    assert len(m["files"]) == m["n_files"] == 1136
    assert all(len(x["sha256"] or "") == 64 for x in m["files"])
    assert "note" not in m and hub.get_dataset("emg2qwerty")["forms"][0]["files"][0]["sha256"] in m["checksums"]


def test_verify_checks_emg2qwerty_per_file_hashes(monkeypatch, tmp_path, capsys):
    """Generated small files in the real manifest format: ok, then a changed byte, then a missing file."""
    data = tmp_path / "emg2qwerty-data-2021-08"
    data.mkdir()
    files = {"metadata.csv": b"session,user\n", "2020-01-01-1-keystrokes.hdf5": b"\x89HDF" * 64}
    for name, blob in files.items():
        (data / name).write_bytes(blob)
    real = hub.load_manifest("manifests/emg2qwerty-2021-08.json")
    rows = [{"name": n, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()} for n, b in sorted(files.items())]
    man = {k: real[k] for k in ("schema", "dataset", "version", "form", "checksums")} | {
        "n_files": len(rows), "total_bytes": sum(r["bytes"] for r in rows), "files": rows}
    assert hub.check_manifest(man) == []
    monkeypatch.setattr(hub, "load_manifest", lambda name: man)
    args = ["verify", "emg2qwerty", "--data", str(data), "--form", "extracted"]
    assert H.main(args) == 0
    assert "OK: every found file matches" in capsys.readouterr().err
    (data / "metadata.csv").write_bytes(b"session,uses\n")  # same size, other bytes
    assert H.main(args) == 1
    out = capsys.readouterr()
    assert "sha256-mismatch" in out.out and "metadata.csv" in out.out and "FAIL" in out.err
    (data / "metadata.csv").unlink()
    assert H.main(args) == 1
    out = capsys.readouterr()
    assert "missing" in out.out and "1 of 2 registered files are missing" in out.err
