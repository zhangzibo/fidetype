"""Generated HDF5, cache headers and historical sentence-writer rows only."""
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

h5py = pytest.importorskip("h5py")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_t15 as prep


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def source(tmp_path, monkeypatch):
    root = tmp_path / "generated"
    der = root / "derived"
    cache = der / "m4-01-02-lookahead"
    ck = root / "runs/m4-13-long0/best.pt"
    ck.parent.mkdir(parents=True)
    ck.write_bytes(b"generated checkpoint")
    monkeypatch.setattr(prep, "CHECKPOINT_SHA", digest(ck.read_bytes()))
    monkeypatch.setattr(prep, "N", 3)
    monkeypatch.setattr(prep, "PREP", tmp_path / "prep.json")
    put(prep.PREP, {"sessions": [dict(session="session", n_val_eval=4, n_val_eval_oov=1)]})
    put(cache / "sessions.json", ["session"])
    scores = [0.87, 0.8699999999999999, 0.94]
    rows = []
    buffer = io.BytesIO()
    with h5py.File(buffer, "w") as val:
        for j in range(8):
            g = val.create_group(str(j))
            if j in (1, 5, 7):
                i = len(rows)
                top = ["alpha", "beta", ""][i]
                action = ["COMMIT", "OFFER", "ABSTAIN"][i]
                g.attrs.update(block_num=[2, 1, 2][i], trial_num=[2, 9, 1][i], sentence_label=" ALPHA ")
                g.create_dataset("input_features", shape=(7 + i, 512), dtype="f")
                rows.append(dict(i=i, truth="alpha", top1=top, text=top if i == 0 else None,
                                 score=scores[i], p_top1=0.6, guard_risk=0.1, raw=action,
                                 action=["commit", "offer", "withhold"][i]))
    archive = root / prep.ARCHIVE
    archive.parent.mkdir(parents=True)
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("bundle/session/data_val.hdf5", buffer.getvalue())
    monkeypatch.setattr(prep, "ARCHIVE_SHA", digest(archive.read_bytes()))
    np.savez(cache / "session.npz", val_eval_known=np.array([True, False, True, True]),
             **{f"val_eval_X{i}": np.zeros((n,512), np.float16) for i,n in [(0,7),(2,8),(3,9)]})
    for path in (prep.PRIMARY, prep.REPLICA):
        put(der / path, rows)
    put(der / "m4-13/decode-m4-13-long0-val_eval.json",
        dict(run="m4-13-long0", which="dedicated_0", checkpoint_sha256=prep.CHECKPOINT_SHA,
             part="val_eval", lookahead_bins=[0], n_items=3, limit=None))
    np.savez(der / "m4-13/logprobs-m4-13-long0-val_eval.npz",
             **{f"session|val_eval|{i}|L0": np.zeros((1,41)) for i in (3,0,2)})
    return root


def test_temp_projection_and_hdf5(source, tmp_path, monkeypatch):
    scratch = tmp_path / "projection"
    scratch.mkdir()
    monkeypatch.setattr(prep.tempfile, "tempdir", str(tmp_path))
    temporary = prep.tempfile.TemporaryFile
    seen = []

    def checked(*args, **kwargs):
        seen.append(Path(kwargs["dir"]))
        return temporary(*args, **kwargs)

    monkeypatch.setattr(prep.tempfile, "TemporaryFile", checked)
    args = ["--data-root", str(source), "--scratch", str(scratch)]
    prep.main(args)
    prep.main([*args, "--verify"])
    assert seen and set(seen) == {scratch.resolve()}
    assert list(scratch.iterdir()) == [scratch / "t15-candidate.json"]
    assert not (source / "derived/p5-25").exists()
    with pytest.raises(ValueError, match="private TEMP"):
        prep.main(["--data-root", str(source), "--scratch", str(source)])


