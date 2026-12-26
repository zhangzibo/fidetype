"""P14-12 metadata-only E1 cut audit. No fits, clearance, alternate pins or input flags.

Use the fixed SDK data root and the ordered combined MAT pin from the 2026-12-16
word-LM run. Hash whole files as opaque streams. Read seven metadata vectors
and check the neural matrix extent from its header only. SDK elapsed bins
are end minus go. Report final-bin inclusion separately and fail on any other
discrepancy. Count each pair once per check, by the other role. A training
cut can intersect both the other delay [delay, go) and the other E1 cut.
"""
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import stat
import sys
import warnings

import numpy as np
from scipy.io import loadmat, whosmat

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.handwriting_track.prepare import _entries

_MAT = "bdff15e69f4a610c9377446e99ae97bc75e21620a58666898824922866e14161"
_LAYOUT = "raw/willett-handwriting/extracted/handwritingBCIData/Datasets"
_FIELDS = ("goCueOnsetTimeBin", "sentenceEndTimeBin", "numTimeBinsPerSentence",
           "sentenceBlockNums", "excludedSentences", "delayCueOnsetTimeBin", "blockNumsTimeSeries")
_SIGNAL = "neuralActivityTimeSeries"
_ROLES = ("train", "val", "cal", "test", "excluded")


class Invalid(ValueError):
    """Only constant diagnostic codes may leave the verifier."""


def _check(ok, code):
    if not ok:
        raise Invalid(code)


def _inventory():
    root = Path(os.environ.get("FIDETYPE_BCI_DATA") or Path.home() / "bci-data").expanduser()
    _check(root.is_absolute() and not root.drive.startswith("\\"), "data_root")
    paths = sorted((root / _LAYOUT).glob("*/sentences.mat"))
    _check(len(paths) == 10, "file_count")
    result = {}
    for path in paths:
        info = path.lstat()
        _check(stat.S_ISREG(info.st_mode) and not path.parent.is_symlink()
               and not path.parent.is_junction() and 0 < info.st_size <= 400_000_000, "file_type")
        result[path] = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
    return result


def _digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").digest()


def _vectors(path, expected):
    # Recheck the open descriptor before parsing and after the selective read.
    with path.open("rb") as f:
        _check(file_digest(f, "sha256").digest() == expected, "changed_file")
        f.seek(0)
        headers = {}
        for name, shape, kind in whosmat(f, appendmat=False):
            if name in _FIELDS or name == _SIGNAL:
                _check(name not in headers, "duplicate_field")
                headers[name] = shape, kind
        _check(_SIGNAL in headers, "signal_extent")
        shape, kind = headers[_SIGNAL]
        _check(kind in {"double", "single", "uint8", "uint16", "uint32", "uint64",
                        "int8", "int16", "int32", "int64"}, "signal_type")
        _check(all(name in headers for name in _FIELDS), "metadata_vector")
        f.seek(0)
        data = loadmat(f, variable_names=list(_FIELDS), appendmat=False)
        f.seek(0)
        _check(file_digest(f, "sha256").digest() == expected, "changed_file")
    out = []
    for name in _FIELDS:
        v = data.get(name)
        flags = name == "excludedSentences"
        _check(type(v) is np.ndarray and v.ndim == 2 and 1 in v.shape and v.size > 0
               and v.dtype.kind in ("biuf" if flags else "iuf"), "metadata_vector")
        _check(np.isfinite(v).all() and v.min() >= (0 if flags else 1)
               and v.max() <= (1 if flags else 2**31 - 1)
               and (v.dtype.kind != "f" or np.equal(v, np.floor(v)).all()), "metadata_value")
        out.append(v.ravel().astype(np.int64, copy=False))
    _check(len({v.size for v in out[:-1]}) == 1, "trial_count")
    _check(shape == (out[-1].size, 192), "signal_extent")
    return out


def _hash(key):
    return sha256(("fidetype/tracks/0.2/willett-hw|" + key).encode()).hexdigest()


