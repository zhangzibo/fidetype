"""Read-only content comparison of selected and independently rebuilt M4 snapshots."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import warnings
from zipfile import ZipFile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pin_sources_v2 import committed, local

TABLE = "experiments/2026-11-13-m4-01-02-lookahead/results/prep.json"
SESSIONS = (17, 19, 20, 22, 23, 25, 26)
PARTS = ("train", "val_select", "val_eval")


def require(condition):
    if not condition:
        raise ValueError("snapshot comparison failed")


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def compare_archive(left, right, row):
    with ZipFile(left) as first, ZipFile(right) as second:
        expected = {}
        for part in PARTS:
            count = row["n_" + part]
            expected[f"{part}_n.npy"] = ("count", part)
            expected[f"{part}_known.npy"] = ("known", part)
            for i in range(count):
                expected[f"{part}_X{i}.npy"] = ("features", part)
                expected[f"{part}_ph{i}.npy"] = ("phones", part)
        for archive in (first, second):
            names = archive.namelist()
            require(len(names) == len(expected) and set(names) == expected.keys())
        for key, (kind, part) in expected.items():
            arrays = []
            for archive in (first, second):
                with archive.open(key) as source:
                    arrays.append(np.lib.format.read_array(source, allow_pickle=False))
                    require(not source.read(1))
            a, b = arrays
            require(a.shape == b.shape and a.dtype.str == b.dtype.str)
            count = row["n_" + part]
            if kind == "count":
                require(a.shape == () and a.dtype.kind == "i" and int(a) == count)
            elif kind == "known":
                require(a.shape == (count,) and a.dtype == np.bool_
                        and count - np.count_nonzero(a) == row["n_" + part + "_oov"])
            elif kind == "features":
                require(a.ndim == 2 and a.shape[1] == 512 and a.dtype == np.float16)
            else:
                require(a.ndim == 1 and a.dtype == np.int16)
            require(a.tobytes(order="C") == b.tobytes(order="C"))


def compare(selected, rebuilt):
    selected, rebuilt = local(selected), local(rebuilt)
    require(selected != rebuilt)
    rows = committed(TABLE)["sessions"]
    names = [row["session"] for row in rows]
    files = ["sessions.json", "texts.json", *(names[s] + ".npz" for s in SESSIONS)]
    byte_matches = []
    for filename in files:
        left, right = (local(root / filename) for root in (selected, rebuilt))
        require(left == selected / filename and right == rebuilt / filename and not left.samefile(right))
        with left.open("rb") as a, right.open("rb") as b:
            byte_matches.append(hashlib.file_digest(a, "sha256").digest()
                                == hashlib.file_digest(b, "sha256").digest())
            a.seek(0)
            b.seek(0)
            if filename.endswith(".npz"):
                compare_archive(a, b, rows[names.index(left.stem)])
                continue
            first, second = (json.load(source, object_pairs_hook=unique_object) for source in (a, b))
            require(first == second)
            if filename == "sessions.json":
                require(first == names)
            else:
                require(isinstance(first, dict) and first.keys() == set(names))
                for row in rows:
                    splits = first[row["session"]]
                    require(isinstance(splits, dict) and splits.keys() == set(PARTS))
                    for part in PARTS:
                        words = splits[part]
                        require(isinstance(words, list) and len(words) == row["n_" + part]
                                and all(isinstance(word, str) for word in words))
    return {"content_match": True, "files_compared": len(files),
            "sessions_index_bytes_match": byte_matches[0], "text_index_bytes_match": byte_matches[1],
            "session_archive_byte_matches": sum(byte_matches[2:])}


class PrivateArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's diagnostic can quote unrecognized arguments, including private paths.
        self.exit(2, "Invalid arguments. Supply the selected and rebuilt snapshot directories.\n")


def main(argv=None):
    parser = PrivateArgumentParser(description=__doc__)
    parser.add_argument("selected", type=Path)
    parser.add_argument("rebuilt", type=Path)
    args = parser.parse_args(argv)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            report = compare(args.selected, args.rebuilt)
    except Exception:
        # JSON, ZIP and NPY parser diagnostics can include private values and paths.
        print("M4 comparison failed. Check the private snapshots and reference table.", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
