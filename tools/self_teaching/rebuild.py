"""Private, prospective M4 reconstruction. No archive reader, CLI or run permission.

rebuild(workspace, catalog=..., ...) takes an existing empty private scratch
directory outside the repository and study trees, under exclusive caller control.
The upstream verifier must authenticate the original ZIP (11,051,034,483
bytes, SHA256 below), perform a fresh immutable extraction, rule out links,
aliases and extra session trees,
and bind both callbacks to that extraction. An archive digest argument alone
cannot prove origin. Never supply a selected snapshot or old preparation cache.

catalog maps session -> {'train': tuple(keys), 'val': tuple(keys)}. Use () for
absent validation. Independently pin SHA256 of default json.dumps of the list
of (session, split, key) triples in sorted session, train then val, sorted key
order, encoded as UTF-8. Both readers take one triple and return (observed
triple, value). read_label supplies a sentence_label str or UTF-8 bytes.
read_features supplies one input_features matrix. Keep all inputs,
exceptions, outputs and receipts private.

On success compare workspace / 'snapshot' with compare_m4_v2. Retain the
returned nine-file manifest bytes and their SHA256 separately for reproduce
only after comparison. Interrupted staging directories or unreceipted output
are unusable. Start again in fresh scratch. No historical identity is inferred.
"""
from hashlib import file_digest, sha256
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
from fidetype.adapters.b2t25 import VOCAB, normalize_words

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "experiments/2026-12-10-self-teaching-harm"))
from compare_m4_v2 import PARTS, SESSIONS, TABLE
from compare_top1_v2 import pinned_source
from static_policy_v2 import _definitions

# M4-01/02 config, prep table (LF), t15-m4-13 released CMUdict.
ARCHIVE = "fb828fa7ef937aca405d6912addc876f6747f75a8a1711f6d2052aacf34ec5b5"
PREP = "60e4b1beb30e205315a94519cb9b431d2a79d1fee166e3208414e6a487a6a6bb"
CMU = "81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22"
PH_ID = {p: i for i, p in enumerate(VOCAB)}


def _check(ok):
    if not ok:
        raise ValueError("invalid private rebuild input or destination")


def _table():
    data = (REPO / TABLE).read_bytes().replace(b"\r\n", b"\n")
    _check(sha256(data).hexdigest() == PREP)
    return json.loads(data)["sessions"]


def _plan(catalog, pin):
    rows = _table()
    names = [row["session"] for row in rows]
    _check(type(catalog) is dict and len(catalog) == len(rows) == 45
           and all(type(s) is str for s in catalog) and sorted(catalog) == names)
    plan, roster = [], []
    for name, row in zip(names, rows):
        splits = catalog[name]
        _check(type(splits) is dict and splits.keys() == {"train", "val"})
        for keys in splits.values():
            _check(type(keys) is tuple and all(type(k) is str and k and k not in (".", "..")
                   and not re.search(r"[/\\\x00]", k) for k in keys) and len(set(keys)) == len(keys))
        tr, val = ([(name, p, k) for k in sorted(splits[p])] for p in ("train", "val"))
        roster.extend(tr)
        roster.extend(val)
        parts = dict(zip(PARTS, (tr, val[::2], val[1::2]), strict=True))
        _check(all(len(keys) == row["n_" + p] for p, keys in parts.items()))
        plan.append((row, parts))
    _check(type(pin) is str and sha256(json.dumps(roster).encode()).hexdigest() == pin)
    return plan


def _read(reader, identity):
    observed, value = reader(identity)
    _check(type(observed) is tuple and all(type(x) is str for x in observed) and observed == identity)
    return value


def _array(archive, key, array):
    with archive.open(key + ".npy", "w", force_zip64=True) as stream:
        np.lib.format.write_array(stream, array, version=(1, 0), allow_pickle=False)


def _session(out, row, parts, needed, phones, read_label, read_features):
    name = row["session"]
    words, labels, flags = {}, {}, {}
    for part, keys in parts.items():
        words[part], labels[part], flags[part] = [], [], []
        for identity in keys:
            text = _read(read_label, identity)
            if isinstance(text, bytes):
                text = text.decode("utf-8")
            _check(isinstance(text, str))
            text = normalize_words(text)
            ph, known = phones(text)
            words[part].append(text)
            if needed:
                labels[part].append(np.array([PH_ID[q] for q in ph], np.int16))
            flags[part].append(known and bool(ph))
        _check(flags[part].count(False) == row["n_" + part + "_oov"])
    if needed:
        with ZipFile(out / (name + ".npz"), "x") as archive:
            for part, keys in parts.items():
                for i, identity in enumerate(keys):
                    x = _read(read_features, identity)
                    _check(type(x) is np.ndarray and x.dtype.kind in "iuf"
                           and x.ndim == 2 and x.shape[0] > 0 and x.shape[1] == 512)
                    with np.errstate(over="raise", invalid="raise"):
                        x = x.astype(np.float32, copy=False).astype(np.float16)
                    _check(np.isfinite(x).all())
                    _array(archive, f"{part}_X{i}", x)
            for part in parts:
                _array(archive, part + "_n", np.array(len(words[part])))
            for part in parts:
                for i, ph in enumerate(labels[part]):
                    _array(archive, f"{part}_ph{i}", ph)
            for part in parts:
                _array(archive, part + "_known", np.array(flags[part], bool))
    return words


def rebuild(workspace, *, catalog, expected_catalog_sha256, archive_sha256, cmu, read_label, read_features):
    """Use only train and validation providers. Pass the exact CMUdict bytes."""
    root = Path(workspace)
    _check(root.is_absolute() and not root.drive.startswith("\\\\") and ".." not in root.parts
           and not root.is_relative_to(REPO) and "derived" not in (s.lower() for s in root.parts))
    for parent in (*reversed(root.parents), root):
        info = parent.lstat()
        _check(stat.S_ISDIR(info.st_mode)
               and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    _check(root.resolve(strict=True) == root and not any(root.iterdir()))
    _check(type(archive_sha256) is str and archive_sha256 == ARCHIVE
           and type(cmu) is bytes and sha256(cmu).hexdigest() == CMU)
    plan = _plan(catalog, expected_catalog_sha256)
    code = pinned_source((REPO / TABLE).parents[1] / "t15.py", "c6e5f0c91c729d3a20af0a0b422ee916456570c2")
    parser = _definitions(code, ("load_cmudict", "phonemize"),
                          {"re": re, "open": lambda *a, **kw: io.StringIO(cmu.decode("utf-8"))})
    lex = parser.load_cmudict(None)
    with TemporaryDirectory(dir=root) as tmp:
        out = Path(tmp) / "snapshot"
        out.mkdir(mode=0o700)
        texts = {}
        for i, (row, parts) in enumerate(plan):
            texts[row["session"]] = _session(out, row, parts, i in SESSIONS,
                                             lambda t: parser.phonemize(t, lex), read_label, read_features)
        (out / "sessions.json").write_bytes(json.dumps(list(texts)).encode())
        (out / "texts.json").write_bytes(json.dumps(texts).encode())
        files = {}
        for path in out.iterdir():
            with path.open("rb") as stream:
                files[path.name] = file_digest(stream, "sha256").hexdigest()
        receipt = json.dumps(files, sort_keys=True).encode()
        _check(len(files) == 9 and not os.path.lexists(root / "snapshot"))
        out.rename(root / "snapshot")
    return receipt
