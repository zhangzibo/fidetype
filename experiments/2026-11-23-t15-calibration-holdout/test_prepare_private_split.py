"""Generated-only parity and rejection cases for the projection candidate."""

import copy
import hashlib
import itertools
import json
from pathlib import Path
import string
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import holdout as H
from prepare_private_split import candidate


def encoded(value):
    return json.dumps(value).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def attest(projection, version):
    raw = encoded(projection)
    receipt = encoded(dict(schema="t15-split-projection-receipt/1", source_version=version,
                           projection_sha256=digest(raw)))
    return raw, receipt, digest(receipt)


@pytest.fixture
def generated(tmp_path, monkeypatch):
    # Only the historical comparator sees this generated source layout.
    root = tmp_path / "derived"
    source = root / "m4-01-02-lookahead"
    source.mkdir(parents=True)
    monkeypatch.setattr(H, "DERIVED_ROOT", root)
    words = ("generated " + "".join(pair) for pair in itertools.product(string.ascii_lowercase, repeat=2))
    held = list(itertools.islice((w for w in words if H.group_u(w) < H.Q), 3))
    shared, first, second = sorted(held, key=lambda w: H._u(H.SALT, "tune-group", w))
    names = ["generated-b", "generated-a"]
    mixed = {}
    sessions = []
    for name in names:
        train = [shared, first, ""] + [first] * 125 + [second]
        val = [shared.upper(), ""]
        mixed[name] = dict(train=train, val_select=val, val_eval=["sealed fixture"])
        projected = {}
        arrays = {}
        for part, texts in (("train", train), ("val_select", val)):
            known = [bool(w) for w in texts]
            projected[part] = dict(count=len(texts), known=known, texts=list(texts))
            arrays.update({part + "_n": len(texts), part + "_known": np.array(known)})
        np.savez(source / (name + ".npz"), **arrays)
        sessions.append(dict(name=name, **projected))
    (source / "sessions.json").write_bytes(encoded(names))
    (source / "texts.json").write_bytes(encoded(mixed))
    return source, root / "t15-calho", dict(schema="t15-split-projection/1", sessions=sessions)


def test_registered_writer_parity(generated):
    source, out, projection = generated
    raw, receipt, pin = attest(projection, H.tune_source_version(source))
    pair = candidate(raw, receipt, attested_receipt_sha256=pin)
    assert not out.exists()
    assert H.main(["write", "--derived", str(source), "--out", str(out), "--tune-labels"]) == 0
    assert pair.keys() == {"split.json", "tune-labels.json"}
    for name, body in pair.items():
        assert body == (out / name).read_bytes()
    assert len(json.loads(pair["tune-labels.json"])["texts"]) == 252


@pytest.mark.parametrize("field", ["val_eval", "test", "features", "phoneme_targets"])
def test_refuse_extra_fields_even_with_matching_digest(generated, field):
    source, _, projection = generated
    for obj in (projection["sessions"][0], projection["sessions"][0]["train"]):
        obj[field] = []
        raw, receipt, pin = attest(projection, H.tune_source_version(source))
        with pytest.raises(ValueError, match="fields"):
            candidate(raw, receipt, attested_receipt_sha256=pin)
        del obj[field]


def test_attestation_covers_original_stamps_and_exact_projection(generated):
    source, _, projection = generated
    version = H.tune_source_version(source)
    raw, receipt, pin = attest(projection, version)
    changed = copy.deepcopy(version)
    changed[1][3] += 1
    _, altered_receipt, _ = attest(projection, changed)
    for body, record in ((raw + b" ", receipt), (raw, altered_receipt)):
        with pytest.raises(ValueError, match="digest"):
            candidate(body, record, attested_receipt_sha256=pin)
    projection["sessions"].reverse()
    raw, receipt, pin = attest(projection, version)
    with pytest.raises(ValueError, match="session binding"):
        candidate(raw, receipt, attested_receipt_sha256=pin)
