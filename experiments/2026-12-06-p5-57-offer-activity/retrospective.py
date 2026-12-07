"""Score the published 80-template bank. Run with the CPU venv, -B -I.

Private paired checkpoints live in the experiment's TEMP folder. Only the
aggregate JSON beside this script is suitable for the project records.
"""

import hashlib
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

for name in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
    os.environ[name] = "-1"
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOFTWARE = "479ef80bad3b179d7c3458a2223642bd18626077"
EXPERIMENT = "experiments/2026-12-06-p5-57-offer-activity"
PINNED = {
    "src/fidetype/benchmark/hallucination.py": "39527388e98708be2d2babb23abad71ebc41ab67",
    "src/fidetype/pretrained/manifests/willett-hw.json": "c61dfedf0b778e865ec8311ab68cfa2ef28230d2",
    f"{EXPERIMENT}/demo.py": "db79ed5c8ea5c182b1eb79923848d0db5deea3f8",
}

DATA = Path.home() / "bci-data"
SPLIT = DATA / "derived/p15-08/willett"
FRAMES = DATA / "derived/p14-41"
FROZEN = {
    SPLIT / "splits.json": "903b7feba47981efeba08d99200137be5c199aba5ef7b31d05e07bcbc9dc8eb8",
    SPLIT / "meta.json": "6470e0cd3a0bf77e26cd89c99ac6127a97e129dc22c8c48b59cc159b7a374624",
    FRAMES / "items.json": "248de93ec48e144ca052d3284fb3840c8ea960279fa59ce33503df035e6ae981",
    FRAMES / "lp_test_real.npz": "ef571b3de839328b3eda9a7db3164e9a0343940c407cda58449b6a02f48891e4",
}
ORDER = "87748c56fe1c29e1999a2eeeee27c91c94ac3619294ff0fcfe3b694748ec9cde"
DRAWS = {
    "rest": "497a301ee10bb1491567d90ea8f34e1e52cc8efa059d72d307e3a0b5b4549cd1",
    "other_movement": "a686f3d3540464f354af0f16c18ce1b666786db5de15d36e5835f5a0195f746c",
    "other_modality": "09e3cf070255ef77520c87aa158165afd6f4101ab09d088080d13dc680c34769",
}


