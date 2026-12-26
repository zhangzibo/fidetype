"""Offline P6-09 prompt overlap from authenticated training labels and shapes.

Usage: repeats.py --extraction-dir DIR --cmu FILE --archive ZIP
DIR contains the session directories directly or under hdf5_data_final.
The raw ZIP is hashed in full. Only training members are decompressed.
HDF5 inspection reads sentence labels and feature dimensions only.
known_train counts dictionary-eligible labels before length filtering.
post_filter_train applies the common M4-12/M4-13 pre-sampling length filter.
Neither count describes physical sampling during training.
Counts compare legacy truncated fingerprints. They do not certify trial identity.
"""

from collections import Counter
from contextlib import ExitStack, contextmanager
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import stat
import sys
from zipfile import ZipFile

import h5py
from fidetype.adapters.b2t25 import normalize_words

if __package__:
    from . import variant as v
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import variant as v


# M4-01/02 config.json archive_size and archive_sha256. No configured paths.
ARCHIVE_SIZE = 11051034483
ARCHIVE_SHA256 = "fb828fa7ef937aca405d6912addc876f6747f75a8a1711f6d2052aacf34ec5b5"
PREFIX = "hdf5_data_final"
TRAIN = "data_train.hdf5"
# LF-normalized M4-01/02 prep pin shared with validation_noise/audit.py.
PREP = v.ROOT / "experiments/2026-11-13-m4-01-02-lookahead/results/prep.json"
PREP_SHA = "60e4b1beb30e205315a94519cb9b431d2a79d1fee166e3208414e6a487a6a6bb"
MAX_TRAIN_BINS = 2475  # train_bins.max in the pinned preparation table (including OOV).
TRAIN_CONFIGS = (
    ("2026-11-14-m4-12-decoder-retrain", "8a0c46b87f4ea91347bc7b1c37de76249f5cffd8eea2029c9846102c70f25acc"),
    ("2026-11-15-m4-13-long-train", "d786df081eb815665c55bbfdb6b7817917070ce171f8a1419863887794a615b0"),
)
MANIFEST = v.ROOT / "src/fidetype/pretrained/manifests/t15-m4-13.json"
MANIFEST_SHA = "7c6a955df44582c00bbdbd81e4fe8b8f5c69d5d2a44b7473471a730308295f33"


def _require(valid):
    if not valid:
        raise ValueError("invalid coverage input")


def _candidate():
    units = v._roster()
    _require(v._split(units) == json.loads(v.SPLIT.read_bytes()))
    return Counter(u.ref["hash"] for u in units)


def _sessions():
    prep = v._pinned(PREP, PREP_SHA)
    rows = prep["sessions"]
    expected = {r["session"]: (r["n_train"], r["n_train"] - r["n_train_oov"]) for r in rows}
    _require(len(rows) == len(expected) == prep["n_sessions"] == 45
             and sum(n for n, _ in expected.values()) == prep["n_train"] == 8072
             and sum(k for _, k in expected.values()) == prep["n_train_used"] == 8065)
    return expected


def _plain(path):
    info = path.lstat()
    _require(not stat.S_ISLNK(info.st_mode)
             and not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT))
    return info


def _directory(path):
    path = path.absolute()
    _require(".." not in path.parts)
    for part in (*reversed(path.parents), path):
        _require(stat.S_ISDIR(_plain(part).st_mode))
    return path


def _file(path):
    info = _plain(path)
    _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    return info


def _train_files(root, expected):
    def folders(parent):
        _require(not (parent / TRAIN).exists())
        return {p.name: p for p in parent.iterdir() if stat.S_ISDIR(_plain(p).st_mode)}

    dirs = folders(_directory(root))
    if dirs.keys() == {PREFIX}:
        dirs = folders(dirs[PREFIX])
    _require(dirs.keys() == expected.keys())
    files = []
    seen = set()
    for name in expected:
        # The original prep recursively found training files. A second tree
        # below a session must not disappear from our roster comparison.
        _require(not any(stat.S_ISDIR(_plain(p).st_mode) for p in dirs[name].iterdir()))
        path = dirs[name] / TRAIN
        info = _file(path)
        seen.add((info.st_dev, info.st_ino))
        files.append((path, info))
    _require(len(seen) == len(expected))
    return files


def _unchanged(path, info, stream):
    # Windows may report different ctimes via lstat and fstat. Compare
    # each clock to its own baseline and verify the shared file identity.
    named = _file(path)
    _require(named.st_ctime_ns == info.st_ctime_ns)
    for current in (os.fstat(stream.fileno()), named):
        _require(os.path.samestat(info, current) and current.st_nlink == 1
                 and (info.st_size, info.st_mtime_ns) == (current.st_size, current.st_mtime_ns))


@contextmanager
def _stable(path, info):
    with path.open("rb") as stream:
        ctime = os.fstat(stream.fileno()).st_ctime_ns
        _unchanged(path, info, stream)
        yield stream
        _unchanged(path, info, stream)
        _require(os.fstat(stream.fileno()).st_ctime_ns == ctime)


def _archive_pins(path, files):
    path = _directory(path.parent) / path.name
    info = _file(path)
    _require(info.st_size == ARCHIVE_SIZE)
    expected = {f"{PREFIX}/{p.parent.name}/{TRAIN}": local.st_size for p, local in files}
    pins = {}
    with _stable(path, info) as stream:
        _require(file_digest(stream, "sha256").hexdigest() == ARCHIVE_SHA256)
        _unchanged(path, info, stream)
        stream.seek(0)
        with ZipFile(stream) as archive:
            members = {}
            for item in archive.infolist():
                name = item.filename
                _require(name == item.orig_filename and "\\" not in name
                         and not stat.S_ISLNK(item.external_attr >> 16))
                if name.rstrip("/ .").rsplit("/", 1)[-1].casefold() == TRAIN:
                    _require(name in expected and name not in members and item.file_size == expected[name]
                             and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG))
                    members[name] = item
            _require(members.keys() == expected.keys())
            for name, member in members.items():
                with archive.open(member) as source:
                    pins[name.split("/")[1]] = file_digest(source, "sha256").digest()
    return pins


