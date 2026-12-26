"""P15-67 source metadata only. No cache, arrays or execution permission.

Use duplicate-free JSON metadata. The independent verifier supplies the digest
of [producer, index, splits] from the original roster and preparation evidence
and a second digest of the generic-only file descriptors. Never derive trusted
pins from the candidate. Producer values are SHA-256 of f22fb254 Git contents.
A matching declaration cannot prove which code ran or authenticate file bytes.
The public digest covers the frozen source recipe and extraction schema only.

At authorized load, bind the same roster, verify each file against its retained
SHA-256 and recheck headers, lengths and contents. Check finite signals, key
alignment and CTC via SessionSampler, and verify pre-quantization sums and
squares before session_moments.normalization. Never use mixed statistics.
"""

from hashlib import sha256
import json
import re


_PRODUCER = {
    "prep.py": "37dc2eed21b5df62dfde8234b66d01481d3fdaf23e1005da698c8c8e1a45a5ac",
    "emg2qwerty.py": "b9733bf53c6cc84353f2c73815522a192c9909f657e39b860d7440b26fa88220",
    "config.json": "ea6d31b1d949b42b69e7f567f1195a23d6557c88c796c5f2790e2dc284c3f406",
}
_EXTRACTION = {
    "fs": 2000, "win": 64, "hop": 20, "log_eps": 1e-6,
    "band_edges": [1, 2, 3, 4, 5, 6, 8, 10, 13, 16, 20, 25, 33],
    "vocab": ["<blank>", *map(chr, range(32, 127)), "\u232b", "\u23ce"],
}


def digest(value):
    """Canonical metadata SHA-256 for the independent verifier."""
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                             allow_nan=False, ensure_ascii=True).encode("ascii")).hexdigest()


def _require(ok):
    if not ok:
        raise ValueError("inconsistent source metadata")


def _roster(index, splits, controls):
    rows = index["sessions"]
    _require(type(rows) is list and type(splits) is dict)
    _require(digest({k: v for k, v in index.items() if k not in ("sessions", "totals")})
             == digest(_EXTRACTION))
    meta, users, stems = {}, {}, set()
    counts = ("n_samples", "n_frames", "n_keys", "dropped_keys", "n_prompts")
    for row in rows:
        name, user = row["session"], row["user"]
        _require(type(name) is str and name.strip() and type(user) is str and user.strip())
        # Distinct stems must also identify distinct files on Windows.
        _require(not re.search(r'[<>:"/\\|?*\x00-\x1f]', name) and name.casefold() not in stems)
        stems.add(name.casefold())
        _require(set(row) == {"session", "user", "seconds", *counts})
        _require(all(type(row[k]) is int and row[k] >= 0 for k in counts))
        _require(type(row["seconds"]) in (int, float) and row["seconds"] >= 0)
        _require(row["n_frames"] == max(0, (row["n_samples"] - 64) // 20 + 1))
        users.setdefault(user, []).append(name)
        meta[name] = row
    totals = index["totals"]
    size = totals["bytes"]
    frames = sum(r["n_frames"] for r in rows)
    # NPY prefixes and headers are padded to a multiple of 16 bytes.
    # This checks only aggregate plausibility. Never request excluded files.
    overhead = size - frames * 32 * 12 * 2
    _require(type(size) is int and overhead >= 16 * len(rows) and overhead % 16 == 0)
    _require(digest(totals) == digest(dict(sessions=len(rows), frames=frames, bytes=size,
                                          keys=sum(r["n_keys"] for r in rows),
                                          dropped_keys=sum(r["dropped_keys"] for r in rows))))

    layers = controls.session_layers(index, splits)
    excluded = splits["test_users"]
    _require(type(splits["personal"]) is dict and set(splits["personal"]) == set(excluded))
    personal = {}
    for user in excluded:
        names = sorted(users[user])
        personal[user] = dict(train=names[:-4], val=names[-4:-2], test=names[-2:])
    expected = dict(
        rule="see prep.py make_splits; salt fidetype-p11-01-2026-11-16",
        test_users=excluded, generic_train=list(layers), personal=personal,
        generic_val=sorted(s for v in personal.values() for s in v["val"]),
        generic_test=sorted(s for v in personal.values() for s in v["test"]),
        counts=dict(users=108, generic_train_users=100, generic_train_sessions=1036,
                    personal_train_sessions=sum(len(v["train"]) for v in personal.values())))
    _require(digest(splits) == digest(expected))
    return meta, layers


def _schemas(row):
    n, k, p = row["n_frames"], row["n_keys"], row["n_prompts"]
    return {".feat.npy": ["<f2", [n, 32, 12]],
            ".lab.npz": {"key_frame": ["<i8", [k]], "key_tok": ["<i2", [k]],
                         "prompt_lo": ["<i8", [p]], "prompt_hi": ["<i8", [p]],
                         "feat_sum": ["<f8", [32, 12]], "feat_sq": ["<f8", [32, 12]]}}


def admit(index, splits, producer, descriptors, *, controls, metadata_sha256, descriptors_sha256):
    """Return private controls.session_layers and public source counts/config digest.

    descriptors maps each generic filename to session, user, role, sha256 and
    schema (NumPy dtype.str and shape list, by member for the label archive).
    Inject the reviewed training-controls module. No descriptor for other roles.
    """
    try:
        _require(type(metadata_sha256) is str and type(descriptors_sha256) is str)
        _require(producer == _PRODUCER and digest([producer, index, splits]) == metadata_sha256)
        meta, layers = _roster(index, splits, controls)
        _require(type(descriptors) is dict and set(descriptors) ==
                 {s + ext for s in layers for ext in (".feat.npy", ".lab.npz")})
        _require(digest(descriptors) == descriptors_sha256)
        for name in layers:
            row = meta[name]
            for ext, schema in _schemas(row).items():
                entry = descriptors[name + ext]
                pin = entry["sha256"]
                _require(type(pin) is str and re.fullmatch("[0-9a-f]{64}", pin))
                expected = dict(session=name, user=row["user"], role="generic_train",
                                sha256=pin, schema=schema)
                _require(digest(entry) == digest(expected))
        frames = sum(meta[s]["n_frames"] for s in layers)
        _require(frames <= 2**53)
        return layers, dict(users=108, excluded_users=8, train_users=100, train_sessions=len(layers),
                            train_frames=frames, train_keys=sum(meta[s]["n_keys"] for s in layers),
                            source_config_sha256=digest([_PRODUCER, _EXTRACTION]))
    except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
        raise ValueError("source admission failed") from None
