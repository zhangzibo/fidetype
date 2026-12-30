"""Generated labels and features. Only counts by session come from public metadata."""
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from fidetype.adapters import b2t25 as B
from fidetype.benchmark import tracks
from tools.t12_speed import labels, selection, source


CMU = b"zib(2) AA1 AA0 # first\nzib B\nvot ZH\n"
# Raw text, normalized words, known, phone IDs, bins, v2 exclusion.
CASES = (
    ("Zib!? VOT", "zib vot", True, (2, 2, 1, 40), 44, None),
    ("zib", "zib", True, (2, 2), 35, "short"),
    ("zib qqq vot", "zib qqq vot", False, (2, 2, 1, 40), 44, "unknown"),
    ("vot", "vot", True, (40,), 32, None),
    ("qqq", "qqq", False, (), 3, "unknown"),
    ("...", "", True, (), 3, "empty"),
    ("vot", "vot", True, (40,), 31, "short"),
    ("zib", "zib", True, (2, 2), 36, None),
)
SHORT = ("vot", "vot", True, (40,), 2, "short")


def digest(obj):
    return sha256(json.dumps(obj, separators=(",", ":")).encode()).hexdigest()


def raw(day, i, n):
    return np.full((n, 512), day * 1000 + i, np.float32)


def pin(role, src, evidence, cmu=CMU):
    return digest(["t12-labels-v1", role, src, sha256(cmu).hexdigest(), evidence])


@pytest.fixture(scope="module")
def generated():
    inventory, units, examples = [], [], {}
    roles = {"fit": [], "selection": []}
    for day, (_, rows) in enumerate(groupby(selection.plan(), key=lambda t: t.group)):
        session = f"t12.2100.01.{day+1:02}"
        file = digest(session)
        starts = {role: len(ev) for role, ev in roles.items()}
        for i, t in enumerate(rows):
            name = f"{session}|train|{i}"
            part = "cal" if t.role == "cal" else "train"
            case = SHORT
            if t.role in roles:
                j = len(roles[t.role]) - starts[t.role]
                if j < len(CASES):
                    case = CASES[j]
            text, words, known, ids, bins, _ = case
            u = tracks.LocalUnit("trial", name, session, words, part)
            units.append(u)
            e = u.entry("b2t24-t12")
            x = raw(day, i, bins)
            p = source.Position(session, file, i, i // 20 if part == "train" else 100, bins,
                                digest(name), e["h"], e["fp"], "C", sha256(x).hexdigest())
            inventory.append(p)
            examples[file, i] = day, t.role, p, case
            if t.role in roles:
                roles[t.role].append((p.unit, digest([file, i, p.unit, text, known, ids])))
    units.append(tracks.LocalUnit("trial", "dummy", "unused", "", "test"))
    return tuple(inventory), tracks.make_split("b2t24-t12", units), examples, roles


@pytest.fixture
def inputs(generated, monkeypatch):
    inventory, split, examples, roles = generated
    monkeypatch.setattr(tracks, "load_split", lambda _: split)
    reg = json.dumps(split, sort_keys=True, separators=(",", ":")).encode()
    monkeypatch.setattr(selection, "_REGISTRY", sha256(reg).hexdigest())
    src = digest(["t12-source-v1", inventory])

    def args(role):
        evidence = tuple(roles[role])
        return dict(inventory=inventory, source_sha256=src, evidence=evidence,
                    expected_sha256=pin(role, src, evidence), cmu_bytes=CMU)
    return args, examples


@pytest.mark.parametrize("role,count,raw_count", [("fit", 6460, 6460), ("selection", 480, 960)])
def test_all_rows_in_order(inputs, role, count, raw_count):
    args, examples = inputs
    reads, targets = [], []

    def read(file, i):
        day, actual, p, _ = examples[file, i]
        assert actual in (role, role + "_history")
        reads.append(p.unit)
        return file, i, raw(day, i, p.bins)

    def label(file, i):
        _, actual, p, case = examples[file, i]
        assert actual == role
        targets.append(p.unit)
        return file, i, p.unit, case[0]

    stream = labels.iter_labeled(role, **args(role), read=read, read_label=label)
    assert not reads and not targets
    expected = [v for v in examples.values() if v[1] == role]
    assert len(expected) == count
    for j, (row, (day, _, p, case)) in enumerate(zip(stream, expected, strict=True)):
        assert len(targets) == j + 1
        assert (row.unit, row.session_index, row.index, row.bins) == (p.unit, day, p.index, p.bins)
        assert (row.words, row.known, row.phones, row.exclusion) == (*case[1:4], case[5])
        assert row.x.dtype == np.float16 and row.x.shape == (p.bins, 512)
        if j in (20, 21) and role == "fit":
            # Every startup row contributes, including unknown and too-short ones.
            values = np.repeat(np.arange(j - 20, j), [v[2].bins for v in expected[j - 20:j]])
            assert np.all(row.x == np.float16((j - values.mean()) / values.std()))
        if role == "fit" and row.exclusion is None:
            session, x, ids = row.fit_item()
            assert session == day and x is row.x and ids.dtype == np.int64
            assert tuple(ids) == case[3]
        elif j < len(CASES):
            with pytest.raises(ValueError):
                row.fit_item()
    assert reads == [p.unit for _, r, p, _ in examples.values() if r in (role, role + "_history")]
    assert len(reads) == raw_count
    assert targets == [p.unit for _, _, p, _ in expected]


