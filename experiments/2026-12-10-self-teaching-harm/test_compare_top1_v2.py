"""Two separately pinned generated F export sets and generated M4 source files."""

import json
import hashlib
import io
import os
from pathlib import Path
import sys
from zipfile import ZipFile

import pytest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_top1_v2 as comparison


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    root, manifest = tmp_path / "source", tmp_path / "source.json"
    (root / comparison.M4).mkdir(parents=True)
    (root / comparison.FROZEN).mkdir(parents=True)
    lex = root / comparison.LEXICON
    lex.parent.mkdir(parents=True)
    lex.write_bytes(b"one W\ntwo T\nrepeat W W\ndouble W T\n")
    get = comparison.committed
    def metadata(path):
        obj = get(path)
        if path == comparison.RELEASE:
            next(r for r in obj["files"] if r["name"] == "cmudict.dict")["sha256"] = digest(lex.read_bytes())
        return obj
    monkeypatch.setattr(comparison, "committed", metadata)
    table = get(comparison.TABLE)["sessions"]
    names = [r["session"] for r in table]
    files, fixed = comparison.inventory(names, metadata(comparison.RELEASE))
    (root / comparison.M4 / "sessions.json").write_bytes(json.dumps(names).encode())
    texts = {}
    for s in comparison.PHASE_C:
        name = names[s]
        refs = texts[name] = {}
        arrays, rows = {}, []
        for part in comparison.PARTS:
            n = table[s]["n_" + part]
            arrays[part + "_n"] = np.array(n)
            arrays[part + "_known"] = np.arange(n) >= table[s]["n_" + part + "_oov"]
            refs[part] = ["one"] * n
        order = [("train", i) for i in range(len(refs["train"]))]
        order += sorted(((part, i) for part in comparison.PARTS[1:] for i in range(len(refs[part]))),
                        key=lambda x: (x[1], x[0] == "val_eval"))
        for part, i in order:
            if not arrays[part + "_known"][i]:
                continue
            idx = len(rows)
            rows.append(dict(id=f"{name}|{part}|{i}", part=part, i=i, idx=idx, si=s, n_bins=18,
                             shown="base", phase="A" if idx < 24 else "B" if idx < 69 else "C",
                             truth="one", top1="two one" if idx % 3 else "unknown"))
            arrays[f"{part}_ph{i}"] = np.array([comparison.VOCAB.index("W")], np.int16)
            arrays[f"{part}_X{i}"] = np.zeros((18, 1), np.float16)
        np.savez(root / comparison.M4 / (name + ".npz"), **arrays)
        (root / comparison.FROZEN / f"S{s}.jsonl").write_bytes(b"\n".join(json.dumps(r).encode() for r in rows))
    write_json(root / comparison.M4 / "texts.json", texts)
    write_json(manifest, {k: fixed[k] if k in fixed else digest((root / k).read_bytes()) for k in files})
    other = tmp_path / "independent"
    other.mkdir()
    other_pins = {}
    for s in comparison.PHASE_C:
        name = f"S{s}.jsonl"
        data = (root / comparison.FROZEN / name).read_bytes()
        (other / name).write_bytes(data)
        other_pins[name] = digest(data)
    receipt = tmp_path / "independent.json"
    write_json(receipt, dict(run="F-U1-s2", basis="reproduced", files=other_pins))
    return [root, manifest, other, receipt]


def invoke(inputs, capsys, source_pin=None, independent_pin=None):
    _, src, _, ref = inputs
    args = [*map(str, inputs), "--source-sha256", source_pin or digest(src.read_bytes()),
            "--independent-sha256", independent_pin or digest(ref.read_bytes())]
    status = comparison.main(args)
    out = capsys.readouterr()
    if status == 2:
        assert not out.out and out.err == "Invalid or unverified comparison inputs.\n"
        return status, {}
    report = json.loads(out.out)
    assert not out.err and all(type(value) is int for value in report.values())
    return status, report


def edit(inputs, edit_rows, both=False):
    root, src, other, ref = inputs
    paths = [(other / "S17.jsonl", ref, False)]
    if both:
        paths.append((root / comparison.FROZEN / "S17.jsonl", src, True))
    for path, manifest, selected in paths:
        rows = list(map(comparison.parse, path.read_bytes().splitlines()))
        edit_rows(rows)
        data = b"\n".join(json.dumps(r).encode() for r in rows)
        path.write_bytes(data)
        pins = comparison.parse(manifest.read_bytes())
        if selected:
            pins[comparison.FROZEN + "/S17.jsonl"] = digest(data)
        else:
            pins["files"]["S17.jsonl"] = digest(data)
        write_json(manifest, pins)


