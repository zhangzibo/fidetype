"""Generated archives and a temporary registry only."""

import gzip
import hashlib
import importlib.util
import io
import json
import os
import tarfile
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("make_hub_manifests", Path(__file__).with_name("make_hub_manifests.py"))
hub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hub)

ROOT = "emg2qwerty-data-2021-08"
FILES = {"metadata.csv": b"a,b\n", "sample.hdf5": b"xyz" * 400_000}
MEMBERS = [(ROOT + "/" + name, data, tarfile.REGTYPE) for name, data in FILES.items()]


def archive_bytes(members):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, data, kind in [(ROOT, b"", tarfile.DIRTYPE), *members]:
            info = tarfile.TarInfo(name)
            info.type = kind
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return gzip.compress(buf.getvalue(), mtime=0)


def pin(archive, data):
    archive.write_bytes(data)
    file = {"name": ROOT + ".tar.gz", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    forms = [{"form": "tar.gz", "files": [file]},
             {"form": "extracted", "manifest": "manifests/emg2qwerty-2021-08.json"}]
    registry = {"schema": "fidetype.hub.registry/0.1",
                "datasets": [{"id": "emg2qwerty", "version": "2021-08", "forms": forms}]}
    (archive.parent / "datasets-0.1.json").write_text(json.dumps(registry), encoding="utf-8")


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(hub, "OUT", tmp_path / "manifests")
    hub.OUT.mkdir()
    target = hub.OUT / "emg2qwerty-2021-08.json"
    rows = [{"name": name, "bytes": len(data), "sha256": None} for name, data in FILES.items()]
    target.write_text(json.dumps({
        "schema": hub.SCHEMA, "dataset": "emg2qwerty", "version": "2021-08", "form": "extracted",
        "note": "sizes only", "files": rows, "n_files": len(rows), "total_bytes": sum(map(len, FILES.values())),
    }), encoding="utf-8")
    archive = tmp_path / "copy.tar.gz"
    pin(archive, archive_bytes(MEMBERS[::-1]))
    return archive, target


def run(archive):
    return hub.main(["emg2qwerty", "--archive", str(archive)])


def rejected(archive, target):
    before = target.read_bytes()
    with pytest.raises(SystemExit) as error:
        run(archive)
    assert error.value.code == 2
    assert target.read_bytes() == before
    assert list(target.parent.iterdir()) == [target]


def test_standalone_deterministic_streaming(local, monkeypatch):
    archive, target = local
    registry = archive.parent / "datasets-0.1.json"
    original = registry.read_bytes()
    for method in ("extract", "extractall", "getmembers"):
        monkeypatch.setattr(tarfile.TarFile, method, lambda *a, **kw: pytest.fail("must stream"))
    other = target.with_name("other.json")
    other.write_bytes(b"untouched")
    assert run(archive) == 0
    saved = target.read_bytes()
    result = json.loads(saved)
    assert result["files"] == [{"name": k, "bytes": len(v), "sha256": hashlib.sha256(v).hexdigest()}
                               for k, v in FILES.items()]
    assert "note" not in result
    assert hashlib.sha256(archive.read_bytes()).hexdigest() in result["checksums"]
    assert run(archive) == 0
    assert target.read_bytes() == saved
    with pytest.raises(SystemExit, match="discard"):
        hub.build(archive.parent / "absent", archive.parent)
    assert target.read_bytes() == saved
    assert registry.read_bytes() == original and other.read_bytes() == b"untouched"


@pytest.mark.parametrize("case", ["size", "digest", "missing", "ambiguous", "manifest"])
def test_pin_checked_before_parsing(local, monkeypatch, case):
    archive, target = local
    registry = archive.parent / "datasets-0.1.json"
    obj = json.loads(registry.read_bytes())
    forms = obj["datasets"][0]["forms"]
    if case == "size":
        archive.write_bytes(archive.read_bytes()[:-1])
    elif case == "digest":
        archive.write_bytes(b"x" + archive.read_bytes()[1:])
    elif case == "missing":
        del forms[0]["files"][0]["sha256"]
    elif case == "ambiguous":
        forms.append(forms[0])
    else:
        forms[1]["manifest"] = "other.json"
    registry.write_text(json.dumps(obj), encoding="utf-8")
    monkeypatch.setattr(hub, "_emg_members", lambda *a: pytest.fail("unverified archive parsed"))
    rejected(archive, target)


@pytest.mark.parametrize("case", ["missing", "duplicate", "extra", "size", "root", "traversal",
                                  "symlink", "hardlink", "crc", "truncated", "second_tar"])
def test_pinned_but_inconsistent(local, case):
    archive, target = local
    name, payload, regular = MEMBERS[0]
    edits = {
        "missing": [], "duplicate": [MEMBERS[0]] * 2,
        "extra": [MEMBERS[0], (ROOT + "/other", b"", regular)],
        "size": [(name, payload + b"!", regular)], "root": [("metadata.csv", payload, regular)],
        "traversal": [(ROOT + "/../" + name, payload, regular)],
        "symlink": [(name, payload, tarfile.SYMTYPE)], "hardlink": [(name, payload, tarfile.LNKTYPE)],
    }
    data = archive_bytes([MEMBERS[1], *edits.get(case, MEMBERS[:1])])
    if case == "crc":
        data = data[:-8] + bytes([data[-8] ^ 1]) + data[-7:]
    elif case == "truncated":
        data = data[:-1]
    elif case == "second_tar":
        data += archive_bytes(MEMBERS)
    pin(archive, data)
    rejected(archive, target)


@pytest.mark.parametrize("case", ["duplicate", "total", "conflict"])
def test_invalid_baseline(local, case):
    archive, target = local
    obj = json.loads(target.read_bytes())
    if case == "duplicate":
        obj["files"][1]["name"] = "metadata.csv"
    elif case == "total":
        obj["total_bytes"] += 1
    else:
        obj["files"][1]["sha256"] = "0" * 64
    target.write_text(json.dumps(obj), encoding="utf-8")
    rejected(archive, target)


def test_second_pass_rechecks_compressed_bytes(local, monkeypatch):
    archive, target = local
    parse = hub._emg_members

    def changed(reader, expected):
        # Different gzip timestamp, identical members and archive length.
        with archive.open("r+b") as writable:
            writable.seek(4)
            writable.write(b"\x01")
        parse(reader, expected)
        assert reader.raw.tell() == archive.stat().st_size
        assert reader.digest.hexdigest() == hashlib.sha256(archive.read_bytes()).hexdigest()

    monkeypatch.setattr(hub, "_emg_members", changed)
    rejected(archive, target)


@pytest.mark.parametrize("case", ["registry", "manifest"])
def test_preserve_concurrent_edits(local, monkeypatch, case):
    archive, target = local
    parse = hub._emg_members
    path = target if case == "manifest" else archive.parent / "datasets-0.1.json"
    updated = json.loads(path.read_bytes())
    if case == "registry":
        updated["datasets"][0]["forms"][0]["files"][0]["sha256"] = "1" * 64
    else:
        updated["note"] = "new revision"
    original = target.read_bytes()

    def changed(reader, expected):
        parse(reader, expected)
        path.write_text(json.dumps(updated), encoding="utf-8")

    monkeypatch.setattr(hub, "_emg_members", changed)
    with pytest.raises(SystemExit) as error:
        run(archive)
    assert error.value.code == 2
    assert json.loads(path.read_bytes()) == updated
    if case == "registry":
        assert target.read_bytes() == original
    assert list(target.parent.iterdir()) == [target]


def test_failed_replace_leaves_original(local, monkeypatch):
    def fail(*args):
        raise OSError("interrupted publication")

    monkeypatch.setattr(Path, "replace", fail)
    rejected(*local)


# The archive was not kept: hash the extracted folder after a recorded archive SHA-256 matches the pin.

@pytest.fixture
def extracted(local, tmp_path):
    archive, target = local
    folder = tmp_path / "extracted" / ROOT
    folder.mkdir(parents=True)
    for name, data in FILES.items():
        (folder / name).write_bytes(data)
    record = tmp_path / "verify.log"
    record.write_text(f"pass1 start\n{hashlib.sha256(archive.read_bytes()).hexdigest()} *-\n1136 list\n",
                      encoding="utf-8")
    archive.unlink()  # the extracted path must not need the archive
    return folder, record, target


def run_extracted(folder, record, *extra):
    return hub.main(["emg2qwerty-extracted", "--root", str(folder), "--archive-record", str(record), *extra])


def rejected_extracted(folder, record, target, *extra):
    before = target.read_bytes()
    with pytest.raises(SystemExit) as error:
        run_extracted(folder, record, *extra)
    assert error.value.code == 2
    assert target.read_bytes() == before
    assert list(target.parent.iterdir()) == [target]


def test_extracted_writes_hashes_and_is_idempotent(extracted, tmp_path):
    folder, record, target = extracted
    cache = tmp_path / "cache.jsonl"
    assert run_extracted(folder, record, "--cache", str(cache)) == 0
    saved = target.read_bytes()
    result = json.loads(saved)
    assert result["files"] == [{"name": k, "bytes": len(v), "sha256": hashlib.sha256(v).hexdigest()}
                               for k, v in FILES.items()]
    assert "note" not in result and "archive was not kept" in result["checksums"]
    assert len(cache.read_text(encoding="utf-8").splitlines()) == len(FILES)
    assert run_extracted(folder, record, "--cache", str(cache)) == 0  # resumed from the cache: same result
    assert target.read_bytes() == saved
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == FILES  # read only


def test_extracted_cache_row_of_a_changed_file_is_ignored(extracted, tmp_path):
    folder, record, target = extracted
    cache = tmp_path / "cache.jsonl"
    st = (folder / "metadata.csv").stat()
    cache.write_text(json.dumps({"name": "metadata.csv", "bytes": st.st_size, "mtime_ns": st.st_mtime_ns + 1,
                                 "sha256": "0" * 64}) + "\n", encoding="utf-8")
    assert run_extracted(folder, record, "--cache", str(cache)) == 0
    row, = (r for r in json.loads(target.read_bytes())["files"] if r["name"] == "metadata.csv")
    assert row["sha256"] == hashlib.sha256(FILES["metadata.csv"]).hexdigest()


@pytest.mark.parametrize("case", ["wrong", "absent", "conflict", "other_name"])
def test_extracted_checks_the_archive_record_first(extracted, monkeypatch, case):
    folder, record, target = extracted
    good = record.read_text(encoding="utf-8")
    digest = good.split()[2]
    record.write_text({"wrong": f"{'1' * 64} *-\n", "absent": "no digest here\n",
                       "conflict": good + f"{'2' * 64}  {ROOT}.tar.gz\n",
                       "other_name": f"{digest}  other.tar.gz\n"}[case], encoding="utf-8")
    monkeypatch.setattr(hub, "_file_digest", lambda *a: pytest.fail("hashed before the archive check"))
    rejected_extracted(folder, record, target)


@pytest.mark.parametrize("case", ["missing", "extra", "size", "subdir", "no_root"])
def test_extracted_folder_must_match_the_manifest(extracted, monkeypatch, case):
    folder, record, target = extracted
    if case == "missing":
        (folder / "metadata.csv").unlink()
    elif case == "extra":
        (folder / "other.hdf5").write_bytes(b"")
    elif case == "size":
        (folder / "metadata.csv").write_bytes(b"a,b,c\n")
    elif case == "subdir":
        (folder / "nested").mkdir()
    else:
        folder = folder.with_name("absent")
    monkeypatch.setattr(hub, "_file_digest", lambda *a: pytest.fail("hashed an unchecked folder"))
    rejected_extracted(folder, record, target)


def test_extracted_conflicting_existing_hash(extracted):
    folder, record, target = extracted
    obj = json.loads(target.read_bytes())
    obj["files"][0]["sha256"] = "0" * 64
    target.write_text(json.dumps(obj), encoding="utf-8")
    rejected_extracted(folder, record, target)


def test_extracted_file_changed_during_hashing(extracted, monkeypatch):
    folder, record, target = extracted
    digest = hub._file_digest

    def touch(path, rate):
        out = digest(path, rate)
        os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 10**9))
        return out

    monkeypatch.setattr(hub, "_file_digest", touch)
    rejected_extracted(folder, record, target)