def digest(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()


def file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def target_bank():
    for path, expected in FROZEN.items():
        if file_hash(path) != expected:
            raise ValueError(f"frozen input mismatch: {path.name}")
    indices = json.loads((SPLIT / "splits.json").read_bytes())["test"]
    metadata = json.loads((SPLIT / "meta.json").read_bytes())
    order = []
    for ordinal, idx in enumerate(indices):
        row = metadata[idx]
        order.append([ordinal, idx, row["session"], row["block"], row["trial"], row["T"]])
    if len(order) != 80 or digest(order) != ORDER:
        raise ValueError("ordered target list differs from eligibility manifest")
    with np.load(FRAMES / "lp_test_real.npz", allow_pickle=False) as archive:
        return [row[2] for row in order], [archive[f"arr_{i}"] for i in range(80)]


def decision_record(result):
    # Keep the decision and the identity of its visible content in private
    # scratch. No transcript, offered string or participant identifier is saved.
    return [result.raw_action, digest([result.text, result.choices]), result.complete,
            result.n_words_committed]


def score(db, kind, ordinal, matrix, baseline, gated):
    from demo import Counts

    h = hashlib.sha256(json.dumps([matrix.dtype.str, matrix.shape]).encode())
    h.update(np.ascontiguousarray(matrix).data)
    matrix_hash = h.hexdigest()
    cached = db.execute("SELECT matrix_hash, counts FROM pairs WHERE kind=? AND ordinal=?",
                        (kind, ordinal)).fetchone()
    if cached:
        if cached[0] != matrix_hash:
            raise ValueError("cached pair has different matrix content")
        return Counts(**json.loads(cached[1]))
    a, b = baseline.decide(matrix), gated.decide(matrix)
    counts = Counts()
    counts.add(a, b)
    with db:
        db.execute("INSERT INTO pairs VALUES (?, ?, ?, ?, ?, ?)",
                   (kind, ordinal, matrix_hash, json.dumps(decision_record(a)), json.dumps(decision_record(b)),
                    json.dumps(vars(counts))))
    baseline.audit_log.clear()
    gated.audit_log.clear()
    return counts


def add_counts(total, pair):
    for field, value in vars(pair).items():
        setattr(total, field, getattr(total, field) + value)


def git_bytes(*args):
    return subprocess.check_output(["git", *args], cwd=REPO)


def published_runner():
    path = f"{EXPERIMENT}/retrospective.py"
    published = git_bytes("show", f"origin/main:{path}")
    if Path(__file__).read_bytes().replace(b"\r\n", b"\n") != published:
        raise ValueError("the local evaluator differs from its published version")
    return hashlib.sha256(published).hexdigest()


def frozen_runtime(directory):
    # Import the entire transitive Fidetype implementation from the named
    # commit, including its readouts, gate code, manifest and scoring helpers.
    if any(k == "demo" or k.split(".")[0] == "fidetype" for k in sys.modules):
        raise RuntimeError("start the evaluator in a fresh isolated interpreter")
    raw = git_bytes("-c", "core.autocrlf=false", "-c", "core.eol=lf", "archive", "--format=zip",
                    SOFTWARE, "src/fidetype", f"{EXPERIMENT}/demo.py")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.comment.decode() != SOFTWARE:
            raise ValueError("unexpected software revision")
        for path, expected in PINNED.items():
            data = archive.read(path)
            if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != expected:
                raise ValueError(f"registered blob mismatch: {path}")
        archive.extractall(directory)
    sys.path[:0] = [str(directory / "src"), str(directory / EXPERIMENT)]
    import fidetype
    import demo

    if (Path(fidetype.__file__).resolve() != directory / "src/fidetype/__init__.py" or
            Path(demo.__file__).resolve() != directory / EXPERIMENT / "demo.py"):
        raise RuntimeError("scoring modules resolved outside the pinned archive")
    return hashlib.sha256(raw).hexdigest()


def open_checkpoint(path, identity):
    db = sqlite3.connect(path)
    if db.execute("PRAGMA user_version").fetchone()[0] == 0:
        if db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchone():
            db.close()
            raise ValueError("unversioned checkpoint")
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE identity (fingerprint TEXT NOT NULL)")
            db.execute("INSERT INTO identity VALUES (?)", (identity,))
            db.execute("CREATE TABLE pairs (kind, ordinal, matrix_hash, before, after, counts, "
                       "PRIMARY KEY(kind, ordinal))")
            db.execute("PRAGMA user_version=1")
    if (db.execute("PRAGMA user_version").fetchone()[0] != 1 or
            db.execute("SELECT fingerprint FROM identity").fetchall() != [(identity,)]):
        db.close()
        raise ValueError("checkpoint belongs to a different run")
    return db


def compare(db, sessions, matrices, baseline, gated):
    from demo import Counts, overall_verdict
    from fidetype.benchmark.hallucination import NONTARGET_KINDS, make_nontarget

    total = Counts()
    per_session = {}
    for i, (session, matrix) in enumerate(zip(sessions, matrices, strict=True)):
        pair = score(db, "target", i, matrix, baseline, gated)
        add_counts(total, pair)
        add_counts(per_session.setdefault(session, Counts()), pair)
    print("80 target pairs complete", flush=True)

    controls = {}
    segment_hash = hashlib.sha256()
    for kind in NONTARGET_KINDS:
        track = make_nontarget(matrices, blank_id=0, seed=57, n_segments=300, kinds=[kind])
        if digest(track.template_idx[kind]) != DRAWS[kind]:
            raise ValueError(f"frozen draw mismatch: {kind}")
        counts = Counts()
        segment_hash.update(kind.encode() + b"\n")
        for i, matrix in enumerate(track.segments[kind]):
            segment_hash.update(np.ascontiguousarray(matrix, dtype=np.float32).tobytes())
            add_counts(counts, score(db, kind, i, matrix, baseline, gated))
            if (i + 1) % 50 == 0:
                print(f"{kind}: {i + 1}/300", flush=True)
        controls[kind] = counts.control_report()
        del track
    target = total.target_report()
    return {"scope": "exposed target bank", "eligibility_commit": "6164b38",
              "baseline_guard_id": baseline.guard_id, "gated_guard_id": gated.guard_id,
              "generator_seed": 57, "segments_sha256": segment_hash.hexdigest(),
              "target": target, "target_by_session": [row.target_report() for row in per_session.values()],
              "controls": controls, "verdict_for_this_bank": overall_verdict(target, controls)}


def main():
    if not sys.flags.isolated or not sys.dont_write_bytecode or np.__version__ != "2.5.4":
        raise RuntimeError("use the CPU interpreter with -B -I and NumPy 2.5.4")
    runner = published_runner()
    scratch = Path(tempfile.gettempdir()) / HERE.name
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        archive = frozen_runtime(Path(directory))
        from fidetype import pretrained
        from fidetype.trust import OfferGate

        model = pretrained.load("willett-hw", cache_dir=DATA / "pretrained", verify=True)
        baseline, gated = model.guard(), model.guard()
        gated.set_offer_gate([*gated.offer_gates, OfferGate("handwriting_letters", 3)])
        if (baseline.guard_id != "tcfg-39aac48688b8bd12+ogate-3f39cc94f648400e" or
                gated.guard_id != "tcfg-39aac48688b8bd12+ogate-f78a6a3269af26a5"):
            raise ValueError("guard identity differs from eligibility manifest")
        sessions, matrices = target_bank()
        identity = digest([SOFTWARE, archive, runner, sys.version, np.__version__, list(FROZEN.values()),
                           ORDER, DRAWS, baseline.guard_id, gated.guard_id])
        db = open_checkpoint(scratch / f"{identity}.sqlite", identity)
        try:
            report = compare(db, sessions, matrices, baseline, gated)
        finally:
            db.close()
    report.update(software_commit=SOFTWARE, software_archive_sha256=archive,
                  evaluator_sha256=runner, checkpoint_identity=identity)
    out = HERE / "retrospective.json"
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(out)
    print("Aggregate report complete", flush=True)


if __name__ == "__main__":
    main()
