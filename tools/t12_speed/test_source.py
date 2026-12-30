"""Generated positions and features only. No source files or label payloads."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from fidetype.benchmark import tracks
from tools.t12_speed import selection, source


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pin(inventory):
    return digest(json.dumps(["t12-source-v1", inventory], separators=(",", ":")).encode())


def raw(day, i):
    x = np.full((2 + i % 2, 512), day * 1000 + i, np.float32, order="F" if i % 2 else "C")
    x[:, 1] += np.arange(len(x))
    return x


@pytest.fixture(scope="module")
def generated():
    track = "b2t24-t12"
    inventory, units = [], []
    for day in range(1, 25):
        session = f"t12.2100.01.{day:02}"
        file = digest(session.encode())
        n, cal = (320, 40) if day <= 20 else (375, 20)
        for i in range(n + cal):
            key = f"{session}|train|{i}"
            unit = tracks.LocalUnit("trial", key, session, "", "train" if i < n else "cal")
            units.append(unit)
            entry = unit.entry(track)
            x = raw(day, i)
            order = "F" if x.flags.f_contiguous else "C"
            inventory.append(source.Position(
                session, file, i, i // 40 if i < n else 20, len(x), digest(key.encode()),
                entry["h"], entry["fp"], order, digest(x.tobytes(order=order))))
    # SDK structural validation requires a scored set. This marker has no source position.
    units.append(tracks.LocalUnit("trial", "synthetic-marker", "unused", "", "test"))
    return tuple(inventory), tracks.make_split(track, units)


@pytest.fixture
def inventory(generated, monkeypatch):
    rows, split = generated
    monkeypatch.setattr(tracks, "load_split", lambda track: split)
    encoded = json.dumps(split, sort_keys=True, separators=(",", ":")).encode()
    monkeypatch.setattr(selection, "_REGISTRY", digest(encoded))
    return rows


def forbidden(*args):
    pytest.fail("unexpected feature access")


@pytest.mark.parametrize("role,n_read,n_out", [("fit", 6460, 6460), ("selection", 960, 480), ("cal", 1360, 880)])
def test_bound_stream(inventory, role, n_read, n_out):
    groups = {p.file_sha256: int(p.session[-2:]) for p in inventory}
    schedule = selection.plan()
    support = [p for p, r in zip(inventory, schedule, strict=True) if r.role in (role, role + "_history")]
    targets = [r for r in schedule if r.role == role]
    calls = 0
    buffer = np.empty(3 * 512, np.float32)

    def read(file, index):
        nonlocal calls
        p = support[calls]
        assert (file, index) == (p.file_sha256, p.index)
        calls += 1
        x = buffer[:p.bins * 512].reshape(p.bins, 512, order=p.order)
        x[:] = raw(groups[file], index)
        return file, index, x

    stream = source.iter_features(role, inventory, expected_sha256=pin(inventory), read=read)
    lookup = {p.unit: p for p in support}
    assert calls == 0
    for (unit, group, bins, z), row in zip(stream, targets, strict=True):
        p = lookup[row.unit]
        assert (unit, group, bins) == (row.unit, row.group, p.bins)
        assert z.shape == (bins, 512) and z.dtype == np.float16
        if p.index % 20 == 0 or p.index % 20 == 19:
            day = groups[p.file_sha256]
            history = np.vstack([raw(day, lookup[h].index) for h in row.history]).astype(np.float64)
            expected = (raw(day, p.index) - history.mean(0)) / history.std(0)
            assert np.array_equal(z, expected.astype(np.float16))
    assert calls == len(support) == n_read and len(targets) == n_out


def test_external_pin_binds_even_permitted_metadata_change(inventory):
    updated = (*inventory[:-1], inventory[-1]._replace(bins=64))
    with pytest.raises(ValueError, match="pin"):
        next(source.iter_features("fit", updated, expected_sha256=pin(inventory), read=forbidden))


@pytest.mark.parametrize("bad", ["missing", "extra", "index", "bool", "block", "early_cal", "late_cal",
                                 "file", "switched", "session", "alias", "fingerprint", "origin", "raw_sha256"])
def test_inconsistent_even_with_new_pin(inventory, bad):
    rows = list(inventory)
    if bad == "missing":
        rows.pop()
    elif bad == "extra":
        rows.append(rows[0])
    elif bad == "early_cal":
        rows[319] = rows[319]._replace(block=20)
    elif bad == "late_cal":
        rows[320] = rows[320]._replace(block=7)
    elif bad == "file":
        rows[-395:] = [r._replace(file_sha256=rows[0].file_sha256) for r in rows[-395:]]
    elif bad == "switched":
        rows[-1] = rows[-1]._replace(file_sha256=digest(b"other"))
    elif bad == "session":
        rows[:720] = rows[360:720] + rows[:360]
    else:
        changes = {"index": dict(index=2), "bool": dict(index=True), "block": dict(block=18),
                   "alias": dict(unit="a" * 16), "fingerprint": dict(fingerprint=rows[0].fingerprint),
                   "origin": dict(origin=rows[0].origin), "raw_sha256": dict(raw_sha256=rows[0].raw_sha256)}
        rows[1] = rows[1]._replace(**changes[bad])
    rows = tuple(rows)
    with pytest.raises(ValueError):
        next(source.iter_features("fit", rows, expected_sha256=pin(rows), read=forbidden))


@pytest.mark.parametrize("bad", ["file", "index", "length", "layout", "value", "reader"])
def test_corrupt_history(inventory, bad):
    def read(file, i):
        assert i == 300
        x = raw(1, i)
        if bad == "reader":
            raise KeyError(file)
        if bad == "length":
            x = x[:1]
        if bad == "layout":
            x = x.copy(order="F")
        if bad == "value":
            x[-1, -1] += 1
        return (inventory[-1].file_sha256 if bad == "file" else file, i + (bad == "index"), x)

    with pytest.raises(ValueError, match="raw") as exc:
        next(source.iter_features("cal", inventory, expected_sha256=pin(inventory), read=read))
    assert inventory[0].file_sha256 not in str(exc.value)


def test_changed_target_rejected_after_history(inventory):
    def read(file, i):
        return file, i, raw(1, i if i != 280 else 282)

    with pytest.raises(ValueError, match="digest"):
        next(source.iter_features("selection", inventory, expected_sha256=pin(inventory), read=read))


@pytest.mark.parametrize("role", ["test", "holdout", "cal_history", "selection_history"])
def test_no_other_role(inventory, role):
    with pytest.raises(ValueError, match="role"):
        next(source.iter_features(role, inventory, expected_sha256=pin(inventory), read=forbidden))


def test_even_pinned_nonfinite_raw_fails(inventory):
    x = raw(1, 0)
    x[0, -1] = np.nan
    changed = (inventory[0]._replace(raw_sha256=digest(x.tobytes())), *inventory[1:])
    with pytest.raises(ValueError, match="raw"):
        next(source.iter_features("fit", changed, expected_sha256=pin(changed),
                                  read=lambda file, i: (file, i, x)))


def test_foreign_registry_rejected_before_read(inventory, monkeypatch):
    split = tracks.load_split("b2t24-t12")
    entries = list(split["entries"])
    entries[-2] = dict(entries[-2], fp="0" * 16)
    foreign = dict(split, entries=entries, digest=tracks.entries_digest(entries))
    assert not tracks.check_split(foreign)
    monkeypatch.setattr(tracks, "load_split", lambda _: foreign)
    with pytest.raises(ValueError, match="registry"):
        next(source.iter_features("selection", inventory, expected_sha256=pin(inventory), read=forbidden))
