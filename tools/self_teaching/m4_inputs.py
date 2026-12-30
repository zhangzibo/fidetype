"""Private HDF5 adapter for rebuild. No extraction, discovery or study entry point.

Call rebuild_from_hdf5 with the directory immediately above the 45 sessions
and an empty, exclusive private scratch directory outside the extraction.
An independent publisher supplies manifest bytes (UTF-8 JSON list of
[session, split, byte_count, lowercase_sha256] in prep table order, train
then val, omitting val for zero validation count), its separately retained
SHA256 and rebuild's ordered catalog pin. Use the verified ZIP digest and
original CMUdict bytes. Keep inputs, receipts, exceptions and output private.

The caller must verify rights, original ZIP size and digest, fresh extraction
and exact mapping to immutable, trusted local files. Hashing the named HDF5
files covers all their bytes. Only the seven required sessions supply feature
arrays. As in rebuild, compare the new snapshot before using the returned
manifest. Discard interrupted scratch and never retry into occupied output.
"""
from contextlib import ExitStack
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import h5py

from tools.t15_coverage import repeats as files
from . import rebuild as b


def _directory(path):
    path = Path(path)
    b._check(path.is_absolute() and not path.drive.startswith("\\\\")
             and not path.is_relative_to(b.REPO) and "derived" not in (s.lower() for s in path.parts))
    files._directory(path)
    b._check(path.resolve(strict=True) == path)
    return path


def _sources(root, rows, manifest, pin, stack):
    b._check(type(manifest) is bytes and type(pin) is str and sha256(manifest).hexdigest() == pin)
    entries = json.loads(manifest.decode("utf-8"))
    expected = [(r["session"], split, count) for r in rows for split, count in
                (("train", r["n_train"]), ("val", r["n_val_select"] + r["n_val_eval"])) if count]
    b._check(type(entries) is list and len(entries) == len(expected))
    streams, seen = {}, set()
    for entry, (name, split, count) in zip(entries, expected, strict=True):
        b._check(type(entry) is list and len(entry) == 4 and entry[:2] == [name, split])
        size, digest = entry[2:]
        b._check(type(size) is int and size > 0 and type(digest) is str and re.fullmatch("[a-f0-9]{64}", digest))
        path = _directory(root / name) / f"data_{split}.hdf5"
        info = files._file(path)
        physical = (info.st_dev, info.st_ino)
        b._check(info.st_size == size and physical not in seen)
        seen.add(physical)
        stream = stack.enter_context(files._stable(path, info))
        b._check(file_digest(stream, "sha256").hexdigest() == digest)
        stream.seek(0)
        streams[name, split] = stream, count
    return streams


def _member(parent, name, kind):
    b._check(type(parent.get(name, getlink=True)) is h5py.HardLink)
    obj = parent[name]
    b._check(type(obj) is kind and obj.file.id == parent.file.id and h5py.h5o.get_info(obj.id).rc == 1
             and obj.name == parent.name.rstrip("/") + "/" + name)
    return obj


def _features(group, split):
    data = _member(group, "input_features", h5py.Dataset)
    creation = data.id.get_create_plist()
    b._check(creation.get_layout() != h5py.h5d.VIRTUAL and not creation.get_external_count())
    limit = files.MAX_TRAIN_BINS if split == "train" else 8192  # validation_noise.audit._array bound
    b._check(data.ndim == 2 and data.shape[1] == 512 and 0 < data.shape[0] <= limit
             and data.dtype.kind in "iuf" and data.dtype.itemsize <= 8)
    return data[()]


def rebuild_from_hdf5(extraction, workspace, *, manifest, expected_manifest_sha256,
                      expected_catalog_sha256, archive_sha256, cmu):
    """Return rebuild's private manifest bytes. Both input pins must come from outside this adapter."""
    root, dest = _directory(extraction), _directory(workspace)
    b._check(not root.is_relative_to(dest) and not dest.is_relative_to(root) and not any(dest.iterdir()))
    b._check(type(archive_sha256) is str and archive_sha256 == b.ARCHIVE
             and type(cmu) is bytes and sha256(cmu).hexdigest() == b.CMU)
    rows = b._table()
    needed = {rows[i]["session"] for i in b.SESSIONS}
    catalog = {r["session"]: {"train": (), "val": ()} for r in rows}
    # Close all HDF5 handles and pass every _stable post-read check before publication.
    with TemporaryDirectory(dir=dest) as staging:
        with ExitStack() as stack:
            streams = _sources(root, rows, manifest, expected_manifest_sha256, stack)
            opened = {}
            for (name, split), (stream, count) in streams.items():
                h5 = stack.enter_context(h5py.File(stream, "r"))
                b._check(len(h5) == count)
                catalog[name][split] = tuple(h5.keys())
                opened[name, split] = h5

            def read(identity, *, features=False):
                session, part, key = identity
                b._check(key in catalog[session][part] and (not features or session in needed))
                group = _member(opened[session, part], key, h5py.Group)
                observed = session, part, group.name[1:]
                if features:
                    return observed, _features(group, part)
                b._check("sentence_label" in group.attrs)
                attr = group.attrs.get_id("sentence_label")
                b._check(attr.shape == () and h5py.check_string_dtype(attr.dtype) is not None)
                text = group.attrs["sentence_label"]
                if isinstance(text, bytes):
                    text = text.decode("utf-8")
                b._check(isinstance(text, str) and text.strip() and text.encode("utf-8"))
                return observed, text

            receipt = b.rebuild(staging, catalog=catalog, expected_catalog_sha256=expected_catalog_sha256,
                                archive_sha256=archive_sha256, cmu=cmu, read_label=read,
                                read_features=lambda identity: read(identity, features=True))
        b._check(not os.path.lexists(dest / "snapshot"))
        (Path(staging) / "snapshot").rename(dest / "snapshot")
    return receipt
