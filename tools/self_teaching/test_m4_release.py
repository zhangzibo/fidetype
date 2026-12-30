"""Generated ZIP and HDF5 fixtures only, in exclusive temporary scratch."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import h5py
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.self_teaching import m4_release as release
from tools.self_teaching.test_m4_inputs import case, comparator, source

m = release.m


@pytest.fixture
def bundle(source, case, monkeypatch):
    root, dest, args = source
    scratch = dest.parent / "custodian"
    scratch.mkdir()
    archive = dest.parent / "toy.zip"
    prefix = m.files.PREFIX
    members = {f"{prefix}/{name}/data_{split}.hdf5": root / name / f"data_{split}.hdf5"
               for name, split, *_ in json.loads(args["manifest"])}
    expected = list(members)
    members[f"{prefix}/toy-00/data_test.hdf5"] = b"excluded"

    def seal(extra=None):
        with ZipFile(archive, "x", compression=ZIP_DEFLATED) as z:
            z.mkdir(prefix)
            z.mkdir(f"{prefix}/toy-00")
            for key, data in reversed(members.items()):
                z.writestr(key, data if isinstance(data, bytes) else data.read_bytes())
            if extra is not None:
                z.writestr(extra, b"unexpected")
        pin = sha256(archive.read_bytes()).hexdigest()
        monkeypatch.setattr(m.files, "ARCHIVE_SIZE", archive.stat().st_size)
        monkeypatch.setattr(m.files, "ARCHIVE_SHA256", pin)
        monkeypatch.setattr(m.b, "ARCHIVE", pin)
        args["archive_sha256"] = case[1]["archive_sha256"] = pin

    return archive, scratch, members, expected, seal


def test_private_handoff(bundle, source, case):
    archive, scratch, _, expected, seal = bundle
    seal()
    opened = []
    original = ZipFile.open

    def observe(self, item, *a, **kw):
        opened.append(item.filename)
        assert item.filename == expected[len(opened) - 1]
        return original(self, item, *a, **kw)

    with patch.object(ZipFile, "open", observe), \
            patch.object(h5py.Dataset, "__getitem__", side_effect=AssertionError), \
            patch.object(h5py.AttributeManager, "__getitem__", side_effect=AssertionError):
        receipt = release.publish(archive, scratch)
    assert opened == expected and len(opened) == 89
    root = scratch / "extraction"
    assert sorted(p.relative_to(scratch).as_posix() for p in root.rglob("*") if p.is_file()) == sorted(
        "extraction/" + k.split("/", 1)[1] for k in expected)
    # Independent pins from pre-ZIP fixtures. The publisher never invokes the adapter.
    _, dest, args = source
    assert not any(dest.iterdir())
    assert receipt.manifest == args["manifest"]
    assert receipt.archive_sha256 == args["archive_sha256"]
    assert receipt.manifest_sha256 == args["expected_manifest_sha256"]
    assert receipt.catalog_sha256 == args["expected_catalog_sha256"]
    inputs = args | dict(manifest=receipt.manifest)
    for field in ("expected_manifest_sha256", "expected_catalog_sha256", "archive_sha256"):
        with pytest.raises(ValueError), patch.object(h5py.Dataset, "__getitem__", side_effect=AssertionError):
            m.rebuild_from_hdf5(root, dest, **(inputs | {field: "0" * 64}))
        assert not any(dest.iterdir())
    m.rebuild_from_hdf5(root, dest, **inputs)
    ref = dest.parent / "reference"
    ref.mkdir()
    m.b.rebuild(ref, **case[1])
    result = comparator.compare(ref / "snapshot", dest / "snapshot")
    assert result["content_match"] and result["files_compared"] == 9
    assert result["sessions_index_bytes_match"] and result["text_index_bytes_match"]
    with pytest.raises(ValueError):
        release.publish(archive, scratch)


@pytest.mark.parametrize("issue", ["size", "tamper", "hardlink", "relative", "occupied"])
def test_before_zip_parse(bundle, issue):
    archive, scratch, _, _, seal = bundle
    seal()
    if issue == "size":
        with archive.open("ab") as stream:
            stream.write(b"x")
    elif issue == "tamper":
        # Even a change solely to the excluded member's compressed bytes fails.
        with ZipFile(archive) as z:
            entry = z.infolist()[2]
            assert entry.filename.endswith("data_test.hdf5")
        with archive.open("r+b") as stream:
            offset = entry.header_offset + 30 + len(entry.filename)
            stream.seek(offset)
            byte = stream.read(1)[0]
            stream.seek(offset)
            stream.write(bytes([byte ^ 1]))
    elif issue == "hardlink":
        os.link(archive, archive.with_suffix(".link"))
    elif issue == "relative":
        archive = Path(archive.name)
    else:
        (scratch / "taken").mkdir()
    before = list(scratch.iterdir())
    with patch.object(release, "ZipFile", side_effect=AssertionError), pytest.raises(ValueError):
        release.publish(archive, scratch)
    assert list(scratch.iterdir()) == before


@pytest.mark.parametrize("issue", ["duplicate", "case", "traversal", "nested", "unexpected_val",
                                   "missing", "link", "extra_session", "oversize"])
def test_reject_member(bundle, issue):
    archive, scratch, members, expected, seal = bundle
    key = expected[0]
    extra = None
    if issue == "duplicate":
        with pytest.warns(UserWarning, match="Duplicate"):
            seal(key)
    else:
        if issue == "case":
            extra = key.upper()
        elif issue == "traversal":
            extra = "../" + key
        elif issue == "nested":
            extra = "other/" + key
        elif issue == "unexpected_val":
            extra = key.replace("toy-00", "toy-19").replace("train", "val")
        elif issue == "missing":
            del members[expected[-1]]
        elif issue == "link":
            del members[key]
            extra = ZipInfo(key)
            extra.external_attr = stat.S_IFLNK << 16
        elif issue == "extra_session":
            extra = key.replace("toy-00", "toy-99")
        elif issue == "oversize":
            members[key] = bytes(33 * 2**20)
        seal(extra)
    with pytest.raises(ValueError), patch.object(ZipFile, "open", side_effect=AssertionError):
        release.publish(archive, scratch)
    assert not any(scratch.iterdir())


@pytest.mark.parametrize("issue", ["count", "alias", "soft", "external", "not_group", "changed"])
def test_late_failure_leaves_no_output(bundle, issue):
    archive, scratch, members, expected, seal = bundle
    with h5py.File(members[expected[-1]], "r+") as h5:
        if issue != "changed":
            del h5["2"]
        if issue == "alias":
            h5["2"] = h5["1"]
        elif issue == "soft":
            h5["2"] = h5py.SoftLink("/1")
        elif issue == "external":
            h5["2"] = h5py.ExternalLink("unopened", "/1")
        elif issue == "not_group":
            h5["2"] = 0
    seal()
    original = release._copy

    def late(z, item, *args):
        result = original(z, item, *args)
        if item.filename == expected[-1] and issue == "changed":
            with archive.open("ab") as stream:
                stream.write(b"x")
        return result

    with patch.object(release, "_copy", late), pytest.raises(ValueError):
        release.publish(archive, scratch)
    assert not any(scratch.iterdir())
