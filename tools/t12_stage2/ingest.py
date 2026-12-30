"""Private T12 v2 manifest ingestion. Generated checks only, no admission or file access.

Supply immutable (stem, NPZ bytes) pairs in prep order, the sessions list from
prep.json, texts.json bytes, first-pronunciation stress-free CMU mapping and
independent archive (by stem), text and stage2.fingerprint SHA-256 pins.
The caller authenticates these separately, including the prep table at
29c1dc9 (f6bda75fc7f4), CMU bytes and the adapter from stage2.sources().
Prepared arrays cannot prove original unpadded lengths, 20 ms timing,
tx1 then spikePow, block order, last-block validation, later pool blocks or
rolling normalization. Independently verify the source and pinned prep
(64a84d73f17f, mapping 0ac81d211467) and recheck staging. Never pass this
builder's references to a predictor or use it as the independent audit.
"""
from hashlib import sha256
from io import BytesIO
import json
from math import prod
from tokenize import TokenError
from zipfile import BadZipFile, ZIP_STORED, ZipFile

import numpy as np
from fidetype.adapters import b2t25 as B

if __package__:
    from . import s7, stage2 as s
else:
    import s7
    import stage2 as s


def _unique(pairs):
    obj = dict(pairs)
    s.require(len(obj) == len(pairs), "duplicate text key")
    return obj


def _array(z, key, dtype, rank):
    # Plain np.savez members. Check extents before interpreting any bytes.
    info = z.getinfo(key + ".npy")
    with z.open(info) as f:
        fmt = np.lib.format
        s.require(info.compress_type == ZIP_STORED and fmt.read_magic(f) == (1, 0), "NPY format")
        shape, fortran, actual = fmt.read_array_header_1_0(f)
        s.require(actual == np.dtype(dtype) and len(shape) == rank
                  and all(type(n) is int and n >= 0 for n in shape)
                  and f.tell() + prod(shape) * actual.itemsize == info.file_size, "NPY layout")
        return np.frombuffer(f.read(), actual).reshape(shape, order="F" if fortran else "C")


def _partition(z, part, words, day):
    n = len(words)
    s.require(_array(z, part + "_n", "<i8", 0).item() == n, "partition count")
    flags = _array(z, part + "_known", "?", 1)
    s.require(flags.shape == (n,) and flags.view("u1").max() <= 1, "known flags")
    rows, eligible = [], []
    for i, (text, known, phones) in enumerate(words):
        x = _array(z, f"{part}_X{i}", "<f2", 2)
        ph = _array(z, f"{part}_ph{i}", "<i2", 1)
        bins = len(x)
        s.require(x.shape == (bins, 512) and bins > 0 and np.isfinite(x).all()
                  and np.abs(x).max() <= 10, "feature layout or range")
        s.require(bool(flags[i]) == known and tuple(ph) == phones, "pronunciation mismatch")
        # Hash even the excluded rows, in original partition order.
        rows.append([i, bins, sha256(x.tobytes(order="C")).hexdigest(), known,
                     sha256(ph.tobytes()).hexdigest(), text])
        if known:
            if day >= 7:
                s.require(bins >= 32, "undecodable replay item")
            elif part != "pool" and (bins - 32) // 4 + 1 < len(phones):
                continue
            eligible.append(i)
    data = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return sha256(data).hexdigest(), tuple(eligible)


def _reference(text, cmu):
    s.require(type(text) is str and text and text == B.normalize_words(text), "word normalization")
    tokens = text.split()
    # v2 phonemize skips unknown words but stores the other phones with SIL.
    present = [w for w in tokens if w in cmu]
    for word in present:
        pron = cmu[word]
        s.require(type(pron) in (list, tuple) and pron
                  and all(type(p) is str and p in B.PHONEMES for p in pron), "CMU pronunciation")
    return text, len(present) == len(tokens), s7._phones(" ".join(present), cmu)


def _session(day, rec, raw, words, cmu, pin):
    s.require(type(raw) is bytes and type(pin) is str and sha256(raw).hexdigest() == pin,
              "archive digest")
    s.require(type(rec["index"]) is int and rec["index"] == day
              and type(words) is dict and tuple(words) == s.PARTS, "session order")
    counts = tuple(rec["n_" + p] for p in s.PARTS)
    s.require(all(type(n) is int and n > 0 and type(words[p]) is list and len(words[p]) == n
                  for p, n in zip(s.PARTS, counts)), "text roster")
    keys = [f"{p}_X{i}" for p in s.PARTS for i in range(len(words[p]))]
    keys += [p + "_n" for p in s.PARTS]
    keys += [f"{p}_ph{i}" for p in s.PARTS for i in range(len(words[p]))]
    keys += [p + "_known" for p in s.PARTS]
    parts = []
    with ZipFile(BytesIO(raw)) as z:
        s.require([i.orig_filename for i in z.infolist()] == [k + ".npy" for k in keys], "archive members")
        for p in s.PARTS:
            refs = [_reference(text, cmu) for text in words[p]]
            oov = rec["n_" + p + "_oov"]
            s.require(type(oov) is int and oov == sum(not known for _, known, _ in refs), "OOV count")
            parts.append(_partition(z, p, refs, day))
    digests, indices = zip(*parts)
    return s.Session(rec["session"], counts, digests, pin, indices)


def ingest(archives, *, adapter, sessions, texts, texts_sha256, cmu, archive_sha256, expected_sha256):
    """Return (private Session tuple, aggregate exclusion counts).

    The base length filter applies only to train and val. Its unused pool
    retains known indices. S7 onward requires decodability, even when a
    reference is too long to fit. No features or references leave this call.
    """
    try:
        s.require(type(texts) is bytes and type(texts_sha256) is str
                  and sha256(texts).hexdigest() == texts_sha256, "text digest")
        sidecar = json.loads(texts.decode("utf-8"), object_pairs_hook=_unique)
        s.require(type(sessions) in (list, tuple), "ordered preparation table")
        names = tuple(r["session"] for r in sessions)
        adapter.schedule(names)
        s.require(type(sidecar) is dict and tuple(sidecar) == names and type(cmu) is dict
                  and type(archive_sha256) is dict and archive_sha256.keys() == set(names), "source roster")
        rows = []
        for day, (rec, (name, raw)) in enumerate(zip(sessions, archives, strict=True)):
            s.require(type(name) is str and name == rec["session"], "archive order")
            rows.append(_session(day, rec, raw, sidecar[name], cmu, archive_sha256[name]))
        rows = tuple(rows)
        s.require(type(expected_sha256) is str, "manifest digest")
        s.layout(adapter, rows, expected_sha256)
        unknown = sum(r["n_" + p + "_oov"] for r in sessions for p in s.PARTS)
        excluded = sum(sum(row.counts) - sum(row.sizes) for row in rows)
        return rows, dict(unknown=unknown, base_too_short=excluded - unknown)
    except (BadZipFile, EOFError, LookupError, TypeError, ValueError, OverflowError,
            AttributeError, RuntimeError, OSError, SyntaxError, TokenError):
        # Parser exceptions can contain private header lines. Discard their context.
        pass
    raise ValueError("inconsistent T12 preparation evidence") from None
