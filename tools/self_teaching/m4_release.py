"""Private, independent M4 custodian step. No rebuild, study or approval.

publish(archive, workspace) requires permission to hash the entire original
M4-01/02 ZIP and read its directory and train/validation members only. Supply
an immutable local file and a fresh empty private directory outside the repo
and study trees, with exclusive access throughout. Keep errors private. Discard
interrupted scratch or unreceipted output and start over in a new directory.

On success seal workspace / 'extraction' read-only upstream. Independently
retain archive_sha256, manifest_sha256 and catalog_sha256 out of band before
handing off manifest bytes and the extraction to m4_inputs. The pins cover
raw ZIP bytes, default json.dumps of [session, split, size, member SHA256]
rows and default json.dumps of [session, split, key] rows respectively (UTF-8,
prep order, train then val, lexical keys). The consumer must authenticate those
pins separately, verify rights and supply the pinned lexicon. This step cannot
prove historical identity, verify labels or grant permission to proceed.
"""
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from typing import NamedTuple
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import h5py

from . import m4_inputs as m
from .rebuild import _check


class Receipt(NamedTuple):
    manifest: bytes
    manifest_sha256: str
    catalog_sha256: str
    archive_sha256: str


def _members(archive, rows):
    prefix = m.files.PREFIX
    names = [r["session"] for r in rows]
    _check(len(names) == 45 and names == sorted(set(names)))
    dirs = {f"{prefix}/", *(f"{prefix}/{name}/" for name in names)}
    excluded = {f"{prefix}/{name}/data_test.hdf5" for name in names}
    expected = {}
    for row in rows:
        name = row["session"]
        for split, count in (("train", row["n_train"]), ("val", row["n_val_select"] + row["n_val_eval"])):
            if count:
                expected[f"{prefix}/{name}/data_{split}.hdf5"] = (name, split, count)

    # Exact whitelist also rejects alternate trees, traversal and drive/case aliases.
    entries, offsets = {}, set()
    for item in archive.infolist():
        key = item.filename
        _check(key == item.orig_filename and key not in entries and item.header_offset not in offsets)
        _check(key in expected or key in dirs or key in excluded)
        _check(stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFDIR if key in dirs else stat.S_IFREG)
               and not item.external_attr & stat.FILE_ATTRIBUTE_REPARSE_POINT)
        entries[key] = item
        offsets.add(item.header_offset)
    _check(expected.keys() <= entries.keys())
    for key, (name, split, count) in expected.items():
        item = entries[key]
        # Bound disk use by the adapter's frame limits plus 1 MiB metadata per trial.
        frames = m.files.MAX_TRAIN_BINS if split == "train" else 8192
        _check(0 < item.file_size <= count * (frames * 512 * 8 + 2**20)
               and item.compress_type in (ZIP_STORED, ZIP_DEFLATED) and not item.flag_bits & 1)
        yield item, name, split, count


def _copy(archive, item, path, count):
    digest = sha256()
    with archive.open(item) as src, path.open("xb") as dst:
        while chunk := src.read(2**20):
            digest.update(chunk)
            _check(dst.write(chunk) == len(chunk))
        _check(dst.tell() == item.file_size)
    info = m.files._file(path)
    with m.files._stable(path, info) as stream:
        _check(info.st_size == item.file_size and file_digest(stream, "sha256").digest() == digest.digest())
        stream.seek(0)
        with h5py.File(stream, "r") as h5:
            _check(len(h5) == count)
            keys = sorted(h5.keys())
            for key in keys:
                _check(type(key) is str and key and key not in (".", "..") and "\\" not in key)
                m._member(h5, key, h5py.Group)
    return digest.hexdigest(), keys


def publish(archive, workspace):
    """Return a private Receipt after atomic publication of train and validation only."""
    path, dest = Path(archive), m._directory(workspace)
    _check(not any(dest.iterdir()) and path.name and ":" not in path.name and path.name == path.name.rstrip(" ."))
    m._directory(path.parent)
    info = m.files._file(path)
    _check(info.st_size == m.files.ARCHIVE_SIZE)
    entries, catalog = [], []
    with TemporaryDirectory(dir=dest) as tmp:
        root = Path(tmp) / "extraction"
        root.mkdir()
        with m.files._stable(path, info) as stream:
            pin = file_digest(stream, "sha256").hexdigest()
            _check(pin == m.files.ARCHIVE_SHA256 == m.b.ARCHIVE)
            m.files._unchanged(path, info, stream)
            stream.seek(0)
            with ZipFile(stream) as z:
                for item, name, split, count in _members(z, m.b._table()):
                    if split == "train":
                        (root / name).mkdir()
                    out = root / name / f"data_{split}.hdf5"
                    digest, keys = _copy(z, item, out, count)
                    entries.append([name, split, item.file_size, digest])
                    catalog.extend((name, split, key) for key in keys)
        manifest = json.dumps(entries).encode()
        receipt = Receipt(manifest, sha256(manifest).hexdigest(),
                          sha256(json.dumps(catalog).encode()).hexdigest(), pin)
        _check(not os.path.lexists(dest / "extraction"))
        root.rename(dest / "extraction")
    return receipt