def test_equal(inputs, capsys):
    rc, result = invoke(inputs, capsys)
    assert rc == 0 and result["source_rows"] == 1327 and result["training_rows"] == 400
    assert result["byte_matches"] == 7 and result["selected_eligible"] == result["independent_eligible"]
    # Different serialization and a bank top-1 do not change the training labels.
    edit(inputs, lambda rows: rows[116].update(top1="different"))
    rc, result = invoke(inputs, capsys)
    assert rc == 0 and result["byte_matches"] == 6


def test_suffix_and_eligibility(inputs, capsys):
    # Row 119 is training and its generated two-word label needs more than its available frames.
    edit(inputs, lambda rows: rows[119].update(top1="two"))
    rc, result = invoke(inputs, capsys)
    assert rc == 1 and result["text_differences"] == result["phone_label_differences"] == 1
    assert result["eligibility_differences"] == 1
    assert result["independent_eligible"] == result["selected_eligible"] + 1
    assert result["permuted_eligibility_differences"] > 0


def test_two_ineligible_labels_still_compared(inputs, capsys):
    edit(inputs, lambda rows: rows[117].update(top1="unknown suffix"))
    rc, result = invoke(inputs, capsys)
    assert rc == 1 and result["text_differences"] == 1 and result["phone_label_differences"] == 0
    assert result["eligibility_differences"] == 0


def test_equal_length_repeated_phone_needs_blank(inputs, capsys):
    edit(inputs, lambda rows: rows[117].update(top1="double"), both=True)
    edit(inputs, lambda rows: rows[117].update(top1="repeat"))
    rc, result = invoke(inputs, capsys)
    assert rc == 1 and result["eligibility_differences"] == 1
    assert result["selected_eligible"] == result["independent_eligible"] + 1


def test_swapped_training_values_same_histogram(inputs, capsys):
    def swap(rows):
        rows[117]["top1"], rows[119]["top1"] = rows[119]["top1"], rows[117]["top1"]
    edit(inputs, swap)
    rc, result = invoke(inputs, capsys)
    assert rc == 1 and result["text_differences"] == 2 and result["eligibility_differences"] == 0


@pytest.mark.parametrize("field", ["id", "idx", "si", "shown", "phase", "part", "i", "n_bins"])
def test_matching_substitution_not_source_identity(inputs, capsys, field):
    edit(inputs, lambda rows: rows[117].update({field: "private-marker"}), both=True)
    assert invoke(inputs, capsys)[0] == 2


def test_evaluation_reference(inputs, capsys):
    edit(inputs, lambda rows: rows[118].update(truth="different"), both=True)
    assert invoke(inputs, capsys)[0] == 2


def test_independent_pins_and_alias(inputs, capsys):
    root, _, other, _ = inputs
    assert invoke(inputs, capsys, source_pin="0"*64)[0] == 2
    assert invoke(inputs, capsys, independent_pin="0"*64)[0] == 2
    assert invoke([*inputs[:2], root / comparison.FROZEN, inputs[3]], capsys)[0] == 2
    # Equal bytes in a separate file are admissible, a hard link to the source is not.
    (other / "S26.jsonl").unlink()
    os.link(root / comparison.FROZEN / "S26.jsonl", other / "S26.jsonl")
    assert invoke(inputs, capsys)[0] == 2


def test_unpinned_bytes(inputs, capsys):
    with (inputs[2] / "S17.jsonl").open("ab") as stream:
        stream.write(b" ")
    assert invoke(inputs, capsys)[0] == 2


def test_valid_but_unregistered_derangement(inputs, capsys, monkeypatch):
    default_rng = np.random.default_rng

    class ShiftDonors:
        def choice(self, n, size, replace):
            return np.arange(n)

        def permutation(self, n):
            return np.roll(np.arange(n), 1)

    def drift(seed):
        return ShiftDonors() if len(seed) == 4 else default_rng(seed)

    monkeypatch.setattr(np.random, "default_rng", drift)
    assert invoke(inputs, capsys)[0] == 2


def test_repinned_duplicate_mask_with_valid_last_entry(inputs, capsys):
    root, manifest, _, _ = inputs
    name = comparison.committed(comparison.TABLE)["sessions"][17]["session"]
    key = f"{comparison.M4}/{name}.npz"
    path = root / key
    duplicate = "train_known.npy"
    with ZipFile(io.BytesIO(path.read_bytes())) as original, ZipFile(path, "w") as changed:
        mask = np.load(io.BytesIO(original.read(duplicate)), allow_pickle=False)
        invalid = io.BytesIO()
        np.save(invalid, np.zeros_like(mask))
        changed.writestr(duplicate, invalid.getvalue())
        for entry in original.infolist():
            if entry.filename == duplicate:
                with pytest.warns(UserWarning, match="Duplicate name"):
                    changed.writestr(entry.filename, original.read(entry))
            else:
                changed.writestr(entry.filename, original.read(entry))
    pins = comparison.parse(manifest.read_bytes())
    pins[key] = digest(path.read_bytes())
    write_json(manifest, pins)
    assert invoke(inputs, capsys)[0] == 2
