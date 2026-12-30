"""Generated HDF5 only. No original extraction, archives or recordings."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import h5py
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.self_teaching import m4_inputs as m
from tools.self_teaching.test_rebuild import case, comparator, SELECTED


def attest(entries):
    data = json.dumps(entries).encode()
    return dict(manifest=data, expected_manifest_sha256=sha256(data).hexdigest())


@pytest.fixture
def source(case):
    dest, fixture, _ = case
    root = dest.parent / "fresh"
    root.mkdir()
    entries = []
    for i, (name, splits) in enumerate(sorted(fixture["catalog"].items())):
        (root / name).mkdir()
        for part, keys in splits.items():
            if not keys:
                continue
            path = root / name / f"data_{part}.hdf5"
            with h5py.File(path, "x", track_order=True) as h5:
                for key in keys:
                    identity = name, part, key
                    g = h5.create_group(key)
                    g.attrs["sentence_label"] = fixture["read_label"](identity)[1]
                    if i in SELECTED:
                        g["input_features"] = fixture["read_features"](identity)[1]
            raw = path.read_bytes()
            entries.append([name, part, len(raw), sha256(raw).hexdigest()])
    args = {k: fixture[k] for k in ("expected_catalog_sha256", "archive_sha256", "cmu")}
    return root, dest, args | attest(entries)


def test_end_to_end(case, source, monkeypatch):
    root, dest, args = source
    seen = []
    original = h5py.Dataset.__getitem__

    def observe(dataset, *a, **kw):
        seen.append(dataset.name)
        return original(dataset, *a, **kw)

    with monkeypatch.context() as mp:
        mp.setattr(h5py.Dataset, "__getitem__", observe)
        receipt = m.rebuild_from_hdf5(root, dest, **args)
    # One selected session has no validation. Keys are sorted lexically then split by parity.
    order = ["1", "10", "2"]
    expected = [k for i in SELECTED for k in order + ([] if i == 19 else ["1", "2", "10"])]
    assert seen == [f"/{k}/input_features" for k in expected]
    out = dest / "snapshot"
    assert json.loads(receipt) == {p.name: sha256(p.read_bytes()).hexdigest() for p in out.iterdir()}
    ref = dest.parent / "ref"
    ref.mkdir()
    m.b.rebuild(ref, **case[1])
    report = comparator.compare(ref / "snapshot", out)
    assert report["content_match"] and report["files_compared"] == 9
    assert report["sessions_index_bytes_match"] and report["text_index_bytes_match"]


@pytest.mark.parametrize("issue", ["manifest", "archive", "lexicon", "missing", "order", "foreign", "size",
                                   "changed_last", "hardlink", "overlap", "relative", "occupied"])
def test_fail_before_hdf5(source, issue):
    root, dest, args = source
    entries = json.loads(args["manifest"])
    if issue == "manifest":
        args["manifest"] += b" "
    elif issue == "archive":
        args["archive_sha256"] = "0"*64
    elif issue == "lexicon":
        args["cmu"] += b" "
    elif issue == "changed_last":
        path = root / "toy-44" / "data_val.hdf5"
        data = path.read_bytes()
        path.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    elif issue == "hardlink":
        (root.parent / "alias").hardlink_to(root / "toy-00" / "data_train.hdf5")
    elif issue == "overlap":
        dest = root / "scratch"
        dest.mkdir()
    elif issue == "relative":
        root = Path(".")
    elif issue == "occupied":
        (dest / "prior").mkdir()
    else:
        if issue == "missing":
            entries.pop()
        elif issue == "order":
            entries.reverse()
        elif issue == "foreign":
            entries[0][1] = "../other"
        else:
            entries[0][2] += 1
        args.update(attest(entries))
    with patch.object(h5py, "File", side_effect=AssertionError), pytest.raises(ValueError):
        m.rebuild_from_hdf5(root, dest, **args)
    assert not (dest / "snapshot").exists()


@pytest.mark.parametrize("issue", ["catalog", "label", "absent", "group_alias", "group_soft", "group_external",
                                   "dataset_alias", "dataset_soft", "dataset_external", "storage", "virtual",
                                   "width", "shape"])
def test_untrusted_hdf5_before_payload(source, issue):
    root, dest, args = source
    path = root / "toy-17" / "data_train.hdf5"
    with h5py.File(path, "r+") as f:
        g = f["1"]
        if issue == "catalog":
            f.move("2", "3")
        elif issue == "label":
            g.attrs["sentence_label"] = 15
        elif issue == "absent":
            del g.attrs["sentence_label"]
        elif issue.startswith("group"):
            del f["1"]
            if issue == "group_external":
                f["1"] = h5py.ExternalLink("unavailable.h5", "/other")
            else:
                f["1"] = f["2"] if issue == "group_alias" else h5py.SoftLink("/2")
        else:
            key = "input_features"
            del g[key]
            if issue == "dataset_alias":
                g[key] = f["2"][key]
            elif issue == "dataset_soft":
                g[key] = h5py.SoftLink("/2/input_features")
            elif issue == "dataset_external":
                g[key] = h5py.ExternalLink("unavailable.h5", "/other")
            elif issue == "storage":
                g.create_dataset(key, (2, 512), dtype="f4", external=[(str(root / "unused.bin"), 0, 4096)])
            elif issue == "virtual":
                layout = h5py.VirtualLayout((2, 512), dtype=np.float32)
                layout[:] = h5py.VirtualSource(".", "/2/input_features", shape=(2, 512))
                g.create_virtual_dataset(key, layout)
            else:
                g.create_dataset(key, (2, 511) if issue == "width" else (0, 512), dtype="f4")
    entries = json.loads(args["manifest"])
    data = path.read_bytes()
    entry, = [row for row in entries if row[:2] == ["toy-17", "train"]]
    entry[2:] = len(data), sha256(data).hexdigest()
    args.update(attest(entries))
    with patch.object(h5py.Dataset, "__getitem__", side_effect=AssertionError), pytest.raises(ValueError):
        m.rebuild_from_hdf5(root, dest, **args)
    assert not list(dest.iterdir())


def test_postread_stability_before_publish(source, monkeypatch):
    root, dest, args = source
    rebuild = m.b.rebuild
    original = m.files._unchanged
    finished = False

    def done(*a, **kw):
        nonlocal finished
        receipt = rebuild(*a, **kw)
        finished = True
        return receipt

    def verify(*a):
        original(*a)
        if finished:
            raise ValueError

    monkeypatch.setattr(m.b, "rebuild", done)
    monkeypatch.setattr(m.files, "_unchanged", verify)
    with pytest.raises(ValueError):
        m.rebuild_from_hdf5(root, dest, **args)
    assert finished and not list(dest.iterdir())