def _dictionary(path):
    item, = (r for r in v._pinned(MANIFEST, MANIFEST_SHA)["files"]
             if r["role"] == "text" and r["name"] == "cmudict.dict")
    path = _directory(path.parent) / path.name
    info = _file(path)
    _require(info.st_size == item["size"] and path.suffix.lower() not in (".h5", ".hdf5"))
    with _stable(path, info) as stream:
        raw = stream.read(item["size"] + 1)
    _require(sha256(raw).hexdigest() == item["sha256"])
    # M4-01/02 t15.py:46-69 keeps the first pronunciation after stripping
    # variant suffixes. Removing stress digits does not change token counts.
    lengths = {}
    for line in raw.decode("utf-8").splitlines():
        fields = line.partition("#")[0].split()
        if len(fields) >= 2:
            lengths.setdefault(re.sub(r"\(\d+\)$", "", fields[0].lower()), len(fields) - 1)
    return lengths


def _length_rule():
    rule = (3, 14, 4)
    for folder, pin in TRAIN_CONFIGS:
        config = v._pinned(v.ROOT / "experiments" / folder / "config.json", pin)
        _require((config["train"]["random_cut_bins"], config["model"]["patch"],
                  config["model"]["stride"]) == rule)
    return rule


def _fingerprint(words):
    # P15-07 held_t15 and hallucination.split_definition: unsalted UTF-8
    # reference after whitespace collapse, distinct from the salted trial ID.
    return sha256(" ".join(words.split()).encode("utf-8")).hexdigest()[:16]


def _bins(group):
    _require(type(group.get("input_features", getlink=True)) is h5py.HardLink)
    features = group["input_features"]
    _require(type(features) is h5py.Dataset and h5py.h5o.get_info(features.id).rc == 1
             and not features.is_virtual and features.id.get_create_plist().get_external_count() == 0)
    shape = features.shape
    _require(shape is not None and len(shape) == 2 and shape[1] == 512 and 0 < shape[0] <= MAX_TRAIN_BINS)
    return shape[0]


def _labels(stream, count):
    stream.seek(0)
    with h5py.File(stream, "r") as f:
        _require(len(f) == count)
        for key in sorted(f.keys()):
            _require(type(f.get(key, getlink=True)) is h5py.HardLink)
            group = f[key]
            _require(type(group) is h5py.Group and h5py.h5o.get_info(group.id).rc == 1)
            label = group.attrs["sentence_label"]
            if isinstance(label, bytes):
                label = label.decode("utf-8")
            _require(isinstance(label, str) and label.strip())
            label.encode("utf-8")  # Reject surrogate escapes from malformed variable-length attributes.
            yield normalize_words(label), _bins(group)


def report(extraction_dir, cmu, archive):
    candidate = _candidate()
    expected = _sessions()
    cut, patch, stride = _length_rule()
    files = _train_files(Path(extraction_dir), expected)
    dictionary = _dictionary(Path(cmu))
    pins = _archive_pins(Path(archive), files)
    all_train, known, filtered = Counter(), Counter(), Counter()
    # Authenticate every session before the first label. Keep the same open
    # descriptors through HDF5 parsing and check again before releasing counts.
    with ExitStack() as stack:
        streams = {}
        for path, info in files:
            stream = stack.enter_context(_stable(path, info))
            _require(file_digest(stream, "sha256").digest() == pins[path.parent.name])
            streams[path.parent.name] = stream
        for path, info in files:
            name = path.parent.name
            count, eligible = expected[name]
            _unchanged(path, info, streams[name])
            n = 0
            for words, bins in _labels(streams[name], count):
                key = _fingerprint(words)
                all_train[key] += 1
                tokens = words.split()
                if tokens and all(w in dictionary for w in tokens):
                    known[key] += 1
                    n += 1
                    # One SIL between words. M4-12 train.py:266 and M4-13 train.py:343.
                    phones = sum(dictionary[w] for w in tokens) + len(tokens) - 1
                    if (bins - cut - patch) // stride + 1 >= phones:
                        filtered[key] += 1
            _require(n == eligible)

    def overlap(train):
        matches = candidate.keys() & train.keys()
        return dict(train_rows=train.total(), matching_candidate_units=sum(candidate[k] for k in matches),
                    distinct_matching_prompts=len(matches))

    repeated = [n for n in candidate.values() if n > 1]
    return dict(candidate_units=candidate.total(), all_train=overlap(all_train), known_train=overlap(known),
                post_filter_train=overlap(filtered),
                within_candidate=dict(repeated_groups=len(repeated), affected_rows=sum(repeated),
                                      excess_copies=sum(repeated) - len(repeated)))


def main(args):
    try:
        _require(len(args) == 6 and set(args[::2]) == {"--extraction-dir", "--cmu", "--archive"}
                 and all(args[1::2]))
        options = dict(zip(args[::2], args[1::2]))
        result = report(options["--extraction-dir"], options["--cmu"], options["--archive"])
    except Exception:
        pass
    else:
        print(json.dumps(result, sort_keys=True))
        return
    sys.exit("training-label overlap unavailable or invalid")


if __name__ == "__main__":
    main(sys.argv[1:])
