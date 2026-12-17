"""Prepare (or independently admit) a private T15 learned-sentence replay candidate."""

import argparse
import hashlib
import json
import math
import re
import shutil
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

import h5py
import numpy as np

from fidetype.adapters.b2t25 import normalize_words
from fidetype.trust.content import CommitGate
from fidetype.trust.policy import Action, DecisionPolicy, PolicyConfig, PolicyInputs

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import replay
from prepare_t12 import EVIDENCE_FIELDS, PROTOCOL, pool_bins, private_directory, read, require, store_candidate

PREP = HERE.parent / "2026-11-13-m4-01-02-lookahead/results/prep.json"
ARCHIVE = "brain-to-text-25/neural/t15_copyTask_neuralData.zip"
ARCHIVE_SHA = "fb828fa7ef937aca405d6912addc876f6747f75a8a1711f6d2052aacf34ec5b5"
CHECKPOINT_SHA = "8fafe9160616815296a27cab00b16a795dbcbc56dcc52fa75c1c68e82482ac72"
GUARD_SHA = "fca9a8d2db4b796f501f5f8408ed1eb704e12aac3abff7e2c83906d39f92ec8b"
GUARD_ID = "tcfg-4211e41a0b5d69b9"
PRIMARY = "p5-23/decisions-p5-23-t15-m4-13-learned.json"
REPLICA = "p5-24/decisions-p5-24-t15-m4-13-sentence.json"
N = 701


def decision(row, replica, i, truth, policy, gate, cutoff):
    require(all(row[k] == replica[k] for k in EVIDENCE_FIELDS)
            and type(row["i"]) is type(replica["i"]) is int and row["i"] == i, "pooled decision join mismatch")
    top = row["top1"]
    require(isinstance(top, str) and top == " ".join(top.split()) and row["truth"] == truth,
            "top choice or original reference mismatch")
    score, prob, risk = (row[k] for k in ("score", "p_top1", "guard_risk"))
    require(all(type(r[k]) in (float, int) and 0 <= r[k] <= 1
                for r in (row, replica) for k in ("score", "p_top1", "guard_risk"))
            and float(score).hex() == float(replica["score"]).hex(),
            "invalid learned decision values")
    commit = bool(top) and score >= cutoff and gate.violation(top, risk) is None
    inputs = PolicyInputs((top,) if top else (), prob, (), guard_risk=risk)
    fallback = policy.decide(inputs, final_attempt=True).action
    action = Action.COMMIT if commit else fallback
    public = {Action.COMMIT: "commit", Action.OFFER: "offer", Action.ABSTAIN: "withhold"}
    require(row["action"] == public[action] and row["raw"] == action.value
            and (not commit or " ".join(row["text"].split()) == top), "frozen policy decision mismatch")
    return dict(score=score if commit else None, fallback_offer=fallback == Action.OFFER,
                exact=top == truth, top_words=len(top.split()), truth_words=len(truth.split()),
                truth_chars=len(truth))


def validation_trials(archive, member_name, cache_path, session, scratch):
    """Join odd sorted HDF5 group positions to eligible NPZ rows without decoding signals."""
    s, n = session["session"], session["n_val_eval"]
    with zipfile.ZipFile(cache_path) as features, tempfile.TemporaryFile(dir=scratch) as tmp:
        counts = Counter(features.namelist())
        require(counts["val_eval_known.npy"] == 1, "expected one validation mask")
        with features.open("val_eval_known.npy") as mask:
            known = np.lib.format.read_array(mask, allow_pickle=False)
        require(known.dtype == np.bool_ and known.shape == (n,)
                and sum(~known) == session["n_val_eval_oov"], "eval membership mismatch")
        require(all(counts[f"val_eval_X{i}.npy"] == 1 for i in np.flatnonzero(known)),
                "expected one feature member per selected validation trial")
        with archive.open(member_name) as member:
            shutil.copyfileobj(member, tmp)
        tmp.seek(0)
        with h5py.File(tmp, "r") as val:
            selected = sorted(val.keys())[1::2]
            require(len(selected) == n, "original validation roster mismatch")
            for i, key in enumerate(selected):
                if not known[i]:
                    continue
                trial = val[key]
                block, number = (trial.attrs[k] for k in ("block_num", "trial_num"))
                require(all(isinstance(k, (int, np.integer)) and k >= 0 for k in (block, number)),
                        "invalid original chronology")
                position = (s, int(block), int(number))
                label = trial.attrs["sentence_label"]
                if isinstance(label, bytes):
                    label = label.decode("utf-8")
                require(isinstance(label, str), "invalid original reference")
                truth = normalize_words(label)
                shape = trial["input_features"].shape
                require(len(shape) == 2 and shape[1] == 512 and shape[0] > 0,
                        "invalid measured neural shape")
                bins = pool_bins(features, i, "val_eval")
                require(bins == shape[0], "measured duration mismatch")
                yield i, position, truth, bins


