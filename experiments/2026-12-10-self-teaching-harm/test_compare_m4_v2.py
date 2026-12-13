import json
import os
from pathlib import Path
import subprocess
import sys
import warnings
from zipfile import ZipFile

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_m4_v2 as m4


@pytest.fixture
def snapshots(tmp_path, monkeypatch):
    roots = [tmp_path / name for name in ("selected", "rebuilt")]
    names = [f"generated-{i}" for i in range(45)]
    rows = []
    texts = {}
    arrays = {}
    for name in names:
        row = {"session": name}
        texts[name] = {}
        for part in m4.PARTS:
            row["n_" + part] = 1
            row["n_" + part + "_oov"] = 0
            texts[name][part] = [name + part]
            arrays[part + "_n"] = np.array(1)
            arrays[part + "_known"] = np.array([True])
            arrays[part + "_ph0"] = np.array([1], dtype=np.int16)
            arrays[part + "_X0"] = np.zeros((2, 512), dtype=np.float16)
        rows.append(row)
    monkeypatch.setattr(m4, "committed", lambda path: {"sessions": rows})
    for i, root in enumerate(roots):
        root.mkdir()
        for file, value in [("sessions.json", names), ("texts.json", texts)]:
            (root / file).write_text(json.dumps(value, indent=i, sort_keys=bool(i)))
        for s in m4.SESSIONS:
            writer = np.savez_compressed if i else np.savez
            writer(root / (names[s] + ".npz"), **(arrays | {"train_ph0": np.array([s], np.int16)}))
    return roots


def test_distinguish_serialization(snapshots, capsys):
    assert m4.main(list(map(str, snapshots))) == 0
    assert json.loads(capsys.readouterr().out) == {
        "content_match": True, "files_compared": 9, "sessions_index_bytes_match": False,
        "text_index_bytes_match": False, "session_archive_byte_matches": 0}
    a, b = snapshots
    for file in a.iterdir():
        (b / file.name).write_bytes(file.read_bytes())
    report = m4.compare(a, b)
    assert report["session_archive_byte_matches"] == 7
    assert report["text_index_bytes_match"] and report["sessions_index_bytes_match"]


@pytest.mark.parametrize("change", ["order", "text", "text_schema", "duplicate_json", "keys",
                                    "shape", "dtype", "value", "swap", "duplicate_zip", "alias"])
def test_fail_closed(snapshots, change, capsys):
    a, b = snapshots
    target = b / "generated-26.npz"
    if change == "order":
        for root in snapshots:
            path = root / "sessions.json"
            path.write_text(json.dumps(json.loads(path.read_text())[::-1]))
    elif change in ("text", "text_schema", "duplicate_json"):
        path = b / "texts.json"
        data = json.loads(path.read_text())
        data["generated-0"]["train"][0] = "private-fixture-marker"
        if change == "text_schema":
            data["generated-0"]["train"] = "private-fixture-marker"
            (a / path.name).write_text(json.dumps(data))
        raw = json.dumps(data)
        if change == "duplicate_json":
            raw = '{"generated-0":"private-fixture-marker",' + (a / path.name).read_text()[1:]
        path.write_text(raw)
    elif change == "alias":
        target.unlink()
        os.link(a / target.name, target)
    elif change == "swap":
        target.write_bytes((b / "generated-25.npz").read_bytes())
    elif change == "duplicate_zip":
        with ZipFile(target, "a") as archive, warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            archive.writestr("train_n.npy", archive.read("train_n.npy"))
    else:
        with np.load(target, allow_pickle=False) as archive:
            arrays = dict(archive)
        key = "val_eval_X0"
        if change == "keys":
            arrays.pop(key)
        elif change == "shape":
            arrays[key] = arrays[key].reshape(1, 1024)
        elif change == "dtype":
            arrays[key] = arrays[key].astype(np.float32)
        else:
            arrays[key][0, 0] = -0.0
        np.savez(target, **arrays)
    assert m4.main(list(map(str, snapshots))) == 2
    streams = capsys.readouterr()
    assert streams.out == ""
    assert streams.err == "M4 comparison failed. Check the private snapshots and reference table.\n"


@pytest.mark.parametrize("bad_argument", ["private-path-canary/trailing component", "--private-path-canary"])
def test_cli_argument_errors_do_not_echo_private_values(snapshots, bad_argument):
    result = subprocess.run(
        [sys.executable, "-I", "-B", m4.__file__, *snapshots, bad_argument],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 2
    assert "private-path-canary" not in result.stdout + result.stderr
    assert result.stdout == ""
    assert result.stderr == "Invalid arguments. Supply the selected and rebuilt snapshot directories.\n"
