"""In-memory v2 archives only. No original inputs, trainer or manifest writer."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import traceback
from zipfile import ZipFile

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ingest as m

s = m.s
CMU = {"one": ["AA"], "two": ["ZH"]}


def digest(data):
    return sha256(data).hexdigest()


def archive(data):
    stream = BytesIO()
    np.savez(stream, **data)
    return stream.getvalue()


def generated(day, name):
    # Exact prep.py member sequence. The expected digests include *all*
    # original rows, with hand-coded first pronunciations and exclusions.
    counts = (20, 2, 1 if day < 7 else 50)
    rec = dict(session=name, index=day)
    features, sizes, targets, flags, words = {}, {}, {}, {}, {}
    hashes = []
    for j, (p, n) in enumerate(zip(s.PARTS, counts)):
        rec["n_" + p] = n
        rec["n_" + p + "_oov"] = 2 if j == 0 else 0
        sizes[p + "_n"] = np.array(n, "<i8")
        known = flags[p + "_known"] = np.ones(n, bool)
        words[p], rows = [], []
        for i in range(n):
            text, phones, bins = "one", [2], 32
            if p == "train" and i in (0, 3):
                text, phones, bins = "one two", [2, 1, 40], 39 if i == 0 else 40
            if p == "train" and i in (1, 2):
                known[i] = False
                text, phones = ("one absent two", [2, 1, 40]) if i == 1 else ("absent", [])
                bins = 10
            if day < 7 and p == "val" and i == 0:
                bins = 31
            words[p].append(text)
            x = features[f"{p}_X{i}"] = np.zeros((bins, 512), "<f2", order="F" if i == 0 else "C")
            x[0, :4] = [day / 4, j, i / 8, -10]
            ph = targets[f"{p}_ph{i}"] = np.array(phones, "<i2")
            rows.append([i, bins, digest(x.tobytes()), bool(known[i]), digest(ph.tobytes()), text])
        hashes.append(digest(json.dumps(rows, separators=(",", ":")).encode()))
    data = {**features, **sizes, **targets, **flags}
    raw = archive(data)
    eligible = (tuple(range(3, 20)), (1,), (0,)) if day < 7 else (
        (0, *range(3, 20)), (0, 1), tuple(range(50)))
    return rec, words, data, raw, s.Session(name, counts, tuple(hashes), digest(raw), eligible)


@pytest.fixture(scope="module")
def packet():
    adapter, _ = s.sources()
    sessions, texts, archives, rows = [], {}, [], []
    for day, name in enumerate(adapter.generated_roster()):
        rec, texts[name], _, raw, row = generated(day, name)
        sessions.append(rec)
        archives.append((name, raw))
        rows.append(row)
    raw = json.dumps(texts).encode()
    rows = tuple(rows)
    return rows, dict(adapter=adapter, sessions=sessions, texts=raw, texts_sha256=digest(raw), cmu=CMU,
                      archive_sha256={r.name: r.archive for r in rows},
                      expected_sha256=s.fingerprint(rows), archives=tuple(archives))


def test_complete_manifest(packet):
    expected, args = packet
    rows, counts = m.ingest(**dict(args, archives=iter(args["archives"])))
    assert rows == expected and counts == dict(unknown=48, base_too_short=14)
    assert rows[0].sizes == (17, 1, 1)
    assert len(s.items(7, rows[7])) == 70
    assert s.items(7, rows[7])[:2] == ((7, "train", 0), (7, "train", 3))
    assert s.items(23, rows[23])[-1] == (23, "pool", 49)


@pytest.mark.parametrize("issue", ["pin", "sidecar", "duplicate", "missing", "order", "name", "count",
                                    "manifest", "cmu", "unknown", "index", "empty", "corrupt"])
def test_independent_evidence(packet, issue):
    rows, args = packet
    args = dict(args)
    name = rows[0].name
    if issue == "pin":
        args["archive_sha256"] = dict(args["archive_sha256"], **{name: "0"*64})
    elif issue == "sidecar":
        args["texts"] += b" "
    elif issue == "duplicate":
        args["texts"] = args["texts"].replace(b'"train":', b'"train": [], "train":', 1)
        args["texts_sha256"] = digest(args["texts"])
    elif issue in ("missing", "order"):
        args["archives"] = () if issue == "missing" else args["archives"][::-1]
    elif issue in ("name", "index", "count", "unknown"):
        change = dict(name=dict(session="bad"), index=dict(index=False),
                      count=dict(n_train=21), unknown=dict(n_train_oov=1))[issue]
        args["sessions"] = [dict(args["sessions"][0], **change), *args["sessions"][1:]]
    elif issue == "manifest":
        other = replace(rows[0], eligible=((0,), (1,), (0,)))
        args["expected_sha256"] = s.fingerprint((other, *rows[1:]))
    elif issue == "cmu":
        args["cmu"] = dict(CMU, one=["AE"])
    elif issue == "empty":
        args["cmu"] = dict(CMU, one=[])
    else:
        args["archives"] = ((name, b"bad"), *args["archives"][1:])
        args["archive_sha256"] = dict(args["archive_sha256"], **{name: digest(b"bad")})
    with pytest.raises(ValueError):
        m.ingest(**args)


def test_excluded_feature_drift_still_changes_partition():
    rec, words, data, _, row = generated(7, "fixture")
    data["train_X1"][0, 0] += 1
    raw = archive(data)
    changed = m._session(7, rec, raw, words, CMU, digest(raw))
    assert changed.eligible == row.eligible and changed.partitions[0] != row.partitions[0]
    assert changed.partitions[1:] == row.partitions[1:]


@pytest.mark.parametrize("key,alter", [
    ("train_n", lambda a: np.array(19)),
    ("train_n", lambda a: a[None]),
    ("train_known", lambda a: a.astype("u1")),
    ("train_known", lambda a: np.full(a.shape, 2, dtype="u1").view("?")),
    ("train_known", lambda a: a[:-1]),
    ("train_known", lambda a: ~a),
    ("train_ph0", lambda a: a.astype("i4")),
    ("train_ph0", lambda a: a[None]),
    ("train_ph0", lambda a: a[:0]),
    ("train_ph0", lambda a: np.array([2, 0, 40], "<i2")),
    ("train_ph1", lambda a: a[:0]),  # unknown middle word still leaves phones
    ("train_ph2", lambda a: np.array([2], "<i2")),
    ("train_X0", lambda a: a.astype("f4")),
    ("train_X0", lambda a: a.astype(">f2")),
    ("train_X0", lambda a: a[:31]),
    ("train_X1", lambda a: a[:, :511]),
    ("train_X1", lambda a: np.full_like(a, np.nan)),
    ("train_X1", lambda a: np.full_like(a, 11)),
])
def test_invalid_even_with_matching_archive_pin(key, alter):
    rec, words, data, _, _ = generated(7, "fixture")
    data[key] = alter(data[key])
    raw = archive(data)
    with pytest.raises(ValueError):
        m._session(7, rec, raw, words, CMU, digest(raw))


@pytest.mark.parametrize("issue", ["missing", "extra", "duplicate", "normal", "blank"])
def test_members_and_words(issue):
    rec, words, data, _, _ = generated(0, "fixture")
    if issue == "missing":
        del data["pool_ph0"]
    elif issue == "extra":
        data["unexpected"] = np.array(1)
    elif issue in ("normal", "blank"):
        words["train"][0] = "One  TWO!" if issue == "normal" else ""
    raw = archive(data)
    if issue == "duplicate":
        buf = BytesIO(raw)
        with pytest.warns(UserWarning), ZipFile(buf, "a") as z:
            z.writestr("train_n.npy", z.read("train_n.npy"))
        raw = buf.getvalue()
    with pytest.raises(ValueError):
        m._session(0, rec, raw, words, CMU, digest(raw))


@pytest.mark.parametrize("header", [
    b"{'descr': '<i8', 'shape': (), 'fortran_order': False, # PRIVATE_MARKER\n",
    b"    x\n  PRIVATE_MARKER\n",
], ids=["unclosed-dict", "bad-indentation"])
def test_malformed_numpy_header_is_private(packet, header):
    _, args = packet
    (name, original), *rest = args["archives"]
    buf = BytesIO()
    with ZipFile(BytesIO(original)) as src, ZipFile(buf, "w") as dst:
        for key in src.namelist():
            data = src.read(key)
            if key == "train_n.npy":
                size = int.from_bytes(data[8:10], "little")
                data = data[:10] + header.ljust(size) + data[10 + size:]
            dst.writestr(key, data)
    raw = buf.getvalue()
    pins = {**args["archive_sha256"], name: digest(raw)}
    with pytest.raises(ValueError, match="^inconsistent T12 preparation evidence$") as caught:
        m.ingest(**dict(args, archives=[(name, raw), *rest], archive_sha256=pins))
    assert "PRIVATE_MARKER" not in repr(caught.value)
    assert "PRIVATE_MARKER" not in "".join(traceback.format_exception(caught.value))
    assert caught.value.__context__ is None