def _roles(session, ordinal, flags, entries):
    # SDK tracks.units_willett: skip exclusions for rank, preserve original index for identity.
    n = len(flags) - int(flags.sum())
    late = ordinal >= 7
    head = n // 3 if late else n - max(1, (n + 9) // 10)
    group = _hash("group|" + session)[:12]
    roles = []
    rank = 0
    for i, excluded in enumerate(flags):
        if excluded:
            roles.append("excluded")
            continue
        role = ("cal" if rank < head else "test") if late else ("train" if rank < head else "val")
        entry = next(entries, None)
        _check(entry is not None and entry["u"] == "trial" and entry["g"] == group
               and entry["h"] == _hash(f"{session}|{i}")[:16] and entry["s"] == role, "roster")
        roles.append(role)
        rank += 1
    _check(rank > 0, "empty_session")
    return roles


def _session(vectors, roles, report):
    go, end, lengths, labels, _, delay, blocks = vectors
    _check((delay <= go).all(), "delay_bounds")
    cuts = []
    for i, role in enumerate(roles):
        a = int(go[i]) - 1
        b = a + int(lengths[i])
        sdk = int(end[i]) - int(go[i])
        _check(0 <= a < b <= len(blocks) and sdk > 0 and end[i] <= len(blocks), "bounds")
        _check((blocks[a:b] == labels[i]).all(), "writing_block")
        c = b
        while c < min(b + 100, len(blocks)) and blocks[c] == blocks[a]:
            c += 1
        stats = report["roles"][role]
        stats["trials"] += 1
        stats["sdk_bins"] += sdk
        stats["writing_bins"] += b - a
        stats["cut_bins"] += c - a
        stats["full" if c == b + 100 else "session_end" if c == len(blocks) else "block_end"] += 1
        # SDK duration counts intervals. E1 may also include the final bin.
        delta = b - a - sdk
        stats["inclusive_end"] += int(delta == 1)
        stats["timing_conflicts"] += int(delta not in (0, 1))
        # Protect the SDK's inclusive end as well as the entire other E1 cut.
        cuts.append((a, c, int(end[i]), role, int(delay[i]) - 1))

    # Compare every pair, including earlier tails, nested windows and excluded rows.
    for i, (a, c, own_marker, role, own_delay) in enumerate(cuts):
        if role != "train":
            continue
        for j, (left, right, marker, other, start) in enumerate(cuts):
            if i == j or (other == "train" and j < i):
                continue
            hit = a < max(right, marker) and left < c
            delay_hit = max(a, start) < min(c, left)
            if other == "train":
                hit |= left < max(c, own_marker) and a < right
                delay_hit |= max(left, own_delay) < min(right, a)
            if delay_hit:
                report["delay_overlap_pairs"][other] += 1
            if hit:
                report["overlap_pairs"][other] += 1


def verify():
    files = _inventory()
    digests = [_digest(path) for path in files]
    _check(sha256(b"".join(digests)).hexdigest() == _MAT, "mat_pin")
    _check(_inventory() == files, "changed_inventory")
    entries = iter(_entries())
    fields = ("trials", "sdk_bins", "writing_bins", "cut_bins", "full", "session_end",
              "block_end", "inclusive_end", "timing_conflicts")
    report = {"roles": {r: dict.fromkeys(fields, 0) for r in _ROLES},
              "overlap_pairs": dict.fromkeys(_ROLES, 0),
              "delay_overlap_pairs": dict.fromkeys(_ROLES, 0)}
    for k, (path, digest) in enumerate(zip(files, digests, strict=True)):
        vectors = _vectors(path, digest)
        roles = _roles(path.parent.name, k, vectors[4], entries)
        _session(vectors, roles, report)
        del vectors
    _check(next(entries, None) is None and report["roles"]["excluded"]["trials"] == 33, "roster")
    _check(_inventory() == files, "changed_inventory")
    report["windows_ok"] = not (any(report["overlap_pairs"].values())
                                or any(report["delay_overlap_pairs"].values())
                                or any(r["timing_conflicts"] for r in report["roles"].values()))
    return report


def main():
    try:
        _check(len(sys.argv) == 1, "unexpected_arguments")
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            report = verify()
    except Invalid as exc:
        report = {"windows_ok": False, "error": str(exc)}
    except Exception:
        report = {"windows_ok": False, "error": "input_or_split_error"}
    print(json.dumps(report, sort_keys=True))
    return 0 if report["windows_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
