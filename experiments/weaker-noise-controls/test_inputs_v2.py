"""Generated metadata, references and numeric inputs only."""

from contextlib import contextmanager
import hashlib
import json

import numpy as np
import pytest

import inputs_v2 as v


def write_json(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def fixture(root, monkeypatch, name, fallback=False):
    t12 = name == "t12"
    base = root / (v.T12 if t12 else "m4-01-02-lookahead")
    base.mkdir()
    sessions = ["second", "first"]
    part = "pool" if t12 else "val_eval"
    texts = {s: {part: ["   generated\t" + s + " one ", "other", "third"]} for s in sessions}
    write_json(base / "texts.json", texts)
    write_json(base / "sessions.json", sessions)
    rows = [(s, i) for s in sessions for i in ((0, 1, 2) if t12 else (0, 2))]
    ids = tuple(f"{s}|{'pool' if t12 else 'val'}|{i}" for s, i in rows)
    truths = tuple(" ".join(texts[s][part][i].split()) for s, i in rows)
    keys = list(ids) if t12 else [f"{s}|val_eval|{i}|L0" for s, i in rows]
    rng = np.random.default_rng(42)
    xs = [rng.normal(size=(j + 2, 41)).astype(np.float16) for j in range(len(keys))]
    # Other splits can include unreadable object columns. They must never be opened.
    data = {"ignored|val_select|1|L0": np.array([None], dtype=object)}
    data.update(reversed(list(zip(keys, xs))))
    if t12:
        path = base / "logprobs.npz"
        write_json(base / "logprobs-meta.json", {"checkpoint_sha256": "abc"})
    elif name == "t15":
        path = base / "logprobs-m4-12-fixed0.npz"
    else:
        folder = root / ("trust-reruns-m4-13" if fallback else "m4-13")
        folder.mkdir()
        path = folder / "logprobs-m4-13-long0-val_eval.npz"
        if not fallback:
            alt = root / "trust-reruns-m4-13"
            alt.mkdir()
            (alt / path.name).write_bytes(b"unused")
    np.savez(path, **data)
    A = v.admission
    dataset, decoder, _ = A.SETS[name]
    n = len(rows)
    monkeypatch.setitem(A.SETS, name, (dataset, decoder, n))
    digest = v.hb.make_signal_checks([x.astype(np.float32) for x in xs], list(truths)).digest()
    split = {"dataset": dataset, "n_real": n, "trials": [
        {"h": v.hb.trial_hash(dataset, i), "text_sha256": hashlib.sha256(t.encode()).hexdigest()[:16]}
        for i, t in zip(ids, truths)]}
    docs = {
        (A.REGISTRATION, f"{A.SPLITS}/{dataset}.json"): split,
        (A.HISTORY, f"{A.RESULTS}/results.json"): {name: dict(dataset=dataset, decoder=decoder, n=n,
                                                               signal_digest=digest)},
        (A.REGISTRATION, f"experiments/{v.T12}/config.json"): {"decoder_checkpoint_sha256": "abc"},
        (A.REGISTRATION, f"experiments/{v.T12}/results/prep.json"): {"sessions": [
            {"session": "ignored", "role": "train"}, *[{"session": s, "role": "test"} for s in sessions]]},
    }
    monkeypatch.setattr(A, "_pinned", lambda commit, path: docs[commit, path])
    return ids, truths, xs, digest, path, data, split, base


@pytest.mark.parametrize("name,fallback", [("t15", False), ("m413", False), ("m413", True), ("t12", False)])
def test_historical_selection(tmp_path, monkeypatch, name, fallback):
    ids, truths, xs, digest, *_ = fixture(tmp_path, monkeypatch, name, fallback)
    got = v.load_inputs(name, derived_root=tmp_path)
    assert (got.trial_ids, got.truths, got.signal_digest) == (ids, truths, digest)
    for actual, source in zip(got.signals, xs, strict=True):
        assert actual.dtype == np.float32 and not actual.flags.writeable
        np.testing.assert_array_equal(actual, source)
    assert "generated" not in repr(got)


@pytest.mark.parametrize("fault", ["id order", "truth", "missing key", "extra held", "matrix", "nan",
                                   "width", "object", "nonarray", "wrong lookahead", "checkpoint"])
def test_reject_drift(tmp_path, monkeypatch, fault):
    name = "t12" if fault == "checkpoint" else "t15"
    ids, _, _, _, path, data, split, base = fixture(tmp_path, monkeypatch, name)
    key = "second|val_eval|0|L0"
    if fault == "id order":
        split["trials"].reverse()
    elif fault == "truth":
        refs = json.loads((base / "texts.json").read_text())
        refs["second"]["val_eval"][0] = "private edited reference"
        write_json(base / "texts.json", refs)
    elif fault == "missing key":
        del data[key]
    elif fault == "extra held":
        data["second|val_eval|1|L0"] = data[key]
    elif fault == "wrong lookahead":
        data[key.replace("L0", "L4")] = data.pop(key)
    elif fault == "matrix":
        data[key][0, 0] += 1
    elif fault == "nan":
        data[key][0, 0] = np.nan
    elif fault == "width":
        data[key] = data[key][:, :2]
    elif fault == "object":
        data[key] = np.array(["private object"], dtype=object)
    elif fault == "nonarray":
        data[key] = b"private member"
    else:
        write_json(base / "logprobs-meta.json", {"checkpoint_sha256": "wrong"})
    seen = []

    @contextmanager
    def reader(p):
        seen.append(p)
        try:
            yield data
        finally:
            seen.append("closed")

    with pytest.raises(ValueError) as exc:
        v.load_inputs(name, derived_root=tmp_path, archive_reader=reader)
    assert all(s not in str(exc.value) for s in (*ids, "private edited", "private member", str(path)))
    assert seen == ([] if fault == "checkpoint" else [path, "closed"])


def test_default_reader_refuses_pickled_member(tmp_path, monkeypatch):
    _, _, _, _, path, data, _, _ = fixture(tmp_path, monkeypatch, "m413")
    data["second|val_eval|0|L0"] = np.array([None], dtype=object)
    np.savez(path, **data)
    with pytest.raises(ValueError, match="malformed"):
        v.load_inputs("m413", derived_root=tmp_path)


def test_split_order_checked_before_matrix_reads(tmp_path, monkeypatch):
    _, _, _, _, _, data, split, _ = fixture(tmp_path, monkeypatch, "t12")
    split["trials"].reverse()

    class KeysOnly(dict):
        def __getitem__(self, key):
            pytest.fail("read a matrix before verifying the registered order")

    @contextmanager
    def reader(path):
        yield KeysOnly(data)

    with pytest.raises(ValueError, match="registered split"):
        v.load_inputs("t12", derived_root=tmp_path, archive_reader=reader)
