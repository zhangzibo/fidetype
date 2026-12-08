"""After plan publication: score.py --execute-reviewed --data-root ROOT --model-dir RELEASE.

Writes aggregate JSON to stdout. Private resumable action codes stay in derived/p5-60.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import numpy as np
from fidetype import pretrained
from fidetype.benchmark import hallucination as hb
from fidetype.pretrained.manifest import manifest_dir
from fidetype.utils.isolation import TimingLock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODEL = "t15-m4-13"
CONFIG = "tcfg-1016759f08a3f9a1"
GATED = CONFIG + "+ogate-0d7abf6ff3a18122"
CHECKPOINT = "8fafe9160616815296a27cab00b16a795dbcbc56dcc52fa75c1c68e82482ac72"
BANK = "038e1cc9a73769bead58952bf75ac57f7b7deaf52185368703372adabf4991d9"
MANIFEST_SHA = "3d6082b0d90108a9592abe71731c6ad1d62d6603ddb262323324f4e2ef7bcdbd"
GUARD_SHA = "b1a69a44032865620e0fd4e6fa6bb3ea8cf7bf748a2e486690268f660fca29d0"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def source_hash(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def software_id():
    # Bind cached actions to the actual installed code, including editable changes.
    package = Path(pretrained.__file__).resolve().parents[1]
    sources = {p.relative_to(package).as_posix(): source_hash(p) for p in package.rglob("*.py")}
    sources.update(runner=source_hash(Path(__file__)), plan=source_hash(HERE/"plan.md"),
                   numpy=np.__version__, python=sys.version)
    return hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()


def committed():
    for path in (HERE/"plan.md", HERE/"score.py", HERE/"test_score.py"):
        rel = path.relative_to(ROOT).as_posix()
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=ROOT, stderr=subprocess.DEVNULL)
        require(git("rev-parse", "HEAD:" + rel) == git("hash-object", "--", rel),
                "commit the reviewed registration and implementation before execution")


def templates(derived):
    # Same lookup, key order and float32 conversion as common.load_part in P15-56.
    name = "m4-13-long0-val_eval"
    folder = derived/"m4-13"
    if not (folder/f"logprobs-{name}.npz").is_file():
        folder = derived/"trust-reruns-m4-13"
    meta = json.loads((folder/f"decode-{name}.json").read_bytes())
    require(meta["checkpoint_sha256"] == CHECKPOINT and meta["step"] == 115000 and
            meta["part"] == "val_eval", "wrong decoder metadata")
    sessions = json.loads((derived/"m4-01-02-lookahead/sessions.json").read_bytes())
    order = {s: i for i, s in enumerate(sessions)}
    with np.load(folder/f"logprobs-{name}.npz", allow_pickle=False) as archive:
        keys = [key for key in archive.files if "|val_eval|" in key]
        def index(key):
            session, part, ordinal, _ = key.split("|")
            require(part == "val_eval", "wrong split key")
            return order[session], int(ordinal)
        require(len(keys) == len({index(key) for key in keys}) == 701, "incomplete template roster")
        return [archive[key].astype(np.float32) for key in sorted(keys, key=index)]


def guards(model):
    require(model.name == MODEL and source_hash(manifest_dir()/(MODEL+".json")) == MANIFEST_SHA
            and source_hash(model.guard_path()) == GUARD_SHA, "wrong release assets")
    decode = model.text_decoder()
    baseline = model.guard(decode_fn=decode, offer_gate=False, audit_text=False)
    gated = model.guard(decode_fn=decode, audit_text=False)
    require(baseline.config_id == gated.config_id == baseline.guard_id == CONFIG and
            gated.guard_id == model.manifest.guard_id() == GATED, "incorrect guard pair")
    return baseline, gated


def paired_actions(baseline, gated, matrix):
    old, new = baseline.decide(matrix), gated.decide(matrix)
    before, after = old.action, new.action
    require(before in ("commit", "offer", "withhold") and
            (before == after or (before, after) == ("offer", "withhold")), "invalid action change")
    if before == after:
        require((old.raw_action, old.text, old.choices, old.complete, old.n_words_committed) ==
                (new.raw_action, new.text, new.choices, new.complete, new.n_words_committed),
                "retained decision changed")
    baseline.audit_log.clear()
    gated.audit_log.clear()
    return before, after


def score_bank(nt, baseline, gated, db, *, expected_digest, n_segments, software):
    require(tuple(nt.kinds()) == hb.NONTARGET_KINDS and nt.seed == 0 and nt.blank_id == 0 and
            all(nt.sources[k] == "synthetic" and len(nt.segments[k]) == n_segments for k in nt.kinds())
            and nt.digest() == expected_digest, "unmatched non-target bank")
    binding = json.dumps([expected_digest, baseline.guard_id, gated.guard_id, software, n_segments])
    db.execute("CREATE TABLE IF NOT EXISTS pairs (binding TEXT, kind TEXT, ordinal INTEGER, "
               "before TEXT, after TEXT, PRIMARY KEY(binding, kind, ordinal))")
    records = {"ungated": [], "shipped": []}
    pairing = {}
    for kind in nt.kinds():
        retained = removed = 0
        for i, matrix in enumerate(nt.segments[kind]):
            row = db.execute("SELECT before, after FROM pairs WHERE binding=? AND kind=? AND ordinal=?",
                             (binding, kind, i)).fetchone()
            if row is None:
                before, after = paired_actions(baseline, gated, matrix)
                with db:
                    db.execute("INSERT INTO pairs VALUES (?,?,?,?,?)", (binding, kind, i, before, after))
            else:
                before, after = row
                require(before in ("commit", "offer", "withhold") and
                        (before == after or (before, after) == ("offer", "withhold")), "invalid saved pair")
            retained += before == after == "offer"
            removed += (before, after) == ("offer", "withhold")
            for arm, action in (("ungated", before), ("shipped", after)):
                records[arm].append(hb.NonTargetRecord(kind, i, int(action == "commit"), int(action == "offer")))
        pairing[kind] = dict(n=n_segments, offers_retained=retained, offers_withheld=removed)
    report = dict(model=MODEL, guard_ids=dict(ungated=baseline.guard_id, shipped=gated.guard_id),
                  segments_sha256=expected_digest, seed=nt.seed, blank_id=nt.blank_id,
                  software_sha256=software, paired=pairing, arms={})
    for arm, recs in records.items():
        outcomes = hb.to_nontarget_outcomes(recs, sources=nt.sources, system=arm)
        card = hb.score_nontarget_outcomes(outcomes)
        report["arms"][arm] = dict(kinds=card["kinds"], commit_verdict=card["nontarget_verdict"])
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--execute-reviewed", required=True, action="store_true")
    ap.add_argument("--data-root", required=True, type=Path)
    ap.add_argument("--model-dir", required=True, type=Path)
    args = ap.parse_args(argv)
    require(all(os.getenv(k) == "-1" for k in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES")) and
            all(os.getenv(k) == "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")),
            "use the registered CPU masks and thread limits")
    committed()
    derived = args.data_root.resolve(strict=True)/"derived"
    work = derived/"p5-60"
    require(work.resolve() == work and not work.is_relative_to(ROOT), "use a private study directory")
    work.mkdir(exist_ok=True)
    lock = TimingLock(directory=work)
    lock.acquire(label="paired offer gate scoring")
    try:
        model = pretrained.load(MODEL, weights=args.model_dir, verify=True, download=False)
        baseline, gated = guards(model)
        nt = hb.make_nontarget(templates(derived), seed=0, blank_id=0, n_segments=300)
        with closing(sqlite3.connect(work/"pairs.sqlite")) as db:
            report = score_bank(nt, baseline, gated, db, expected_digest=BANK, n_segments=300,
                                software=software_id())
    finally:
        lock.release()
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        # Source errors can carry input or filesystem details. Do not print them.
        raise SystemExit(f"Paired comparison unavailable ({type(exc).__name__}).") from None