def project(root, scratch=None):
    derived = root / "derived"
    cache = derived / "m4-01-02-lookahead"
    roster = read(PREP)["sessions"]
    names = [r["session"] for r in roster]
    require(names == sorted(set(names)) == read(cache / "sessions.json"), "session chronology mismatch")
    metadata = read(derived / "m4-13/decode-m4-13-long0-val_eval.json")
    fixed = dict(run="m4-13-long0", which="dedicated_0", checkpoint_sha256=CHECKPOINT_SHA,
                 part="val_eval", lookahead_bins=[0], n_items=N, limit=None)
    require(all(k in metadata and metadata[k] == v for k, v in fixed.items()), "decoder metadata mismatch")
    with (root / "runs/m4-13-long0/best.pt").open("rb") as ck:
        require(hashlib.file_digest(ck, "sha256").hexdigest() == CHECKPOINT_SHA, "checkpoint mismatch")
    raw = (replay.BASE / "guard-p5-23-t15-m4-13-learned.json").read_bytes().replace(b"\r\n", b"\n")
    require(hashlib.sha256(raw).hexdigest() == GUARD_SHA, "frozen guard mismatch")
    guard = json.loads(raw)
    cfg, sheet = guard["config"], guard["sheet"]
    require(sheet["config_id"] == GUARD_ID and sheet["commit_threshold"] == 0.87, "guard identity mismatch")
    policy = DecisionPolicy(PolicyConfig(**{**cfg["policy"], "commit_p": math.inf}))
    gate = CommitGate.from_dict(cfg["commit_gate"])
    primary, replica = read(derived / PRIMARY), read(derived / REPLICA)
    require(len(primary) == len(replica) == N, "wrong decision count")
    with zipfile.ZipFile(derived / "m4-13/logprobs-m4-13-long0-val_eval.npz") as z:
        keys = z.namelist()
    require(len(keys) == len(set(keys)) == N, "invalid historical decoder key roster")
    remaining = set(keys)
    ordered = {}
    pooled = 0
    with (root / ARCHIVE).open("rb") as src:
        require(hashlib.file_digest(src, "sha256").hexdigest() == ARCHIVE_SHA, "original archive mismatch")
        src.seek(0)
        with zipfile.ZipFile(src) as archive:
            members = {}
            for name in archive.namelist():
                path = PurePosixPath(name)
                if path.name == "data_val.hdf5" and path.parent.name in names:
                    require(path.parent.name not in members, "duplicate validation member")
                    members[path.parent.name] = name
            for session in roster:
                s = session["session"]
                n = session["n_val_eval"]
                if not n:
                    continue
                trials = validation_trials(archive, members[s], cache / (s + ".npz"), session,
                                           root if scratch is None else scratch)
                for i, position, truth, bins in trials:
                    cache_key = f"{s}|val_eval|{i}|L0.npy"
                    require(cache_key in remaining, "decoder row missing or wrong split/lookahead")
                    remaining.remove(cache_key)
                    require(position not in ordered, "duplicate chronological identity")
                    row = decision(primary[pooled], replica[pooled], pooled, truth, policy, gate,
                                   sheet["commit_threshold"])
                    identity = f"b2t25/t15-m4-13/{s}/{position[1]}/{position[2]}".encode("ascii")
                    row.update(item_sha256=hashlib.sha256(identity).hexdigest(), neural_bins=bins)
                    ordered[position] = (row, primary[pooled]["score"])
                    pooled += 1
    require(not remaining and pooled == N, "incomplete historical join")
    rows, scores = [], hashlib.sha256()
    for ordinal, position in enumerate(sorted(ordered)):
        row, score = ordered[position]
        row["ordinal"] = ordinal
        scores.update(f"{ordinal} {row['item_sha256']} {float(score).hex()} {int(row['score'] is not None)}\n"
                      .encode("ascii"))
        rows.append(row)
    replay.validate(rows, sheet["commit_threshold"])
    return {"dataset": "t15", "config_id": GUARD_ID, "rows": rows}, scores.hexdigest()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--scratch", type=Path, help="existing private TEMP subdirectory for projection and HDF5 scratch")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--admit", action="store_true")
    p.add_argument("--attestation", type=Path)
    p.add_argument("--attestation-sha256")
    args = p.parse_args(argv)
    proof = None
    if args.admit:
        if not args.attestation or not re.fullmatch("[a-f0-9]{64}", args.attestation_sha256 or ""):
            p.error("admission requires the verifier manifest and its independently trusted digest")
        raw = args.attestation.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == args.attestation_sha256, "attestation digest mismatch")
        proof = json.loads(raw)
        fixed = dict(schema="t15-frozen-scores-attestation/1", protocol=PROTOCOL, n_trials=N,
                     config_id=GUARD_ID, archive_sha256=ARCHIVE_SHA, checkpoint_sha256=CHECKPOINT_SHA)
        required = set(fixed) | {"basis", "ordered_scores_sha256", "projection_sha256"}
        require(isinstance(proof, dict) and set(proof) == required and type(proof["n_trials"]) is int
                and all(proof[k] == v for k, v in fixed.items()), "attestation source or protocol mismatch")
        require(proof["basis"] in ("authenticated-historical-score-record", "independent-decoder-reconstruction"),
                "independent score provenance required")
        for field in ("ordered_scores_sha256", "projection_sha256"):
            require(isinstance(proof[field], str) and re.fullmatch("[a-f0-9]{64}", proof[field]),
                    "invalid attested digest")
    elif args.attestation or args.attestation_sha256:
        p.error("attestation arguments require --admit")
    root = args.data_root.resolve()
    directory = private_directory(root, args.scratch)
    out = directory / "t15-candidate.json"
    require(not out.resolve().is_relative_to(HERE.parents[1]) and out.resolve() == out and not out.is_symlink(),
            "output must be in private storage")
    projection, scores = project(root, directory if args.scratch is not None else None)
    data = json.dumps(projection, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    digest = hashlib.sha256(data).hexdigest()
    if proof is not None:
        require(proof["ordered_scores_sha256"] == scores, "independently bound scores differ")
        require(proof["projection_sha256"] == digest, "independently bound projection differs")
    store_candidate(out, data, verify=args.verify or args.admit)
    print("Admitted projection SHA-256" if args.admit else "Unattested candidate SHA-256", digest)


if __name__ == "__main__":
    main()
