"""Generated toy sources and temporary snapshots only."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import Mock

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.self_teaching import rebuild as b
import compare_m4_v2 as comparator

SELECTED = (17, 19, 20, 22, 23, 25, 26)
LEX = b"foo F UW1 # first\nfoo(2) AA2\nbar B AA1 R\n"
KEYS = ("2", "10", "1")
LABELS = {"train": {"1": b"FOO!", "10": "foo ??? zzz bar", "2": "Bar"},
          "val": {"1": "bar", "10": "zzz", "2": "FOO-bar"}}


def test_public_counts(monkeypatch):
    rows = b._table()
    assert len(rows) == len({r["session"] for r in rows}) == 45
    assert b.SESSIONS == SELECTED
    assert [(sum(r["n_" + p] for r in rows), sum(r["n_" + p + "_oov"] for r in rows))
            for p in b.PARTS] == [(8072, 7), (722, 0), (704, 3)]
    monkeypatch.setattr(b, "PREP", "0" * 64)
    with pytest.raises(ValueError):
        b._table()


@pytest.fixture
def case(monkeypatch):
    rows, catalog, roster = [], {}, []
    for i in range(45):
        name = f"toy-{i:02}"
        val = i != 19
        catalog[name] = dict(train=KEYS, val=KEYS if val else ())
        rows.append(dict(session=name, n_train=3, n_train_oov=1, n_val_select=2*val,
                         n_val_select_oov=0, n_val_eval=int(val), n_val_eval_oov=int(val)))
        roster.extend((name, part, k) for part in catalog[name] for k in ("1", "10", "2")
                      if val or part == "train")
    monkeypatch.setattr(b, "_table", lambda: rows)
    monkeypatch.setattr(b, "CMU", sha256(LEX).hexdigest())
    monkeypatch.setattr(comparator, "committed", lambda path: dict(sessions=rows))

    def features(identity):
        name, part, key = identity
        assert int(name[-2:]) in SELECTED
        x = np.full((2, 512), 100*int(name[-2:]) + (20 if part == "val" else 0) + int(key), float)
        x[0, 0], x[0, 1] = 1.00048828125 + 1e-9, -0.
        return identity, x

    args = dict(catalog=dict(reversed(catalog.items())), archive_sha256=b.ARCHIVE, cmu=LEX,
                expected_catalog_sha256=sha256(json.dumps(roster).encode()).hexdigest(),
                read_label=Mock(side_effect=lambda x: (x, LABELS[x[1]][x[2]])),
                read_features=Mock(side_effect=features))
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        assert not root.resolve().is_relative_to(b.REPO)
        (root / "new").mkdir()
        yield root / "new", args, roster


def test_writer_parity_and_scope(case):
    root, args, roster = case
    manifest = b.rebuild(root, **args)
    snap, ref = root / "snapshot", root.parent / "reference"
    assert json.loads(manifest) == {p.name: sha256(p.read_bytes()).hexdigest() for p in snap.iterdir()}
    assert sorted(c.args[0] for c in args["read_label"].call_args_list) == sorted(roster)
    eligible = [r for r in roster if int(r[0][-2:]) in SELECTED]
    assert sorted(c.args[0] for c in args["read_features"].call_args_list) == sorted(eligible)

    ref.mkdir()
    texts = {}
    for i, name in enumerate(sorted(args["catalog"])):
        words = dict(train=["foo", "foo zzz bar", "bar"],
                     val_select=["bar", "foo bar"] if i != 19 else [], val_eval=["zzz"] if i != 19 else [])
        texts[name] = words
        if i not in SELECTED:
            continue
        arrays = {}
        for part, keys in dict(train=[1, 10, 2], val_select=[1, 2], val_eval=[10]).items():
            arrays[part + "_n"] = np.array(len(words[part]))
            arrays[part + "_known"] = np.array(["zzz" not in w for w in words[part]], bool)
            for j, text in enumerate(words[part]):
                phones = {"foo": "F UW", "foo zzz bar": "F UW SIL B AA R", "bar": "B AA R",
                          "foo bar": "F UW SIL B AA R", "zzz": ""}[text]
                arrays[f"{part}_ph{j}"] = np.array([b.VOCAB.index(p) for p in phones.split()], np.int16)
                x = np.full((2, 512), i*100 + (0 if part == "train" else 20) + keys[j], np.float16)
                x[0, :2] = [1., -0.]
                arrays[f"{part}_X{j}"] = x
        np.savez(ref / (name + ".npz"), **arrays)
    (ref / "sessions.json").write_bytes(json.dumps(list(texts)).encode())
    (ref / "texts.json").write_bytes(json.dumps(texts).encode())
    report = comparator.compare(ref, snap)
    assert report["content_match"] and report["files_compared"] == 9
    assert report["sessions_index_bytes_match"] and report["text_index_bytes_match"]


@pytest.mark.parametrize("issue", ["missing", "foreign", "duplicate", "count", "key", "archive", "cmu", "pin"])
def test_reject_before_read(case, issue):
    root, args, _ = case
    cat = args["catalog"]
    if issue == "missing":
        cat.pop("toy-00")
    elif issue == "foreign":
        cat["toy-01"]["test"] = KEYS
    elif issue == "duplicate":
        cat["toy-00"]["train"] = ("1", "1", "2")
    elif issue == "count":
        cat["toy-44"]["val"] = KEYS[:2]
    elif issue == "key":
        cat["toy-01"]["train"] = ("1", "10", "3")
    elif issue == "cmu":
        args["cmu"] += b"\n"
    else:
        args["archive_sha256" if issue == "archive" else "expected_catalog_sha256"] = "0"*64
    with pytest.raises(ValueError):
        b.rebuild(root, **args)
    args["read_label"].assert_not_called()
    args["read_features"].assert_not_called()
    assert not list(root.iterdir())


@pytest.mark.parametrize("issue", ["label", "oov", "missing", "feature", "width", "inf", "overflow", "interrupt"])
def test_abort_without_publication(case, issue):
    root, args, _ = case
    if issue in ("label", "oov", "missing"):
        args["read_label"] = lambda x: (x[::-1] if issue == "label" else x, None if issue == "missing" else "foo")
    else:
        def altered(x):
            if issue == "interrupt":
                raise InterruptedError
            v = {"inf": np.inf, "overflow": 70000}.get(issue, 1.)
            return (x[::-1] if issue == "feature" else x), np.full((2, 511 if issue == "width" else 512), v)
        args["read_features"] = altered
    with pytest.raises((ValueError, FloatingPointError, InterruptedError)):
        b.rebuild(root, **args)
    assert not list(root.iterdir())


def test_unsafe_and_existing_destinations(case):
    root, args, _ = case
    occupied = root / "snapshot"
    occupied.write_bytes(b"prior")
    for bad in (b.REPO, Path("."), root / "..", root):
        with pytest.raises(ValueError):
            b.rebuild(bad, **args)
    assert occupied.read_bytes() == b"prior"
    args["read_label"].assert_not_called()


def test_existing_output_at_publication(case):
    root, args, _ = case
    label = args["read_label"]

    def read(x):
        if not label.called:
            (root / "snapshot").mkdir()
        return label(x)

    args["read_label"] = read
    with pytest.raises(ValueError):
        b.rebuild(root, **args)
    assert list(root.iterdir()) == [root / "snapshot"]
    assert not list((root / "snapshot").iterdir())


def test_interrupted_archive_after_first_session(case, monkeypatch):
    root, args, _ = case
    write = b._array

    def interrupt(z, key, array):
        if len(list(Path(z.filename).parent.glob("*.npz"))) == 2:
            raise InterruptedError
        write(z, key, array)

    monkeypatch.setattr(b, "_array", interrupt)
    with pytest.raises(InterruptedError):
        b.rebuild(root, **args)
    assert not list(root.iterdir())