def forbidden(*args):
    pytest.fail("unexpected input access")


@pytest.mark.parametrize("role", ["selection_history", "cal_history", "cal", "test", "holdout"])
def test_forbidden_role(inputs, role):
    args, _ = inputs
    with pytest.raises(ValueError, match="role"):
        next(labels.iter_labeled(role, **args("fit"), read=forbidden, read_label=forbidden))


@pytest.mark.parametrize("bad", ["mutable", "missing", "swapped", "duplicate", "other_role",
                                  "role_pin", "source_pin", "cmu_pin", "inventory"])
def test_before_reads(inputs, bad):
    args, _ = inputs
    kw = args("selection")
    ev = kw["evidence"]
    if bad in ("mutable", "missing", "swapped", "duplicate", "other_role"):
        ev = {"mutable": list(ev), "missing": ev[:-1], "swapped": (ev[1], ev[0], *ev[2:]),
              "duplicate": (ev[1], *ev[1:]), "other_role": args("fit")["evidence"]}[bad]
        kw.update(evidence=ev, expected_sha256=pin("selection", kw["source_sha256"], ev))
    elif bad == "role_pin":
        kw["expected_sha256"] = pin("fit", kw["source_sha256"], ev)
    elif bad == "source_pin":
        kw["expected_sha256"] = pin("selection", "a" * 64, ev)
    elif bad == "cmu_pin":
        kw["cmu_bytes"] += b"# drift"
    else:
        kw["inventory"] = kw["inventory"][::-1]
    with pytest.raises(ValueError):
        next(labels.iter_labeled("selection", **kw, read=forbidden, read_label=forbidden))


@pytest.mark.parametrize("bad", ["file", "index", "bool", "alias", "text", "reader", "phones",
                                  "blank", "sil", "known", "normalized_only"])
def test_refuse_first_mismatch(inputs, bad):
    args, examples = inputs
    kw = args("fit")
    p = kw["inventory"][0]
    text = CASES[0][0]
    if bad in ("phones", "blank", "sil", "known"):
        cmu = {"phones": b"zib AA\nvot ZH", "blank": b"zib <blank>", "sil": b"zib SIL",
               "known": b"vot ZH"}[bad]
        kw.update(cmu_bytes=cmu, expected_sha256=pin("fit", kw["source_sha256"], kw["evidence"], cmu))
    if bad == "text":
        # Even matching private evidence cannot override the SDK fingerprint.
        text = "zib"
        row = digest([p.file_sha256, 0, p.unit, text, True, (2, 2)])
        ev = ((p.unit, row), *kw["evidence"][1:])
        kw.update(evidence=ev, expected_sha256=pin("fit", kw["source_sha256"], ev))

    def label(file, i):
        assert i == 0
        if bad == "reader":
            raise RuntimeError("private-marker")
        return ("other" if bad == "file" else file,
                False if bad == "bool" else i + (bad == "index"),
                kw["inventory"][1].unit if bad == "alias" else p.unit,
                B.normalize_words(text) if bad == "normalized_only" else text)

    def read(file, i):
        return file, i, raw(0, i, examples[file, i][2].bins)

    match = "fingerprint" if bad == "text" else "label|pronunciation"
    with pytest.raises(ValueError, match=match) as exc:
        next(labels.iter_labeled("fit", **kw, read=read, read_label=label))
    assert "private-marker" not in str(exc.value)


@pytest.mark.parametrize("cmu", [b"# no entries", b"\xff"])
def test_invalid_dictionary_before_reads(inputs, cmu):
    args, _ = inputs
    kw = args("selection")
    kw.update(cmu_bytes=cmu, expected_sha256=pin("selection", kw["source_sha256"], kw["evidence"], cmu))
    with pytest.raises(ValueError, match="dictionary"):
        next(labels.iter_labeled("selection", **kw, read=forbidden, read_label=forbidden))


def test_row_representation_is_private():
    row = labels.Row("fit", "private-unit", "private-group", 7, 13, 32,
                     np.full((32, 512), 8.75, np.float16), "private words", True, (17, 19))
    assert repr(row) == str(row) == "<private T12 row>"
    assert repr([row]) == "[<private T12 row>]"


@pytest.mark.parametrize("where", ["dictionary", "label", "feature"])
def test_private_failures_leave_no_exception_chain(inputs, where):
    args, examples = inputs
    kw = args("fit")
    if where == "dictionary":
        cmu = b"private-marker\xff"
        kw.update(cmu_bytes=cmu, expected_sha256=pin("fit", kw["source_sha256"], kw["evidence"], cmu))

    def fail(*args):
        raise RuntimeError("private-marker") from KeyError("private-cause")

    def read(file, i):
        return file, i, raw(0, i, examples[file, i][2].bins)

    with pytest.raises(ValueError, match=where) as exc:
        next(labels.iter_labeled("fit", **kw, read=read if where == "label" else fail,
                                 read_label=fail))
    assert "private" not in repr(exc.value)
    assert exc.value.__cause__ is None
    assert exc.value.__context__ is None
