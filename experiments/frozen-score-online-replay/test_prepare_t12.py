"""Generated historical-format input on the ordinary T12 preparation path."""

import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import numpy as np
import pytest
from scipy.io import savemat

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_t12 as prep


def dump(path, value):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def source(tmp_path, monkeypatch):
    root = tmp_path / "private"
    registration = tmp_path / "registration"
    monkeypatch.setattr(prep, "REGISTRATION", registration)
    derived = root / "derived"
    cache = derived / prep.V2
    checkpoint = root / "runs/t12-v2-final/best.pt"
    checkpoint.parent.mkdir(parents=True)
    checkpoint.write_bytes(b"generated opaque bytes")
    pin = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    dump(cache / "logprobs-meta.json", {"checkpoint_sha256": pin})
    raw = root / "raw/b2t24"
    extracted = raw / "extracted/competitionData/test"
    extracted.mkdir(parents=True)
    archive = raw / "competitionData.tar.gz"
    roster, rows = [], []
    with tarfile.open(archive, "w:gz") as tar:
        for s in range(10):
            name = f"session{s}"
            roster.append({"session": name, "role": "test", "n_pool": 40})
            signals = np.empty((1, 40), object)
            pool, cues = {}, []
            for i in range(40):
                ordinal = len(rows)
                bins = 1 + i % 3
                signals[0, i] = np.zeros((bins, 1))
                pool[f"pool_X{i}"] = np.zeros((bins, 512), dtype=np.float16)
                truth = "word " + chr(97 + s) + chr(97 + i // 26) + chr(97 + i % 26)
                cues.append(truth.upper())
                commit = i % 2 == 0
                top = truth if i % 3 else "another word"
                rows.append(dict(i=ordinal, truth=truth, top1=top, text=top if commit else None,
                                 score=0.28 if commit else 0.279999, p_top1=0.8, guard_risk=0.1,
                                 action="commit" if commit else "offer", raw="COMMIT" if commit else "OFFER"))
            path = extracted / (name + ".mat")
            savemat(path, dict(tx1=signals, blockIdx=np.ones((1, 40)), sentenceText=np.array(cues)))
            tar.add(path, arcname=f"competitionData/test/{name}.mat")
            np.savez(cache / (name + ".npz"), **pool)
    dump(registration / "results/prep.json", {"sessions": roster})
    dump(registration / "config.json", dict(archive_md5=hashlib.md5(archive.read_bytes()).hexdigest(),
                                           decoder_checkpoint_sha256=pin))
    for path in (prep.PRIMARY_ROWS, prep.REPLICA_ROWS):
        dump(derived / path, rows)
    monkeypatch.setattr(sys, "argv", ["prepare_t12.py", "--data-root", str(root)])
    return root


def test_temp_projection(source, tmp_path, monkeypatch):
    scratch = tmp_path / "projection"
    scratch.mkdir()
    monkeypatch.setattr(prep.tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--scratch", str(scratch)])
    prep.main()
    candidate = scratch / "t12-candidate.json"
    assert candidate.is_file() and not (source / "derived/p5-25").exists()
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--verify"])
    prep.main()
    for bad in (source, source / "derived", tmp_path, tmp_path.parent):
        with pytest.raises(ValueError, match="private TEMP"):
            prep.private_directory(source.resolve(), bad)


def test_candidate_and_verify(source, monkeypatch):
    prep.main()
    path = source / "derived/p5-25/t12-candidate.json"
    initial = path.read_bytes()
    first, second, *rest = json.loads(initial)["rows"]
    assert len(rest) == 398 and set(first) == prep.replay.FIELDS
    assert (first["score"], first["fallback_offer"], first["exact"]) == (0.28, True, False)
    assert (second["score"], second["fallback_offer"], second["neural_bins"]) == (None, True, 2)
    with pytest.raises(FileExistsError):
        prep.main()
    assert path.read_bytes() == initial
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--verify"])
    prep.main()
    path.write_bytes(initial + b" ")
    with pytest.raises(ValueError, match="candidate differs"):
        prep.main()


@pytest.mark.parametrize("error,reason", [
    ("score", "decision row"), ("order", "reference join"), ("bins", "duration mismatch"),
    ("mat", "extracted test source"), ("archive", "archive checksum"), ("checkpoint", "checkpoint mismatch"),
])
def test_source_divergence(source, error, reason):
    derived = source / "derived"
    if error == "score":
        path = derived / prep.REPLICA_ROWS
        rows = prep.read(path)
        rows[0]["score"] = 0.2800000000000001
        dump(path, rows)
    elif error == "order":
        for name in (prep.PRIMARY_ROWS, prep.REPLICA_ROWS):
            path = derived / name
            rows = prep.read(path)
            rows[0]["truth"], rows[1]["truth"] = rows[1]["truth"], rows[0]["truth"]
            dump(path, rows)
    elif error == "bins":
        path = derived / prep.V2 / "session0.npz"
        with np.load(path) as pool:
            arrays = dict(pool)
        arrays["pool_X0"], arrays["pool_X1"] = arrays["pool_X1"], arrays["pool_X0"]
        np.savez(path, **arrays)
    else:
        paths = {"mat": "raw/b2t24/extracted/competitionData/test/session0.mat",
                 "archive": "raw/b2t24/competitionData.tar.gz", "checkpoint": "runs/t12-v2-final/best.pt"}
        with (source / paths[error]).open("ab") as file:
            file.write(b"changed")
    with pytest.raises(ValueError, match=reason):
        prep.main()
    assert not (derived / "p5-25/t12-candidate.json").exists()


def test_independent_admission_cli(source, tmp_path):
    # Run the real CLI from a fixture checkout with only its registration pins replaced.
    exps = tmp_path / "checkout/experiments"
    script = exps / prep.HERE.name / "prepare_t12.py"
    script.parent.mkdir(parents=True)
    for src in ("prepare_t12.py", "replay.py"):
        shutil.copyfile(prep.HERE / src, script.parent / src)
    shutil.copytree(prep.REGISTRATION, exps / prep.V2)
    for guard in (prep.replay.BASE / "guard-p5-23-t12-v2-learned.json",
                  prep.REPLICA / "guard-p5-24-t12-v2-sentence.json"):
        dest = exps / guard.relative_to(prep.HERE.parent)
        dest.parent.mkdir(parents=True)
        shutil.copyfile(guard, dest)

    def run(*args):
        return subprocess.run([sys.executable, "-IB", str(script), "--data-root", str(source), *args],
                              capture_output=True, text=True, timeout=30)

    projection = {"dataset": "t12", "config_id": prep.GUARD_ID, "rows": []}
    scores = hashlib.sha256()
    for ordinal in range(400):
        session, i = divmod(ordinal, 40)
        key = hashlib.sha256(f"b2t24/t12-v2/session{session}/pool/{i}".encode()).hexdigest()
        commit = i % 2 == 0
        score = 0.28 if commit else 0.279999
        scores.update(f"{ordinal} {key} {score.hex()} {int(commit)}\n".encode())
        projection["rows"].append(dict(ordinal=ordinal, item_sha256=key, score=score if commit else None,
                                       fallback_offer=True, exact=bool(i % 3), truth_chars=8,
                                       truth_words=2, top_words=2, neural_bins=1+i % 3))
    raw = json.dumps(projection, sort_keys=True, separators=(",", ":")).encode()
    frozen = hashlib.sha256(raw).hexdigest()
    cfg = prep.read(prep.REGISTRATION / "config.json")
    proof = {"schema": "t12-frozen-scores-attestation/1", "protocol": prep.PROTOCOL,
             "config_id": prep.GUARD_ID, "n_trials": 400, "basis": "independent-decoder-reconstruction",
             "archive_md5": cfg["archive_md5"], "checkpoint_sha256": cfg["decoder_checkpoint_sha256"],
             "ordered_scores_sha256": scores.hexdigest(), "projection_sha256": frozen}
    path = tmp_path / "generated-independent-proof.json"
    dump(path, proof)
    trusted = hashlib.sha256(path.read_bytes()).hexdigest()
    args = ["--admit", "--attestation", str(path), "--attestation-sha256", trusted]
    assert run().returncode == 0
    result = run(*args)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "Admitted projection SHA-256 " + frozen
    assert run("--admit").returncode != 0
    assert run(*args[:-1], "0"*64).returncode != 0
    candidate = source / "derived/p5-25/t12-candidate.json"
    for name in (prep.PRIMARY_ROWS, prep.REPLICA_ROWS):
        data = prep.read(source / "derived" / name)
        for r in data:
            if r["action"] == "commit":
                r["score"] = 0.99
        dump(source / "derived" / name, data)
    for r in projection["rows"]:
        if r["score"] is not None:
            r["score"] = 0.99
    candidate.write_text(json.dumps(projection, sort_keys=True, separators=(",", ":")), encoding="ascii")
    assert "Unattested candidate" in run("--verify").stdout
    refusal = run(*args)
    assert refusal.returncode != 0 and "independently bound scores differ" in refusal.stderr
    assert not refusal.stdout