def test_candidate_and_independent_admission(source, tmp_path):
    args = ["--data-root", str(source)]
    prep.main(args)
    candidate = source / "derived/p5-25/t15-candidate.json"
    data = candidate.read_bytes()
    result = json.loads(data)
    assert result["dataset"] == "t15" and result["config_id"] == prep.GUARD_ID
    rows = result["rows"]
    assert all(set(r) == prep.replay.FIELDS for r in rows)
    assert [r["ordinal"] for r in rows] == [0,1,2]
    assert [r["neural_bins"] for r in rows] == [8,9,7]
    assert [r["exact"] for r in rows] == [False,False,True]
    assert [r["score"] for r in rows] == [None,None,0.87]
    assert [r["fallback_offer"] for r in rows] == [True,False,True]
    assert [r["top_words"] for r in rows] == [1,0,1]
    assert all(r["truth_chars"] == 5 and r["truth_words"] == 1 for r in rows)
    scores = hashlib.sha256()
    for i, (block,trial,s,bit) in enumerate([(1,9,0.8699999999999999,0),(2,1,0.94,0),(2,2,0.87,1)]):
        key = digest(f"b2t25/t15-m4-13/session/{block}/{trial}".encode())
        assert rows[i]["item_sha256"] == key
        scores.update(f"{i} {key} {s.hex()} {bit}\n".encode())
    proof = tmp_path / "independent.json"
    put(proof, dict(schema="t15-frozen-scores-attestation/1", protocol=prep.PROTOCOL,
                    config_id=prep.GUARD_ID, n_trials=3, archive_sha256=prep.ARCHIVE_SHA,
                    checkpoint_sha256=prep.CHECKPOINT_SHA, basis="authenticated-historical-score-record",
                    ordered_scores_sha256=scores.hexdigest(), projection_sha256=digest(data)))
    admit = [*args, "--admit", "--attestation", str(proof), "--attestation-sha256", digest(proof.read_bytes())]
    malformed = tmp_path / "float-count.json"
    put(malformed, {**prep.read(proof), "n_trials": 3.0})
    with pytest.raises(ValueError, match="attestation source or protocol"):
        prep.main([*args, "--admit", "--attestation", str(malformed),
                   "--attestation-sha256", digest(malformed.read_bytes())])
    prep.main(admit)
    with pytest.raises(FileExistsError):
        prep.main(args)
    with pytest.raises(ValueError, match="attestation digest"):
        prep.main([*admit[:-1], digest(data)])
    # A common edit to a historical noncommit leaves every released candidate byte unchanged.
    for name in (prep.PRIMARY, prep.REPLICA):
        path = source / "derived" / name
        records = prep.read(path)
        records[1]["score"] = 0.81
        put(path, records)
    prep.main([*args, "--verify"])
    with pytest.raises(ValueError, match="independently bound scores"):
        prep.main(admit)


@pytest.mark.parametrize("name", ["val_eval_known.npy", "val_eval_X2.npy"])
def test_refuse_duplicate_cache_member(source, name):
    derived = source / "derived"
    with zipfile.ZipFile(derived / "m4-01-02-lookahead/session.npz", "a") as cache:
        original = cache.read(name)
        with pytest.warns(UserWarning, match="Duplicate name"):
            cache.writestr(name, original)
    with pytest.raises(ValueError, match="expected one"):
        prep.main(["--data-root", str(source)])
    assert not (derived / "p5-25/t15-candidate.json").exists()


@pytest.mark.parametrize("fault", ["cache-duration", "wrong-lookahead", "reordered", "action", "reference"])
def test_refuse_bad_join(source, fault):
    der = source / "derived"
    if fault == "cache-duration":
        path = der / "m4-01-02-lookahead/session.npz"
        with np.load(path) as z:
            contents = dict(z)
        contents["val_eval_X2"] = contents["val_eval_X0"]
        np.savez(path, **contents)
    elif fault == "wrong-lookahead":
        np.savez(der / "m4-13/logprobs-m4-13-long0-val_eval.npz",
                 **{f"session|val_eval|{i}|L1": [] for i in (0,2,3)})
    else:
        for name in (prep.PRIMARY, prep.REPLICA):
            records = prep.read(der / name)
            if fault == "reordered":
                records.reverse()
            elif fault == "action":
                records[0]["action"] = "offer"
            else:
                records[0]["truth"] = "beta"
            put(der / name, records)
    with pytest.raises(ValueError):
        prep.main(["--data-root", str(source)])
    assert not (der / "p5-25/t15-candidate.json").exists()
